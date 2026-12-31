/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edanimation
 *
 * BFA - Motion View: the runtime of the live motion paths and onion skins. BFA-only, see
 * ED_anim_motion_view.hh.
 *
 * What it does, once per timer step: collect the subjects from the selection, ask the motion cache
 * for their poses over the frame range and for their meshes at the ghost frames only
 * (#motion_cache::sync and #motion_cache::advance_all), advance the hover and the fades, and when
 * something visible changed publish a new #Snapshot and tag the 3D views for a redraw. When
 * nothing changed, nothing is redrawn.
 *
 * Calm hover: the path point under the mouse lights up at once. Once the mouse has rested on it
 * (#Settings::dwell) its frame becomes the "section": the onion skins move there and one hover
 * ghost fades in. The section holds while the mouse travels to other points, until it rests on one
 * of them, and is dropped once the mouse has left the path (#Settings::grace). Mouse events only
 * record what is under the mouse; all the timing is done by the timer step.
 *
 * Why there is no modal operator: `wm_autosave_timer` postpones saving for as long as any window
 * has a modal operator handler, so an operator that stays on would stop autosave for good. The
 * runtime hangs on window UI handlers (#WM_HANDLER_TYPE_UI in `win->handlers`) and a 60 Hz window
 * timer instead. Timer events always pass, so they reach that list also while a modal operator
 * (transform) or a menu runs. It must not be `win->modalhandlers`: any UI handler there stops
 * drags to other windows (`wm_event_cursor_other_windows`) and hides priority operators from the
 * order of the modal operators (`wm_handler_operator_insert`).
 *
 * The timer sends #TIMER2, not #TIMER: every modal operator of the window gets the event, and some
 * (paint strokes, text selection, tree view scrolling, many add-ons) act on any #TIMER.
 *
 * Invariants:
 * - Main thread only. The only cross reader is #snapshot_get(), guarded by a mutex.
 * - The handler never returns BREAK: every event goes on. #WM_HANDLER_KEEP_UI_WHEEL keeps it
 *   from turning off the wheel for later UI handlers.
 * - The handler stores no area or region (it is added without a context), and a step reads the
 *   scene and selection from the host window, never from the context: the context has the editor
 *   under the cursor, whose local view would change what is selected.
 * - While running there is exactly one timer, on the "host" window, and one handler on every
 * window that shows the scene of the host (added by the timer step, so a new window has it one
 * step later). The host decides the scene and view layer the paths belong to. A handler on another
 *   window only reports mouse moves; the pick uses the 3D view under the mouse in that window. The
 *   handler's user data holds the generation number of the start and the window id: a handler of
 *   an earlier start that is not freed yet is recognised by it and does nothing.
 * - While an animation plays the ghosts are hidden, unless #Settings::ghosts_playback.
 * - While the interface is locked (bake, locked render) the window manager calls no UI handler,
 *   so nothing ticks.
 *
 * On and off:
 * - The switch is a scene setting (anim_motion_view_settings.cc). The runtime follows it: the
 *   operator and the RNA property start and stop, and so do the callbacks after a file load and
 *   undo (#sync_runtime), and when a window changes to a scene that has it on (#on_scene_shown).
 * - There is one runtime for all windows. It follows the window in use: when that one shows
 *   another scene that has the switch on, it becomes the host (#follow_window). A host window that
 *   changes to a scene with the switch off leaves the timer running with nothing published.
 * - Background mode never starts on its own, there is no view.
 *
 * Ends of life:
 * - Toggled off: timer removed, handlers flagged, our caches freed, snapshot cleared.
 * - The host window closes: moved to another window that shows the same scene, else to one whose
 *   scene has the switch on, else off.
 * - A file is opened (also new, revert): off before the old data goes away (`load_pre`).
 * - Exit: off (`exit_pre`), and the memory is released before the allocator checks for leaks.
 * - Undo keeps windows and handlers. The cache frees itself then, the next step makes new ones.
 */

#include <algorithm>
#include <cfloat>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <map>
#include <mutex>
#include <string>
#include <tuple>

#include <fmt/format.h>

#include "BLI_fileops.hh"
#include "BLI_function_ref.hh"
#include "BLI_listbase.hh"
#include "BLI_map.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_vector.hh"
#include "BLI_rect.hh"
#include "BLI_set.hh"
#include "BLI_string.hh"
#include "BLI_threads.hh"
#include "BLI_time.hh"
#include "BLI_vector.hh"

#include "DNA_action_types.h"
#include "DNA_anim_types.h"
#include "DNA_armature_types.h"
#include "DNA_key_types.h"
#include "DNA_object_types.h"
#include "DNA_scene_types.h"
#include "DNA_screen_types.h"
#include "DNA_userdef_types.h"
#include "DNA_view3d_types.h"
#include "DNA_windowmanager_types.h"

#include "BKE_action.hh"
#include "BKE_anim_data.hh"
#include "BKE_anim_visualization.h"
#include "BKE_blender.hh"
#include "BKE_callbacks.hh"
#include "BKE_context.hh"
#include "BKE_global.hh"
#include "BKE_key.hh"
#include "BKE_layer.hh"
#include "BKE_lib_id.hh"
#include "BKE_library.hh"
#include "BKE_main.hh"
#include "BKE_nla.hh"
#include "BKE_object.hh"
#include "BKE_report.hh"
#include "BKE_screen.hh"
#include "BKE_wm_runtime.hh"

#include "BLT_translation.hh"

#include "ANIM_action.hh"
#include "ANIM_action_iterators.hh"
#include "ANIM_armature.hh"

#include "RNA_access.hh"
#include "RNA_builder.hh"
#include "RNA_define.hh"

#include "WM_api.hh"
#include "WM_types.hh"

#include "ED_anim_api.hh"
#include "ED_anim_motion_cache.hh"
#include "ED_anim_motion_path.hh"
#include "ED_anim_motion_view.hh"
#include "ED_armature.hh"
#include "ED_object.hh"
#include "ED_screen.hh"
#include "ED_view3d.hh"

#include "anim_motion_path_intern.hh"

namespace blender {
namespace ed::motion_view {

namespace mc = motion_cache;

namespace {

/** Time the cache may spend filling frames in one timer step, and while a path is dragged. */
constexpr double FILL_BUDGET_MS = 4.0;
constexpr double FILL_BUDGET_EDIT_MS = 8.0;
/** Selected keys that get handles at most. */
constexpr int MAX_HANDLES = 32;
constexpr double TIMER_STEP = 1.0 / 60.0;

struct KeyInfo {
  /** Frames with a key, sorted, whole frames only. */
  Vector<int> frames;
  /** A location curve of the owner really moves it. */
  bool moves_location = false;
  /** The owner has keys on a location, rotation or scale channel: it is animated, and keeps its
   * path also while it rests in the shown frames (#build_path). */
  bool transform_keys = false;
  /** Keys of the location and the rotation channels and of any channel: frame to selected. */
  Map<int, bool> location, rotation, any;

  /** The frame counts as selected: by the channels that move the point, else by any. */
  bool selected(const int frame, const bool use_location) const
  {
    const Map<int, bool> &driving = use_location ? location : rotation;
    return driving.lookup_default(frame, any.lookup_default(frame, false));
  }
};

struct Subject {
  Object *ob = nullptr;
  mc::Handle handle;
  /** A path of the object itself. */
  bool object_path = false;
  /** Paths of these bones: the selected ones and the pinned ones. */
  Vector<std::string> bones;
  Vector<std::string> selected_bones;
  Vector<std::string> pinned_bones;
  bool object_pinned = false;
  /** Selected (in Pose Mode a posed armature), not only a subject because a path is pinned. */
  bool selected = false;
  /** The active object (or posed armature): its onion skins show while nothing is hovered. */
  bool active = false;
};

struct SubjectState {
  /** `ID::session_uid` of the object, finds the subject again when undo freed its cache. */
  uint32_t object_uid = 0;
  /** Keys per owner: "" is the object, else a bone name. */
  Map<std::string, KeyInfo> keys;
  bool keys_valid = false;
  /** The key frames for onion skins on keyframes (#subject_key_frames), and the hash of the owners
   * they were taken from. Empty until they are asked for after a #scan_keys. */
  std::optional<Vector<int>> onion_keys;
  uint64_t onion_owners = 0;
  /** Part of another selected subject that shows onion skins of it (#update_ghosts). */
  bool carried = false;
  /** #column_editable per owner, the reason for a refusal, empty when editable. Asked once per
   * #keys: it walks all curves of the slot, and the paths are built with every step while the
   * cache fills. */
  Map<std::string, std::string> editable;
  uint64_t revision_seen = 0;
  uint64_t selection_seen = 0;
  uint64_t locks_seen = 0;
  /* What the cache was last asked for. Asking again with the same values is not free: the cache
   * then forgets that its byte budget is full and tries to fill the refused meshes again. */
  Vector<int> wanted_meshes;
  bool wanted_meshes_set = false;
  int64_t mesh_budget = -1;
};

/** The frame of one subject, as found under the mouse or as shown. */
struct HoverFrame {
  bool valid = false;
  uint64_t subject_id = 0;
  int frame = 0;
  /** The path of the point, its colour tints the hover ghost. */
  std::string label;

  bool same_frame(const HoverFrame &o) const
  {
    return valid == o.valid && (!valid || (subject_id == o.subject_id && frame == o.frame));
  }
};

/** A ghost that is wanted or still fading out. */
struct GhostKey {
  /** Onion skin and hover ghost of one frame are separate ghosts with their own fades. */
  bool hover = false;
  uint64_t subject_id = 0;
  int frame = 0;
  /** -1 before the centre of the onion skins, 1 after it, 0 for the hover ghost. In the key, so a
   * frame that changes sides fades from one colour to the other. */
  int side = 0;

  bool operator<(const GhostKey &o) const
  {
    return std::tie(hover, subject_id, frame, side) <
           std::tie(o.hover, o.subject_id, o.frame, o.side);
  }
  bool operator==(const GhostKey &o) const
  {
    return hover == o.hover && subject_id == o.subject_id && frame == o.frame && side == o.side;
  }
};

/** A fade from the alpha #from towards 0 or 1. */
struct Fade {
  bool on = false;
  float from = 0.0f;
  double start = 0.0;
  float duration = 0.0f;
  /** Focus of a view only: its first paths are still coming in from the cache. */
  bool appearing = false;

  float alpha(const double now) const
  {
    const float p = duration > 0.0f ? std::clamp(float((now - start) / duration), 0.0f, 1.0f) :
                                      1.0f;
    const float to = on ? 1.0f : 0.0f;
    /* Smootherstep: starts and ends without a jolt. */
    return from + (to - from) * p * p * p * (p * (p * 6.0f - 15.0f) + 10.0f);
  }
  bool busy(const double now) const
  {
    return now < start + duration;
  }
};

struct Ghost {
  /** The block shown. Kept while the cache refills the frame, so an edit does not blink. */
  mc::MeshPtr meshes;
  uint32_t object_uid = 0;
  Fade fade;
  bool wanted = false;
  /** Frames to the centre of the onion skins. */
  int distance = 0;
  /** Opacity before the fade. It moves to #base with #base_fade: the distance of a ghost changes
   * when the section moves, which must not show as a jump. */
  float base = 0.0f;
  float base_from = 0.0f;
  Fade base_fade;

  float base_alpha(const double now) const
  {
    return base_from + (base - base_from) * base_fade.alpha(now);
  }
  /** Since when the cache does not have the frame, -1 while it does. */
  double lost_since = -1.0;
};

struct Hover {
  /* What the mouse events saw last. */

  /** A point is picked: the mouse is on it, or left it less than the grace time ago. */
  bool picked = false;
  HoverFrame pick;
  /** Since when the mouse misses the picked point, -1 while it is on it. */
  double miss_since = -1.0;
  float2 mouse = float2(0.0f);
  /** The last mouse move that reached a handler: the window (#wmWindow::winid, -1 for none) and
   * the position in it. */
  int winid = -1;
  int2 mouse_xy = int2(0);
  /** That position is in a 3D view that shows Motion View, not over another editor or a menu. */
  bool over_view = false;
  /** That position is in a 3D view, one with Motion View hidden too: the tick compares its
   * switches with #over_view and #over_edits, to look again when one is switched back on. */
  bool over_view3d = false;
  /** That view let the paths be edited at the last look (#view_edits_motion). */
  bool over_edits = false;
  double mouse_time = 0.0;
  /** Smoothed, in pixels per second. */
  float mouse_speed = 0.0f;

  /* What the timer made of it. */

  HoverFrame candidate;
  double candidate_since = 0.0;
  /** The frame the section and the hover ghost show: a candidate the mouse has rested on. */
  HoverFrame shown;
  double shown_since = 0.0;
  /** The hover ghost that fades in or holds. All others are fading out. */
  bool has_current = false;
  GhostKey current;
};

/** Counters for tests. */
struct Counters {
  int64_t ticks = 0;
  int64_t publishes = 0;
  int64_t redraw_tags = 0;
  int64_t picks = 0;
  double tick_ms_max = 0.0;
};

/** A path drag holds the highlight and the onion skins at its point. */
struct Hold {
  bool active = false;
  KeyRef ref;
  std::string label;
};

/** What the path gizmo of a view decided at the last mouse position it tested
 * (#edit_pick_report). The pointers are only compared, never followed. */
struct GizmoPick {
  const ARegion *region = nullptr;
  /** The snapshot #hit indexes. Not a plain pointer: a new snapshot can get the address of a freed
   * one, and #hit.path would then reach past its paths. */
  std::weak_ptr<const Snapshot> snapshot;
  float2 mval = float2(-1.0f);
  /** A transform gizmo handle comes first there. */
  bool blocked = false;
  PickHit hit;
};

struct Runtime {
  std::mutex mutex;
  /** Guarded by the mutex. */
  std::shared_ptr<const Snapshot> snapshot;

  /* Main thread only from here on. */

  /** See #snapshot_before_click. */
  std::shared_ptr<const Snapshot> before_click;
  double before_click_time = 0.0;
  Settings settings;
  bool running = false;
  /** Between `load_pre` and `load_post`: a handler of an add-on must not start us on data that is
   * about to be freed. */
  bool loading = false;
  /** Number of the current start, part of the user data of its handlers. */
  uint32_t generation = 0;
  wmWindow *host = nullptr;
  wmTimer *timer = nullptr;
  /** #wmWindow::winid of every window that has our event handler, the host included. */
  Set<int> attached;
  /** Ghosts are hidden because an animation plays (#Settings::ghosts_playback off). */
  bool ghosts_hidden = false;
  /** When #ghosts_hidden changed last. */
  double ghosts_hidden_time = 0.0;
  uint32_t scene_uid = 0;
  /** Set by every change that is not seen in the signature or the cache revisions. */
  bool dirty = true;
  uint64_t signature = 0;
  /** Keyed by #motion_cache::Handle::id. */
  Map<uint64_t, SubjectState> subjects;
  /** All paths of the subjects, also those that are not published (#Settings::paths off). */
  Vector<std::shared_ptr<const PathData>> paths;
  Hover hover;
  /** Focus on Active: the paths the pointer brings up or has just left, by object uid and label.
   * The uid and not the cache id, so that an undo under a resting mouse does not blink. */
  std::map<std::pair<uint32_t, std::string>, Fade> focus_fades;
  /** The last step drew some paths faint in some view (#focus_step): the mouse has to pick them up
   * even with nothing else to show on hover (#hover_wanted). */
  bool focus_on = false;
  /** How far each 3D view of the scene is in focus (#Snapshot::view_focus), by its `View3D`,
   * only compared. */
  Map<const View3D *, Fade> view_fades;
  GizmoPick gizmo_pick;
  Hold hold;
  std::map<GhostKey, Ghost> ghosts;
  /** The current frame of the last step. */
  int cfra = 0;
  /** The current frame changed in this step while nothing is hovered. */
  bool frame_changed = false;
  /** See #notices_get. */
  std::string notices;
  /** See #pointer_note_get. */
  std::string pointer_note;
  /** The 3D view the note is about. Only compared, never read: the area can be closed. */
  const ScrArea *pointer_note_area = nullptr;
  /** See #edit_refusal_note: the reason, its view and when it goes. */
  std::string refusal_note;
  const ScrArea *refusal_area = nullptr;
  double refusal_until = 0.0;
  /** Given during playback, gone when that stops. */
  bool refusal_playing = false;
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

/** A path whose speeds differ by less than this share of its highest speed moves evenly. */
constexpr float EVEN_SPEED_RANGE = 0.04f;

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

/** What the colour of a path is made of, one value per frame of a track of points. */
struct Motion {
  /** The mean length of the two segments that meet at a frame. */
  Array<float> speed;
  /** The change of the step from one segment to the next. */
  Array<float> evenness;
};

/** Frames that are not cached or held take no part. */
Motion motion_of(const Span<float3> positions, const Span<uint8_t> flags)
{
  const int n = int(positions.size());
  auto cached = [&](const int i) {
    return i >= 0 && i < n && (flags[i] & (PATH_FRAME_CACHED | PATH_FRAME_HELD));
  };
  Motion motion = {Array<float>(n, 0.0f), Array<float>(n, 0.0f)};
  for (int i = 0; i < n; i++) {
    if (!cached(i)) {
      continue;
    }
    float sum = 0.0f;
    int segments = 0;
    for (const int other : {i - 1, i + 1}) {
      if (cached(other)) {
        sum += math::distance(positions[i], positions[other]);
        segments++;
      }
    }
    motion.speed[i] = segments ? sum / float(segments) : 0.0f;
    if (cached(i - 1) && cached(i + 1)) {
      motion.evenness[i] = math::length(positions[i + 1] - 2.0f * positions[i] + positions[i - 1]);
    }
  }
  if (n >= 3) {
    motion.evenness[0] = motion.evenness[1];
    motion.evenness[n - 1] = motion.evenness[n - 2];
  }
  return motion;
}

/**
 * The colours of \a tracks by #Settings::path_color. They share one scale, so that among the axis
 * tracers the tip that barely moves stays cool. \a plain is used with "Plain". Returns the scale.
 */
float color_tracks(const Settings &settings,
                   const Span<Motion> tracks,
                   const Span<uint8_t> flags,
                   const float3 &plain,
                   const Span<MutableSpan<float3>> r_colors)
{
  const bool by_evenness = settings.path_color == PATH_COLOR_EVENNESS;
  Vector<float> sorted;
  for (const Motion &motion : tracks) {
    for (const int i : flags.index_range()) {
      if (flags[i] & (PATH_FRAME_CACHED | PATH_FRAME_HELD)) {
        sorted.append(by_evenness ? motion.evenness[i] : motion.speed[i]);
      }
    }
  }
  const float scale = ramp_scale(sorted, settings.speed_scale);
  /* #ramp_scale sorted the values. With an even speed and an automatic scale every value equals
   * the scale, which would paint a calm move in the hottest colour. */
  const bool even_speed = !by_evenness && settings.speed_scale <= 0.0f && !sorted.is_empty() &&
                          sorted.last() - sorted.first() <= EVEN_SPEED_RANGE * sorted.last();
  for (const int t : tracks.index_range()) {
    const Span<float> values = by_evenness ? tracks[t].evenness.as_span() :
                                             tracks[t].speed.as_span();
    for (const int i : flags.index_range()) {
      r_colors[t][i] = settings.path_color == PATH_COLOR_PLAIN ?
                           plain :
                           ramp_color(by_evenness ? ramp_evenness : ramp_speed,
                                      even_speed ? 0.5f : values[i] / scale);
    }
  }
  return scale;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Subjects and keys
 * \{ */

/** True when the data has an action, NLA tracks or drivers. Animation data left over after its
 * action was taken away does not count: the subject rules and the notes have to agree, else onion
 * skins of something that never moves come with a note saying that nothing moves. */
bool id_is_animated(const ID *id)
{
  const AnimData *adt = id ? BKE_animdata_from_id(id) : nullptr;
  return adt && (adt->action || !BLI_listbase_is_empty(&adt->nla_tracks) ||
                 !BLI_listbase_is_empty(&adt->drivers));
}

/** True when something can move the origin of the object over time, or change its shape with
 * animated shape keys: such an object has no path but it has onion skins. An object without any of
 * these looks the same on every frame, so it needs no cache. */
bool object_can_move(const Object &ob)
{
  const Key *key = BKE_key_from_object(const_cast<Object *>(&ob));
  return id_is_animated(&ob.id) || ob.parent || !BLI_listbase_is_empty(&ob.constraints) ||
         ob.rigidbody_object || (key && id_is_animated(&key->id));
}

/**
 * The key frames the onion skins of \a subject are on, sorted: of its selected bones (of a subject
 * that is only there for a pin, of the pinned ones), of an object the keys of its path. Without
 * any of those, every key of the assigned action slot.
 */
Vector<int> subject_key_frames(const Subject &subject, const SubjectState &state)
{
  Vector<int> frames;
  auto add = [&](const StringRef owner) {
    if (const KeyInfo *info = state.keys.lookup_ptr_as(owner)) {
      frames.extend(info->frames);
    }
  };
  if (!subject.selected_bones.is_empty()) {
    for (const std::string &bone : subject.selected_bones) {
      add(bone);
    }
  }
  else if (!subject.selected && !subject.pinned_bones.is_empty()) {
    for (const std::string &bone : subject.pinned_bones) {
      add(bone);
    }
  }
  else if (subject.ob->type != OB_ARMATURE) {
    add("");
  }
  if (frames.is_empty()) {
    for (const KeyInfo &info : state.keys.values()) {
      frames.extend(info.frames);
    }
  }
  std::sort(frames.begin(), frames.end());
  frames.resize(std::unique(frames.begin(), frames.end()) - frames.begin());
  return frames;
}

/**
 * The subject rules:
 * - Pose Mode (also while weight painting with a posed armature): the selected, visible pose bones
 *   of every armature that is in Pose Mode. With ghosts on, the active armature is a subject also
 *   without a selected bone (onion skins, no paths), with Objects set to Selected every armature
 *   in Pose Mode.
 * - Object Mode: the selected objects. Those that cannot move (#object_can_move) are left out
 *   early, so they take no place under the limit.
 * - Grease Pencil modes: the active Grease Pencil object, its path is shown but not edited there
 *   (a drag draws or sculpts).
 * - Every other mode: nothing.
 * - Pinned paths (#pins_resolved) come on top in each of these modes: their objects are subjects
 *   also without being selected, after the selected ones, so the limit leaves pins out first.
 * The "active" subject, whose onion skins show, is the active object, or while weight painting the
 * first posed armature.
 * What moves a subject does not matter (own animation, parent, constraints, drivers). Whether it
 * moves at all is only known from the cached points, a path that stays in one place is not
 * published (#build_path). At most #Settings::max_objects objects are subjects, \a r_left_out
 * counts those the limit left out (for the notice).
 */
void collect_subjects(
    Main *bmain, Scene *scene, ViewLayer *view_layer, Vector<Subject> &r_subjects, int &r_left_out)
{
  if (!bmain || !scene || !view_layer) {
    return;
  }
  BKE_view_layer_synced_ensure(*bmain, scene, view_layer);
  Object *active = BKE_view_layer_active_object_get(view_layer);
  const int limit = std::max(runtime().settings.max_objects, 1);
  const bool ghosts = runtime().settings.ghosts;
  const bool all_skins = ghosts && runtime().settings.ghost_objects == GHOST_OBJECTS_SELECTED;

  /* Objects the limit left out, each counted once. */
  Set<const Object *> over_limit;
  bool supported = true;

  auto add = [&](Object *ob, const bool pose_mode) {
    Subject s;
    s.ob = ob;
    s.object_path = !pose_mode;
    s.selected = true;
    s.active = ob == active;
    if (pose_mode) {
      for (bPoseChannel &pchan : ob->pose->chanbase) {
        if (animrig::bone_is_selected(*ob, &pchan)) {
          s.selected_bones.append(pchan.name);
        }
      }
      s.bones = s.selected_bones;
      /* Without a selected bone there is no path, only onion skins: of the active armature, or
       * with Objects set to Selected of every armature in Pose Mode. */
      if (s.bones.is_empty() && !(ghosts && s.active) && !all_skins) {
        return;
      }
    }
    s.handle = mc::ensure(bmain, scene, view_layer, ob);
    if (!s.handle.is_null()) {
      r_subjects.append(std::move(s));
    }
  };

  /* No 3D view: the paths are for all views, each one hides those of its hidden objects. The
   * result is empty unless the active object is posed or weight painted with a posed armature. */
  Vector<Object *> posed;
  if (active) {
    posed = BKE_object_pose_array_get(*bmain, scene, view_layer, nullptr);
  }
  if (!posed.is_empty()) {
    for (Object *ob : posed) {
      if (ob->type != OB_ARMATURE || !ob->pose) {
        continue;
      }
      if (r_subjects.size() < limit) {
        add(ob, true);
        continue;
      }
      /* Over the limit: counted when it would have had a path or onion skins. */
      if (all_skins) {
        over_limit.add(ob);
        continue;
      }
      for (bPoseChannel &pchan : ob->pose->chanbase) {
        if (animrig::bone_is_selected(*ob, &pchan)) {
          over_limit.add(ob);
          break;
        }
      }
    }
    if (!r_subjects.is_empty() && std::none_of(r_subjects.begin(),
                                               r_subjects.end(),
                                               [](const Subject &s) { return s.active; }))
    {
      r_subjects.first().active = true;
    }
  }
  else if (!active || active->mode == OB_MODE_OBJECT) {
    for (Base &base : *BKE_view_layer_object_bases_get(view_layer)) {
      if (BASE_SELECTED(static_cast<const View3D *>(nullptr), &base) &&
          object_can_move(*base.object))
      {
        if (r_subjects.size() < limit) {
          add(base.object, false);
        }
        else {
          over_limit.add(base.object);
        }
      }
    }
  }
  else if (active->type == OB_GREASE_PENCIL) {
    if (object_can_move(*active)) {
      add(active, false);
    }
  }
  else {
    supported = false;
  }

  if (supported) {
    for (const Pin &pin : pins_resolved(*bmain, *scene)) {
      /* A hidden object shows no path, it must not take a place under the limit. */
      const Base *base = BKE_view_layer_base_find(view_layer, pin.ob);
      if (!base || !BASE_VISIBLE(static_cast<const View3D *>(nullptr), base) ||
          (pin.bone.empty() && !object_can_move(*pin.ob)))
      {
        continue;
      }
      Subject *subject = std::find_if(
          r_subjects.begin(), r_subjects.end(), [&](const Subject &s) { return s.ob == pin.ob; });
      if (subject == r_subjects.end()) {
        if (r_subjects.size() >= limit) {
          over_limit.add(pin.ob);
          continue;
        }
        Subject s;
        s.ob = pin.ob;
        s.handle = mc::ensure(bmain, scene, view_layer, pin.ob);
        if (s.handle.is_null()) {
          continue;
        }
        r_subjects.append(std::move(s));
        subject = &r_subjects.last();
      }
      if (pin.bone.empty()) {
        subject->object_path = true;
        subject->object_pinned = true;
      }
      else {
        subject->bones.append_non_duplicates(pin.bone);
        subject->pinned_bones.append(pin.bone);
      }
    }
  }
  r_left_out = int(over_limit.size());
}

/** One pass over the assigned action: key frames per owner and which owners move by location. */
void scan_keys(const Object &ob, SubjectState &state)
{
  state.keys.clear();
  state.onion_keys.reset();
  state.editable.clear();
  state.keys_valid = true;
  AnimData *adt = BKE_animdata_from_id(&ob.id);
  if (!adt || !adt->action) {
    return;
  }
  /* In NLA tweak mode the keys are in the time of the strip, the same mapping as path editing. */
  const KeyTime time = key_time(ob);
  animrig::foreach_fcurve_in_action_slot(adt->action->wrap(), adt->slot_handle, [&](FCurve &fcu) {
    if (!fcu.rna_path_ptr || !fcu.bezt || fcu.totvert == 0) {
      return;
    }
    std::string owner;
    bool location = false;
    bool is_location = false, is_rotation = false, transform = false;
    int start = 0, end = 0;
    if (BLI_str_quoted_substr_range(fcu.rna_path_ptr, "pose.bones[", &start, &end)) {
      /* Quotes and backslashes of the name are escaped in the path. */
      char name[MAXBONENAME * 2];
      const size_t len = std::min(size_t(end - start), sizeof(name) - 1);
      owner.assign(name, BLI_str_unescape(name, fcu.rna_path_ptr + start, len));
      location = strstr(fcu.rna_path_ptr + end, "].location") != nullptr;
      is_rotation = strstr(fcu.rna_path_ptr + end, "].rotation_") != nullptr;
      transform = location || is_rotation || strstr(fcu.rna_path_ptr + end, "].scale");
    }
    else {
      location = STRPREFIX(fcu.rna_path_ptr, "location");
      is_rotation = STRPREFIX(fcu.rna_path_ptr, "rotation_");
      transform = location || is_rotation || STRPREFIX(fcu.rna_path_ptr, "scale") ||
                  STRPREFIX(fcu.rna_path_ptr, "delta_");
    }
    is_location = location;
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
    info.transform_keys |= transform;
    for (int i = 0; i < fcu.totvert; i++) {
      const float frame = time.to_scene(fcu.bezt[i].vec[1][0]);
      /* A key the strip does not play at its frame is not shown, and so never edited. */
      if (std::abs(frame - std::round(frame)) < 2e-3f && time.plays(frame)) {
        const int whole = int(std::round(frame));
        info.frames.append(whole);
        const BezTriple &bezt = fcu.bezt[i];
        const bool selected = (bezt.f1 | bezt.f2 | bezt.f3) & SELECT;
        info.any.lookup_or_add(whole, false) |= selected;
        if (is_location) {
          info.location.lookup_or_add(whole, false) |= selected;
        }
        if (is_rotation) {
          info.rotation.lookup_or_add(whole, false) |= selected;
        }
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
  if (settings.path_range == PATH_RANGE_AROUND) {
    /* Around the current frame, inside the range. The current frame may be outside of it. */
    r_start = std::max(r_start, scene.r.cfra - settings.path_before);
    r_end = std::max(std::min(r_end, scene.r.cfra + settings.path_after), r_start);
  }
}

/** True when no two cached or held points are apart: there is no motion to show. The tolerance
 * grows with the distance from the world origin, like the rounding noise of the coordinates. */
bool path_is_static(const PathData &path)
{
  float3 lo(FLT_MAX), hi(-FLT_MAX);
  for (const int i : path.positions.index_range()) {
    if (path.flags[i] & (PATH_FRAME_CACHED | PATH_FRAME_HELD)) {
      lo = math::min(lo, path.positions[i]);
      hi = math::max(hi, path.positions[i]);
    }
  }
  if (lo.x > hi.x) {
    return true; /* No point at all. */
  }
  const float reach = std::max(math::reduce_max(math::abs(lo)), math::reduce_max(math::abs(hi)));
  return math::reduce_max(hi - lo) <= std::max(1e-6f, 5e-7f * reach);
}

/**
 * The world length at which the motion of an axis tip is measured for the colours of the tracers:
 * half the bone, or half of the largest side of the object's bounds. The drawn tracers have a size
 * on screen (#Settings::rotation_axes_size), which differs between views, their colours must not.
 * Taken from the object as it is now, not per frame. Nothing is evaluated for it.
 */
float axis_reference_length(const Object &ob, const int bone_index, const std::string &bone_name)
{
  const float3 scale = math::abs(math::to_scale(ob.object_to_world()));
  if (bone_index >= 0) {
    const bPoseChannel *pchan = BKE_pose_channel_find_name(ob.pose, bone_name.c_str());
    const Bone *bone = pchan ? pchan->bone_get(ob) : nullptr;
    return 0.5f * (bone ? bone->length : 1.0f) * (scale.x + scale.y + scale.z) / 3.0f;
  }
  float dimensions[3] = {0.0f, 0.0f, 0.0f};
  BKE_object_dimensions_get(&ob, dimensions);
  const float side = std::max(
      {std::abs(dimensions[0]), std::abs(dimensions[1]), std::abs(dimensions[2])});
  if (side > 1e-6f) {
    return 0.5f * side;
  }
  /* No bounds: an empty, camera or light. */
  const float largest = std::max({scale.x, scale.y, scale.z});
  return (ob.type == OB_EMPTY ? ob.empty_drawsize : 0.5f) * largest;
}

/** The orientation of every frame, from the cached poses, and the colours of the axis tracers. */
void build_rotation(const Subject &subject,
                    const int bone_index,
                    const PathData *previous,
                    PathData &path)
{
  const Settings &settings = runtime().settings;
  const int n = int(path.positions.size());
  path.axes = Array<float3x3>(n, float3x3::zero());
  for (int i = 0; i < n; i++) {
    if (path.flags[i] & PATH_FRAME_HELD) {
      /* Like the position: the last known one until the frame is filled again. */
      const int64_t old = path.frame_start + i - previous->frame_start;
      if (old < previous->axes.size()) {
        path.axes[i] = previous->axes[old];
      }
      continue;
    }
    if (!(path.flags[i] & PATH_FRAME_CACHED)) {
      continue;
    }
    const mc::PosePtr pose = mc::frame_data(subject.handle, path.frame_start + i).poses;
    float4x4 matrix = pose->object_to_world;
    if (bone_index >= 0) {
      matrix = matrix * pose->pose_mats[bone_index];
    }
    for (const int axis : IndexRange(3)) {
      path.axes[i][axis] = math::normalize(float3(matrix[axis]));
    }
  }
  /* A plain path has one colour, the tracers would look alike: they keep the axis colours. */
  if (settings.axis_tracers && settings.tracer_color == TRACER_COLOR_PATH &&
      settings.path_color != PATH_COLOR_PLAIN)
  {
    /* The tracers' own motion, not the path's: a turn on the spot has a speed only out there. */
    Vector<Motion> motions;
    Vector<MutableSpan<float3>> colors;
    const float length = axis_reference_length(*subject.ob, bone_index, path.bone);
    for (const int axis : IndexRange(3)) {
      Array<float3> tips(n);
      for (const int i : IndexRange(n)) {
        tips[i] = path.positions[i] + path.axes[i][axis] * length;
      }
      motions.append(motion_of(tips, path.flags));
      path.tracer_colors[axis] = Array<float3>(n, float3(1.0f));
      colors.append(path.tracer_colors[axis]);
    }
    color_tracks(settings, motions, path.flags, float3(0.85f, 0.85f, 0.9f), colors);
  }
}

/** True when the shown rotation differs between two frames: an object or bone that turns on the
 * spot has a path to show although its point never moves. */
bool rotation_changes(const PathData &path)
{
  if (path.axes.is_empty()) {
    return false;
  }
  int first = -1;
  for (const int i : path.flags.index_range()) {
    if (!(path.flags[i] & (PATH_FRAME_CACHED | PATH_FRAME_HELD))) {
      continue;
    }
    if (first < 0) {
      first = i;
      continue;
    }
    for (const int axis : IndexRange(3)) {
      if (math::distance_squared(path.axes[i][axis], path.axes[first][axis]) > 1e-8f) {
        return true;
      }
    }
  }
  return false;
}

/** Which frames of a path have a position: at least one, and all of them. */
bool path_has_point(const PathData &path)
{
  return std::any_of(path.flags.begin(), path.flags.end(), [](const uint8_t flag) {
    return flag & (PATH_FRAME_CACHED | PATH_FRAME_HELD);
  });
}
bool path_complete(const PathData &path)
{
  return std::all_of(path.flags.begin(), path.flags.end(), [](const uint8_t flag) {
    return flag & (PATH_FRAME_CACHED | PATH_FRAME_HELD);
  });
}

/**
 * \a bone_index is -1 for the object origin. A path that rests in one place over the whole range
 * is published when its owner has keys on its transform channels (#KeyInfo::transform_keys): a
 * holding bone stays visible and editable as one point, and so is every pinned one, keyed or not
 * (NLA strip, driver, constraint): a pin means "show me this". Null when nothing of it moves,
 * nothing of it is keyed and it is not pinned, or a selected rig would put a point on each of its
 * hundreds of unanimated bones. While the cache fills, a path not shown yet waits for all its
 * frames: a moving one whose first frames agree must not appear as a resting point first.
 */
std::shared_ptr<const PathData> build_path(const Subject &subject,
                                           SubjectState &state,
                                           const int bone_index,
                                           const bool use_head,
                                           std::string label,
                                           const KeyInfo *keys,
                                           const PathData *previous,
                                           const int start,
                                           const int end)
{
  const Settings &settings = runtime().settings;
  auto path = std::make_shared<PathData>();
  path->object_uid = subject.ob->id.session_uid;
  path->subject_id = subject.handle.id;
  path->label = std::move(label);
  path->use_head = use_head;
  path->bone = bone_index >= 0 ? path->label.substr(strlen(subject.ob->id.name + 2) + 1) : "";
  path->pinned = bone_index >= 0 ? subject.pinned_bones.contains(path->bone) :
                                   subject.object_pinned;
  path->frame_start = start;
  const int n = end - start + 1;
  path->positions = Array<float3>(n, float3(0.0f));
  path->colors = Array<float3>(n, float3(1.0f));
  path->flags = Array<uint8_t>(n, 0);

  for (int i = 0; i < n; i++) {
    const mc::PosePtr pose = mc::frame_data(subject.handle, start + i).poses;
    if (!pose) {
      /* Dropped by an edit and not filled again yet: keep the last known point, or the path would
       * blink with every step of a drag. */
      const int64_t old = previous ? start + i - previous->frame_start : -1;
      if (old >= 0 && old < previous->positions.size() &&
          (previous->flags[old] & (PATH_FRAME_CACHED | PATH_FRAME_HELD)))
      {
        path->positions[i] = previous->positions[old];
        path->flags[i] = PATH_FRAME_HELD;
      }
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
        if (keys->selected(frame, bone_index < 0 || use_head)) {
          path->flags[frame - start] |= PATH_FRAME_SELECTED;
          path->has_selected_keys = true;
        }
      }
    }
  }

  /* While a path of the object is dragged none of its paths may vanish. */
  const bool held = runtime().hold.active && previous &&
                    runtime().hold.ref.object == subject.ob->id.name + 2;
  if (settings.rotation_axes) {
    build_rotation(subject, bone_index, previous, *path);
  }
  /* Held points keep a moving path moving here while it is refilled, so neither of the two blinks.
   */
  path->still = path_is_static(*path);
  const bool keeps_point = path->pinned || (keys && keys->transform_keys);
  if (!held && path->still && !rotation_changes(*path) &&
      !(keeps_point && (previous ? path_has_point(*path) : path_complete(*path))))
  {
    return nullptr;
  }

  const Motion motion = motion_of(path->positions, path->flags);
  path->speed = motion.speed;
  MutableSpan<float3> colors = path->colors;
  path->speed_scale = color_tracks(settings,
                                   Span(&motion, 1),
                                   path->flags,
                                   use_head ? float3(0.85f, 0.85f, 0.9f) :
                                              float3(0.7f, 0.9f, 0.7f),
                                   Span(&colors, 1));

  if (settings.path_edit) {
    /* Editability does not change during a drag. */
    if (held) {
      path->editable = previous->editable;
      path->locked_reason = previous->locked_reason;
    }
    else {
      path->locked_reason = state.editable.lookup_or_add_cb(path->bone, [&]() {
        std::string reason;
        return column_editable(*subject.ob, path->bone, reason) ? std::string() : reason;
      });
      path->editable = path->locked_reason.empty();
    }
  }
  return path;
}

/** The handles of the selected keys of the editable paths. */
void build_handles(const Subject &subject,
                   const Span<std::string> bone_names,
                   std::shared_ptr<const PathData> &path)
{
  Vector<int> frames;
  for (const int i : path->flags.index_range()) {
    if (path->flags[i] & PATH_FRAME_SELECTED) {
      frames.append(path->frame_start + i);
    }
  }
  if (!path->editable || frames.is_empty() || frames.size() > MAX_HANDLES) {
    return;
  }
  auto result = std::make_shared<PathData>(*path);
  result->handles = column_handles(*subject.ob, path->bone, frames, subject.handle, bone_names);
  path = std::move(result);
}

void build_paths(const Subject &subject,
                 SubjectState &state,
                 const int start,
                 const int end,
                 const Snapshot *previous,
                 Vector<std::shared_ptr<const PathData>> &r_paths)
{
  const Vector<std::string> cache_bones = !subject.bones.is_empty() ?
                                              mc::bone_names(subject.handle) :
                                              Vector<std::string>();
  auto find_previous = [&](const StringRef label, const bool use_head) -> const PathData * {
    /* Nothing is held for a subject that can't be cached, its points would never be replaced. */
    if (previous && mc::is_cacheable(subject.handle)) {
      for (const std::shared_ptr<const PathData> &path : previous->paths) {
        if (path->object_uid == subject.ob->id.session_uid && path->use_head == use_head &&
            path->label == label)
        {
          return path.get();
        }
      }
    }
    return nullptr;
  };
  const std::string name = subject.ob->id.name + 2;
  auto add = [&](std::shared_ptr<const PathData> path) {
    if (path) {
      if (runtime().settings.path_edit && runtime().settings.path_handles) {
        build_handles(subject, cache_bones, path);
      }
      r_paths.append(std::move(path));
    }
  };
  auto add_object_path = [&]() {
    add(build_path(subject,
                   state,
                   -1,
                   false,
                   name,
                   state.keys.lookup_ptr_as(""),
                   find_previous(name, false),
                   start,
                   end));
  };
  /* The heat map takes the first path of a subject: a selected object's own, else a bone's. */
  const bool object_first = subject.object_path && subject.selected;
  if (object_first) {
    add_object_path();
  }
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
    const std::string label = name + ":" + bone;
    add(build_path(subject,
                   state,
                   bone_index,
                   use_head,
                   label,
                   keys,
                   find_previous(label, use_head),
                   start,
                   end));
  }
  if (subject.object_path && !object_first) {
    add_object_path();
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
/** \name Ghosts and hover
 * \{ */

double time_now()
{
  return BLI_time_now_seconds();
}

float duration_of(const float seconds)
{
  return (U.uiflag & USER_REDUCE_MOTION) ? 0.0f : std::max(seconds, 0.0f);
}

/** Turn the ghost towards visible or hidden, from the alpha it has now. */
void fade_to(Ghost &ghost, const bool on, const float seconds)
{
  if (ghost.fade.on == on) {
    return;
  }
  const double now = time_now();
  ghost.fade = {on, ghost.fade.alpha(now), now, duration_of(seconds)};
}

/** The mouse over a path shows something: the onion skin of the frame, its rotation axes and the
 * axis tracers around it, or a faint path in full. */
bool hover_wanted(const Settings &settings)
{
  return settings.paths && (settings.hover_ghost || settings.rotation_axes ||
                            (settings.focus_active && runtime().focus_on));
}

/**
 * Focus on Active per view, fills #Snapshot::view_focus: a view goes into focus when it draws more
 * than #Settings::focus_above paths that move (local view, hidden objects and collections and
 * object types of the view count). Resting ones (#PathData::still) are one point each and clutter
 * nothing: with a key on every bone of a rig they would make the few that move faint. A
 * view fades there and back with the hover fade times instead of jumping, and one seen for the
 * first time with paths starts where it belongs. Returns true when some view focuses or is still
 * fading, then the per path values are needed. Only computed with the runtime step, and the views
 * of a resting scene give equal values: no redraw follows.
 */
bool view_focus_step(Main &bmain,
                     const wmWindowManager &wm,
                     const FunctionRef<bool()> filling,
                     Snapshot &snapshot)
{
  Runtime &r = runtime();
  const Settings &settings = r.settings;
  if (!settings.focus_active || snapshot.paths.is_empty()) {
    r.view_fades.clear();
    return false;
  }
  /* A view draws a part of the paths, with few of them nothing has to be counted. */
  const bool many = snapshot.moving_paths_num() > settings.focus_above;
  Set<uint32_t> owners;
  if (many) {
    for (const std::shared_ptr<const PathData> &path : snapshot.paths) {
      owners.add(path->object_uid);
    }
  }
  const double now = time_now();
  Map<const View3D *, Fade> fades;
  bool any = false;
  for (const wmWindow &win : wm.windows) {
    Scene *scene = WM_window_get_active_scene(&win);
    const bScreen *screen = WM_window_get_active_screen(&win);
    if (!scene || !screen || scene->id.session_uid != snapshot.scene_uid) {
      continue;
    }
    ViewLayer *view_layer = WM_window_get_active_view_layer(&win);
    for (const ScrArea &area : screen->areabase) {
      if (area.spacetype != SPACE_VIEW3D) {
        continue;
      }
      const View3D *v3d = area.spacedata.first_as<View3D>();
      if (fades.contains(v3d)) {
        continue;
      }
      bool on = false;
      if (many) {
        Set<uint32_t> visible;
        BKE_view_layer_synced_ensure(bmain, scene, view_layer);
        for (Base &base : *BKE_view_layer_object_bases_get(view_layer)) {
          if (owners.contains(base.object->id.session_uid) && BASE_VISIBLE(v3d, &base)) {
            visible.add(base.object->id.session_uid);
          }
        }
        const int64_t count = std::count_if(
            snapshot.paths.begin(), snapshot.paths.end(), [&](const auto &path) {
              return !path->still && visible.contains(path->object_uid);
            });
        on = count > settings.focus_above;
      }
      const Fade *old = r.view_fades.lookup_ptr(v3d);
      if (r.hold.active && old && !old->appearing) {
        /* Dragging the point of a resting path makes it a moving one, and back at its start it
         * rests again. That may cross #Settings::focus_above, but the paths around a drag must not
         * fade under the hand: decided again when the button is released. */
        on = old->on;
      }
      Fade fade = old ? *old : Fade{on, on ? 1.0f : 0.0f, now, 0.0f};
      /* Paths that come from nothing arrive over several steps when the cache is slow. The count
       * crosses #Settings::focus_above on the way, which is no change to show calmly: the switch
       * is at once until all have arrived (the step they arrive in included). */
      const bool appearing = (!old || old->appearing) && filling();
      if (fade.on != on) {
        /* Going into focus most paths leave, going out of it they come up. */
        const float duration = old && old->appearing ? 0.0f :
                                                       duration_of(on ? settings.hover_fade_out :
                                                                        settings.hover_fade_in);
        fade = {on, fade.alpha(now), now, duration};
      }
      fade.appearing = appearing;
      const float amount = fade.alpha(now);
      any |= on || amount > 0.0f;
      fades.add(v3d, fade);
      snapshot.view_focus.append({v3d, amount});
    }
  }
  r.view_fades = std::move(fades);
  /* No 3D view at all (background): by all paths (#Snapshot::focus_amount). */
  return any || (snapshot.view_focus.is_empty() && many);
}

/**
 * Focus on Active: when a view focuses (#view_focus_step), fill #Snapshot::focus. In full are
 * the path of the active bone or object, pinned paths (pinned to be seen) and the one under the
 * pointer. That one comes up and leaves with the calm hover fades, everything else follows the
 * selection at once. Selected keys do not make a path full, or a freshly keyed rig would have no
 * faint path at all: a faint path draws marks for them.
 */
void focus_step(Main &bmain,
                const wmWindowManager &wm,
                const Span<Subject> subjects,
                const FunctionRef<bool()> filling,
                Snapshot &snapshot)
{
  Runtime &r = runtime();
  const Settings &settings = r.settings;
  if (!view_focus_step(bmain, wm, filling, snapshot)) {
    r.focus_fades.clear();
    r.focus_on = false;
    snapshot.view_focus.clear();
    return;
  }
  const bool was_on = r.focus_on;
  r.focus_on = true;

  /* The active path: of the active armature in Pose Mode (or weight painting) the one of the
   * active bone, else the one of the active object. */
  uint32_t active_uid = 0;
  std::optional<std::string> active_bone = std::string();
  for (const Subject &s : subjects) {
    if (!s.active) {
      continue;
    }
    active_uid = s.ob->id.session_uid;
    if (s.ob->type == OB_ARMATURE && (s.ob->mode & OB_MODE_POSE)) {
      const bArmature *arm = id_cast<const bArmature *>(s.ob->data);
      /* No active bone: nothing is active, not the object's own path either. */
      active_bone.reset();
      if (arm->act_bone) {
        active_bone = arm->act_bone->name;
      }
    }
  }

  const double now = time_now();
  std::map<std::pair<uint32_t, std::string>, Fade> fades;
  snapshot.focus.reserve(snapshot.paths.size());
  for (const std::shared_ptr<const PathData> &path : snapshot.paths) {
    const bool full = path->pinned ||
                      (path->object_uid == active_uid && path->bone == active_bone);
    const bool hovered = r.hover.picked && r.hover.pick.subject_id == path->subject_id &&
                         r.hover.pick.label == path->label;
    const std::pair<uint32_t, std::string> key(path->object_uid, path->label);
    const auto it = r.focus_fades.find(key);
    float value = full ? 1.0f : 0.0f;
    if (hovered) {
      /* A path that was full a moment ago, also with all of them full, does not drop first. */
      Fade fade = it != r.focus_fades.end() ? it->second : Fade{full || !was_on};
      if (full) {
        fade = {true, 1.0f, now, 0.0f};
      }
      else if (!fade.on) {
        fade = {true, fade.alpha(now), now, duration_of(settings.hover_fade_in)};
      }
      value = fade.alpha(now);
      fades.emplace(key, fade);
    }
    else if (!full && it != r.focus_fades.end()) {
      Fade fade = it->second;
      if (fade.on) {
        fade = {false, fade.alpha(now), now, duration_of(settings.hover_fade_out)};
      }
      value = fade.alpha(now);
      if (fade.busy(now)) {
        fades.emplace(key, fade);
      }
    }
    snapshot.focus.append(value);
  }
  /* Entries of paths that are gone are dropped with the old map. */
  r.focus_fades = std::move(fades);
}

/** Let the current hover ghost fade out. None is cut short, a cut shows as a flash. */
void hover_ghost_leave()
{
  Runtime &r = runtime();
  Hover &h = r.hover;
  if (!h.has_current) {
    return;
  }
  h.has_current = false;
  if (const auto it = r.ghosts.find(h.current); it != r.ghosts.end()) {
    fade_to(it->second, false, r.settings.hover_fade_out);
  }
}

/** The calm part of hover: candidate, rest time, shown frame, hover ghost. */
void hover_step(const Span<Subject> subjects)
{
  Runtime &r = runtime();
  Hover &h = r.hover;
  const Settings &settings = r.settings;
  const double now = time_now();

  auto alive = [&](const uint64_t subject_id) {
    return std::any_of(subjects.begin(), subjects.end(), [&](const Subject &s) {
      return s.handle.id == subject_id;
    });
  };

  /* A path drag: its point is the picked and the shown one, without a rest time. */
  if (r.hold.active) {
    for (const Subject &s : subjects) {
      if (r.hold.ref.object == s.ob->id.name + 2) {
        const std::string label = r.hold.ref.bone.empty() ?
                                      r.hold.ref.object :
                                      r.hold.ref.object + ":" + r.hold.ref.bone;
        h.picked = true;
        h.miss_since = -1.0;
        h.pick = {true, s.handle.id, r.hold.ref.frame, label};
        h.candidate = h.pick;
        h.candidate_since = now - settings.dwell;
      }
    }
  }

  if (h.picked && !r.hold.active &&
      (!hover_wanted(settings) || !alive(h.pick.subject_id) ||
       (h.miss_since >= 0.0 && now - h.miss_since > settings.grace)))
  {
    h.picked = false;
  }
  HoverFrame candidate;
  if (h.picked) {
    candidate = h.pick;
  }
  if (!candidate.same_frame(h.candidate)) {
    h.candidate_since = now;
  }
  h.candidate = candidate;

  /* The shown frame only changes when the mouse rests on another one (on it: a mouse that just
   * crossed a path is in its grace time and shows nothing), or when the mouse has left the path.
   * In between, while it travels, the shown frame holds. */
  HoverFrame shown = h.shown;
  if (!candidate.valid || !settings.ghosts || !settings.hover_ghost || r.ghosts_hidden) {
    shown = {};
  }
  else if (h.miss_since < 0.0 && now - h.candidate_since >= settings.dwell) {
    shown = candidate;
  }
  if (shown.valid && !alive(shown.subject_id)) {
    shown = {};
  }
  if (!shown.same_frame(h.shown)) {
    h.shown_since = now;
  }
  h.shown = shown;

  if (!shown.valid) {
    hover_ghost_leave();
    return;
  }

  const GhostKey next{true, shown.subject_id, shown.frame};
  const bool matches = h.has_current && h.current == next;
  if (!matches) {
    /* Promote once the meshes of the frame are there. */
    const mc::FrameData data = mc::frame_data(mc::Handle{shown.subject_id}, shown.frame);
    if (data.meshes) {
      /* A mouse that comes back to a ghost that is fading out makes it the current one again, from
       * its present alpha. */
      hover_ghost_leave();
      h.has_current = true;
      h.current = next;
      Ghost &ghost = r.ghosts[next];
      ghost.meshes = data.meshes;
      ghost.lost_since = -1.0;
      fade_to(ghost, true, settings.hover_fade_in);
      return;
    }
    /* Not cached yet: hold the previous one for a short time. */
    if (h.has_current && now - h.shown_since >= settings.keep_previous) {
      hover_ghost_leave();
    }
  }
}

/** The frames of the onion skins around \a center, without the current frame. With
 * #GHOST_ON_KEYFRAMES they are taken from \a keys (sorted) and counted in keys, not frames. */
void onion_frames(const Settings &settings,
                  const Span<int> keys,
                  const int center,
                  const int cfra,
                  const int start,
                  const int end,
                  Vector<int> &r_frames)
{
  auto add = [&](const int frame) {
    if (frame >= start && frame <= end && frame != cfra) {
      r_frames.append(frame);
    }
  };
  const int step = std::max(settings.ghost_step, 1);
  if (settings.ghost_show_on == GHOST_ON_KEYFRAMES) {
    /* The keys of the range, without the current frame: it has the mesh itself. */
    Vector<int> in_range;
    for (const int key : keys) {
      if (key >= start && key <= end && key != cfra) {
        in_range.append(key);
      }
    }
    const int count = int(in_range.size());
    if (settings.show_all) {
      const int limit = std::max(settings.show_all_max, 1);
      for (int i = 0; i < count; i += std::max(1, (count + limit - 1) / limit)) {
        add(in_range[i]);
      }
      return;
    }
    const int before = int(std::lower_bound(in_range.begin(), in_range.end(), center) -
                           in_range.begin());
    const int after = int(std::upper_bound(in_range.begin(), in_range.end(), center) -
                          in_range.begin());
    for (int i = std::max(before - settings.ghosts_before, 0); i < before; i++) {
      add(in_range[i]);
    }
    for (int i = after; i < std::min(after + settings.ghosts_after, count); i++) {
      add(in_range[i]);
    }
    return;
  }
  if (settings.show_all) {
    const int length = end - start + 1;
    const int limit = std::max(settings.show_all_max, 1);
    for (int f = start; f <= end; f += std::max(step, (length + limit - 1) / limit)) {
      add(f);
    }
    return;
  }
  for (int k = 1; k <= settings.ghosts_before; k++) {
    add(center - k * step);
  }
  for (int k = 1; k <= settings.ghosts_after; k++) {
    add(center + k * step);
  }
}

uint64_t hash_mix(uint64_t h, uint64_t v);

/**
 * Ask the cache for the meshes of the ghost frames, and update which ghosts are wanted. The hover
 * ghost has its own frame; the onion skins leave that frame out.
 */
void update_ghosts(const Span<Subject> subjects, const int cfra, const int start, const int end)
{
  Runtime &r = runtime();
  Hover &h = r.hover;
  const Settings &settings = r.settings;
  const double now = time_now();

  /* A ghost of a subject that is gone (selection, mode, undo) is dropped at once. */
  for (auto it = r.ghosts.begin(); it != r.ghosts.end();) {
    const bool found = std::any_of(subjects.begin(), subjects.end(), [&](const Subject &s) {
      return s.handle.id == it->first.subject_id;
    });
    it = found ? std::next(it) : r.ghosts.erase(it);
  }
  h.has_current = h.has_current && r.ghosts.count(h.current);

  for (auto &item : r.ghosts) {
    item.second.wanted = false;
  }

  /* With all selected objects a character is often selected with its meshes, or a parent with its
   * children. The skins of the first show the second already: a second set in the same place would
   * be twice as strong and take the memory twice. The one with more parts comes first. */
  const bool all_selected = settings.ghost_objects == GHOST_OBJECTS_SELECTED;
  Vector<Vector<uint32_t>> parts;
  Vector<int> order;
  for (const int i : subjects.index_range()) {
    parts.append(all_selected && subjects.size() > 1 ? mc::part_uids(subjects[i].handle) :
                                                       Vector<uint32_t>());
    order.append(i);
  }
  std::stable_sort(order.begin(), order.end(), [&](const int a, const int b) {
    return parts[a].size() > parts[b].size();
  });

  /* The memory limit is for all onion skins together, each object that shows its own gets the same
   * share: a limit per object would grow with the selection, up to #Settings::max_objects times.
   */
  int sharing = 0;
  if (all_selected) {
    for (const Subject &s : subjects) {
      const SubjectState *state = r.subjects.lookup_ptr(s.handle.id);
      sharing += s.selected && s.ob->type != OB_GREASE_PENCIL && !(state && state->carried);
    }
  }
  const int64_t limit = int64_t(std::max(settings.mesh_budget_mb, 0)) * 1024 * 1024;
  const int64_t budget = limit / std::max(sharing, 1);

  for (const int subject_i : order) {
    const Subject &s = subjects[subject_i];
    SubjectState &state = r.subjects.lookup_or_add_default(s.handle.id);
    const bool shown_here = h.shown.valid && h.shown.subject_id == s.handle.id;
    Vector<uint64_t, 4> carriers;
    for (const int i : subjects.index_range()) {
      if (i != subject_i && subjects[i].selected && parts[i].contains(s.ob->id.session_uid) &&
          !parts[subject_i].contains(subjects[i].ob->id.session_uid))
      {
        carriers.append(subjects[i].handle.id);
      }
    }
    state.carried = !carriers.is_empty();
    /* The section: the onion skins belong to the hovered subject while there is one. */
    /* Grease Pencil strokes have their own onion skinning, there is no mesh to show or wait for.
     */
    const bool strokes = s.ob->type == OB_GREASE_PENCIL;
    /* With all selected objects, the others keep their onion skins while one is hovered. */
    const bool onion = settings.ghosts && !r.ghosts_hidden && !strokes &&
                       (all_selected  ? (s.selected || shown_here) :
                        h.shown.valid ? shown_here :
                                        s.active);
    const int center = shown_here ? h.shown.frame : cfra;
    /* Along the whole path the ghosts stay as they are while hovering, only the hovered frame is
     * highlighted: before and after are those of the current frame. */
    const int side_center = settings.show_all ? cfra : center;

    Vector<int> frames;
    if (onion) {
      Span<int> keys;
      if (settings.ghost_show_on == GHOST_ON_KEYFRAMES) {
        if (!state.keys_valid) {
          scan_keys(*s.ob, state);
        }
        /* Gathered again only when the keys or their owners changed: the union of the keys of
         * many bones is too much for every timer step. */
        uint64_t owners = uint64_t(s.selected);
        for (const std::string &bone : s.selected_bones) {
          owners = hash_mix(owners, get_default_hash(bone));
        }
        for (const std::string &bone : s.pinned_bones) {
          owners = hash_mix(owners, ~get_default_hash(bone));
        }
        if (!state.onion_keys || state.onion_owners != owners) {
          state.onion_keys = subject_key_frames(s, state);
          state.onion_owners = owners;
        }
        keys = *state.onion_keys;
      }
      onion_frames(settings, keys, center, cfra, start, end, frames);
      frames.remove_if([&](const int frame) {
        return std::any_of(carriers.begin(), carriers.end(), [&](const uint64_t id) {
          for (const int side : {-1, 1}) {
            const auto it = r.ghosts.find(GhostKey{false, id, frame, side});
            if (it != r.ghosts.end() && it->second.wanted) {
              return true;
            }
          }
          return false;
        });
      });
    }
    if (h.has_current && h.current.subject_id == s.handle.id) {
      frames.remove_if([&](const int f) { return f == h.current.frame; });
    }
    for (const int frame : frames) {
      Ghost &ghost = r.ghosts[GhostKey{false, s.handle.id, frame, frame < side_center ? -1 : 1}];
      ghost.wanted = true;
      ghost.object_uid = s.ob->id.session_uid;
      ghost.distance = std::abs(frame - side_center);
    }

    Vector<int> meshes = frames;
    /* Nothing is asked for while the ghosts are hidden, playback keeps the time. */
    if (settings.ghosts && !r.ghosts_hidden && !strokes) {
      if (shown_here) {
        meshes.append_non_duplicates(h.shown.frame);
      }
      /* Ask for the frame under the mouse a little early, so it is there when it is shown. */
      if (h.candidate.valid && h.candidate.subject_id == s.handle.id &&
          now - h.candidate_since >= 0.5f * settings.dwell)
      {
        meshes.append_non_duplicates(h.candidate.frame);
      }
      if (h.has_current && h.current.subject_id == s.handle.id) {
        meshes.append_non_duplicates(h.current.frame);
      }
    }
    std::sort(meshes.begin(), meshes.end());
    mc::set_center(s.handle, center);
    mc::set_mesh_subdiv_cap(s.handle, settings.ghost_subdiv_cap);
    mc::set_mesh_normals(s.handle, settings.ghost_shading != GHOST_SHADING_FLAT);
    if (state.mesh_budget != budget) {
      state.mesh_budget = budget;
      mc::set_mesh_budget(s.handle, budget);
    }
    if (!state.wanted_meshes_set || state.wanted_meshes.as_span() != meshes.as_span()) {
      state.wanted_meshes_set = true;
      mc::set_wanted_meshes(s.handle, meshes, false);
      state.wanted_meshes = std::move(meshes);
    }
  }

  for (auto &item : r.ghosts) {
    if (item.first.hover) {
      item.second.wanted = true;
      for (const Subject &s : subjects) {
        if (s.handle.id == item.first.subject_id) {
          item.second.object_uid = s.ob->id.session_uid;
        }
      }
    }
  }
}

/** After the fill: take new blocks, start and finish fades, weaker onion skins with distance. */
void step_ghosts()
{
  Runtime &r = runtime();
  Hover &h = r.hover;
  const Settings &settings = r.settings;
  const double now = time_now();

  /* The farthest onion skin of each subject, its fade reaches down to there. */
  Map<uint64_t, int> max_distances;
  for (auto &[key, ghost] : r.ghosts) {
    if (ghost.wanted) {
      const mc::FrameData data = mc::frame_data(mc::Handle{key.subject_id}, key.frame);
      if (data.meshes) {
        ghost.meshes = data.meshes;
        ghost.lost_since = -1.0;
      }
      else if (ghost.meshes && ghost.lost_since < 0.0) {
        ghost.lost_since = now;
      }
      if (!key.hover) {
        int &max_distance = max_distances.lookup_or_add(key.subject_id, 1);
        max_distance = std::max(max_distance, ghost.distance);
      }
    }
    if (!key.hover) {
      /* During a path drag every step drops the frames again: keep what is there. */
      const bool on = ghost.wanted && ghost.meshes &&
                      (ghost.lost_since < 0.0 || r.hold.active ||
                       now - ghost.lost_since < settings.keep_previous);
      fade_to(ghost, on, settings.onion_fade);
    }
  }
  for (auto &[key, ghost] : r.ghosts) {
    float base = ghost.base;
    if (key.hover) {
      /* A little stronger than the onion skins only: the bright rim of the shader makes it stand
       * out, a nearly opaque fill would be louder than the character itself. */
      base = std::min(1.0f, settings.ghost_opacity + 0.1f);
    }
    else if (ghost.wanted) {
      base = settings.ghost_opacity;
      const int max_distance = max_distances.lookup_default(key.subject_id, 1);
      if (settings.ghost_fade && max_distance > 1) {
        base *= 1.0f - settings.ghost_falloff * float(std::max(ghost.distance - 1, 0)) /
                           float(max_distance - 1);
      }
    }
    if (base != ghost.base) {
      /* A ghost that is not visible yet starts with its opacity. */
      const bool visible = ghost.base > 0.0f && ghost.fade.alpha(now) > 0.0f;
      ghost.base_from = visible ? ghost.base_alpha(now) : base;
      ghost.base = base;
      ghost.base_fade = {true, 0.0f, now, duration_of(settings.onion_fade)};
    }
  }
  /* The current frame moved (scrubbing, playback): the character jumps to the new frame and its
   * onion skins go with it. With fades none would get past a fraction of its opacity and the old
   * ones would smear. Only when all of them are cached, else the old ones fade out. */
  if (r.frame_changed && std::all_of(r.ghosts.begin(),
                                     r.ghosts.end(),
                                     [](const auto &item) {
                                       return item.first.hover || !item.second.wanted ||
                                              item.second.meshes;
                                     }))
  {
    for (auto &[key, ghost] : r.ghosts) {
      if (!key.hover) {
        ghost.fade.duration = ghost.base_fade.duration = 0.0f;
      }
    }
  }
  /* Forget what has faded out. */
  for (auto it = r.ghosts.begin(); it != r.ghosts.end();) {
    const bool current = h.has_current && it->first == h.current;
    const bool gone = !it->second.fade.on && !it->second.fade.busy(now);
    if (gone && !current && !(it->second.wanted && !it->first.hover)) {
      it = r.ghosts.erase(it);
    }
    else {
      ++it;
    }
  }
}

/**
 * Many ghosts on top of each other build up to a solid mass, so each onion skin gets weaker the
 * more of them there are: 1 up to a handful, about 0.92 at 10 and 0.5 at 40. The count is the sum
 * of the fades, so it changes continuously while ghosts come and go and nothing pops.
 */
float density_factor(const float count)
{
  const float x = count / 10.0f;
  return std::pow(1.0f + x * x * x * x, -0.125f);
}

/** The ghosts to draw: far in time first, the hover ghost last. */
void snapshot_ghosts(const int cfra, Snapshot &snapshot)
{
  Runtime &r = runtime();
  const Settings &settings = r.settings;
  const double now = time_now();

  /* Onion skins per subject. */
  Map<uint64_t, float> counts;
  Vector<std::pair<int, const std::pair<const GhostKey, Ghost> *>> order;
  for (const auto &item : r.ghosts) {
    if (!item.first.hover && item.second.meshes) {
      counts.lookup_or_add(item.first.subject_id, 0.0f) += item.second.fade.alpha(now);
    }
    const int rank = item.first.hover ? 1 : -std::abs(item.first.frame - cfra);
    order.append({rank, &item});
  }
  std::stable_sort(
      order.begin(), order.end(), [](const auto &a, const auto &b) { return a.first < b.first; });

  for (const auto &entry : order) {
    const GhostKey &key = entry.second->first;
    const Ghost &ghost = entry.second->second;
    const float alpha = ghost.base_alpha(now) * ghost.fade.alpha(now) *
                        (key.hover ? 1.0f :
                                     density_factor(counts.lookup_default(key.subject_id, 0.0f)));
    if (!ghost.meshes || alpha <= 0.002f) {
      continue;
    }
    GhostEntry g;
    g.subject_id = key.subject_id;
    g.object_uid = ghost.object_uid;
    g.frame = key.frame;
    g.side = key.side;
    g.alpha = alpha;
    g.meshes = ghost.meshes;
    if (settings.heat_ghosts) {
      /* The path of the hovered point, else of the active bone (first in the list), else the
       * first one of the subject. */
      const PathData *path = nullptr;
      for (const std::shared_ptr<const PathData> &p : r.paths) {
        if (p->subject_id != key.subject_id) {
          continue;
        }
        const bool hovered = key.hover && r.hover.shown.label == p->label;
        /* A resting path (one point) has no speed to colour with. */
        if (!path || hovered || (path->still && !p->still)) {
          path = p.get();
        }
        if (hovered) {
          break;
        }
      }
      /* The heat map replaces the before and after colours, also for a subject without a path
       * (nothing selected to take the speed from): it is grey then. */
      g.use_heat = true;
      g.heat = float3(0.6f);
      if (path) {
        const int i = std::clamp(
            key.frame - path->frame_start, 0, int(path->positions.size()) - 1);
        g.heat = settings.path_color == PATH_COLOR_EVENNESS ?
                     path->colors[i] :
                     ramp_color(ramp_speed, path->speed[i] / path->speed_scale);
      }
    }
    snapshot.ghosts.append(std::move(g));
  }
}

/** Everything that belongs to the subjects, also without a ghost: nothing may be drawn over it. */
Vector<uint32_t> mask_uids_of(const Span<Subject> subjects)
{
  Vector<uint32_t> result;
  for (const Subject &s : subjects) {
    result.extend_non_duplicates(mc::part_uids(s.handle));
  }
  return result;
}

/** "Motion cache: filling n/m" (poses of the range and wanted meshes), empty once all is there. */
std::string status_text(const Span<Subject> subjects, const int start, const int end)
{
  const Runtime &r = runtime();
  int have = 0, want = 0;
  for (const Subject &s : subjects) {
    if (!mc::is_cacheable(s.handle)) {
      continue;
    }
    want += end - start + 1;
    for (const int frame : mc::cached_frames(s.handle, mc::Level::Poses)) {
      have += frame >= start && frame <= end;
    }
    const SubjectState *state = r.subjects.lookup_ptr(s.handle.id);
    /* Meshes the byte budget refused are not waited for. */
    if (state && !state->wanted_meshes.is_empty()) {
      const mc::Stats stats = mc::stats(s.handle);
      /* Not even one fits: a small share of the limit, or a heavy mesh. */
      const bool none_fits = stats.mesh_frames == 0 && stats.mesh_full;
      const bool full = none_fits || (stats.mesh_budget_bytes > 0 && stats.mesh_frames > 0 &&
                                      stats.mesh_bytes + stats.mesh_bytes / stats.mesh_frames >
                                          stats.mesh_budget_bytes);
      for (const int frame : state->wanted_meshes) {
        const bool ready = mc::frame_ready(s.handle, mc::Level::PosesAndMeshes, frame);
        have += ready;
        want += ready || !full;
      }
    }
  }
  if (have >= want) {
    return "";
  }
  return fmt::format(fmt::runtime(IFACE_("Motion cache: filling {}/{}")), have, want);
}

const char *exclusion_reason_text(const mc::ExclusionReason reason)
{
  switch (reason) {
    case mc::ExclusionReason::Cloth:
      return IFACE_("cloth simulation");
    case mc::ExclusionReason::SoftBody:
      return IFACE_("soft body simulation");
    case mc::ExclusionReason::Particles:
      return IFACE_("hair or particles");
    case mc::ExclusionReason::RigidBody:
      return IFACE_("rigid body physics");
    case mc::ExclusionReason::Fluid:
      return IFACE_("fluid simulation");
    case mc::ExclusionReason::DynamicPaint:
      return IFACE_("dynamic paint");
    case mc::ExclusionReason::OceanCache:
      return IFACE_("baked ocean");
    case mc::ExclusionReason::PointCache:
      return IFACE_("baked simulation");
    case mc::ExclusionReason::BuildModifier:
      return IFACE_("Build modifier");
    case mc::ExclusionReason::SceneTime:
      return IFACE_("geometry nodes that use the scene time");
    case mc::ExclusionReason::SimulationNodes:
      return IFACE_("geometry nodes simulation");
    case mc::ExclusionReason::IkSimulation:
      return IFACE_("IK simulation");
  }
  return "";
}

/** True when something is set up that can change the object or its bones over time. */
bool has_animation(const Object &ob)
{
  for (const Object *o = &ob; o; o = o->parent) {
    const Key *key = BKE_key_from_object(const_cast<Object *>(o));
    if (id_is_animated(&o->id) || id_is_animated(static_cast<const ID *>(o->data)) ||
        (key && id_is_animated(&key->id)) || !BLI_listbase_is_empty(&o->constraints) ||
        o->rigidbody_object)
    {
      return true;
    }
    if (o->pose) {
      for (const bPoseChannel &pchan : o->pose->chanbase) {
        if (!BLI_listbase_is_empty(&pchan.constraints)) {
          return true;
        }
      }
    }
  }
  return false;
}

/**
 * Why nothing at all shows although Motion View is on, translated. Empty when something shows,
 * when it may still come (\a filled false), or in a mode Motion View does not draw in.
 */
std::string nothing_shown_text(Main *bmain,
                               Scene *scene,
                               ViewLayer *view_layer,
                               const Span<Subject> subjects,
                               const bool has_paths,
                               const bool filled)
{
  const Settings &settings = runtime().settings;
  const bool switched_off = !settings.paths && !settings.ghosts;
  BKE_view_layer_synced_ensure(*bmain, scene, view_layer);
  const Object *active = BKE_view_layer_active_object_get(view_layer);
  /* While drawing, sculpting or painting the artist is not asking about motion. */
  const bool painting = active && !ELEM(active->mode, OB_MODE_OBJECT, OB_MODE_POSE);
  const char *nothing_moves = painting ? "" :
                                         IFACE_("Motion View: nothing moves in the selection");
  if (subjects.is_empty()) {
    /* The same cases as in #collect_subjects. */
    const bool posed = active &&
                       !BKE_object_pose_array_get(*bmain, scene, view_layer, nullptr).is_empty();
    const bool object_mode = !active || active->mode == OB_MODE_OBJECT;
    if (!posed && !object_mode && active->type != OB_GREASE_PENCIL) {
      return "";
    }
    if (switched_off) {
      return IFACE_("Motion View: paths and onion skins are switched off");
    }
    if (posed) {
      return IFACE_("Motion View: select an animated bone");
    }
    if (object_mode) {
      for (Base &base : *BKE_view_layer_object_bases_get(view_layer)) {
        if (BASE_SELECTED(static_cast<const View3D *>(nullptr), &base)) {
          return nothing_moves;
        }
      }
      return IFACE_("Motion View: select an animated object");
    }
    return nothing_moves;
  }
  if (switched_off) {
    return IFACE_("Motion View: paths and onion skins are switched off");
  }
  if (!has_paths && std::none_of(subjects.begin(),
                                 subjects.end(),
                                 [](const Subject &s) { return has_animation(*s.ob); }))
  {
    return nothing_moves;
  }
  /* Onion skins alone, of the active subject. They are made of mesh objects only (itself, or what
   * it moves), without one there is nothing to see at all. The targets are known once the meshes
   * graph exists. */
  if (!settings.paths && !painting) {
    for (const Subject &s : subjects) {
      if (!s.active || !has_animation(*s.ob)) {
        continue;
      }
      const mc::Stats stats = mc::stats(s.handle);
      if (stats.slot_alive[1] && stats.mesh_target_count == 0) {
        return IFACE_("Motion View: onion skins need a mesh");
      }
    }
  }
  if (has_paths) {
    return "";
  }
  /* With onion skins the rest of the character may well move. */
  if (!settings.ghosts && filled) {
    return IFACE_("Motion View: the selection does not move in this frame range");
  }
  return "";
}

/** One line per object that has no ghost, or no path at all, with the reason. Before them the
 * notes on what shows nothing at all and on the limits of #Settings::max_objects and
 * #Settings::max_frames (\a frames_left_out of \a frames_total frames are not shown). */
std::string notices_text(const Span<Subject> subjects,
                         const std::string &nothing_shown,
                         const int left_out,
                         const int frames_total,
                         const int frames_left_out)
{
  constexpr int MAX_LINES = 6;
  const Settings &settings = runtime().settings;
  Vector<std::string> lines;
  for (const Subject &s : subjects) {
    const bool cacheable = mc::is_cacheable(s.handle);
    if (cacheable && !settings.ghosts) {
      continue;
    }
    /* Onion skins on keyframes of something that has none. */
    const bool onion = settings.ghost_objects == GHOST_OBJECTS_SELECTED ? s.selected : s.active;
    const SubjectState *state = runtime().subjects.lookup_ptr(s.handle.id);
    if (cacheable && onion && settings.ghost_show_on == GHOST_ON_KEYFRAMES &&
        s.ob->type != OB_GREASE_PENCIL && state && !state->carried && state->onion_keys &&
        state->onion_keys->is_empty())
    {
      lines.append(fmt::format(fmt::runtime(IFACE_("No onion skin for {}: {}")),
                               s.ob->id.name + 2,
                               IFACE_("no keyframes")));
    }
    for (const mc::Exclusion &exclusion : mc::exclusions(s.handle)) {
      /* When the pose can't be cached there is nothing at all, name the character then. */
      const std::string name = cacheable ? exclusion.object : std::string(s.ob->id.name + 2);
      const char *format = cacheable ? IFACE_("No onion skin for {}: {}") :
                                       IFACE_("No path or onion skin for {}: {}");
      lines.append_non_duplicates(
          fmt::format(fmt::runtime(format), name, exclusion_reason_text(exclusion.reason)));
    }
  }
  /* The share of the memory limit is smaller than one onion skin: say so, or they are just
   * missing without a reason. */
  if (settings.ghosts && std::any_of(subjects.begin(), subjects.end(), [](const Subject &s) {
        const SubjectState *state = runtime().subjects.lookup_ptr(s.handle.id);
        return state && !state->wanted_meshes.is_empty() && mc::mesh_over_budget(s.handle);
      }))
  {
    lines.append(IFACE_("Motion View: Memory (MB) is too low for one onion skin"));
  }
  /* An exclusion says more than the general line. */
  if (lines.is_empty() && !nothing_shown.empty()) {
    lines.append(nothing_shown);
  }
  if (frames_left_out > 0 && !subjects.is_empty()) {
    lines.insert(0,
                 fmt::format(fmt::runtime(IFACE_("Motion View: showing {} of {} frames "
                                                 "(Max Frames)")),
                             frames_total - frames_left_out,
                             frames_total));
  }
  if (left_out > 0) {
    lines.insert(0,
                 fmt::format(fmt::runtime(IFACE_("Motion View: showing {} of {} objects "
                                                 "(Max Objects)")),
                             subjects.size(),
                             subjects.size() + left_out));
  }
  std::string text;
  for (const int i : lines.index_range().take_front(MAX_LINES)) {
    text += (i ? "\n" : "") + lines[i];
  }
  return text;
}

void tag_view3d_areas(wmWindowManager *wm)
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
      if (area.spacetype == SPACE_VIEW3D) {
        ED_area_tag_redraw(&area);
      }
    }
  }
}

/** True when both would draw the same. Paths are compared by identity, they are immutable. */
bool snapshots_equal(const Snapshot &a, const Snapshot &b)
{
  if (a.scene_uid != b.scene_uid || a.paths != b.paths || a.mask_uids != b.mask_uids ||
      a.hover_subject != b.hover_subject || a.hover_label != b.hover_label ||
      a.hover_frame != b.hover_frame || a.status != b.status || a.edit_label != b.edit_label ||
      a.edit_label_position != b.edit_label_position || a.ghosts.size() != b.ghosts.size() ||
      a.focus.as_span() != b.focus.as_span() || a.view_focus.size() != b.view_focus.size())
  {
    return false;
  }
  for (const int i : a.view_focus.index_range()) {
    if (a.view_focus[i].view != b.view_focus[i].view ||
        a.view_focus[i].amount != b.view_focus[i].amount)
    {
      return false;
    }
  }
  for (const int i : a.ghosts.index_range()) {
    const GhostEntry &x = a.ghosts[i];
    const GhostEntry &y = b.ghosts[i];
    if (x.subject_id != y.subject_id || x.frame != y.frame || x.side != y.side ||
        x.alpha != y.alpha || x.use_heat != y.use_heat || x.heat != y.heat || x.meshes != y.meshes)
    {
      return false;
    }
  }
  return true;
}

/** Undo frees the caches and the same objects get new ones: keep their ghosts and the hover going
 * under the new id, or every undo would blink. */
void follow_subjects(const Span<Subject> subjects)
{
  Runtime &r = runtime();
  for (const Subject &s : subjects) {
    const uint64_t id = s.handle.id;
    if (r.subjects.contains(id)) {
      continue;
    }
    for (const auto &item : r.subjects.items()) {
      if (item.value.object_uid != s.ob->id.session_uid) {
        continue;
      }
      const uint64_t old_id = item.key;
      std::map<GhostKey, Ghost> ghosts;
      for (auto &[key, ghost] : r.ghosts) {
        GhostKey new_key = key;
        new_key.subject_id = key.subject_id == old_id ? id : key.subject_id;
        ghosts.emplace(new_key, std::move(ghost));
      }
      r.ghosts = std::move(ghosts);
      Hover &h = r.hover;
      for (uint64_t *subject_id : {&h.pick.subject_id,
                                   &h.candidate.subject_id,
                                   &h.shown.subject_id,
                                   &h.current.subject_id})
      {
        if (*subject_id == old_id) {
          *subject_id = id;
        }
      }
      break;
    }
    r.subjects.lookup_or_add_default(id).object_uid = s.ob->id.session_uid;
  }
}

/** True while an animation plays in a window that shows \a scene_uid. Scrubbing is not. */
bool animation_playing(const wmWindowManager *wm, const uint32_t scene_uid)
{
  if (!wm) {
    return false;
  }
  for (const wmWindow &win : wm->windows) {
    const Scene *scene = WM_window_get_active_scene(&win);
    const bScreen *screen = WM_window_get_active_screen(&win);
    if (scene && scene->id.session_uid == scene_uid && screen && screen->animtimer) {
      return true;
    }
  }
  return false;
}

void clear_ghosts()
{
  Runtime &r = runtime();
  r.ghosts.clear();
  r.hover = {};
  r.paths.clear();
  r.focus_fades.clear();
  r.view_fades.clear();
  r.focus_on = false;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Pick
 * \{ */

/** `ID::session_uid` of the objects the view shows. */
Set<uint32_t> visible_uids(const bContext *C, const wmWindow *win, const View3D *v3d)
{
  Set<uint32_t> visible;
  Scene *scene = WM_window_get_active_scene(win);
  ViewLayer *view_layer = WM_window_get_active_view_layer(win);
  if (Main *bmain = CTX_data_main(C)) {
    BKE_view_layer_synced_ensure(*bmain, scene, view_layer);
    for (Base &base : *BKE_view_layer_object_bases_get(view_layer)) {
      if (BASE_VISIBLE(v3d, &base)) {
        visible.add(base.object->id.session_uid);
      }
    }
  }
  return visible;
}

/** Points that the clipping region of the view (Alt+B) cuts away are not drawn, nor picked. */
bool project_point(const ARegion *region, const float3 &co, float2 &r_screen)
{
  float screen[2];
  if (ED_view3d_project_float_global(
          region, co, screen, eV3DProjTest(V3D_PROJ_TEST_CLIP_NEAR | V3D_PROJ_TEST_CLIP_BB)) !=
      V3D_PROJ_RET_OK)
  {
    return false;
  }
  r_screen = float2(screen[0], screen[1]);
  return true;
}

/** Focus on Active: a faint path shows no dots and only the marks of selected keys, so where it
 * runs beside a path drawn in full, that one has to be clearly farther from the mouse before the
 * faint one is meant. In pixels. */
float focus_pick_penalty(const Snapshot &snapshot, const int path, const View3D *v3d)
{
  return snapshot.path_focus(path, v3d) < 1.0f ? 3.0f * UI_SCALE_FAC : 0.0f;
}

/** A resting path is one point and sits on the joint of its bone: with half the reach a click a
 * little beside it still selects the bone or object, as without Motion View. For hover too, so
 * that only what a click would take lights up. */
float resting_reach(const PathData &path, const float reach)
{
  return path.still ? reach * PICK_RESTING_RATIO : reach;
}

/**
 * The point nearest the mouse within reach, the one pick of hover and editing. A key wins over the
 * frame dots around it unless the dot is clearly nearer, and of two points on one spot the one
 * nearer to the current frame wins.
 *
 * \param radius: reach of a key, in pixels.
 * \param edit: for a click: handles are targets and dots and handles have less reach, and paths
 * that can't be edited have their keys only, behind every other target: a drag on one has to be
 * refused with a reason and not move whatever the active tool would move.
 */
PickHit pick_in(const ARegion *region,
                const View3D *v3d,
                const Snapshot &snapshot,
                const Set<uint32_t> &visible,
                const float2 &mval,
                const float radius,
                const bool edit,
                const int cfra)
{
  const Settings &settings = snapshot.settings;
  PickHit key, dot, handle;
  float key_score = FLT_MAX, dot_score = FLT_MAX, handle_score = FLT_MAX;
  const float dot_radius = edit ? radius * PICK_DOT_RATIO : radius;
  const float handle_radius = radius * PICK_HANDLE_RATIO;

  for (const int pi : snapshot.paths.index_range()) {
    const PathData &path = *snapshot.paths[pi];
    if (!visible.contains(path.object_uid)) {
      continue;
    }
    const float behind = focus_pick_penalty(snapshot, pi, v3d);
    for (const int i : path.positions.index_range()) {
      if (!(path.flags[i] & (PATH_FRAME_CACHED | PATH_FRAME_HELD))) {
        continue;
      }
      const bool is_key = settings.keys && (path.flags[i] & PATH_FRAME_KEY);
      /* Hidden dots and keys are no targets. */
      if (edit && !is_key && (!settings.dots || !path.editable)) {
        continue;
      }
      float2 screen;
      if (!project_point(region, path.positions[i], screen)) {
        continue;
      }
      const float d = math::distance(screen, mval);
      if (d >= std::min(is_key ? radius : dot_radius, resting_reach(path, radius))) {
        continue;
      }
      const float score = d + 0.05f * float(std::abs(path.frame_start + i - cfra)) -
                          (is_key ? 2.0f : 0.0f) + (edit && !path.editable ? radius : 0.0f) +
                          behind;
      if (is_key ? score < key_score : score < dot_score) {
        (is_key ? key_score : dot_score) = score;
        (is_key ? key : dot) = {is_key ? PickKind::Key : PickKind::Dot, pi, i, 0, d};
      }
    }
    /* No handles on a faint path: nothing is drawn there, so there is nothing to grab. */
    if (!edit || snapshot.is_faint(pi, v3d)) {
      continue;
    }
    for (const PathHandle &h : path.handles) {
      for (const int side : IndexRange(2)) {
        float2 screen;
        if (!h.has[side] || !project_point(region, h.pos[side], screen)) {
          continue;
        }
        const float d = math::distance(screen, mval);
        if (d < handle_radius && d - 1.0f < handle_score) {
          handle_score = d - 1.0f;
          handle = {PickKind::Handle, pi, h.frame - path.frame_start, side, d};
        }
      }
    }
  }

  PickHit result = dot;
  float score = dot_score;
  if (key.kind != PickKind::None) {
    const float margin = std::max(2.0f * UI_SCALE_FAC, 4.0f * U.pixelsize + 1.0f);
    if (dot.kind == PickKind::None || key.distance <= dot.distance + margin) {
      result = key;
      score = key_score;
    }
  }
  if (handle.kind != PickKind::None && handle_score < score) {
    result = handle;
  }
  return result;
}

/** True when a bone of a posed armature is drawn within \a reach of the mouse. */
bool bone_near(const ARegion *region,
               const Snapshot &snapshot,
               Main &bmain,
               const float2 &mval,
               const float reach)
{
  Set<uint32_t> done;
  for (const std::shared_ptr<const PathData> &path : snapshot.paths) {
    if (path->bone.empty() || !done.add(path->object_uid)) {
      continue;
    }
    const Object *ob = id_cast<Object *>(
        BKE_libblock_find_session_uid(&bmain, ID_OB, path->object_uid));
    if (!ob || !ob->pose) {
      continue;
    }
    for (const bPoseChannel &pchan : ob->pose->chanbase) {
      /* A hidden bone can't be clicked. */
      const Bone *bone = pchan.bone_get(*ob);
      if (!bone || !animrig::bone_is_visible(id_cast<const bArmature *>(ob->data), bone)) {
        continue;
      }
      float2 a, b;
      if (!project_point(
              region, math::transform_point(ob->object_to_world(), float3(pchan.pose_head)), a) ||
          !project_point(
              region, math::transform_point(ob->object_to_world(), float3(pchan.pose_tail)), b))
      {
        continue;
      }
      const float2 segment = b - a;
      const float length_sq = math::dot(segment, segment);
      const float u = length_sq > 0.0f ?
                          std::clamp(math::dot(mval - a, segment) / length_sq, 0.0f, 1.0f) :
                          0.0f;
      if (math::distance(a + u * segment, mval) < reach) {
        return true;
      }
    }
  }
  return false;
}

/** Record the path point under the mouse in \a region of window \a win. Runs on mouse moves and
 * changes nothing on screen by itself: the next timer step does. */
void pick_update(
    bContext *C, const wmWindow *win, ARegion *region, const View3D *v3d, const float2 mval)
{
  Runtime &r = runtime();
  Hover &h = r.hover;
  const Settings &settings = r.settings;
  const double now = time_now();
  r.counters.picks++;

  if (h.mouse_time > 0.0 && now > h.mouse_time) {
    const float speed = math::distance(mval, h.mouse) / float(now - h.mouse_time);
    h.mouse_speed = 0.5f * h.mouse_speed + 0.5f * speed;
  }
  h.mouse = mval;
  h.mouse_time = now;

  const std::shared_ptr<const Snapshot> plan = snapshot_get();
  if (!plan) {
    return;
  }

  /* Paths of objects this view hides (local view, collections) are not drawn, nor picked. */
  const Set<uint32_t> visible = visible_uids(C, win, v3d);
  float radius = settings.pick_radius * UI_SCALE_FAC;
  if (h.mouse_speed > settings.pick_fast_speed) {
    radius *= settings.pick_fast_factor;
  }
  const Scene *active_scene = WM_window_get_active_scene(win);
  const PickHit hit = pick_in(
      region, v3d, *plan, visible, mval, radius, false, active_scene ? active_scene->r.cfra : 0);
  int best_path = hit.path, best_point = hit.point;
  /* Where paths can be edited, what lights up is what a drag takes: the gizmo of this view has
   * decided that for this very position (the window manager runs it before this handler). Paths
   * that can't be edited have nothing to drag, they keep lighting up for their onion skins. */
  const GizmoPick &gizmo = r.gizmo_pick;
  const bool decided = gizmo.region == region && gizmo.snapshot.lock() == plan &&
                       math::distance_squared(gizmo.mval, mval) < 0.25f;
  if (decided) {
    if (gizmo.hit.kind != PickKind::None) {
      best_path = gizmo.hit.path;
      best_point = gizmo.hit.point;
    }
    else if (gizmo.blocked || (best_path >= 0 && plan->paths[best_path]->editable)) {
      best_path = best_point = -1;
      h.picked = false;
    }
  }
  const eV3DProjTest project_flag = eV3DProjTest(V3D_PROJ_TEST_CLIP_NEAR | V3D_PROJ_TEST_CLIP_BB);
  /* Preserve an existing point hover while crossing either adjacent visible segment.
   * Only where the path gizmo has not decided (paths that can't be edited): it is retention only,
   * entering from off path still needs a point hit there. On editable paths the gizmo takes the
   * lines too (#pick_path_target). */
  if (best_path < 0 && h.picked && !decided) {
    const float retain_radius = settings.pick_radius * UI_SCALE_FAC;
    for (const int pi : plan->paths.index_range()) {
      const PathData &pd = *plan->paths[pi];
      if (pd.subject_id != h.pick.subject_id || pd.label != h.pick.label) {
        continue;
      }
      const int i = h.pick.frame - pd.frame_start;
      if (i < 0 || i >= pd.positions.size() ||
          !(pd.flags[i] & (PATH_FRAME_CACHED | PATH_FRAME_HELD)))
      {
        continue;
      }
      float a[2];
      if (ED_view3d_project_float_global(region, pd.positions[i], a, project_flag) !=
          V3D_PROJ_RET_OK)
      {
        continue;
      }
      for (const int j : {i - 1, i + 1}) {
        if (j < 0 || j >= pd.positions.size() ||
            !(pd.flags[j] & (PATH_FRAME_CACHED | PATH_FRAME_HELD)))
        {
          continue;
        }
        float b[2];
        if (ED_view3d_project_float_global(region, pd.positions[j], b, project_flag) !=
            V3D_PROJ_RET_OK)
        {
          continue;
        }
        const float2 origin(a[0], a[1]);
        const float2 segment = float2(b[0], b[1]) - origin;
        const float length_sq = math::dot(segment, segment);
        if (length_sq <= 0.0f) {
          continue;
        }
        const float u = math::dot(mval - origin, segment) / length_sq;
        if (u > 0.0f && u < 1.0f && math::distance(origin + u * segment, mval) < retain_radius) {
          best_path = pi;
          best_point = i;
          break;
        }
      }
      if (best_path >= 0) {
        break;
      }
    }
  }
  /* A faint path is found by its line, not only by the points it does not show: the frame dots of
   * a fast move are far apart. Editable paths have that from the gizmo (#pick_path_target). */
  if (best_path < 0 && !plan->focus.is_empty() && !(decided && gizmo.blocked)) {
    /* Full in this view: those have their points to be picked by. */
    float best = settings.pick_radius * UI_SCALE_FAC;
    for (const int pi : plan->paths.index_range()) {
      const PathData &pd = *plan->paths[pi];
      const bool is_picked = h.picked && pd.subject_id == h.pick.subject_id &&
                             pd.label == h.pick.label;
      if (!visible.contains(pd.object_uid) || (decided && pd.editable) ||
          (plan->path_focus(pi, v3d) >= 1.0f && !is_picked))
      {
        continue;
      }
      for (const int i : pd.positions.index_range().drop_back(1)) {
        float2 a, b;
        if (!(pd.flags[i] & (PATH_FRAME_CACHED | PATH_FRAME_HELD)) ||
            !(pd.flags[i + 1] & (PATH_FRAME_CACHED | PATH_FRAME_HELD)) ||
            !project_point(region, pd.positions[i], a) ||
            !project_point(region, pd.positions[i + 1], b))
        {
          continue;
        }
        const float2 segment = b - a;
        const float length_sq = math::dot(segment, segment);
        const float u = length_sq > 0.0f ?
                            std::clamp(math::dot(mval - a, segment) / length_sq, 0.0f, 1.0f) :
                            0.0f;
        const float d = math::distance(a + u * segment, mval);
        if (d < std::min(best, resting_reach(pd, settings.pick_radius * UI_SCALE_FAC))) {
          best = d;
          best_path = pi;
          best_point = u < 0.5f ? i : i + 1;
        }
      }
    }
  }
  if (best_path >= 0) {
    const PathData &pd = *plan->paths[best_path];
    h.picked = true;
    h.miss_since = -1.0;
    h.pick = {true, pd.subject_id, pd.frame_start + best_point, pd.label};
  }
  /* No hit: the old pick stays until the grace time is over (#hover_step drops it). The mouse
   * resting on a point sends no events, so the pick only ages once the mouse misses. */
  if (best_path < 0 && h.picked && h.miss_since < 0.0) {
    h.miss_since = now;
  }
}

/** The mouse is not on the picked point any more, #Settings::grace starts. */
void hover_miss()
{
  Hover &h = runtime().hover;
  if (h.picked && h.miss_since < 0.0) {
    h.miss_since = time_now();
  }
}

/**
 * Why the path at \a mval can't be edited, translated; empty over an editable path or none. An
 * editable path within reach wins, a drag takes that one.
 */
std::string pointer_note_at(
    bContext *C, const wmWindow *win, const ARegion *region, const View3D *v3d, const float2 &mval)
{
  const std::shared_ptr<const Snapshot> plan = snapshot_get();
  const Scene *scene = WM_window_get_active_scene(win);
  if (!plan || !scene || plan->scene_uid != scene->id.session_uid || runtime().hold.active) {
    return "";
  }
  ViewLayer *view_layer = WM_window_get_active_view_layer(win);
  BKE_view_layer_synced_ensure(*CTX_data_main(C), scene, view_layer);
  const Object *ob = BKE_view_layer_active_object_get(view_layer);
  /* In the paint, sculpt and edit modes a drag belongs to the mode, by design: no note there. */
  if (ob && !ELEM(ob->mode, OB_MODE_OBJECT, OB_MODE_POSE)) {
    return "";
  }
  const bool gizmos = view_edits_motion(*v3d);
  const bool edit = plan->settings.path_edit && gizmos;
  /* The common case costs nothing: every path can be edited. */
  if (edit && std::all_of(plan->paths.begin(),
                          plan->paths.end(),
                          [](const auto &p) { return p->editable; }))
  {
    return "";
  }
  const Set<uint32_t> visible = visible_uids(C, win, v3d);
  float best = plan->settings.pick_radius * UI_SCALE_FAC;
  float best_editable = best;
  const PathData *locked = nullptr;
  bool editable = false;
  const uint8_t have = PATH_FRAME_CACHED | PATH_FRAME_HELD;
  for (const std::shared_ptr<const PathData> &path : plan->paths) {
    if (!visible.contains(path->object_uid)) {
      continue;
    }
    const bool can_edit = edit && path->editable;
    float nearest = FLT_MAX;
    float2 last;
    bool has_last = false;
    /* Points and the lines between them: a fast part has its frame dots far apart. */
    for (const int i : path->positions.index_range()) {
      float2 screen;
      if (!(path->flags[i] & have) || !project_point(region, path->positions[i], screen)) {
        has_last = false;
        continue;
      }
      float2 closest = screen;
      if (has_last) {
        const float2 segment = screen - last;
        const float length_sq = math::dot(segment, segment);
        if (length_sq > 0.0f) {
          closest = last +
                    segment * std::clamp(math::dot(mval - last, segment) / length_sq, 0.0f, 1.0f);
        }
      }
      /* Out of a resting path's reach counts as not there. */
      const float distance = math::distance(closest, mval);
      if (distance < resting_reach(*path, plan->settings.pick_radius * UI_SCALE_FAC)) {
        nearest = std::min(nearest, distance);
      }
      last = screen;
      has_last = true;
    }
    if (can_edit) {
      editable |= nearest < best_editable;
    }
    else if (nearest < best) {
      best = nearest;
      locked = path.get();
    }
  }
  if (editable || !locked) {
    return "";
  }
  const char *reason = !gizmos                        ? IFACE_("Show Gizmos is off") :
                       !edit                          ? IFACE_("Edit Paths is off") :
                       !locked->locked_reason.empty() ? locked->locked_reason.c_str() :
                                                        nullptr;
  if (!reason) {
    return "";
  }
  return fmt::format(
      fmt::runtime(IFACE_("Path of {} can't be edited: {}")), locked->label, reason);
}

void pointer_note_set(bContext *C, const ScrArea *area, std::string note)
{
  Runtime &r = runtime();
  /* A refused drag is often followed by more mouse moves, they must not wipe the reason. The note
   * on a path that can't be edited at all comes first. */
  if (note.empty() && area && area == r.refusal_area && time_now() < r.refusal_until &&
      (!r.refusal_playing || ED_screen_animation_playing(CTX_wm_manager(C))))
  {
    note = r.refusal_note;
  }
  /* The same note in another view has to move there. */
  if (note != r.pointer_note || (!note.empty() && area != r.pointer_note_area)) {
    r.pointer_note = std::move(note);
    r.pointer_note_area = area;
    tag_view3d_areas(CTX_wm_manager(C));
  }
}

/** A mouse move in window \a win: pick in the 3D view under it, else the mouse has left. */
void mouse_moved(bContext *C, const wmWindow *win, const int xy[2])
{
  Runtime &r = runtime();
  if (r.hover.winid != win->winid) {
    /* Positions of two windows give no mouse speed. */
    r.hover.winid = win->winid;
    r.hover.mouse_time = 0.0;
    r.hover.mouse_speed = 0.0f;
  }
  r.hover.mouse_xy = int2(xy);
  r.hover.over_view = false;
  r.hover.over_view3d = false;
  r.hover.over_edits = false;
  /* The note on a locked path does not depend on the hover options. */
  const bool hover = hover_wanted(r.settings);
  if (!r.settings.paths) {
    pointer_note_set(C, nullptr, "");
    return;
  }
  const bScreen *screen = WM_window_get_active_screen(win);
  const Scene *scene = WM_window_get_active_scene(win);
  /* A window that changed to another scene keeps its handler but draws no paths. */
  ScrArea *area = (screen && scene && scene->id.session_uid == r.scene_uid) ?
                      BKE_screen_find_area_xy(screen, SPACE_VIEW3D, xy) :
                      nullptr;
  /* The region seen under the mouse: a sidebar or toolbar may lie over the view. */
  ARegion *region = area ? ED_area_find_region_xy_visual(area, RGN_TYPE_ANY, xy) : nullptr;
  if (region && region->regiontype == RGN_TYPE_WINDOW && region->regiondata) {
    const View3D *v3d = area->spacedata.first_as<View3D>();
    r.hover.over_view3d = true;
    if (view_shows_motion(*v3d)) {
      const float2 mval(float(xy[0] - region->winrct.xmin), float(xy[1] - region->winrct.ymin));
      r.hover.over_view = true;
      r.hover.over_edits = view_edits_motion(*v3d);
      /* Nothing lights up in a view where the paths are read-only (#view_edits_motion), the note
       * on why a path can't be edited still shows. */
      if (hover && view_edits_motion(*v3d)) {
        pick_update(C, win, region, v3d, mval);
      }
      else if (hover) {
        hover_miss();
      }
      pointer_note_set(C, area, pointer_note_at(C, win, region, v3d, mval));
      return;
    }
  }
  if (hover) {
    hover_miss();
  }
  pointer_note_set(C, nullptr, "");
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Tick
 * \{ */

uint64_t hash_mix(const uint64_t h, const uint64_t v)
{
  return h ^ (v + 0x9e3779b97f4a7c15ull + (h << 6) + (h >> 2));
}

int handle_event(bContext *C, const wmEvent *event, void *user_data);
void handler_removed(bContext *C, void *user_data);

/** The user data of the handler of one window: the start it belongs to and the window, both as
 * numbers, so #handler_removed knows which window went away without relying on a pointer. */
void *handler_data(const int winid)
{
  return reinterpret_cast<void *>((uintptr_t(runtime().generation) << 32) | uint32_t(winid));
}

/** True when \a user_data is one of the current start. */
bool handler_current(void *user_data)
{
  const Runtime &r = runtime();
  return r.running && uint32_t(reinterpret_cast<uintptr_t>(user_data) >> 32) == r.generation;
}

int handler_winid(void *user_data)
{
  return int(uint32_t(reinterpret_cast<uintptr_t>(user_data)));
}

void attach_handler(wmWindow &win)
{
  if (runtime().attached.add(win.winid)) {
    WM_event_add_ui_handler(nullptr,
                            &win.runtime->handlers,
                            handle_event,
                            handler_removed,
                            handler_data(win.winid),
                            WM_HANDLER_KEEP_UI_WHEEL);
  }
}

/** Give every window that shows the scene of the host an event handler, for hover. */
void attach_handlers(wmWindowManager *wm)
{
  if (!wm) {
    return;
  }
  for (wmWindow &win : wm->windows) {
    const Scene *scene = WM_window_get_active_scene(&win);
    if (scene && scene->id.session_uid == runtime().scene_uid) {
      attach_handler(win);
    }
  }
}

void follow_window(wmWindowManager *wm);

/** One step: sync and fill the caches, publish and redraw when something changed. */
void tick(bContext *C)
{
  Runtime &r = runtime();
  wmWindowManager *wm = CTX_wm_manager(C);
  if (wm && !wm->runtime->is_interface_locked) {
    follow_window(wm);
  }
  Scene *scene = r.host ? WM_window_get_active_scene(r.host) : nullptr;
  if (!scene || (wm && wm->runtime->is_interface_locked)) {
    return;
  }
  r.scene_uid = scene->id.session_uid;
  if (!enabled_get(*scene)) {
    /* The window changed to a scene that has Motion View off: keep the timer, show nothing. */
    if (snapshot_get() || !r.subjects.is_empty()) {
      free_unused({});
      clear_ghosts();
      r.notices.clear();
      r.pointer_note.clear();
      r.dirty = true;
      publish(nullptr);
      tag_view3d_areas(wm);
    }
    return;
  }
  /* Read again every step: undo, Python and other scenes change them without telling. */
  Settings settings = r.settings;
  settings_read(*scene, settings);
  if (!(settings == r.settings)) {
    r.settings = settings;
    r.dirty = true;
  }
  const double t0 = BLI_time_now_seconds();
  r.counters.ticks++;
  /* Windows opened or switched to this scene since the last step. */
  attach_handlers(wm);
  const bool hidden = !r.settings.ghosts_playback && animation_playing(wm, r.scene_uid);
  if (hidden != r.ghosts_hidden) {
    r.ghosts_hidden = hidden;
    r.ghosts_hidden_time = time_now();
  }

  int start, end;
  path_frame_range(*scene, r.settings, start, end);

  pins_drop_copies(*CTX_data_main(C), *scene);

  Vector<Subject> subjects;
  int left_out = 0;
  ViewLayer *view_layer = WM_window_get_active_view_layer(r.host);
  collect_subjects(CTX_data_main(C), scene, view_layer, subjects, left_out);
  follow_subjects(subjects);
  free_unused(subjects);

  /* The paths also reach keys outside the scene range, so that the first and last key can be
   * grabbed. Onion skins keep to the range, and so does a preview range: that one is chosen. */
  int path_start = start, path_end = end;
  if (r.settings.path_edit && r.settings.path_range == PATH_RANGE_SCENE &&
      !(scene->r.flag & SCER_PRV_RANGE))
  {
    for (const SubjectState &state : r.subjects.values()) {
      for (const auto &item : state.keys.items()) {
        if (!item.value.frames.is_empty()) {
          path_start = std::min(path_start,
                                std::max(item.value.frames.first(), start - choice::SLIP_REACH));
          path_end = std::max(path_end,
                              std::min(item.value.frames.last(), end + choice::SLIP_REACH));
        }
      }
    }
  }

  /* Max Frames: a longer path is cut to a window around the current frame, which stays inside the
   * range at its ends. As with "Around Frame" the cache keeps what it has and only fills what the
   * window moves onto, so playback does not evaluate the window again with every frame. */
  const int frames_total = path_end - path_start + 1;
  const int frames_left_out = std::max(frames_total - r.settings.max_frames, 0);
  if (frames_left_out > 0) {
    int first = path_start;
    int last = path_end - r.settings.max_frames + 1;
    if (end - start + 1 <= r.settings.max_frames) {
      /* Only keys outside the range make the path too long: the range itself stays whole, those
       * keys share what is left. Else a short shot with a long action would lose its first frames
       * near its end, for frames that are not even played. */
      first = std::max(first, end - r.settings.max_frames + 1);
      last = std::min(last, start);
    }
    path_start = std::clamp(scene->r.cfra - r.settings.max_frames / 2, first, last);
    path_end = path_start + r.settings.max_frames - 1;
  }

  /* A time slip can carry the held key out of the shown frames (#Settings::path_range, Max Frames,
   * a preview range): the window grows to it until the release, or its point and frame label would
   * leave the view with the button still down. */
  if (r.hold.active) {
    path_start = std::min(path_start, r.hold.ref.frame);
    path_end = std::max(path_end, r.hold.ref.frame);
  }

  uint64_t signature = hash_mix(scene->id.session_uid, uint64_t(uint32_t(path_start)));
  signature = hash_mix(signature, uint64_t(uint32_t(path_end)));
  Vector<int> dead;
  for (const int i : subjects.index_range()) {
    Subject &s = subjects[i];
    mc::set_range(s.handle, path_start, path_end);
    /* Sync every step, before #advance_all does it internally: only this report tells that the
     * keys changed. */
    const mc::SyncReport report = mc::sync(s.handle);
    if (report.dead) {
      dead.append(i);
      continue;
    }
    if (report.animation_changed || report.all_frames) {
      SubjectState &changed_state = r.subjects.lookup_or_add_default(s.handle.id);
      changed_state.keys_valid = false;
      r.dirty = true;
    }
    /* Selecting keys and locking channels changes no key and tags nothing the cache sees. */
    SubjectState &state = r.subjects.lookup_or_add_default(s.handle.id);
    const uint64_t selection = slot_selection_hash(*s.ob);
    const uint64_t locks = r.settings.path_edit ? object_lock_hash(*s.ob) : 0;
    if (selection != state.selection_seen || locks != state.locks_seen) {
      state.selection_seen = selection;
      state.locks_seen = locks;
      state.keys_valid = false;
      r.dirty = true;
    }
    signature = hash_mix(signature, s.handle.id);
    signature = hash_mix(signature, get_default_hash(StringRef(s.ob->id.name + 2)));
    signature = hash_mix(signature, uint64_t(s.object_path) | uint64_t(s.object_pinned) << 1);
    signature = hash_mix(signature, uint64_t(s.active));
    for (const std::string &bone : s.bones) {
      signature = hash_mix(signature, get_default_hash(bone));
    }
    for (const std::string &bone : s.pinned_bones) {
      signature = hash_mix(signature, ~get_default_hash(bone));
    }
  }
  for (int i = int(dead.size()) - 1; i >= 0; i--) {
    subjects.remove(dead[i]);
  }

  /* Show Gizmos or Show Overlays switched by a hotkey or script under a resting mouse: it sends no
   * event, so a lit point, its onion skin and the note would stay as they were. Look again, once
   * per switch: what is remembered changes here and not in the mouse handler, because a modal
   * operator can keep the event to itself and it would be sent again with every step. */
  if (r.hover.over_view3d && !r.hold.active && wm) {
    for (wmWindow &win : wm->windows) {
      const wmEvent *last = win.runtime->eventstate;
      if (win.winid != r.hover.winid || !last || int2(last->xy) != r.hover.mouse_xy) {
        continue;
      }
      const ScrArea *area = BKE_screen_find_area_xy(
          WM_window_get_active_screen(&win), SPACE_VIEW3D, r.hover.mouse_xy);
      if (!area) {
        continue;
      }
      const View3D *v3d = area->spacedata.first_as<View3D>();
      const bool shows = view_shows_motion(*v3d);
      const bool edits = view_edits_motion(*v3d);
      if (shows != r.hover.over_view || edits != r.hover.over_edits) {
        r.hover.over_view = shows;
        r.hover.over_edits = edits;
        WM_event_add_mousemove(&win);
      }
    }
  }

  /* A modal operator or a menu keeps the mouse moves for itself: the mouse is not on the point any
   * more, or it does something else there. The same when its window is gone. */
  if ((r.hover.picked || !r.pointer_note.empty()) && !r.hold.active && wm) {
    bool moved_away = true;
    for (const wmWindow &win : wm->windows) {
      if (win.winid == r.hover.winid) {
        const wmEvent *last = win.runtime->eventstate;
        moved_away = last && int2(last->xy) != r.hover.mouse_xy;
      }
    }
    if (moved_away) {
      hover_miss();
      if (!r.pointer_note.empty() && time_now() >= r.refusal_until) {
        r.pointer_note.clear();
        tag_view3d_areas(wm);
      }
    }
  }
  /* The reason of a refused drag has had its time, also under a resting mouse. */
  if (!r.refusal_note.empty() && time_now() >= r.refusal_until) {
    if (r.pointer_note == r.refusal_note) {
      r.pointer_note.clear();
      tag_view3d_areas(wm);
    }
    r.refusal_note.clear();
  }
  hover_step(subjects);
  /* Not right after playback started or stopped, that is when the ghosts fade. */
  r.frame_changed = scene->r.cfra != r.cfra && !r.hover.shown.valid && !r.ghosts_hidden &&
                    time_now() - r.ghosts_hidden_time > r.settings.onion_fade;
  r.cfra = scene->r.cfra;
  update_ghosts(subjects, scene->r.cfra, start, end);

  mc::advance_all(r.hold.active ? FILL_BUDGET_EDIT_MS : FILL_BUDGET_MS);
  step_ghosts();
  bool changed = r.dirty || signature != r.signature;
  for (const Subject &s : subjects) {
    SubjectState &state = r.subjects.lookup_or_add_default(s.handle.id);
    const uint64_t revision = mc::revision(s.handle);
    if (revision != state.revision_seen) {
      state.revision_seen = revision;
      changed = true;
    }
  }

  const std::shared_ptr<const Snapshot> previous = snapshot_get();
  auto snapshot = std::make_shared<Snapshot>();
  snapshot->scene_uid = scene->id.session_uid;
  snapshot->settings = r.settings;

  if (signature != r.signature && previous && !previous->paths.is_empty()) {
    /* Without the ghosts, they would keep their meshes in memory. */
    auto before = std::make_shared<Snapshot>();
    before->scene_uid = previous->scene_uid;
    before->settings = previous->settings;
    before->paths = previous->paths;
    r.before_click = std::move(before);
    r.before_click_time = time_now();
  }
  else if (r.before_click && !snapshot_before_click()) {
    r.before_click.reset();
  }

  /* The paths are only built again when their data changed. */
  if (changed) {
    r.signature = signature;
    Snapshot held;
    held.paths = r.paths;
    r.paths.clear();
    for (const Subject &s : subjects) {
      SubjectState &state = r.subjects.lookup(s.handle.id);
      if (!state.keys_valid) {
        scan_keys(*s.ob, state);
      }
      build_paths(s, state, path_start, path_end, &held, r.paths);
    }
  }
  /* After the fill and the paths: what is left out is only known once the private graph is
   * built, and whether anything moves once the paths are. */
  {
    const bool filled = !r.paths.is_empty() || status_text(subjects, path_start, path_end).empty();
    const std::string nothing_shown = nothing_shown_text(
        CTX_data_main(C), scene, view_layer, subjects, !r.paths.is_empty(), filled);
    /* The frame limit is about paths, and like the other notes on it silent while painting,
     * sculpting or editing. */
    const Object *active = BKE_view_layer_active_object_get(view_layer);
    const bool frames_note = r.settings.paths &&
                             (!active || ELEM(active->mode, OB_MODE_OBJECT, OB_MODE_POSE));
    if (std::string notices = notices_text(
            subjects, nothing_shown, left_out, frames_total, frames_note ? frames_left_out : 0);
        notices != r.notices)
    {
      r.notices = std::move(notices);
      tag_view3d_areas(wm);
    }
  }
  if (r.paths.is_empty() && !r.pointer_note.empty()) {
    r.pointer_note.clear();
    tag_view3d_areas(wm);
  }
  if (r.settings.paths) {
    snapshot->paths = r.paths;
  }
  focus_step(
      *CTX_data_main(C),
      *CTX_wm_manager(C),
      subjects,
      [&]() { return !status_text(subjects, path_start, path_end).empty(); },
      *snapshot);
  snapshot_ghosts(scene->r.cfra, *snapshot);
  if (r.hover.picked && r.settings.paths) {
    snapshot->hover_subject = r.hover.pick.subject_id;
    snapshot->hover_label = r.hover.pick.label;
    snapshot->hover_frame = r.hover.pick.frame;
  }
  if (r.hold.active && !r.hold.label.empty()) {
    for (const std::shared_ptr<const PathData> &path : r.paths) {
      const int i = r.hold.ref.frame - path->frame_start;
      if (path->bone == r.hold.ref.bone && i >= 0 && i < path->positions.size() &&
          StringRef(path->label).startswith(r.hold.ref.object))
      {
        snapshot->edit_label = r.hold.label;
        snapshot->edit_label_position = path->positions[i];
      }
    }
  }
  if (!snapshot->ghosts.is_empty()) {
    snapshot->mask_uids = mask_uids_of(subjects);
  }
  if (r.settings.status_text && !subjects.is_empty()) {
    /* What the cache holds only changes with its revision. */
    snapshot->status = (changed || !previous) ? status_text(subjects, path_start, path_end) :
                                                previous->status;
  }

  if (r.dirty || !previous || !snapshots_equal(*previous, *snapshot)) {
    r.dirty = false;
    publish(std::move(snapshot));
    r.counters.publishes++;
    tag_view3d_regions(wm);
    /* The paths changed under a mouse that may rest on them (undo, a script, a key edited in
     * another editor, a setting): it sends no event, so what was lit would stay lit while a drag
     * there goes to the tool, or the other way round. Look again. Not during a drag, the hold says
     * there what is lit. Only where there is something to light: other editors, menus and modal
     * operators must not get a mouse move with every frame that plays. */
    if (changed && !r.hold.active && r.hover.over_view && wm) {
      for (wmWindow &win : wm->windows) {
        const wmEvent *last = win.runtime->eventstate;
        if (win.winid == r.hover.winid && last && int2(last->xy) == r.hover.mouse_xy) {
          WM_event_add_mousemove(&win);
        }
      }
    }
  }
  r.counters.tick_ms_max = std::max(r.counters.tick_ms_max, (BLI_time_now_seconds() - t0) * 1e3);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Start, stop and the host window
 * \{ */

bool window_is_open(const wmWindowManager &wm, const wmWindow *win)
{
  for (const wmWindow &iter : wm.windows) {
    if (&iter == win) {
      return true;
    }
  }
  return false;
}

/** Make \a win the host: it gets the timer (and a handler, if it has none yet). */
void attach(wmWindowManager *wm, wmWindow *win)
{
  Runtime &r = runtime();
  r.host = win;
  r.timer = WM_event_timer_add(wm, win, TIMER2, TIMER_STEP);
  attach_handler(*win);
}

/** Make \a win the host instead of the present one. */
void move_host(wmWindowManager *wm, wmWindow *win)
{
  Runtime &r = runtime();
  if (r.timer) {
    WM_event_timer_remove(wm, nullptr, r.timer);
    r.timer = nullptr;
  }
  r.dirty = true;
  /* Fade the hover ghost out first: forgotten by the reset, it would stay for good. */
  hover_ghost_leave();
  r.hover = {};
  r.pointer_note.clear();
  r.refusal_until = 0.0;
  attach(wm, win);
}

/** Remove the timer and flag the handlers. Flagged handlers are freed by the event loop later,
 * without calling #handler_removed, so this is safe from inside a handler and from callbacks. */
void detach(wmWindowManager *wm)
{
  Runtime &r = runtime();
  if (wm) {
    if (r.timer) {
      WM_event_timer_remove(wm, nullptr, r.timer);
    }
    for (wmWindow &win : wm->windows) {
      WM_event_remove_ui_handler(
          &win.runtime->handlers, handle_event, handler_removed, handler_data(win.winid), true);
    }
  }
  r.attached = {};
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
  r.before_click.reset();
  detach(wm);
  free_unused({});
  clear_ghosts();
  r.notices.clear();
  r.pointer_note.clear();
  r.refusal_until = 0.0;
  r.signature = 0;
  r.dirty = true;
  publish(nullptr);
  tag_view3d_areas(wm);
}

/** Switch on with \a win as host. The timer does the first step. */
void start(wmWindowManager *wm, wmWindow *win)
{
  Runtime &r = runtime();
  r.running = true;
  r.loading = false;
  r.generation++;
  r.dirty = true;
  r.signature = 0;
  r.counters = {};
  r.ghosts_hidden = false;
  r.ghosts_hidden_time = 0.0;
  /* The hover and pick read these before the first step. */
  if (const Scene *scene = WM_window_get_active_scene(win)) {
    settings_read(*scene, r.settings);
  }
  attach(wm, win);
}

/** A window that shows a scene with Motion View switched on, \a preferred first. */
wmWindow *find_enabled_window(wmWindowManager *wm, wmWindow *preferred)
{
  auto wanted = [](const wmWindow &win) {
    const Scene *scene = WM_window_get_active_scene(&win);
    return scene && enabled_get(*scene);
  };
  if (preferred && wanted(*preferred)) {
    return preferred;
  }
  for (wmWindow &win : wm->windows) {
    if (wanted(win)) {
      return &win;
    }
  }
  return nullptr;
}

/** The host is the window in use when that one shows another scene with the switch on. When the
 * host's own scene has it off, any window whose scene has it on. */
void follow_window(wmWindowManager *wm)
{
  auto scene_on = [](const wmWindow *win) -> const Scene * {
    const Scene *scene = win ? WM_window_get_active_scene(win) : nullptr;
    return scene && enabled_get(*scene) ? scene : nullptr;
  };
  wmWindow *active = wm->runtime->winactive;
  const Scene *active_scene = active && !WM_window_is_temp_screen(active) ? scene_on(active) :
                                                                            nullptr;
  const Scene *host_scene = scene_on(runtime().host);
  if (host_scene && (!active_scene || active_scene == host_scene)) {
    return;
  }
  if (wmWindow *win = active_scene ? active : find_enabled_window(wm, nullptr)) {
    move_host(wm, win);
  }
}

/** Start or stop so that the runtime matches the switch of the scenes that are shown. */
void sync_runtime(wmWindowManager *wm, wmWindow *preferred)
{
  Runtime &r = runtime();
  if (!wm || r.loading) {
    return;
  }
  if (r.running) {
    const Scene *scene = window_is_open(*wm, r.host) ? WM_window_get_active_scene(r.host) :
                                                       nullptr;
    if (scene && enabled_get(*scene)) {
      r.dirty = true;
      return;
    }
    stop(wm);
  }
  /* Background mode has no view to draw in: nothing starts on its own there. */
  if (G.background) {
    return;
  }
  if (wmWindow *win = find_enabled_window(wm, preferred)) {
    start(wm, win);
  }
}

/** `undo_pre` and `redo_pre`. */
void on_undo_pre(Main *bmain, PointerRNA ** /*pointers*/, const int /*num*/, void * /*arg*/)
{
  if (bmain) {
    settings_undo_pre(*bmain);
  }
}

/** `save_pre`: pins of renamed owners are stored under the new names. */
void on_save_pre(Main *bmain, PointerRNA ** /*pointers*/, const int /*num*/, void * /*arg*/)
{
  if (bmain) {
    pins_refresh(*bmain);
  }
}

/** `load_post`: overrides lost the marks of their pins, see #pins_refresh. */
void on_file_loaded(Main *bmain, PointerRNA ** /*pointers*/, const int /*num*/, void * /*arg*/)
{
  if (bmain) {
    pins_drop_dead(*bmain);
    pins_refresh(*bmain);
  }
}

/** `load_post` and `load_post_fail`. */
void on_data_new(Main *bmain, PointerRNA ** /*pointers*/, const int /*num*/, void * /*arg*/)
{
  runtime().loading = false;
  wmWindowManager *wm = bmain ? static_cast<wmWindowManager *>(bmain->wm.first()) : nullptr;
  if (wm) {
    sync_runtime(wm, nullptr);
    tag_view3d_areas(wm);
  }
}

/** `undo_post` and `redo_post`. */
void on_undo_post(Main *bmain, PointerRNA **pointers, const int num, void *arg)
{
  if (bmain) {
    settings_undo_post(*bmain);
  }
  pins_index_clear();
  on_data_new(bmain, pointers, num, arg);
}

/** `frame_change_post`, which every change of the scene of a window sends: a scene that has the
 * switch on may be shown now. Also called by render threads, and by every frame of a playback. */
void on_scene_shown(Main *bmain, PointerRNA ** /*pointers*/, const int /*num*/, void * /*arg*/)
{
  if (!BLI_thread_is_main() || runtime().running) {
    return;
  }
  sync_runtime(bmain ? static_cast<wmWindowManager *>(bmain->wm.first()) : nullptr, nullptr);
}

/** `load_pre` and `exit_pre`: the data goes away, the paths go first. */
void on_data_end(Main *bmain, PointerRNA ** /*pointers*/, const int /*num*/, void * /*arg*/)
{
  stop(bmain ? static_cast<wmWindowManager *>(bmain->wm.first()) : nullptr);
  pins_index_clear();
  runtime().loading = true;
}

/** Containers of the runtime use the guarded allocator, release them before its leak check. */
void release_memory(void * /*user_data*/)
{
  Runtime &r = runtime();
  r.running = false;
  r.attached = {};
  r.subjects = {};
  clear_ghosts();
  publish(nullptr);
  settings_undo_clear();
  pins_index_clear();
}

/** The window manager frees the handlers of a window: it closes (or, with a file load or exit, the
 * callbacks have stopped us already). For the host: move to a window that shows the same scene,
 * else to one whose scene has Motion View on, or stop. */
void handler_removed(bContext *C, void *user_data)
{
  Runtime &r = runtime();
  if (!handler_current(user_data)) {
    return;
  }
  const int winid = handler_winid(user_data);
  /* The id is free for the next window that opens. */
  r.attached.remove(winid);
  if (r.hover.winid == winid) {
    hover_miss();
    r.hover.winid = -1;
  }
  wmWindowManager *wm = C ? CTX_wm_manager(C) : nullptr;
  if (!wm) {
    r.attached = {};
    r.timer = nullptr;
    r.host = nullptr;
    r.running = false;
    clear_ghosts();
    publish(nullptr);
    return;
  }
  if (!r.host || r.host->winid != winid) {
    return;
  }
  /* The closing window may still be in the list. */
  wmWindow *next = nullptr;
  int next_rank = -1;
  for (wmWindow &win : wm->windows) {
    const Scene *scene = WM_window_get_active_scene(&win);
    if (win.winid == winid || !scene || !enabled_get(*scene)) {
      continue;
    }
    /* A main window is better than a temporary one (preferences, render). */
    const int rank = (scene->id.session_uid == r.scene_uid ? 2 : 0) +
                     (WM_window_is_temp_screen(&win) ? 0 : 1);
    if (rank > next_rank) {
      next = &win;
      next_rank = rank;
    }
  }
  if (!next) {
    stop(wm);
    return;
  }
  move_host(wm, next);
}

int handle_event(bContext *C, const wmEvent *event, void *user_data)
{
  Runtime &r = runtime();
  if (handler_current(user_data)) {
    /* The timer belongs to the host, so only the host's handler sees it. */
    if (event->type == TIMER2 && event->customdata == r.timer) {
      tick(C);
    }
    else if (event->type == MOUSEMOVE) {
      const wmWindow *win = CTX_wm_window(C);
      if (win && win->winid == handler_winid(user_data)) {
        mouse_moved(C, win, event->xy);
      }
    }
  }
  /* Never BREAK: every event goes on. */
  return WM_UI_HANDLER_CONTINUE;
}

bool run_poll(bContext *C)
{
  if (!CTX_wm_window(C) || !CTX_data_scene(C)) {
    return false;
  }
  /* It can always be switched off. */
  if (runtime().running) {
    return true;
  }
  /* The switch is stored in the scene. */
  if (!ID_IS_EDITABLE(&CTX_data_scene(C)->id)) {
    CTX_wm_operator_poll_msg_set(C, "Cannot edit external library data");
    return false;
  }
  Object *ob = CTX_data_active_object(C);
  if (ob && ob->mode != OB_MODE_OBJECT && ob->type != OB_GREASE_PENCIL &&
      !BKE_object_pose_armature_get(ob))
  {
    CTX_wm_operator_poll_msg_set(C, "Motion View works in Object Mode and Pose Mode");
    return false;
  }
  return true;
}

wmOperatorStatus run_exec(bContext *C, wmOperator *op)
{
  Runtime &r = runtime();
  wmWindowManager *wm = CTX_wm_manager(C);
  wmWindow *win = CTX_wm_window(C);
  Scene *scene = CTX_data_scene(C);
  if (!wm || !win || !scene) {
    BKE_report(op->reports, RPT_ERROR, "Motion View needs a window");
    return OPERATOR_CANCELLED;
  }
  const bool on = r.running && window_is_open(*wm, r.host) && enabled_get(*scene);
  stop(wm);
  enabled_store(*scene, !on);
  if (!on) {
    start(wm, win);
    tick(C);
  }
  else {
    /* Another window may show a scene that has it on. */
    sync_runtime(wm, nullptr);
  }
  tag_view3d_areas(wm);
  /* No undo step does this for us: the switch is saved in the file. */
  WM_file_tag_modified();
  /* Finished at once: nothing stays modal. */
  return OPERATOR_FINISHED;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Bake to Blender's motion paths
 * \{ */

bool bake_poll(bContext *C)
{
  if (!runtime().running) {
    CTX_wm_operator_poll_msg_set(C, "Switch Motion View on first");
    return false;
  }
  /* The live paths of another window can be those of another scene. */
  const Scene *scene = CTX_data_scene(C);
  if (runtime().paths.is_empty() || !runtime().settings.paths || !scene ||
      scene->id.session_uid != runtime().scene_uid)
  {
    CTX_wm_operator_poll_msg_set(C, "No live motion path to bake");
    return false;
  }
  return true;
}

/** Blender bakes into its own settings, so give them the range of the live paths. */
void bake_range_set(bAnimVizSettings &avs, const int start, const int end)
{
  avs.path_type = MOTIONPATH_TYPE_RANGE;
  avs.path_range = MOTIONPATH_RANGE_MANUAL;
  avs.path_sf = start;
  avs.path_ef = end;
}

/**
 * The steps of Blender's two "Calculate Motion Paths" operators, for the subjects of the live
 * paths instead of the active object. Blender has one head or tip switch per armature, the live
 * paths choose per bone, so the flag is set on each path.
 */
wmOperatorStatus bake_exec(bContext *C, wmOperator *op)
{
  Runtime &r = runtime();
  Main *bmain = CTX_data_main(C);
  Scene *scene = CTX_data_scene(C);
  if (!scene) {
    return OPERATOR_CANCELLED;
  }
  int start, end;
  path_frame_range(*scene, r.settings, start, end);
  /* Blender has no motion path of one frame. */
  if (end <= start) {
    BKE_report(op->reports, RPT_ERROR, "Motion paths need a range of two frames or more");
    return OPERATOR_CANCELLED;
  }

  Vector<Object *> armatures;
  Vector<Object *> objects;
  for (const std::shared_ptr<const PathData> &path : r.paths) {
    Object *ob = id_cast<Object *>(BKE_libblock_find_session_uid(bmain, ID_OB, path->object_uid));
    if (!ob || !ID_IS_EDITABLE(&ob->id)) {
      continue;
    }
    const StringRef name = ob->id.name + 2;
    if (path->label.size() > name.size() && path->label[name.size()] == ':' && ob->pose) {
      bPoseChannel *pchan = BKE_pose_channel_find_name(ob->pose,
                                                       path->label.c_str() + name.size() + 1);
      if (!pchan) {
        continue;
      }
      bake_range_set(ob->pose->avs, start, end);
      if (bke::motionpath::ensure(op->reports, scene, ob, pchan)) {
        SET_FLAG_FROM_TEST(pchan->mpath->flag, path->use_head, MOTIONPATH_FLAG_BHEAD);
        ed::motionpath::tag_for_recalc(*pchan->mpath);
        armatures.append_non_duplicates(ob);
      }
    }
    else {
      bake_range_set(ob->avs, start, end);
      if (bke::motionpath::ensure(op->reports, scene, ob, nullptr)) {
        ed::motionpath::tag_for_recalc(*ob->mpath);
        objects.append_non_duplicates(ob);
      }
    }
  }
  if (armatures.is_empty() && objects.is_empty()) {
    BKE_report(op->reports, RPT_ERROR, "No live motion path to bake");
    return OPERATOR_CANCELLED;
  }
  for (Object *ob : armatures) {
    ED_pose_recalculate_paths(C, scene, ob);
    WM_event_add_notifier(C, NC_OBJECT | ND_DRAW_ANIMVIZ, ob);
  }
  if (!objects.is_empty()) {
    ed::object::motion_paths_recalc(C, scene, objects);
  }
  WM_event_add_notifier(C, NC_OBJECT | ND_DRAW_ANIMVIZ, nullptr);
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
std::string json_state(Main &bmain)
{
  Runtime &r = runtime();
  const std::shared_ptr<const Snapshot> snapshot = snapshot_get();
  char buf[256];
  SNPRINTF(buf,
           "{\"running\":%s,\"ticks\":%lld,\"publishes\":%lld,\"redraw_tags\":%lld,"
           "\"tick_ms_max\":%.3f,\"caches\":%d,\"handlers\":%d,\"paths\":[",
           r.running ? "true" : "false",
           (long long)r.counters.ticks,
           (long long)r.counters.publishes,
           (long long)r.counters.redraw_tags,
           r.counters.tick_ms_max,
           mc::caches_num(),
           int(r.attached.size()));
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
      s += "],\"editable\":";
      s += path.editable ? "true" : "false";
      s += ",\"pinned\":";
      s += path.pinned ? "true" : "false";
      /* As the first 3D view shows it. */
      const View3D *first = snapshot->view_focus.is_empty() ? nullptr :
                                                              snapshot->view_focus.first().view;
      SNPRINTF(buf, ",\"focus\":%.3f", snapshot->path_focus(p, first));
      s += buf;
      s += ",\"handles\":[";
      /* What the view shows: none on a faint path. */
      for (const int i : path.handles.index_range().take_front(
               snapshot->is_faint(p, first) ? 0 : path.handles.size()))
      {
        const PathHandle &h = path.handles[i];
        SNPRINTF(buf,
                 "%s[%d,%d,%.6f,%.6f,%.6f,%d,%.6f,%.6f,%.6f]",
                 i ? "," : "",
                 h.frame,
                 int(h.has[0]),
                 h.pos[0].x,
                 h.pos[0].y,
                 h.pos[0].z,
                 int(h.has[1]),
                 h.pos[1].x,
                 h.pos[1].y,
                 h.pos[1].z);
        s += buf;
      }
      s += "]";
      if (!path.tracer_colors[0].is_empty()) {
        s += ",\"tracer_colors\":[";
        for (const int k : IndexRange(3)) {
          s += k ? ",[" : "[";
          for (const int i : path.tracer_colors[k].index_range()) {
            const float3 &col = path.tracer_colors[k][i];
            SNPRINTF(buf, "%s[%.3f,%.3f,%.3f]", i ? "," : "", col.x, col.y, col.z);
            s += buf;
          }
          s += "]";
        }
        s += "]";
      }
      s += ",\"axes\":[";
      for (const int i : path.axes.index_range()) {
        const float3x3 &m = path.axes[i];
        SNPRINTF(buf,
                 "%s[%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f]",
                 i ? "," : "",
                 m[0].x,
                 m[0].y,
                 m[0].z,
                 m[1].x,
                 m[1].y,
                 m[1].z,
                 m[2].x,
                 m[2].y,
                 m[2].z);
        s += buf;
      }
      s += "]}";
    }
  }
  s += "]";
  s += ",\"view_focus\":[";
  for (const int i : IndexRange(snapshot ? snapshot->view_focus.size() : 0)) {
    SNPRINTF(buf, "%s%.3f", i ? "," : "", snapshot->view_focus[i].amount);
    s += buf;
  }
  s += "]";
  s += ",\"edit_label\":\"" + (snapshot ? snapshot->edit_label : std::string()) + "\"";
  s += ",\"pointer_note\":\"" + r.pointer_note + "\"";
  const Hover &h = r.hover;
  SNPRINTF(buf,
           ",\"time\":%.4f,\"picks\":%lld,\"picked\":%s,\"pick_frame\":%d,\"missing\":%s,"
           "\"shown_frame\":%d,\"tracked\":%d,\"ghosts\":[",
           time_now(),
           (long long)r.counters.picks,
           h.picked ? "true" : "false",
           h.picked ? h.pick.frame : -100000,
           (h.picked && h.miss_since >= 0.0) ? "true" : "false",
           h.shown.valid ? h.shown.frame : -100000,
           int(r.ghosts.size()));
  s += buf;
  if (snapshot) {
    for (const int i : snapshot->ghosts.index_range()) {
      const GhostEntry &g = snapshot->ghosts[i];
      SNPRINTF(buf,
               "%s[%d,%d,%.4f,%d,%.3f,%.3f,%.3f]",
               i ? "," : "",
               g.frame,
               g.side,
               g.alpha,
               int(g.use_heat),
               g.heat.x,
               g.heat.y,
               g.heat.z);
      s += buf;
    }
    /* The object of each ghost, in the same order. */
    s += "],\"ghost_owners\":[";
    for (const int i : snapshot->ghosts.index_range()) {
      const ID *id = BKE_libblock_find_session_uid(&bmain, ID_OB, snapshot->ghosts[i].object_uid);
      s += (i ? ",\"" : "\"") + std::string(id ? id->name + 2 : "?") + "\"";
    }
    s += "],\"status\":\"" + snapshot->status + "\",\"mask\":[";
    for (const int i : snapshot->mask_uids.index_range()) {
      const ID *id = BKE_libblock_find_session_uid(&bmain, ID_OB, snapshot->mask_uids[i]);
      s += (i ? ",\"" : "\"") + std::string(id ? id->name + 2 : "?") + "\"";
    }
  }
  int64_t mesh_bytes = 0, mesh_frames = 0;
  for (const uint64_t id : r.subjects.keys()) {
    const mc::Stats stats = mc::stats(mc::Handle{id});
    mesh_bytes += stats.mesh_bytes;
    mesh_frames += stats.mesh_frames;
  }
  SNPRINTF(buf,
           "],\"mesh_bytes\":%lld,\"mesh_frames\":%lld}",
           (long long)mesh_bytes,
           (long long)mesh_frames);
  return s + buf;
}

wmOperatorStatus set_exec(bContext *C, wmOperator *op)
{
  Runtime &r = runtime();
  Settings &settings = r.settings;
  char name[64];
  RNA_string_get(op->ptr, "name", name);
  const float value = RNA_float_get(op->ptr, "value");
  Scene *scene = CTX_data_scene(C);

  /* Settings stored in the scene, by their RNA identifiers. */
  if (scene && setting_store(*scene, STREQ(name, "keys") ? "keyframes" : name, value)) {
    r.dirty = true;
    return OPERATOR_FINISHED;
  }
  /* Short forms the tests use. */
  if (scene && STREQ(name, "path_window")) {
    setting_store(*scene, "path_range", value > 0.0f ? PATH_RANGE_AROUND : PATH_RANGE_SCENE);
    if (value > 0.0f) {
      setting_store(*scene, "path_before", value);
      setting_store(*scene, "path_after", value);
    }
    r.dirty = true;
    return OPERATOR_FINISHED;
  }
  const StringRef name_ref = name;
  if (scene && (name_ref.startswith("ghost_before_") || name_ref.startswith("ghost_after_"))) {
    const bool before = name_ref.startswith("ghost_before_");
    const char channel = name[strlen(name) - 1];
    Settings stored = settings;
    settings_read(*scene, stored);
    float3 color = before ? stored.ghost_before : stored.ghost_after;
    color[channel == 'r' ? 0 : (channel == 'g' ? 1 : 2)] = value;
    setting_store_color(*scene, before ? "ghost_color_before" : "ghost_color_after", color);
    r.dirty = true;
    return OPERATOR_FINISHED;
  }
  /* Timing of the hover, not stored. */
  const std::pair<const char *, float *> floats[] = {
      {"dwell", &settings.dwell},
      {"grace", &settings.grace},
      {"keep_previous", &settings.keep_previous},
      {"pick_fast_factor", &settings.pick_fast_factor}};
  for (const auto &item : floats) {
    if (STREQ(name, item.first)) {
      *item.second = value;
      r.dirty = true;
      return OPERATOR_FINISHED;
    }
  }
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
    write_text(filepath, json_state(*CTX_data_main(C)));
    return OPERATOR_FINISHED;
  }
  BKE_reportf(op->reports, RPT_ERROR, "Unknown Motion View setting '%s'", name);
  return OPERATOR_CANCELLED;
}

#endif /* WITH_BFA_MOTION_VIEW_TESTS */

/** \} */

}  // namespace

Set<uint32_t> view_visible_objects(const bContext *C)
{
  const wmWindow *win = CTX_wm_window(C);
  const View3D *v3d = CTX_wm_view3d(C);
  return win && v3d ? visible_uids(C, win, v3d) : Set<uint32_t>();
}

PickHit pick_path_point(bContext *C, ARegion *region, const Snapshot &snapshot, const float2 &mval)
{
  const wmWindow *win = CTX_wm_window(C);
  const View3D *v3d = CTX_wm_view3d(C);
  const Scene *scene = CTX_data_scene(C);
  if (!win || !v3d || !region || !scene || snapshot.scene_uid != scene->id.session_uid) {
    return {};
  }
  const Settings &settings = snapshot.settings;
  const float gizmo = 0.75f + 0.25f * float(U.gizmo_size) / 75.0f;
  /* Never less than what is drawn and a little more. */
  const float radius = std::max(settings.pick_radius * UI_SCALE_FAC * gizmo,
                                4.0f * U.pixelsize + 3.0f);
  const Set<uint32_t> visible = visible_uids(C, win, v3d);
  PickHit hit = pick_in(region, v3d, snapshot, visible, mval, radius, true, scene->r.cfra);
  /* A frame dot gives way to a bone beside it, a click there is for the bone. */
  if (hit.kind == PickKind::Dot && hit.distance > 2.0f * U.pixelsize + 2.0f &&
      bone_near(region, snapshot, *CTX_data_main(C), mval, PICK_BONE_WINS * UI_SCALE_FAC))
  {
    return {};
  }
  return hit;
}

PickHit pick_path_segment(bContext *C,
                          ARegion *region,
                          const Snapshot &snapshot,
                          const float2 &mval)
{
  const Set<uint32_t> visible = view_visible_objects(C);
  const float reach = snapshot.settings.pick_radius * PICK_DOT_RATIO * UI_SCALE_FAC;
  PickHit result;
  float best = reach;
  for (const int pi : snapshot.paths.index_range()) {
    const PathData &path = *snapshot.paths[pi];
    if (!path.editable || !visible.contains(path.object_uid)) {
      continue;
    }
    const uint8_t have = PATH_FRAME_CACHED | PATH_FRAME_HELD;
    for (const int i : path.positions.index_range().drop_back(1)) {
      float2 a, b;
      if (!(path.flags[i] & have) || !(path.flags[i + 1] & have) ||
          !project_point(region, path.positions[i], a) ||
          !project_point(region, path.positions[i + 1], b))
      {
        continue;
      }
      const float2 segment = b - a;
      const float length_sq = math::dot(segment, segment);
      const float u = length_sq > 0.0f ?
                          std::clamp(math::dot(mval - a, segment) / length_sq, 0.0f, 1.0f) :
                          0.0f;
      const float d = math::distance(a + u * segment, mval);
      if (d >= resting_reach(path, snapshot.settings.pick_radius * UI_SCALE_FAC)) {
        continue;
      }
      const float score = d + focus_pick_penalty(snapshot, pi, CTX_wm_view3d(C));
      if (score < best) {
        best = score;
        const int point = u < 0.5f ? i : i + 1;
        const bool key = snapshot.settings.keys && (path.flags[point] & PATH_FRAME_KEY);
        result = {key ? PickKind::Key : PickKind::Dot, pi, point, 0, d, true};
      }
    }
  }
  /* As for a dot (#pick_path_point): a bone beside the line keeps its click. */
  if (result.kind == PickKind::Dot && result.distance > 2.0f * U.pixelsize + 2.0f &&
      bone_near(region, snapshot, *CTX_data_main(C), mval, PICK_BONE_WINS * UI_SCALE_FAC))
  {
    return {};
  }
  return result;
}

PickHit pick_path_target(bContext *C,
                         ARegion *region,
                         const Snapshot &snapshot,
                         const float2 &mval)
{
  const PickHit hit = pick_path_point(C, region, snapshot, mval);
  return hit.kind != PickKind::None ? hit : pick_path_segment(C, region, snapshot, mval);
}

void edit_pick_report(const ARegion *region,
                      const float2 &mval,
                      const PickHit &hit,
                      const bool blocked)
{
  GizmoPick &pick = runtime().gizmo_pick;
  pick.region = region;
  pick.mval = mval;
  pick.blocked = blocked;
  pick.hit = hit;
  pick.snapshot = snapshot_get();
}

bool pick_to_ref(const Snapshot &snapshot, const PickHit &hit, KeyRef &r_ref)
{
  if (hit.kind == PickKind::None) {
    return false;
  }
  const PathData &path = *snapshot.paths[hit.path];
  r_ref.bone = path.bone;
  r_ref.object = path.bone.empty() ?
                     path.label :
                     path.label.substr(0, path.label.size() - path.bone.size() - 1);
  r_ref.frame = path.frame_start + hit.point;
  return true;
}

void edit_refusal_note(bContext *C, const std::string &reason)
{
  Runtime &r = runtime();
  r.refusal_note = reason;
  r.refusal_area = CTX_wm_area(C);
  r.refusal_until = time_now() + 4.0;
  r.refusal_playing = ED_screen_animation_playing(CTX_wm_manager(C)) != nullptr;
  pointer_note_set(C, r.refusal_area, reason);
}

void edit_hold_set(const KeyRef &ref, const std::string &label)
{
  Runtime &r = runtime();
  /* A drag that starts has nothing to say about the one before. */
  r.refusal_until = 0.0;
  r.hold = {true, ref, label};
  r.dirty = true;
}

void edit_hold_clear()
{
  Runtime &r = runtime();
  r.hold = {};
  /* The mouse left the point long ago as far as the hover knows. */
  r.hover.picked = false;
  r.dirty = true;
}

void refresh_now(bContext *C)
{
  if (runtime().running) {
    tick(C);
  }
}

bool view_shows_motion(const View3D &v3d)
{
  return !(v3d.flag2 & V3D_HIDE_OVERLAYS) && !(v3d.overlay.flag & V3D_OVERLAY_HIDE_MOTION_PATHS);
}

bool view_edits_motion(const View3D &v3d)
{
  return view_shows_motion(v3d) && !(v3d.gizmo_flag & V3D_GIZMO_HIDE);
}

bool path_edit_available(const bContext *C)
{
  const View3D *v3d = CTX_wm_view3d(C);
  if (v3d && !view_edits_motion(*v3d)) {
    return false;
  }
  const Runtime &r = runtime();
  const Object *ob = CTX_data_active_object(C);
  const Scene *scene = CTX_data_scene(C);
  if (!scene || scene->id.session_uid != r.scene_uid) {
    return false;
  }
  const bool pose = ob && ob->mode == OB_MODE_POSE;
  if (!r.running || (ob && !pose && ob->mode != OB_MODE_OBJECT)) {
    return false;
  }
  const std::shared_ptr<const Snapshot> snapshot = snapshot_get();
  /* Paths that can't be edited count too, the refusal is part of the editing. */
  return snapshot && snapshot->settings.paths && snapshot->settings.path_edit &&
         std::any_of(snapshot->paths.begin(), snapshot->paths.end(), [&](const auto &path) {
           return path->pinned || path->bone.empty() != pose;
         });
}

std::shared_ptr<const Snapshot> snapshot_get()
{
  Runtime &r = runtime();
  std::lock_guard<std::mutex> lock(r.mutex);
  return r.snapshot;
}

std::shared_ptr<const Snapshot> snapshot_before_click()
{
  const Runtime &r = runtime();
  const double age = time_now() - r.before_click_time;
  return (r.running && age < U.dbl_click_time / 1000.0 + 0.1) ? r.before_click : nullptr;
}

void settings_changed(bContext *C, Scene &scene)
{
  wmWindowManager *wm = CTX_wm_manager(C);
  if (!wm) {
    return;
  }
  wmWindow *win = CTX_wm_window(C);
  sync_runtime(wm, (win && WM_window_get_active_scene(win) == &scene) ? win : nullptr);
  tag_view3d_areas(wm);
  /* No undo step does this for us: ask before the settings are lost, and autosave them. */
  WM_file_tag_modified();
}

std::string notices_get(const Scene &scene)
{
  const Runtime &r = runtime();
  return (r.running && r.scene_uid == scene.id.session_uid) ? r.notices : std::string();
}

std::string pointer_note_get(const Scene &scene, const ScrArea *area)
{
  const Runtime &r = runtime();
  return (r.running && r.scene_uid == scene.id.session_uid && area == r.pointer_note_area) ?
             r.pointer_note :
             std::string();
}

void register_callbacks()
{
  using CallbackFn = void (*)(Main *, PointerRNA **, int, void *);
  static const std::pair<eCbEvent, CallbackFn> events[] = {
      {BKE_CB_EVT_LOAD_PRE, on_data_end},
      {BKE_CB_EVT_EXIT_PRE, on_data_end},
      {BKE_CB_EVT_LOAD_POST, on_file_loaded},
      {BKE_CB_EVT_LOAD_POST, on_data_new},
      {BKE_CB_EVT_SAVE_PRE, on_save_pre},
      {BKE_CB_EVT_LOAD_POST_FAIL, on_data_new},
      {BKE_CB_EVT_UNDO_PRE, on_undo_pre},
      {BKE_CB_EVT_REDO_PRE, on_undo_pre},
      {BKE_CB_EVT_UNDO_POST, on_undo_post},
      {BKE_CB_EVT_REDO_POST, on_undo_post},
      {BKE_CB_EVT_FRAME_CHANGE_POST, on_scene_shown},
  };
  static bCallbackFuncStore stores[ARRAY_SIZE(events)];
  static bool registered = false;
  if (registered) {
    return;
  }
  registered = true;
  for (int i = 0; i < ARRAY_SIZE(events); i++) {
    stores[i].alloc = false;
    stores[i].func = events[i].second;
    stores[i].arg = nullptr;
    BKE_callback_add(&stores[i], events[i].first);
  }
  BKE_blender_atexit_register(release_memory, nullptr);
}

}  // namespace ed::motion_view

void ANIM_OT_bfa_motion_view_run(wmOperatorType *ot)
{
  ot->name = "Motion View";
  ot->idname = "ANIM_OT_bfa_motion_view_run";
  ot->description = "Show or hide live motion paths and onion skins in the 3D views";
  ot->exec = ed::motion_view::run_exec;
  ot->poll = ed::motion_view::run_poll;
  /* No undo step: a view setting, kept over undo (#settings_undo_pre). */
  ot->flag = 0;
}

void ANIM_OT_bfa_motion_view_bake(wmOperatorType *ot)
{
  ot->name = "Bake to Legacy Motion Paths";
  ot->idname = "ANIM_OT_bfa_motion_view_bake";
  ot->description =
      "Store the live motion paths as Blender's motion paths, over the same frames. Bake to "
      "Active "
      "Camera is followed: that path is in camera space and differs from the live one";
  ot->exec = ed::motion_view::bake_exec;
  ot->poll = ed::motion_view::bake_poll;
  ot->flag = OPTYPE_REGISTER | OPTYPE_UNDO;
}

#ifdef WITH_BFA_MOTION_VIEW_TESTS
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
#endif

}  // namespace blender
