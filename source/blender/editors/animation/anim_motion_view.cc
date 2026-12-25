/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edanimation
 *
 * BFA - Motion View: the runtime of the live motion paths. BFA-only, see ED_anim_motion_view.hh.
 *
 * What it does, once per timer step: collect the subjects from the selection, ask the motion cache
 * for their poses over the frame range (#motion_cache::sync and #motion_cache::advance_all), and
 * when something changed build a new #Snapshot and tag the 3D views for a redraw. When nothing
 * changed, nothing is redrawn.
 *
 * Why there is no modal operator: `wm_autosave_timer` postpones saving for as long as any window
 * has a modal operator handler, so an operator that stays on would stop autosave for good. The
 * runtime hangs on a window UI handler (#WM_HANDLER_TYPE_UI in `win->modalhandlers`) and a 60 Hz
 * window timer instead.
 *
 * Invariants:
 * - Main thread only. The only cross reader is #snapshot_get(), guarded by a mutex.
 * - The handler never returns BREAK: every event goes on. #WM_HANDLER_KEEP_UI_WHEEL keeps it
 *   from turning off the wheel for later UI handlers.
 * - The handler stores no area or region (it is added without a context).
 * - Exactly one handler and one timer are live while running, both on the "host" window. The host
 *   decides the scene and view layer the paths belong to. The handler's user data is the
 *   generation number of the start: a handler of an earlier start that is not freed yet is
 *   recognised by it and does nothing.
 * - While the interface is locked (bake, locked render) the window manager calls no UI handler,
 *   so nothing ticks.
 *
 * Ends of life:
 * - Toggled off: timer removed, handlers flagged, our caches freed, snapshot cleared.
 * - The host window closes: moved to another window that shows the same scene, else off.
 * - A file is opened (also new, revert): off before the old data goes away (`load_pre`).
 * - Exit: off (`exit_pre`), and the memory is released before the allocator checks for leaks.
 * - Undo keeps windows and handlers. The cache frees itself then, the next step makes new ones.
 */

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <string>

#include "BLI_fileops.hh"
#include "BLI_listbase.hh"
#include "BLI_map.hh"
#include "BLI_math_vector.hh"
#include "BLI_string.hh"
#include "BLI_time.hh"
#include "BLI_vector.hh"

#include "DNA_action_types.h"
#include "DNA_anim_types.h"
#include "DNA_armature_types.h"
#include "DNA_object_types.h"
#include "DNA_scene_types.h"
#include "DNA_screen_types.h"
#include "DNA_windowmanager_types.h"

#include "BKE_action.hh"
#include "BKE_anim_data.hh"
#include "BKE_blender.hh"
#include "BKE_callbacks.hh"
#include "BKE_context.hh"
#include "BKE_main.hh"
#include "BKE_object.hh"
#include "BKE_report.hh"
#include "BKE_screen.hh"

#include "ANIM_action.hh"
#include "ANIM_action_iterators.hh"
#include "ANIM_armature.hh"

#include "RNA_access.hh"
#include "RNA_builder.hh"
#include "RNA_define.hh"

#include "WM_api.hh"
#include "WM_types.hh"

#include "ED_anim_motion_cache.hh"
#include "ED_anim_motion_view.hh"
#include "ED_screen.hh"

namespace blender {
namespace ed::motion_view {

namespace mc = motion_cache;

namespace {

/** Time the cache may spend filling frames in one timer step. */
constexpr double FILL_BUDGET_MS = 4.0;
constexpr double TIMER_STEP = 1.0 / 60.0;

struct KeyInfo {
  /** Frames with a key, sorted, whole frames only. */
  Vector<int> frames;
  /** A location curve of the owner really moves it. */
  bool moves_location = false;
};

struct Subject {
  Object *ob = nullptr;
  mc::Handle handle;
  /** Pose mode: paths of bones, else one path of the object. */
  bool pose_mode = false;
  Vector<std::string> bones;
};

struct SubjectState {
  /** Keys per owner: "" is the object, else a bone name. */
  Map<std::string, KeyInfo> keys;
  bool keys_valid = false;
  uint64_t revision_seen = 0;
};

/** Counters for tests. */
struct Counters {
  int64_t ticks = 0;
  int64_t publishes = 0;
  int64_t redraw_tags = 0;
  double tick_ms_max = 0.0;
};

struct Runtime {
  std::mutex mutex;
  /** Guarded by the mutex. */
  std::shared_ptr<const Snapshot> snapshot;

  /* Main thread only from here on. */
  Settings settings;
  bool running = false;
  /** Number of the current start, the user data of its handler. */
  uintptr_t generation = 0;
  wmWindow *host = nullptr;
  wmTimer *timer = nullptr;
  uint32_t scene_uid = 0;
  /** Set by every change that is not seen in the signature or the cache revisions. */
  bool dirty = true;
  uint64_t signature = 0;
  /** Keyed by #motion_cache::Handle::id. */
  Map<uint64_t, SubjectState> subjects;
  Counters counters;
};

Runtime &runtime()
{
  static Runtime r;
  return r;
}

/* -------------------------------------------------------------------- */
/** \name Colours
 * \{ */

/* Slow is cool, fast is warm. */
const float3 ramp_speed[4] = {
    {0.20f, 0.35f, 1.00f}, {0.10f, 0.85f, 0.95f}, {1.00f, 0.90f, 0.20f}, {1.00f, 0.25f, 0.10f}};
/* Even spacing is green, a jerk is red. */
const float3 ramp_evenness[4] = {
    {0.30f, 0.85f, 0.45f}, {0.85f, 0.90f, 0.25f}, {1.00f, 0.55f, 0.15f}, {1.00f, 0.10f, 0.10f}};

float3 ramp_color(const float3 (&stops)[4], float t)
{
  t = std::isfinite(t) ? std::clamp(t, 0.0f, 1.0f) * 3.0f : 0.0f;
  const int i = std::min(int(t), 2);
  return math::interpolate(stops[i], stops[i + 1], t - float(i));
}

/** The value that maps to the end of the ramp: the 95th percentile, so one jump does not turn the
 * rest of the path into one colour. */
float ramp_scale(Vector<float> &values, const float fixed)
{
  if (fixed > 0.0f) {
    return fixed;
  }
  if (values.is_empty()) {
    return 1.0f;
  }
  std::sort(values.begin(), values.end());
  const float pos = 0.95f * float(values.size() - 1);
  const int lo = int(pos);
  const int hi = std::min(lo + 1, int(values.size()) - 1);
  const float p = values[lo] + (values[hi] - values[lo]) * (pos - float(lo));
  return p > 1e-9f ? p : 1.0f;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Subjects and keys
 * \{ */

bool object_is_animated(const Object &ob)
{
  const AnimData *adt = BKE_animdata_from_id(&ob.id);
  return adt && (adt->action || !BLI_listbase_is_empty(&adt->nla_tracks) ||
                 !BLI_listbase_is_empty(&adt->drivers));
}

/**
 * The subject rules:
 * - Pose Mode (also while weight painting with a posed armature): the selected, visible pose bones
 *   of the active armature.
 * - Object Mode: the selected objects.
 * - Every other mode: nothing.
 * Only animated objects (action, NLA or drivers) are subjects.
 */
void collect_subjects(bContext *C, Vector<Subject> &r_subjects)
{
  Main *bmain = CTX_data_main(C);
  Scene *scene = CTX_data_scene(C);
  ViewLayer *view_layer = CTX_data_view_layer(C);
  if (!bmain || !scene || !view_layer) {
    return;
  }
  Object *active = CTX_data_active_object(C);
  Object *pose_ob = nullptr;
  if (active && (active->mode & OB_MODE_POSE)) {
    pose_ob = active;
  }
  else if (active && (active->mode & OB_MODE_WEIGHT_PAINT)) {
    pose_ob = BKE_object_pose_armature_get(active);
  }

  auto add = [&](Object *ob, const bool pose_mode) {
    if (!object_is_animated(*ob)) {
      return;
    }
    Subject s;
    s.ob = ob;
    s.pose_mode = pose_mode;
    if (pose_mode) {
      for (bPoseChannel &pchan : ob->pose->chanbase) {
        if (animrig::bone_is_selected(*ob, &pchan)) {
          s.bones.append(pchan.name);
        }
      }
      if (s.bones.is_empty()) {
        return;
      }
    }
    s.handle = mc::ensure(bmain, scene, view_layer, ob);
    if (!s.handle.is_null()) {
      r_subjects.append(std::move(s));
    }
  };

  if (pose_ob && pose_ob->type == OB_ARMATURE && pose_ob->pose) {
    add(pose_ob, true);
  }
  else if (!active || active->mode == OB_MODE_OBJECT) {
    const int limit = std::max(runtime().settings.max_objects, 1);
    CTX_DATA_BEGIN (C, Object *, ob, selected_objects) {
      if (r_subjects.size() < limit) {
        add(ob, false);
      }
    }
    CTX_DATA_END;
  }
}

/** One pass over the assigned action: key frames per owner and which owners move by location. */
void scan_keys(const Object &ob, SubjectState &state)
{
  state.keys.clear();
  state.keys_valid = true;
  const AnimData *adt = BKE_animdata_from_id(&ob.id);
  if (!adt || !adt->action) {
    return;
  }
  animrig::foreach_fcurve_in_action_slot(adt->action->wrap(), adt->slot_handle, [&](FCurve &fcu) {
    if (!fcu.rna_path_ptr || !fcu.bezt || fcu.totvert == 0) {
      return;
    }
    std::string owner;
    bool location = false;
    int start = 0, end = 0;
    if (BLI_str_quoted_substr_range(fcu.rna_path_ptr, "pose.bones[", &start, &end)) {
      owner.assign(fcu.rna_path_ptr + start, size_t(end - start));
      location = strstr(fcu.rna_path_ptr + end, "].location") != nullptr;
    }
    else {
      location = STRPREFIX(fcu.rna_path_ptr, "location");
    }
    if (location) {
      /* Only a curve that moves counts. Keying sets and imported files put constant location
       * keys on every bone, and those limbs must keep the path of their tip. */
      float lo = fcu.bezt[0].vec[1][1], hi = lo;
      for (int i = 0; i < fcu.totvert; i++) {
        for (int j = 0; j < 3; j++) {
          lo = std::min(lo, fcu.bezt[i].vec[j][1]);
          hi = std::max(hi, fcu.bezt[i].vec[j][1]);
        }
      }
      location = (hi - lo) > 1e-6f;
    }
    KeyInfo &info = state.keys.lookup_or_add_default_as(owner);
    info.moves_location |= location;
    for (int i = 0; i < fcu.totvert; i++) {
      const float frame = fcu.bezt[i].vec[1][0];
      if (std::abs(frame - std::round(frame)) < 1e-3f) {
        info.frames.append(int(std::round(frame)));
      }
    }
  });
  for (KeyInfo &info : state.keys.values()) {
    std::sort(info.frames.begin(), info.frames.end());
    info.frames.resize(std::unique(info.frames.begin(), info.frames.end()) - info.frames.begin());
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Paths and snapshot
 * \{ */

void path_frame_range(const Scene &scene, const Settings &settings, int &r_start, int &r_end)
{
  const bool preview = (scene.r.flag & SCER_PRV_RANGE) != 0;
  r_start = preview ? scene.r.psfra : scene.r.sfra;
  r_end = std::max(preview ? scene.r.pefra : scene.r.efra, r_start);
  if (settings.path_window > 0) {
    /* Around the current frame, inside the range. The current frame may be outside of it. */
    r_start = std::max(r_start, scene.r.cfra - settings.path_window);
    r_end = std::max(std::min(r_end, scene.r.cfra + settings.path_window), r_start);
  }
}

/** \a bone_index is -1 for the object origin. */
std::shared_ptr<const PathData> build_path(const Subject &subject,
                                           const int bone_index,
                                           const bool use_head,
                                           std::string label,
                                           const KeyInfo *keys,
                                           const int start,
                                           const int end)
{
  const Settings &settings = runtime().settings;
  auto path = std::make_shared<PathData>();
  path->object_uid = subject.ob->id.session_uid;
  path->label = std::move(label);
  path->use_head = use_head;
  path->frame_start = start;
  const int n = end - start + 1;
  path->positions = Array<float3>(n, float3(0.0f));
  path->colors = Array<float3>(n, float3(1.0f));
  path->flags = Array<uint8_t>(n, 0);
  path->speed = Array<float>(n, 0.0f);

  for (int i = 0; i < n; i++) {
    const mc::PosePtr pose = mc::frame_data(subject.handle, start + i).poses;
    if (!pose) {
      continue;
    }
    if (bone_index >= 0) {
      if (bone_index >= pose->heads.size()) {
        continue;
      }
      path->positions[i] = use_head ? pose->heads[bone_index] : pose->tails[bone_index];
    }
    else {
      path->positions[i] = pose->object_to_world.location();
    }
    path->flags[i] = PATH_FRAME_CACHED;
  }
  if (keys) {
    for (const int frame : keys->frames) {
      if (frame >= start && frame <= end) {
        path->flags[frame - start] |= PATH_FRAME_KEY;
      }
    }
  }

  /* Speed: the mean length of the two segments that meet at a frame. Evenness: the change of the
   * step from one segment to the next. Frames that are not cached yet take no part. */
  auto cached = [&](const int i) {
    return i >= 0 && i < n && (path->flags[i] & PATH_FRAME_CACHED);
  };
  Array<float> evenness(n, 0.0f);
  for (int i = 0; i < n; i++) {
    if (!cached(i)) {
      continue;
    }
    float sum = 0.0f;
    int segments = 0;
    for (const int other : {i - 1, i + 1}) {
      if (cached(other)) {
        sum += math::distance(path->positions[i], path->positions[other]);
        segments++;
      }
    }
    path->speed[i] = segments ? sum / float(segments) : 0.0f;
    if (cached(i - 1) && cached(i + 1)) {
      evenness[i] = math::length(path->positions[i + 1] - 2.0f * path->positions[i] +
                                 path->positions[i - 1]);
    }
  }
  if (n >= 3) {
    evenness[0] = evenness[1];
    evenness[n - 1] = evenness[n - 2];
  }

  const bool by_evenness = settings.path_color == PATH_COLOR_EVENNESS;
  const Span<float> values = by_evenness ? evenness.as_span() : path->speed.as_span();
  Vector<float> sorted;
  for (int i = 0; i < n; i++) {
    if (cached(i)) {
      sorted.append(values[i]);
    }
  }
  const float scale = ramp_scale(sorted, settings.speed_scale);
  for (int i = 0; i < n; i++) {
    if (settings.path_color == PATH_COLOR_PLAIN) {
      path->colors[i] = use_head ? float3(0.85f, 0.85f, 0.9f) : float3(0.7f, 0.9f, 0.7f);
    }
    else {
      path->colors[i] = ramp_color(by_evenness ? ramp_evenness : ramp_speed, values[i] / scale);
    }
  }
  return path;
}

void build_paths(const Subject &subject,
                 SubjectState &state,
                 const int start,
                 const int end,
                 Vector<std::shared_ptr<const PathData>> &r_paths)
{
  const std::string name = subject.ob->id.name + 2;
  if (!subject.pose_mode) {
    r_paths.append(build_path(subject, -1, false, name, state.keys.lookup_ptr_as(""), start, end));
    return;
  }
  const Vector<std::string> cache_bones = mc::bone_names(subject.handle);
  for (const std::string &bone : subject.bones) {
    const int bone_index = int(cache_bones.first_index_of_try(bone));
    if (bone_index < 0) {
      continue; /* The cache has not evaluated the pose yet. */
    }
    const KeyInfo *keys = state.keys.lookup_ptr_as(bone);
    /* The head/tip rule: the path follows the tip (what a limb does), unless a location curve
     * moves the head itself (roots, IK controls), which a connected bone cannot do. */
    bool use_head = false;
    if (keys && keys->moves_location) {
      const bPoseChannel *pchan = BKE_pose_channel_find_name(subject.ob->pose, bone.c_str());
      const Bone *data_bone = pchan ? pchan->bone_get(*subject.ob) : nullptr;
      use_head = data_bone && !(data_bone->flag & BONE_CONNECTED);
    }
    r_paths.append(build_path(subject, bone_index, use_head, name + ":" + bone, keys, start, end));
  }
}

void publish(std::shared_ptr<const Snapshot> snapshot)
{
  Runtime &r = runtime();
  std::lock_guard<std::mutex> lock(r.mutex);
  r.snapshot = std::move(snapshot);
}

void tag_view3d_regions(wmWindowManager *wm)
{
  if (!wm) {
    return;
  }
  for (wmWindow &win : wm->windows) {
    bScreen *screen = WM_window_get_active_screen(&win);
    if (!screen) {
      continue;
    }
    for (ScrArea &area : screen->areabase) {
      if (area.spacetype != SPACE_VIEW3D) {
        continue;
      }
      for (ARegion &region : area.regionbase) {
        if (region.regiontype == RGN_TYPE_WINDOW) {
          ED_region_tag_redraw(&region);
          runtime().counters.redraw_tags++;
        }
      }
    }
  }
}

/** Free the caches of the objects that are not subjects any more. */
void free_unused(const Span<Subject> subjects)
{
  Runtime &r = runtime();
  r.subjects.remove_if([&](const auto &item) {
    for (const Subject &s : subjects) {
      if (s.handle.id == item.key) {
        return false;
      }
    }
    mc::free_cache(mc::Handle{item.key});
    return true;
  });
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Tick
 * \{ */

uint64_t hash_mix(const uint64_t h, const uint64_t v)
{
  return h ^ (v + 0x9e3779b97f4a7c15ull + (h << 6) + (h >> 2));
}

/** One step: sync and fill the caches, publish and redraw when something changed. */
void tick(bContext *C)
{
  Runtime &r = runtime();
  wmWindowManager *wm = CTX_wm_manager(C);
  Scene *scene = CTX_data_scene(C);
  if (!scene || (wm && wm->runtime->is_interface_locked)) {
    return;
  }
  const double t0 = BLI_time_now_seconds();
  r.counters.ticks++;
  r.scene_uid = scene->id.session_uid;

  int start, end;
  path_frame_range(*scene, r.settings, start, end);

  Vector<Subject> subjects;
  collect_subjects(C, subjects);
  free_unused(subjects);

  uint64_t signature = hash_mix(scene->id.session_uid, uint64_t(uint32_t(start)));
  signature = hash_mix(signature, uint64_t(uint32_t(end)));
  Vector<int> dead;
  for (const int i : subjects.index_range()) {
    Subject &s = subjects[i];
    mc::set_range(s.handle, start, end);
    mc::set_center(s.handle, scene->r.cfra);
    /* Sync every step, before #advance_all does it internally: only this report tells that the
     * keys changed. */
    const mc::SyncReport report = mc::sync(s.handle);
    if (report.dead) {
      dead.append(i);
      continue;
    }
    if (report.animation_changed || report.all_frames) {
      r.subjects.lookup_or_add_default(s.handle.id).keys_valid = false;
      r.dirty = true;
    }
    signature = hash_mix(signature, s.handle.id);
    signature = hash_mix(signature, uint64_t(s.pose_mode));
    for (const std::string &bone : s.bones) {
      signature = hash_mix(signature, get_default_hash(bone));
    }
  }
  for (int i = int(dead.size()) - 1; i >= 0; i--) {
    subjects.remove(dead[i]);
  }

  mc::advance_all(FILL_BUDGET_MS);

  bool changed = r.dirty || signature != r.signature;
  for (const Subject &s : subjects) {
    SubjectState &state = r.subjects.lookup_or_add_default(s.handle.id);
    const uint64_t revision = mc::revision(s.handle);
    if (revision != state.revision_seen) {
      state.revision_seen = revision;
      changed = true;
    }
  }

  if (changed) {
    r.dirty = false;
    r.signature = signature;
    auto snapshot = std::make_shared<Snapshot>();
    snapshot->scene_uid = scene->id.session_uid;
    snapshot->settings = r.settings;
    if (r.settings.paths) {
      for (const Subject &s : subjects) {
        SubjectState &state = r.subjects.lookup(s.handle.id);
        if (!state.keys_valid) {
          scan_keys(*s.ob, state);
        }
        build_paths(s, state, start, end, snapshot->paths);
      }
    }
    publish(std::move(snapshot));
    r.counters.publishes++;
    tag_view3d_regions(wm);
  }
  r.counters.tick_ms_max = std::max(r.counters.tick_ms_max, (BLI_time_now_seconds() - t0) * 1e3);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Start, stop and the host window
 * \{ */

int handle_event(bContext *C, const wmEvent *event, void *user_data);
void handler_removed(bContext *C, void *user_data);

bool window_is_open(const wmWindowManager &wm, const wmWindow *win)
{
  for (const wmWindow &iter : wm.windows) {
    if (&iter == win) {
      return true;
    }
  }
  return false;
}

void attach(wmWindowManager *wm, wmWindow *win)
{
  Runtime &r = runtime();
  r.host = win;
  r.timer = WM_event_timer_add(wm, win, TIMER, TIMER_STEP);
  WM_event_add_ui_handler(nullptr,
                          &win->runtime->modalhandlers,
                          handle_event,
                          handler_removed,
                          reinterpret_cast<void *>(r.generation),
                          WM_HANDLER_KEEP_UI_WHEEL);
}

/** Remove the timer and flag the handler. Flagged handlers are freed by the event loop later,
 * without calling #handler_removed, so this is safe from inside the handler and from callbacks. */
void detach(wmWindowManager *wm)
{
  Runtime &r = runtime();
  if (wm) {
    if (r.timer) {
      WM_event_timer_remove(wm, nullptr, r.timer);
    }
    for (wmWindow &win : wm->windows) {
      WM_event_remove_ui_handler(&win.runtime->modalhandlers,
                                 handle_event,
                                 handler_removed,
                                 reinterpret_cast<void *>(r.generation),
                                 true);
    }
  }
  r.timer = nullptr;
  r.host = nullptr;
}

void stop(wmWindowManager *wm)
{
  Runtime &r = runtime();
  if (!r.running) {
    return;
  }
  r.running = false;
  detach(wm);
  free_unused({});
  r.signature = 0;
  r.dirty = true;
  publish(nullptr);
  tag_view3d_regions(wm);
}

/** `load_pre` and `exit_pre`: the data goes away, the paths go first. */
void on_data_end(Main *bmain, PointerRNA ** /*pointers*/, const int /*num*/, void * /*arg*/)
{
  stop(bmain ? static_cast<wmWindowManager *>(bmain->wm.first()) : nullptr);
}

/** Containers of the runtime use the guarded allocator, release them before its leak check. */
void release_memory(void * /*user_data*/)
{
  Runtime &r = runtime();
  r.running = false;
  r.subjects = {};
  publish(nullptr);
}

/* Registered at the first start, so no startup code is touched. */
void ensure_callbacks()
{
  static bCallbackFuncStore stores[2];
  static const eCbEvent events[2] = {BKE_CB_EVT_LOAD_PRE, BKE_CB_EVT_EXIT_PRE};
  static bool registered = false;
  if (registered) {
    return;
  }
  registered = true;
  for (int i = 0; i < 2; i++) {
    stores[i].alloc = false;
    stores[i].func = on_data_end;
    stores[i].arg = nullptr;
    BKE_callback_add(&stores[i], events[i]);
  }
  BKE_blender_atexit_register(release_memory, nullptr);
}

/** The window manager frees the handlers of a window: it closes (or, with a file load or exit, the
 * callbacks have stopped us already). Move to a window that shows the same scene, or stop. */
void handler_removed(bContext *C, void *user_data)
{
  Runtime &r = runtime();
  if (!r.running || reinterpret_cast<uintptr_t>(user_data) != r.generation) {
    return;
  }
  wmWindowManager *wm = C ? CTX_wm_manager(C) : nullptr;
  if (!wm) {
    r.timer = nullptr;
    r.host = nullptr;
    r.running = false;
    publish(nullptr);
    return;
  }
  /* The closing window is in the context. It may still be in the list. */
  const wmWindow *closing = CTX_wm_window(C);
  wmWindow *next = nullptr;
  for (wmWindow &win : wm->windows) {
    if (&win == r.host || &win == closing) {
      continue;
    }
    const Scene *scene = WM_window_get_active_scene(&win);
    if (!scene || scene->id.session_uid != r.scene_uid) {
      continue;
    }
    /* A main window is better than a temporary one (preferences, render). */
    if (!next || (WM_window_is_temp_screen(next) && !WM_window_is_temp_screen(&win))) {
      next = &win;
    }
  }
  if (!next) {
    stop(wm);
    return;
  }
  if (r.timer) {
    WM_event_timer_remove(wm, nullptr, r.timer);
    r.timer = nullptr;
  }
  r.dirty = true;
  attach(wm, next);
}

int handle_event(bContext *C, const wmEvent *event, void *user_data)
{
  Runtime &r = runtime();
  if (r.running && reinterpret_cast<uintptr_t>(user_data) == r.generation &&
      event->type == TIMER && event->customdata == r.timer)
  {
    tick(C);
  }
  /* Never BREAK: every event goes on. */
  return WM_UI_HANDLER_CONTINUE;
}

wmOperatorStatus run_exec(bContext *C, wmOperator *op)
{
  Runtime &r = runtime();
  wmWindowManager *wm = CTX_wm_manager(C);
  wmWindow *win = CTX_wm_window(C);
  if (r.running) {
    const bool alive = wm && window_is_open(*wm, r.host);
    stop(wm);
    if (alive) {
      return OPERATOR_FINISHED;
    }
  }
  if (!wm || !win) {
    BKE_report(op->reports, RPT_ERROR, "Motion View needs a window");
    return OPERATOR_CANCELLED;
  }
  ensure_callbacks();
  r.running = true;
  r.generation++;
  r.dirty = true;
  r.signature = 0;
  r.counters = {};
  attach(wm, win);
  tick(C);
  /* Finished at once: nothing stays modal. */
  return OPERATOR_FINISHED;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Settings operator
 * \{ */

#ifdef WITH_BFA_MOTION_VIEW_TESTS

void write_text(const char *filepath, const std::string &text)
{
  if (filepath[0] == '\0') {
    printf("%s\n", text.c_str());
    return;
  }
  if (FILE *file = BLI_fopen(filepath, "wb")) {
    fwrite(text.data(), 1, text.size(), file);
    fclose(file);
  }
}

/** The state and the published paths as JSON (object and bone names are not escaped). */
std::string json_state()
{
  Runtime &r = runtime();
  const std::shared_ptr<const Snapshot> snapshot = snapshot_get();
  char buf[256];
  SNPRINTF(buf,
           "{\"running\":%s,\"ticks\":%lld,\"publishes\":%lld,\"redraw_tags\":%lld,"
           "\"tick_ms_max\":%.3f,\"caches\":%d,\"paths\":[",
           r.running ? "true" : "false",
           (long long)r.counters.ticks,
           (long long)r.counters.publishes,
           (long long)r.counters.redraw_tags,
           r.counters.tick_ms_max,
           mc::caches_num());
  std::string s = buf;
  if (snapshot) {
    for (const int p : snapshot->paths.index_range()) {
      const PathData &path = *snapshot->paths[p];
      s += p ? "," : "";
      s += "{\"label\":\"" + path.label + "\"";
      SNPRINTF(buf,
               ",\"use_head\":%s,\"frame_start\":%d,\"points\":[",
               path.use_head ? "true" : "false",
               path.frame_start);
      s += buf;
      for (const int i : path.positions.index_range()) {
        const float3 &co = path.positions[i];
        const float3 &col = path.colors[i];
        SNPRINTF(buf,
                 "%s[%.6f,%.6f,%.6f,%d,%.6f,%.3f,%.3f,%.3f]",
                 i ? "," : "",
                 co.x,
                 co.y,
                 co.z,
                 int(path.flags[i]),
                 path.speed[i],
                 col.x,
                 col.y,
                 col.z);
        s += buf;
      }
      s += "]}";
    }
  }
  return s + "]}";
}

#endif /* WITH_BFA_MOTION_VIEW_TESTS */

wmOperatorStatus set_exec(bContext *C, wmOperator *op)
{
  Runtime &r = runtime();
  Settings &settings = r.settings;
  char name[64];
  RNA_string_get(op->ptr, "name", name);
  const float value = RNA_float_get(op->ptr, "value");

  const std::pair<const char *, bool *> bools[] = {{"paths", &settings.paths},
                                                   {"dots", &settings.dots},
                                                   {"ticks", &settings.ticks},
                                                   {"keys", &settings.keys}};
  const std::pair<const char *, int *> ints[] = {{"path_color", &settings.path_color},
                                                 {"path_window", &settings.path_window},
                                                 {"max_objects", &settings.max_objects}};
  const std::pair<const char *, float *> floats[] = {{"path_alpha", &settings.path_alpha},
                                                     {"path_thickness", &settings.path_thickness},
                                                     {"speed_scale", &settings.speed_scale}};
  bool found = false;
  for (const auto &item : bools) {
    if (STREQ(name, item.first)) {
      *item.second = value != 0.0f;
      found = true;
    }
  }
  for (const auto &item : ints) {
    if (STREQ(name, item.first)) {
      *item.second = int(std::lround(value));
      found = true;
    }
  }
  for (const auto &item : floats) {
    if (STREQ(name, item.first)) {
      *item.second = value;
      found = true;
    }
  }
  if (found) {
    r.dirty = true;
    return OPERATOR_FINISHED;
  }
#ifdef WITH_BFA_MOTION_VIEW_TESTS
  /* Test actions: background mode runs no timers, and tests need to read the result. */
  if (STREQ(name, "tick")) {
    if (r.running) {
      for (int i = 0; i < std::max(1, int(value)); i++) {
        tick(C);
      }
    }
    return OPERATOR_FINISHED;
  }
  if (STREQ(name, "dump")) {
    char filepath[1024];
    RNA_string_get(op->ptr, "text", filepath);
    write_text(filepath, json_state());
    return OPERATOR_FINISHED;
  }
#else
  UNUSED_VARS(C);
#endif
  BKE_reportf(op->reports, RPT_ERROR, "Unknown Motion View setting '%s'", name);
  return OPERATOR_CANCELLED;
}

/** \} */

}  // namespace

std::shared_ptr<const Snapshot> snapshot_get()
{
  Runtime &r = runtime();
  std::lock_guard<std::mutex> lock(r.mutex);
  return r.snapshot;
}

}  // namespace ed::motion_view

void ANIM_OT_bfa_motion_view_run(wmOperatorType *ot)
{
  ot->name = "Motion View";
  ot->idname = "ANIM_OT_bfa_motion_view_run";
  ot->description =
      "Show live motion paths of the selected bones or objects in the 3D views. Run again to hide "
      "them";
  ot->exec = ed::motion_view::run_exec;
  ot->flag = OPTYPE_INTERNAL;
}

void ANIM_OT_bfa_motion_view_set(wmOperatorType *ot)
{
  ot->name = "Motion View Setting";
  ot->idname = "ANIM_OT_bfa_motion_view_set";
  ot->description = "Change a Motion View setting by name";
  ot->exec = ed::motion_view::set_exec;
  ot->flag = OPTYPE_INTERNAL;

  rna::StructBuilder srna = ot->srna;
  srna.add_string("name").label("Name").description("Name of the setting").maxlength(64);
  srna.add_float("value")
      .label("Value")
      .description("Value of the setting")
      .range(-1e9f, 1e9f)
      .default_value(0.0f);
  srna.add_string("text").label("Text").description("File path of a test action").maxlength(1024);
}

}  // namespace blender
