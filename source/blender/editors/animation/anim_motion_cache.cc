/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edanimation
 *
 * BFA - Motion View: the motion cache. BFA-only, see ED_anim_motion_cache.hh for the API.
 *
 * What it is
 * ----------
 * One #Cache per subject (an armature object with the meshes it deforms, or a plain animated
 * object). It holds the pose of the subject (object matrix, and for armatures head, tail and pose
 * matrix of every bone) and optionally the evaluated shape of the meshes, at many frames. Motion
 * paths, handles and ghosts read these frames. A path is one bone point over many frames.
 *
 * How it maps to Blender's motion path code (`anim_motion_paths.cc`)
 * ------------------------------------------------------------------
 * Motion paths build a minimal depsgraph from the targets (#DEG_graph_new,
 * #DEG_graph_build_from_ids), evaluate it frame by frame with #DEG_evaluate_on_framechange and
 * free it again. This module does the same evaluation, with the same calls, but keeps the graph
 * alive between fills and fills a set of frames on demand. Motion paths find the range to
 * recalculate by evaluating outward until the result is stable. Here the animation key edits give
 * it exactly.
 *
 * Ownership and lifetime (the invariants)
 * ---------------------------------------
 * - The cache owns up to two private depsgraphs ("slots"): slot 0 holds the subject only (poses,
 *   cheap), slot 1 holds the subject and the meshes it deforms (poses and meshes). They are built
 *   the first time a fill needs them and kept alive. The user's graph is never touched: the scene
 *   frame is never changed, nothing is added to Main, no handler fires, no redraw is requested.
 * - Readers hold a #Handle (an id that is never reused), not a pointer. Every public call looks
 *   the cache up again; a freed cache answers with an empty result. Frames are immutable shared
 *   blocks, so a reader's copy stays valid when the cache drops or replaces the frame.
 * - The graphs are freed by exactly these events: free_cache(), free_all(), file load, new file,
 *   exit, a memfile undo or redo step (it replaces Main: a hook in memfile_undo.cc calls
 *   free_all() before the step is decoded), and lazily when the subject, the scene or the view
 *   layer is found to be gone. Edit-mode steps (EDIT_ARMATURE and the other mode specific undo
 *   types) keep Main and arrive as normal update tags. Pose mode has no undo type of its own: its
 *   steps are memfile steps and free everything, like object mode steps.
 * - No dangling IDs. The cache stores session uids and looks IDs up again at the start of every
 *   public call (#resolve). An original ID pointer held by a depsgraph is never dereferenced
 *   unless the lookup by session uid proved the ID is still in Main. The depsgraph's own evaluated
 *   copies (owned by the graph, valid until the graph is freed) are used for everything else.
 * - Everything runs on the main thread. Nothing here is thread safe.
 * - Nothing is saved. There is no DNA and no RNA property.
 *
 * What is never touched, and what is never evaluated
 * --------------------------------------------------
 * - User's scene frame, user's depsgraph, undo stack, bpy.data, point caches, simulation state.
 * - A graph is evaluated only when it holds no object with simulation state and no object that
 *   reads the user's scene frame, see anim_motion_cache_exclude.cc. Meshes that would bring one in
 *   are left out; if the pose depends on one the subject is not cacheable. An unevaluated graph of
 *   such a subject is kept, so the edit that removes the reason is noticed (relations tag).
 * - The graph is never made active (#DEG_make_active), so animation is never flushed to
 *   originals.
 *
 * Invalidation (the important part)
 * ---------------------------------
 * Hook used: the update tags of the depsgraph itself. A private graph is registered in Main like
 * any other, so every #DEG_id_tag_update of the user (key edit, pose edit, transform, modifier
 * change, relations change) reaches it as a recalc flag on the graph's evaluated copy of the ID
 * (`id_cow->recalc`, see graph_id_tag_update()). The flags stay until the graph's owner clears
 * them. This module clears them after every evaluation of its own (#DEG_ids_clear_recalc). So at
 * the start of sync() the flags show exactly what the user tagged since the last evaluation. Why
 * this and not the animation system's notifiers: window-manager notifiers are only sent to editors
 * and carry no ID; the tags are what the evaluation itself depends on, they are sent from every
 * edit path including Python, and they need no change in the f-curve editing code.
 *
 * A tag does not say which channel or frame changed. Rule, in order:
 * 1. Tags are analyzed first, with the graph as it was (before a rebuild).
 * 2. An Action was tagged: its keys are compared with the graph's evaluated copy of the action,
 *    which still holds the keys of the last evaluation (see #diff_actions). Changed keys give
 *    spans from the key before to the key after (old and new curve), so only frames in these
 *    spans are dropped. Changed extrapolation, modifier settings, curve added or removed, a key
 *    edit on a curve that has modifiers, or any NLA on an animated ID in the graph: all frames.
 *    Both slot graphs are compared and the spans are merged: each graph's copy holds the keys of
 *    ITS last evaluation, and frames evaluated by it are valid against exactly those.
 * 3. The subject object or its armature data was tagged: the evaluation inputs of the subject are
 *    hashed (anim_motion_cache_inputs.cc) and compared with the hash taken at the last sync.
 * Equal: the tag (bone selection, mode switch, hide, material edit) invalidates nothing.
 * Different: all frames. Keyed channels are not part of the hash (see that file for the rule).
 * 4. Any other ID in the graph with a relevant recalc flag (object moved, parent, constraint
 *    target, driver source, modifier edited): all frames. If the ID is something the subject's
 *    pose does not depend on (a mesh or a shrinkwrap target), only the meshes of all frames are
 *    dropped. All ID types count but a short deny list of UI and shading types; the scene counts
 *    only when a driver reads it.
 * 5. An ID tagged for animation only, with no action change to explain it (NLA strip, driver edit,
 *    action switched): all frames.
 * 6. Relations changed (#DEG_relations_need_update), a target mesh is gone, its visibility
 *    changed or it became or stopped being excluded: the graphs are rebuilt in place. A signature
 *    of the IDs and the links between them that the graph holds is compared before and after
 *    (#compute_signature). Equal: frames are kept (adding or deleting an unrelated object does
 *    nothing). Different poses signature: all frames. Only the mesh signature different (a new
 *    skinned mesh, a ghost target hidden): the meshes of all frames. The decisions of 2 to 5 are
 *    applied on top. A graph that was evaluated before keeps its evaluated copies through the
 *    rebuild and stays readable by the next sync.
 * Actions: a key span is a span of scene frames only for an action assigned directly to an ID of
 * the graph and not also used by an Action constraint or an NLA strip; any other action edit
 * drops all frames.
 * Known limits: a change the tags do not carry is not seen (a Python `ob["prop"] = x` without
 * update). A relations tag that changes only the links between IDs already in the graph and tags
 * none of them is not seen (all known edit paths tag the owner as well).
 *
 * Drivers and time: a driver that reads its own `frame` variable is exact. A driver that reads the
 * scene's frame through a scene property is exact thanks to the second evaluation in
 * evaluate_slot(). Code that reads the time of the INPUT scene (the user's frame) instead of the
 * graph's cannot be served and is excluded (anim_motion_cache_exclude.cc). Time remapping is
 * checked by value in sync().
 *
 * Reading, revisions, budgets
 * ---------------------------
 * - Every store or invalidation bumps #Cache::revision and is logged (bounded), so a reader asks
 *   what changed since the revision it knows. Each stored block has a version.
 * - Mesh frames are limited by a byte budget; eviction takes frames that left the wanted set
 * first, then by distance from the center frame, and a frame that ranks below everything cached is
 *   refused instead of evicting nearer ones. The budget counts the positions only: triangles and
 *   weights (#MeshTopology, shared between frames) are not in it, see Stats::topology_bytes; with
 *   a topology that changes every frame they can be larger than the positions.
 * - Budgeted fills use the stored time estimate; see #fill() for the progress rule.
 */

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <memory>
#include <string>

#include "MEM_guardedalloc.h"

#include "BLI_array.hh"
#include "BLI_listbase.hh"
#include "BLI_map.hh"
#include "BLI_math_base.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_vector.hh"
#include "BLI_math_vector_types.hh"
#include "BLI_set.hh"
#include "BLI_string.hh"
#include "BLI_task.hh"
#include "BLI_time.hh"
#include "BLI_vector.hh"

#include "DNA_action_types.h"
#include "DNA_anim_types.h"
#include "DNA_armature_types.h"
#include "DNA_constraint_types.h"
#include "DNA_curve_types.h"
#include "DNA_layer_types.h"
#include "DNA_mesh_types.h"
#include "DNA_meshdata_types.h"
#include "DNA_modifier_types.h"
#include "DNA_object_types.h"
#include "DNA_scene_types.h"
#include "DNA_windowmanager_types.h"

#include "BKE_anim_data.hh"
#include "BKE_attribute.hh"
#include "BKE_blender.hh"
#include "BKE_callbacks.hh"
#include "BKE_deform.hh"
#include "BKE_fcurve.hh"
#include "BKE_global.hh"
#include "BKE_layer.hh"
#include "BKE_lib_id.hh"
#include "BKE_lib_query.hh"
#include "BKE_main.hh"
#include "BKE_mesh.hh"
#include "BKE_mesh_wrapper.hh"
#include "BKE_object.hh"
#include "BKE_scene.hh"
#include "BKE_wm_runtime.hh"

#include "ANIM_action.hh"
#include "ANIM_action_iterators.hh"

#include "DEG_depsgraph.hh"
#include "DEG_depsgraph_build.hh"
#include "DEG_depsgraph_query.hh"

#include "ED_anim_motion_cache.hh"

#include "WM_api.hh"

#include "anim_motion_cache_intern.hh"

namespace blender::ed::motion_cache {

/* -------------------------------------------------------------------- */
/** \name Data
 * \{ */

constexpr double INF = 1e30;
/** The change log keeps this many entries; older revisions answer "everything changed". */
constexpr int LOG_MAX = 256;
/** A call that filled nothing only because of the time estimate counts as starved; after this
 * many in a row the next call evaluates one frame anyway. Fewer for a frame only a little over the
 * budget, see fill_cache(). */
constexpr int STARVED_BEFORE_FORCE = 3;

struct Interval {
  double a, b;
};

/** A mesh that depends on the subject, visible or not (so a visibility change is noticed). */
struct Candidate {
  uint uid = 0;
  bool visible = false;
  /** The object's own exclusion reason at collection time (-1: none). */
  int excluded_reason = -1;
};

struct MeshTarget {
  uint uid = 0;
  std::string name;
  /** Only valid right after a lookup in resolve(), never used by the graph code. */
  Object *ob = nullptr;
  /** Topologies seen on this target. Weak: a topology lives while a stored frame uses it. */
  Map<uint64_t, std::weak_ptr<const MeshTopology>> topo_by_key;
  Map<uint32_t, std::weak_ptr<const MeshTopology>> topo_by_id;
  /** The last one used, kept alive so a constant topology is never rebuilt. */
  TopologyPtr last;
  uint64_t last_key = 0;
};

/** A private graph and what was put in it. */
struct Slot {
  Depsgraph *graph = nullptr;
  bool with_meshes = false;
  int64_t builds = 0;
  int64_t rebuilds = 0;
  bool never_evaluated = true;
  double build_ms = 0.0;
  /** Why this graph must not be evaluated (empty: it may). Set by #inspect_slot. */
  Vector<Exclusion> blocked;
  /** The graph needs a build without scene cameras but a job ran: build again when idle. */
  bool camera_hide_pending = false;
};

/** The IDs and links the graph holds, see compute_signature(). */
struct Signature {
  uint64_t poses = 0;
  uint64_t all = 0;
  bool valid = false;
};

/** A frame as stored: two independent immutable blocks. */
struct FrameSlot {
  PosePtr poses;
  MeshPtr meshes;
};

struct LogEntry {
  uint64_t revision = 0;
  int a = 0, b = 0;
  bool all = false;
  bool layout = false;
};

struct Cache {
  uint64_t handle_id = 0;
  Main *bmain = nullptr;
  Scene *scene = nullptr;
  uint scene_uid = 0;
  ViewLayer *view_layer = nullptr;
  std::string view_layer_name;
  Object *subject = nullptr;
  uint subject_uid = 0;
  std::string subject_name;
  bool subject_is_armature = false;

  Slot slots[2];
  Vector<MeshTarget> targets;
  Vector<Candidate> candidates;
  bool targets_collected = false;
  /** Session uids of the subject and of every object that depends on it, of any type. */
  Vector<uint32_t> part_uids;
  /** Meshes left out of #targets and why. */
  Vector<Exclusion> excluded;
  Vector<std::string> bone_names;

  Map<int, FrameSlot> frames;
  int range_start = 1;
  int range_end = 250;
  int center = 1;
  bool has_wanted_meshes = false;
  bool wanted_neighbors = false;
  Vector<int> wanted_meshes;
  /** #set_mesh_normals. */
  bool mesh_normals = true;
  int mesh_subdiv_cap = -1;
  int64_t mesh_budget = 0;
  bool capture_weights = false;
  /** Set when the byte budget refused a mesh frame; cleared when the situation can change. */
  bool mesh_full = false;
  int64_t mesh_frame_bytes_est = 0;

  int64_t pose_bytes = 0;
  int64_t mesh_bytes = 0;

  uint64_t revision = 1;
  uint64_t log_floor = 0; /* Revisions up to this one are no longer in the log. */
  Vector<LogEntry> log;
  uint64_t version_counter = 0;
  uint32_t next_topology_id = 1;

  /** Evaluation inputs of the subject (hash and keyed channels), taken at build and each sync. */
  EvalInputs inputs;
  /** Animation data signatures (drivers, NLA, action assignment) of every ID in the graphs. */
  Map<uintptr_t, Vector<double>> adt_sigs;
  bool graph_has_nla = false;
  /* Actions (original addresses, keys only) assigned directly to an ID of the graph,
   * whose key times are scene frames, and actions the graph also evaluates in another time
   * (Action constraint, NLA strip). Only the first kind may invalidate by frame span. */
  Set<uintptr_t> scene_time_actions;
  Set<uintptr_t> other_time_actions;
  /** IDs (original addresses, keys only) a driver in the graphs reads: they count whatever their
   * type, a driver can turn a collection property or a speaker volume into a pose. */
  Set<uintptr_t> driver_sources;
  Signature sig;
  Vector<std::pair<short, uint>> closure_ids; /* Type and session uid of the IDs in sig. */
  /** scene->r.framelen (time remapping) the frames were evaluated with (-1: none yet). */
  float framelen_seen = -1.0f;
  /** Frame rate the frames were evaluated with, see sync_cache(). */
  float fps_seen = -1.0f;

  int starved_calls[2] = {0, 0};
  /* The first frame evaluated after a (re)build includes the first evaluation of the graph, which
   * is several times the cost of a normal frame: it must not seed the time estimate. */
  bool first_eval_pending[2] = {true, true};

  /** Counters for tests. */
  int64_t sync_count = 0;
  int64_t invalidations_all = 0;
  int64_t invalidations_ranged = 0;
  int64_t invalidations_meshes = 0;
  int64_t cap_reapplied = 0;
  int64_t scene_frame_reevals = 0;
  double inspect_ms = 0.0;
  int64_t inspections = 0;
  int64_t inputs_compares = 0, inputs_unchanged = 0, inputs_changed = 0;
  int64_t rebuilds_kept = 0, rebuilds_dropped = 0;
  int64_t topologies_created = 0;
  double weight_capture_ms = 0.0;
  int64_t weight_captures = 0;
  double ema_frame_ms[2] = {0.0, 0.0};
};

static Vector<std::unique_ptr<Cache>> &registry()
{
  static Vector<std::unique_ptr<Cache>> g_caches;
  return g_caches;
}

static uint64_t g_next_handle_id = 1;

static Cache *lookup(const Handle handle)
{
  if (handle.is_null()) {
    return nullptr;
  }
  for (std::unique_ptr<Cache> &c : registry()) {
    if (c->handle_id == handle.id) {
      return c.get();
    }
  }
  return nullptr;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Small helpers
 * \{ */

static double now_ms()
{
  return BLI_time_now_seconds() * 1e3;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Animation comparison (used only after a tag says an action changed)
 * \{ */

/* The whole value-changing state of an F-curve that is not a key: modifier settings (a Noise
 * strength or a Stepped step changes frames) and the flags that change evaluation besides mute.
 * Modifier UI flags (expanded, active) are left out. */
static uint64_t fcurve_other_hash(const FCurve &fcu)
{
  uint64_t h = 14695981039346656037ull;
  h = hash_value(h, int(fcu.extend));
  h = hash_value(h, int(fcu.auto_smoothing));
  h = hash_value(h,
                 int(fcu.flag & (FCURVE_MUTED | FCURVE_MOD_OFF | FCURVE_INT_VALUES |
                                 FCURVE_DISCRETE_VALUES)));
  if (fcu.fpt) {
    h = hash_value(h, int(fcu.totvert));
    h = hash_bytes(h, fcu.fpt, sizeof(FPoint) * fcu.totvert);
  }
  for (const FModifier &fcm : fcu.modifiers) {
    h = hash_value(h, int(fcm.type));
    h = hash_value(h,
                   int(fcm.flag & (FMODIFIER_FLAG_DISABLED | FMODIFIER_FLAG_MUTED |
                                   FMODIFIER_FLAG_RANGERESTRICT | FMODIFIER_FLAG_USEINFLUENCE)));
    h = hash_value(h, fcm.influence);
    h = hash_value(h, fcm.sfra);
    h = hash_value(h, fcm.efra);
    h = hash_value(h, fcm.blendin);
    h = hash_value(h, fcm.blendout);
    const FModifierTypeInfo *fmi = fmodifier_get_typeinfo(&fcm);
    if (fcm.data && fmi && fmi->size > 0) {
      h = hash_bytes(h, fcm.data, size_t(fmi->size));
    }
    if (fcm.type == FMODIFIER_TYPE_GENERATOR && fcm.data) {
      const FMod_Generator *gen = static_cast<const FMod_Generator *>(fcm.data);
      if (gen->coefficients) {
        h = hash_bytes(h, gen->coefficients, sizeof(float) * gen->arraysize);
      }
    }
    else if (fcm.type == FMODIFIER_TYPE_ENVELOPE && fcm.data) {
      const FMod_Envelope *env = static_cast<const FMod_Envelope *>(fcm.data);
      if (env->data) {
        h = hash_bytes(h, env->data, sizeof(FCM_EnvelopeData) * size_t(env->totvert));
      }
    }
  }
  return h;
}

/** The value-relevant part of a key: all three vectors, interpolation, handle types, easing. */
static bool bezt_same(const BezTriple &a, const BezTriple &b)
{
  return memcmp(a.vec, b.vec, sizeof(a.vec)) == 0 && a.ipo == b.ipo && a.h1 == b.h1 &&
         a.h2 == b.h2 && a.easing == b.easing && a.back == b.back && a.amplitude == b.amplitude &&
         a.period == b.period;
}

static uint64_t bezt_hash(uint64_t h, const BezTriple &b)
{
  h = hash_bytes(h, b.vec, sizeof(b.vec));
  h = hash_value(h, int(b.ipo));
  h = hash_value(h, int(b.h1));
  h = hash_value(h, int(b.h2));
  h = hash_value(h, int(b.easing));
  h = hash_value(h, b.back);
  h = hash_value(h, b.amplitude);
  return hash_value(h, b.period);
}

static void collect_fcurves(bAction &action, Vector<const FCurve *> &r_curves)
{
  animrig::foreach_fcurve_in_action(action.wrap(), [&](FCurve &fcu) { r_curves.append(&fcu); });
}

/**
 * Compare the original action with the graph's evaluated copy of it. The copy holds the keys of
 * the graph's last evaluation, because a graph updates its copy only when it evaluates and this
 * module evaluates only after sync() (so no key snapshot is needed).
 * \a r_all is set for changes that cannot be given as a frame span. Otherwise \a r_spans holds the
 * time spans (scene frames, +-INF for open ends) that changed. Handles are part of a key record,
 * so auto handles that moved because a neighbor moved make the neighbor a changed key too and
 * the span grows by itself.
 */
static void diff_actions(bAction &old_action,
                         bAction &new_action,
                         Vector<Interval> &r_spans,
                         bool &r_all,
                         bool &r_any_change,
                         std::string &r_why)
{
  Vector<const FCurve *> oc, nc;
  collect_fcurves(old_action, oc);
  collect_fcurves(new_action, nc);
  if (oc.size() != nc.size()) {
    r_all = true;
    r_any_change = true;
    r_why = "curve_added_or_removed";
    return;
  }
  for (const int64_t ci : nc.index_range()) {
    const FCurve &o = *oc[ci];
    const FCurve &n = *nc[ci];
    if (o.array_index != n.array_index || o.rna_path() != n.rna_path()) {
      r_all = true;
      r_any_change = true;
      r_why = "curve_renamed:" + std::string(n.rna_path().c_str());
      return;
    }
    if (fcurve_other_hash(o) != fcurve_other_hash(n)) {
      r_all = true;
      r_any_change = true;
      r_why = "curve_settings:" + std::string(n.rna_path().c_str());
      return;
    }
    const int64_t on = o.bezt ? o.totvert : 0;
    const int64_t nn = n.bezt ? n.totvert : 0;
    if (on == nn && (on == 0 || memcmp(o.bezt, n.bezt, sizeof(BezTriple) * size_t(on)) == 0)) {
      continue; /* Fast path: bit identical. */
    }
    const Span<BezTriple> ok(o.bezt, on);
    const Span<BezTriple> nk(n.bezt, nn);
    /* Selection flags are not part of the value: a changed byte may still be the same key. */
    const bool has_modifiers = !BLI_listbase_is_empty(&o.modifiers) ||
                               !BLI_listbase_is_empty(&n.modifiers);
    bool any = (on != nn);
    if (!any) {
      for (const int64_t i : ok.index_range()) {
        if (!bezt_same(ok[i], nk[i])) {
          any = true;
          break;
        }
      }
    }
    if (!any) {
      continue;
    }
    r_any_change = true;
    /* With modifiers a key is not local in time (a Cycles modifier repeats the edit in every
     * cycle), so a span would leave stale frames. */
    if (has_modifiers) {
      r_all = true;
      r_why = "keys_on_curve_with_modifiers:" + std::string(n.rna_path().c_str());
      return;
    }
    auto key_x = [](const Span<BezTriple> k, const int64_t i) { return double(k[i].vec[1][0]); };
    auto add_span = [&](const Span<BezTriple> k, const int64_t count, const int64_t i) {
      Interval iv;
      iv.a = i > 0 ? key_x(k, i - 1) : -INF;
      iv.b = i + 1 < count ? key_x(k, i + 1) : INF;
      /* Linear extrapolation from an end key with linear interpolation takes its slope from the
       * neighbor key (see fcurve_eval_keyframes_extrapolate()): the neighbor reaches past the
       * end. */
      if (n.extend == FCURVE_EXTRAPOLATE_LINEAR) {
        if (i == 1 && k[0].ipo == BEZT_IPO_LIN) {
          iv.a = -INF;
        }
        if (i == count - 2 && k[count - 1].ipo == BEZT_IPO_LIN) {
          iv.b = INF;
        }
      }
      r_spans.append(iv);
    };
    int64_t i = 0, j = 0;
    while (i < on || j < nn) {
      if (i < on && j < nn && bezt_same(ok[i], nk[j])) {
        i++;
        j++;
        continue;
      }
      if (j >= nn || (i < on && key_x(ok, i) < key_x(nk, j))) {
        add_span(ok, on, i);
        i++;
      }
      else if (i >= on || key_x(nk, j) < key_x(ok, i)) {
        add_span(nk, nn, j);
        j++;
      }
      else {
        add_span(ok, on, i);
        add_span(nk, nn, j);
        i++;
        j++;
      }
    }
  }
}

/** A signature of the animation data of an ID that is not in its action's keys. */
static Vector<double> adt_signature(const ID *id, bool &r_has_nla)
{
  Vector<double> sig;
  const AnimData *adt = BKE_animdata_from_id(id);
  if (!adt) {
    return sig;
  }
  sig.append(adt->action ? double(adt->action->id.session_uid) : 0.0);
  sig.append(double(adt->slot_handle));
  sig.append(double(adt->flag));
  sig.append(double(adt->act_blendmode));
  sig.append(double(adt->act_extendmode));
  sig.append(double(adt->act_influence));
  sig.append(double(BLI_listbase_count(&adt->drivers)));
  /* The content of the drivers, not only their count. A driver curve edit tags the owner for
   * animation only; with a key edit in the same sync it would otherwise count as explained by the
   * action change. */
  for (const FCurve &fcu : adt->drivers) {
    uint64_t h = fcurve_other_hash(fcu);
    if (fcu.bezt) {
      for (int i = 0; i < int(fcu.totvert); i++) {
        h = bezt_hash(h, fcu.bezt[i]);
      }
    }
    const StringRefNull path = fcu.rna_path();
    h = hash_bytes(h, path.data(), size_t(path.size()));
    h = hash_value(h, fcu.array_index);
    if (const ChannelDriver *driver = fcu.driver) {
      h = hash_value(h, int(driver->type));
      h = hash_value(h, int(driver->flag & DRIVER_FLAG_USE_SELF));
      h = hash_bytes(h, driver->expression, strlen(driver->expression));
      for (const DriverVar &dvar : driver->variables) {
        h = hash_value(h, int(dvar.type));
        h = hash_value(h, int(dvar.num_targets));
        for (int t = 0; t < int(dvar.num_targets); t++) {
          const DriverTarget &dtar = dvar.targets[t];
          h = hash_value(h, uintptr_t(dtar.id));
          if (dtar.rna_path) {
            h = hash_bytes(h, dtar.rna_path, strlen(dtar.rna_path));
          }
          h = hash_bytes(h, dtar.pchan_name, strlen(dtar.pchan_name));
          h = hash_value(h, int(dtar.transChan));
          h = hash_value(h, int(dtar.rotation_mode));
          h = hash_value(h, int(dtar.flag));
          h = hash_value(h, int(dtar.options));
          h = hash_value(h, int(dtar.context_property));
        }
      }
    }
    sig.append(double(uint32_t(h)));
    sig.append(double(uint32_t(h >> 32)));
  }
  /* The strips inside meta strips too: muting one changes the pose. */
  auto strips_sig = [&](const auto &self, const ListBaseT<NlaStrip> &strips) -> void {
    for (const NlaStrip &strip : strips) {
      sig.append(strip.act ? double(strip.act->id.session_uid) : 0.0);
      sig.append(double(strip.action_slot_handle));
      sig.append(double(strip.influence));
      sig.append(double(strip.start));
      sig.append(double(strip.end));
      sig.append(double(strip.actstart));
      sig.append(double(strip.actend));
      sig.append(double(strip.repeat));
      sig.append(double(strip.scale));
      sig.append(double(strip.blendin));
      sig.append(double(strip.blendout));
      sig.append(double(strip.blendmode));
      sig.append(double(strip.extendmode));
      sig.append(double(strip.flag & ~(NLASTRIP_FLAG_SELECT | NLASTRIP_FLAG_ACTIVE)));
      self(self, strip.strips);
    }
  };
  for (const NlaTrack &track : adt->nla_tracks) {
    r_has_nla = true;
    sig.append(double(track.flag));
    strips_sig(strips_sig, track.strips);
  }
  return sig;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Lookup and validation
 * \{ */

/**
 * Check that everything the cache points to is still in Main and refresh the raw pointers from
 * the session uids. False means the cache is dead and must be freed. This is the only place that
 * turns a uid into a pointer; every public call starts with it.
 */
static bool resolve(Cache &c)
{
  Scene *scene = reinterpret_cast<Scene *>(
      BKE_libblock_find_session_uid(c.bmain, ID_SCE, c.scene_uid));
  if (!scene || scene != c.scene) {
    return false;
  }
  ViewLayer *view_layer = BKE_view_layer_find(scene, c.view_layer_name.c_str());
  if (!view_layer || view_layer != c.view_layer) {
    return false;
  }
  Object *ob = reinterpret_cast<Object *>(
      BKE_libblock_find_session_uid(c.bmain, ID_OB, c.subject_uid));
  if (!ob || ob != c.subject) {
    return false;
  }
  for (MeshTarget &t : c.targets) {
    t.ob = reinterpret_cast<Object *>(BKE_libblock_find_session_uid(c.bmain, ID_OB, t.uid));
  }
  return true;
}

static void free_graphs(Cache &c)
{
  for (Slot &s : c.slots) {
    if (s.graph) {
      DEG_graph_free(s.graph);
      s.graph = nullptr;
    }
    s.never_evaluated = true;
    s.blocked.clear();
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Frame store, revisions, accounting
 * \{ */

static int64_t pose_block_bytes(const PoseFrame &p)
{
  return int64_t(sizeof(PoseFrame)) + int64_t(p.pose_mats.size() * sizeof(float4x4)) +
         int64_t((p.heads.size() + p.tails.size()) * sizeof(float3));
}

/** Record a change for readers: one revision per call. */
static void log_change(Cache &c, const int a, const int b, const bool all, const bool layout)
{
  c.revision++;
  LogEntry e;
  e.revision = c.revision;
  e.a = a;
  e.b = b;
  e.all = all;
  e.layout = layout;
  c.log.append(e);
  if (c.log.size() > LOG_MAX) {
    c.log_floor = c.log[0].revision;
    c.log.remove(0);
  }
}

static void drop_slot_meshes(Cache &c, FrameSlot &fs)
{
  if (fs.meshes) {
    c.mesh_bytes -= int64_t(fs.meshes->bytes);
    fs.meshes.reset();
  }
}

static void drop_slot_all(Cache &c, FrameSlot &fs)
{
  drop_slot_meshes(c, fs);
  if (fs.poses) {
    c.pose_bytes -= pose_block_bytes(*fs.poses);
    fs.poses.reset();
  }
}

/* The deform weights stored in a topology are not part of its key (positions and faces are).
 * Every edit that can change them (weight paint, vertex groups, a new bone or another bone order)
 * tags the mesh or the armature and drops all meshes or all frames, so the registries are reset
 * there and the next frame captures the weights again. A per frame hash of the weights would cost
 * too much (+16 ms per mesh frame on a heavy character). Limit: weights that change from frame to
 * frame through modifiers are taken from the first frame of a topology. */
static void reset_weight_topologies(Cache &c)
{
  if (!c.capture_weights) {
    return;
  }
  for (MeshTarget &t : c.targets) {
    t.topo_by_key.clear();
    t.topo_by_id.clear();
    t.last.reset();
  }
}

/**
 * Forget how large a mesh frame is, the next one built tells again. Needed when all meshes are
 * dropped, as the meshes can be lighter now (a lower Subdivision, a modifier removed): a frame
 * that was too large for the budget keeps every later one from being built, so the old size
 * would never be corrected and the onion skins would stay away.
 *
 * Not for a range of frames (#drop_range): that is a key edit, which changes no mesh size, and a
 * mesh over the budget must not be built again with every step of a drag.
 */
static void forget_mesh_size(Cache &c)
{
  c.mesh_frame_bytes_est = 0;
}

static void clear_frames(Cache &c, const bool layout)
{
  reset_weight_topologies(c);
  forget_mesh_size(c);
  if (c.frames.is_empty() && !layout) {
    return;
  }
  for (FrameSlot &fs : c.frames.values()) {
    drop_slot_all(c, fs);
  }
  c.frames.clear();
  c.mesh_full = false;
  log_change(c, INT32_MIN, INT32_MAX, true, layout);
}

static void drop_all_meshes(Cache &c)
{
  reset_weight_topologies(c);
  forget_mesh_size(c);
  bool any = false;
  for (FrameSlot &fs : c.frames.values()) {
    if (fs.meshes) {
      drop_slot_meshes(c, fs);
      any = true;
    }
  }
  c.mesh_full = false;
  if (any) {
    log_change(c, INT32_MIN, INT32_MAX, false, false);
  }
}

/** Drop frames in [start, end] (inclusive). Returns the number of frames touched. */
static int drop_range(Cache &c, const int start, const int end, const bool meshes_only)
{
  int n = 0;
  Vector<int> remove;
  for (auto item : c.frames.items()) {
    const int f = item.key;
    if (f < start || f > end) {
      continue;
    }
    if (meshes_only) {
      if (item.value.meshes) {
        drop_slot_meshes(c, item.value);
        n++;
      }
    }
    else {
      drop_slot_all(c, item.value);
      remove.append(f);
      n++;
    }
  }
  for (const int f : remove) {
    c.frames.remove(f);
  }
  if (n > 0) {
    c.mesh_full = false;
    log_change(c, start, end, false, false);
  }
  return n;
}

static bool pose_ready(const Cache &c, const int frame)
{
  const FrameSlot *fs = c.frames.lookup_ptr(frame);
  return fs && fs->poses;
}

static bool frame_has(const Cache &c, const Level level, const int frame)
{
  const FrameSlot *fs = c.frames.lookup_ptr(frame);
  if (!fs || !fs->poses) {
    return false;
  }
  if (level == Level::PosesAndMeshes) {
    return fs->meshes && fs->meshes->subdiv_cap == c.mesh_subdiv_cap;
  }
  return true;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Graph build
 * \{ */

/** Objects that use any of \a roots, transitively (one pass over Main, then a walk). */
static void find_dependent_objects(Main *bmain, Object *root, Vector<Object *> &r_deps)
{
  Map<const ID *, Vector<Object *>> users;
  for (Object &ob : bmain->objects) {
    BKE_library_foreach_ID_link(
        bmain,
        &ob.id,
        [&](LibraryIDLinkCallbackData *cb_data) -> int {
          ID *id = *cb_data->id_pointer;
          if (id && GS(id->name) == ID_OB && id != &ob.id) {
            users.lookup_or_add_default(id).append(&ob);
          }
          return IDWALK_RET_NOP;
        },
        nullptr,
        IDWALK_READONLY);
  }
  Set<const ID *> seen;
  Vector<const ID *> stack;
  seen.add(&root->id);
  stack.append(&root->id);
  while (!stack.is_empty()) {
    const ID *id = stack.pop_last();
    const Vector<Object *> *list = users.lookup_ptr(id);
    if (!list) {
      continue;
    }
    for (Object *ob : *list) {
      if (seen.add(&ob->id)) {
        r_deps.append(ob);
        stack.append(&ob->id);
      }
    }
  }
}

static void collect_targets(Cache &c)
{
  /* The topology registries survive a re-collection (a kept rebuild must not lose them). */
  Vector<MeshTarget> old = std::move(c.targets);
  c.targets = Vector<MeshTarget>();
  c.candidates.clear();
  c.excluded.clear();
  Vector<Object *> deps;
  BKE_view_layer_synced_ensure(*c.bmain, c.scene, c.view_layer); /* For the base lookups below. */
  if (c.subject->type == OB_MESH) {
    deps.append(c.subject);
  }
  find_dependent_objects(c.bmain, c.subject, deps);
  c.part_uids = {c.subject->id.session_uid};
  for (const Object *ob : deps) {
    c.part_uids.append_non_duplicates(ob->id.session_uid);
  }
  for (Object *ob : deps) {
    if (ob->type != OB_MESH) {
      continue;
    }
    const Base *base = BKE_view_layer_base_find(c.view_layer, ob);
    const bool visible = base && (base->flag & BASE_ENABLED_AND_VISIBLE_IN_DEFAULT_VIEWPORT);
    ExclusionReason reason;
    const bool excluded = object_exclusion_reason(*c.scene, *ob, reason);
    c.candidates.append({ob->id.session_uid, visible, excluded ? int(reason) : -1});
    if (!visible) {
      continue; /* Only visible meshes are ghost targets. */
    }
    if (excluded) {
      c.excluded.append({ob->id.name + 2, ob->id.name + 2, reason});
      continue;
    }
    MeshTarget t;
    t.uid = ob->id.session_uid;
    t.name = ob->id.name + 2;
    t.ob = ob;
    for (MeshTarget &o : old) {
      if (o.uid == t.uid) {
        t.topo_by_key = std::move(o.topo_by_key);
        t.topo_by_id = std::move(o.topo_by_id);
        t.last = std::move(o.last);
        t.last_key = o.last_key;
        break;
      }
    }
    c.targets.append(std::move(t));
  }
  std::sort(c.targets.begin(), c.targets.end(), [](const MeshTarget &a, const MeshTarget &b) {
    return a.name < b.name;
  });
  c.targets_collected = true;
}

/* A deny list, not an allow list: textures, cache files, movie clips, fonts and types added later
 * can all move a vertex. Left out are UI, shading, sound and collection types: an edit of one of
 * these moves nothing by itself. A driver can still turn any of them into a pose, so an ID a
 * driver reads counts whatever its type (#Cache::driver_sources). The scene is handled in sync()
 * (only when a driver reads it). */
static bool id_type_matters(const short type)
{
  return !ELEM(type,
               ID_WM,
               ID_SCR,
               ID_WS,
               ID_BR,
               ID_PAL,
               ID_PC,
               ID_LS,
               ID_SO,
               ID_SPK,
               ID_LA,
               ID_LP,
               ID_WO,
               ID_MA,
               ID_IM,
               ID_GR, /* Membership edits (an object added to the scene collection) move
                         nothing; hiding is checked by value through the base flags. */
               ID_GD_LEGACY);
}

static bool is_link_type(const short type)
{
  /* The scene and collections hold links to everything in them: leaving them out keeps unrelated
   * object adds and collection edits from changing the signature. */
  return !ELEM(type, ID_SCE, ID_GR, ID_WM, ID_SCR, ID_WS);
}

/**
 * A signature of the dependency closure the graphs hold: the IDs the subject (poses) and the
 * subject plus its mesh targets (all) depend on, and the links between those IDs. Taken from the
 * graph that has the most (slot 1 if it exists). Two signatures that are equal mean a rebuild
 * produced the same graph content.
 */
static Signature compute_signature(Cache &c, Vector<std::pair<short, uint>> *r_ids)
{
  Signature sig;
  Depsgraph *graph = c.slots[1].graph ? c.slots[1].graph : c.slots[0].graph;
  if (!graph) {
    return sig;
  }
  auto hash_set = [&](const Set<const ID *> &set, Vector<std::pair<short, uint>> *ids) {
    Vector<uint64_t> items;
    for (const ID *id : set) {
      const short type = GS(id->name);
      items.append(hash_value(hash_value(14695981039346656037ull, type), id->session_uid));
      if (ids) {
        ids->append({type, id->session_uid});
      }
      if (!is_link_type(type)) {
        continue;
      }
      BKE_library_foreach_ID_link(
          c.bmain,
          const_cast<ID *>(id),
          [&](LibraryIDLinkCallbackData *cb_data) -> int {
            const ID *to = *cb_data->id_pointer;
            if (to && set.contains(to)) {
              uint64_t h = hash_value(14695981039346656037ull, id->session_uid);
              h = hash_value(h, to->session_uid);
              items.append(h ^ 0x9e3779b97f4a7c15ull);
            }
            return IDWALK_RET_NOP;
          },
          nullptr,
          IDWALK_READONLY);
    }
    std::sort(items.begin(), items.end());
    uint64_t h = 14695981039346656037ull;
    for (const uint64_t v : items) {
      h = hash_value(h, v);
    }
    return h;
  };

  /* Materials, images, lights and the other types that cannot move a bone or a vertex are not
   * part of the closure (a material assignment must not drop frames). Embedded IDs (the scene's
   * master collection, node trees) are not in Main's lists and not part of it either. */
  auto counts = [](const ID *id) {
    return id_type_matters(GS(id->name)) && !(id->flag & ID_FLAG_EMBEDDED_DATA);
  };
  Set<const ID *> poses_set;
  poses_set.add(&c.subject->id);
  DEG_foreach_ancestor_ID(graph, &c.subject->id, [&](ID *id) {
    if (counts(id)) {
      poses_set.add(id);
    }
  });
  Set<const ID *> all_set = poses_set;
  for (const MeshTarget &t : c.targets) {
    if (!t.ob) {
      continue;
    }
    all_set.add(&t.ob->id);
    DEG_foreach_ancestor_ID(graph, &t.ob->id, [&](ID *id) {
      if (counts(id)) {
        all_set.add(id);
      }
    });
  }
  sig.poses = hash_set(poses_set, nullptr);
  sig.all = hash_set(all_set, r_ids);
  /* The mesh target list itself is part of the "all" signature. */
  for (const MeshTarget &t : c.targets) {
    sig.all = hash_value(sig.all, t.uid);
  }
  sig.valid = true;
  return sig;
}

/** Take the baselines that later syncs compare with. All IDs are valid right after a build. */
static void take_baseline(Cache &c)
{
  c.adt_sigs.clear();
  c.graph_has_nla = false;
  c.scene_time_actions.clear();
  c.other_time_actions.clear();
  c.driver_sources.clear();
  c.inputs.driver_reads[0].clear();
  c.inputs.driver_reads[1].clear();
  /* An Action constraint evaluates its action at a time given by a bone or object transform, and
   * the graph has no relation from that action to the constraint (the action is not even an
   * ancestor of the subject). So its keys are not scene frames. */
  auto note_constraint_actions = [&](const ListBaseT<bConstraint> &list) {
    for (const bConstraint &con : list) {
      if (con.type == CONSTRAINT_TYPE_ACTION && con.data) {
        if (const bAction *act = static_cast<const bActionConstraint *>(con.data)->act) {
          c.other_time_actions.add(uintptr_t(&act->id));
        }
      }
    }
  };
  for (Slot &s : c.slots) {
    if (!s.graph) {
      continue;
    }
    DEG_foreach_ID(s.graph, [&](ID *id) {
      if (GS(id->name) == ID_OB) {
        const Object *ob = reinterpret_cast<const Object *>(id);
        note_constraint_actions(ob->constraints);
        if (ob->pose) {
          for (const bPoseChannel &pchan : ob->pose->chanbase) {
            note_constraint_actions(pchan.constraints);
          }
        }
      }
      if (const AnimData *adt = BKE_animdata_from_id(id)) {
        c.adt_sigs.add_overwrite(uintptr_t(id), adt_signature(id, c.graph_has_nla));
        if (adt->action) {
          c.scene_time_actions.add(uintptr_t(&adt->action->id));
        }
        for (const FCurve &fcu : adt->drivers) {
          if (!fcu.driver) {
            continue;
          }
          for (const DriverVar &dvar : fcu.driver->variables) {
            for (int t = 0; t < int(dvar.num_targets); t++) {
              c.driver_sources.add(uintptr_t(dvar.targets[t].id));
            }
            /* Only this variable type reads a property by path, the others read transforms. */
            const DriverTarget &target = dvar.targets[0];
            if (dvar.type == DVAR_TYPE_SINGLE_PROP && target.id && target.rna_path) {
              if (target.id == &c.subject->id) {
                c.inputs.driver_reads[0].add(target.rna_path);
              }
              else if (c.subject_is_armature && target.id == c.subject->data) {
                c.inputs.driver_reads[1].add(target.rna_path);
              }
            }
          }
        }
        for (const NlaTrack &track : adt->nla_tracks) {
          for (const NlaStrip &strip : track.strips) {
            if (strip.act) {
              c.other_time_actions.add(uintptr_t(&strip.act->id));
            }
          }
        }
      }
    });
  }
  eval_inputs_refresh_keyed(*c.subject, c.inputs);
  c.inputs.hash = eval_inputs_hash(*c.subject, c.inputs);
  c.inputs.valid = true;
  c.closure_ids.clear();
  c.sig = compute_signature(c, &c.closure_ids);
}

static void slot_ids(Cache &c, const bool with_meshes, Vector<ID *> &r_ids)
{
  r_ids.append(&c.subject->id);
  if (with_meshes) {
    for (const MeshTarget &t : c.targets) {
      if (t.ob) {
        r_ids.append(&t.ob->id);
      }
    }
  }
}

/**
 * Apply the subdivision cap to the graph's own scene copy (the evaluated copy, never the user's
 * scene). The copy only exists after an evaluation, so the first frame of a graph is evaluated
 * again when the cap changes something. True if it had to be changed.
 */
static bool apply_cap(Cache &c, Slot &s)
{
  if (s.never_evaluated) {
    return false;
  }
  Scene *scene_eval = DEG_get_evaluated_scene(s.graph);
  if (!scene_eval) {
    return false;
  }
  const bool orig_on = (c.scene->r.mode & R_SIMPLIFY) != 0;
  const int orig_lvl = c.scene->r.simplify_subsurf;
  bool want_on = orig_on;
  int want_lvl = orig_lvl;
  if (c.mesh_subdiv_cap >= 0) {
    want_on = true;
    want_lvl = orig_on ? std::min(orig_lvl, c.mesh_subdiv_cap) : c.mesh_subdiv_cap;
  }
  const bool now_on = (scene_eval->r.mode & R_SIMPLIFY) != 0;
  if (now_on == want_on && (!want_on || scene_eval->r.simplify_subsurf == want_lvl)) {
    return false;
  }
  if (want_on) {
    scene_eval->r.mode |= R_SIMPLIFY;
    scene_eval->r.simplify_subsurf = want_lvl;
  }
  else {
    scene_eval->r.mode &= ~R_SIMPLIFY;
  }
  /* The meshes were evaluated with the other setting: ask for a re-evaluation. This tag source
   * does not write to the original ID and does not touch the point cache. Every mesh object of the
   * graph, not only the targets: a target may read another subdivided mesh (Shrinkwrap, Boolean)
   * that is not evaluated again by a frame change and would keep the other level. */
  DEG_foreach_ID(s.graph, [&](ID *id) {
    if (GS(id->name) == ID_OB && reinterpret_cast<const Object *>(id)->type == OB_MESH) {
      DEG_id_tag_update_for_side_effect_request(s.graph, id, ID_RECALC_GEOMETRY);
    }
  });
  return true;
}

/**
 * False while a render or another job of the scene runs. Then nothing of the scene may be hidden
 * from the graph builder (#RigidBodyWorldHidden, #SceneCamerasHidden): another thread may read it.
 */
static bool scene_is_idle(const Cache &c)
{
  if (G.is_rendering) {
    return false;
  }
  const wmWindowManager *wm = static_cast<const wmWindowManager *>(c.bmain->wm.first());
  if (!wm || !wm->runtime) {
    return true;
  }
  for (const Scene *scene = c.scene; scene; scene = scene->set) {
    if (WM_jobs_has_running(wm, scene, WM_JOB_TYPE_ANY)) {
      return false;
    }
  }
  return true;
}

/** False when a build would have to hide the rigid body world and that is not allowed now. */
static bool can_build_graphs(const Cache &c)
{
  return !scene_has_rigid_body_world(*c.scene) || scene_is_idle(c);
}

/** The IDs the subject, and in the meshes graph its targets, depend on (and themselves). */
static Set<const ID *> needed_ids(const Cache &c, const Slot &s)
{
  Set<const ID *> set;
  auto add = [&](const ID *id) {
    set.add(id);
    DEG_foreach_ancestor_ID(s.graph, id, [&](ID *anc) { set.add(anc); });
  };
  add(&c.subject->id);
  if (s.with_meshes) {
    for (const MeshTarget &t : c.targets) {
      if (t.ob) {
        add(&t.ob->id);
      }
    }
  }
  return set;
}

/**
 * The scene cameras to hide for another build of this graph: empty unless the graph holds objects
 * that must not be evaluated and nothing the cache evaluates depends on any of them. A camera that
 * something depends on is never hidden.
 */
static Vector<Object **> cameras_to_hide(const Cache &c, const Slot &s)
{
  const Vector<Offender> offenders = graph_offenders(s.graph, *c.scene);
  if (offenders.is_empty()) {
    return {};
  }
  const Set<const ID *> needed = needed_ids(c, s);
  for (const Offender &offender : offenders) {
    if (needed.contains(offender.id)) {
      return {};
    }
  }
  return scene_cameras_not_in(*c.scene, needed);
}

/**
 * Leave out the targets that bring an excluded object into the meshes graph. True when targets
 * were removed, so the graph must be built again. An offender the subject itself depends on (or
 * one no target depends on) is left in place: #inspect_slot then blocks the graph.
 */
static bool leave_out_targets(Cache &c, const Slot &s)
{
  const Vector<Offender> offenders = graph_offenders(s.graph, *c.scene);
  if (offenders.is_empty()) {
    return false;
  }
  auto closure_of = [&](const ID *id) {
    Set<const ID *> set;
    set.add(id);
    DEG_foreach_ancestor_ID(s.graph, id, [&](ID *anc) { set.add(anc); });
    return set;
  };
  const Set<const ID *> subject_closure = closure_of(&c.subject->id);
  for (const Offender &offender : offenders) {
    if (subject_closure.contains(offender.id)) {
      return false;
    }
  }
  bool removed = false;
  for (int64_t i = c.targets.size() - 1; i >= 0; i--) {
    MeshTarget &t = c.targets[i];
    if (!t.ob) {
      continue;
    }
    const Set<const ID *> closure = closure_of(&t.ob->id);
    for (const Offender &offender : offenders) {
      if (closure.contains(offender.id)) {
        c.excluded.append({t.name, offender.name, offender.reason});
        c.targets.remove(i);
        removed = true;
        break;
      }
    }
  }
  return removed;
}

/**
 * The gate before evaluation: true when the graph holds nothing that must not be evaluated.
 * Otherwise the reasons are stored and, because the frames of a subject in this state cannot be
 * trusted, dropped. Reads original data only, evaluates nothing.
 */
static bool inspect_slot(Cache &c, Slot &s)
{
  const double t0 = now_ms();
  const Vector<Offender> offenders = graph_offenders(s.graph, *c.scene);
  c.inspections++;
  s.blocked.clear();
  if (!offenders.is_empty()) {
    const Set<const ID *> needed = needed_ids(c, s);
    for (const Offender &offender : offenders) {
      s.blocked.append(
          {c.subject->id.name + 2, offender.name, offender.reason, !needed.contains(offender.id)});
    }
    clear_frames(c, false);
  }
  c.inspect_ms += now_ms() - t0;
  return s.blocked.is_empty();
}

/**
 * Build slot \a index, or rebuild its relations in place. Building never evaluates. Returns the
 * time in ms. The caller checked #can_build_graphs.
 */
static double build_slot(Cache &c, const int index, const bool in_place)
{
  const double t0 = now_ms();
  Slot &s = c.slots[index];
  s.with_meshes = (index == 1);
  if (s.with_meshes && !c.targets_collected) {
    collect_targets(c);
  }
  /* An in-place rebuild keeps the evaluated copies of the IDs that stay (the builder reuses them),
   * so the graph still holds the state of its last evaluation and the next sync must read its
   * tags. Marking it "never evaluated" would make every sync skip it until a frame is evaluated:
   * with all frames cached, a key or pose edit after a kept rebuild would never be seen. */
  bool was_evaluated = false;
  if (!in_place || !s.graph) {
    if (s.graph) {
      DEG_graph_free(s.graph);
    }
    s.graph = DEG_graph_new(c.bmain, c.scene, c.view_layer, DAG_EVAL_VIEWPORT);
    /* Without this, hidden objects and disabled modifiers are not evaluated. Motion paths do the
     * same (via the minimal graph builder). */
    DEG_disable_visibility_optimization(s.graph);
    s.builds++;
  }
  else {
    was_evaluated = !s.never_evaluated;
    s.rebuilds++;
  }
  s.camera_hide_pending = false;
  Vector<Object **> cameras; /* Hidden from the builder, normally none. */
  while (true) {
    Vector<ID *> ids;
    slot_ids(c, s.with_meshes, ids);
    {
      const RigidBodyWorldHidden hidden(*c.scene);
      const SceneCamerasHidden cameras_hidden(cameras);
      DEG_graph_build_from_ids(s.graph, ids);
    }
    if (s.with_meshes && leave_out_targets(c, s)) {
      continue;
    }
    if (cameras.is_empty()) {
      /* The scene camera can bring in something unrelated to the rig: build once more. */
      cameras = cameras_to_hide(c, s);
      if (!cameras.is_empty()) {
        if (scene_is_idle(c)) {
          continue;
        }
        s.camera_hide_pending = true;
      }
    }
    break;
  }
  s.never_evaluated = !was_evaluated;
  if (was_evaluated) {
    /* The user's tags were consumed by sync() before; these are the ones the rebuild set (copies
     * to refresh), the next evaluation refreshes them anyway. */
    DEG_ids_clear_recalc(s.graph, false);
  }
  c.first_eval_pending[index] = true;
  inspect_slot(c, s);
  s.build_ms = now_ms() - t0;
  return s.build_ms;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Extraction
 * \{ */

/** Extract poses of the subject from the evaluated graph. */
static PosePtr extract_poses(Cache &c, Slot &s)
{
  std::shared_ptr<PoseFrame> p = std::make_shared<PoseFrame>();
  Object *ob_eval = DEG_get_evaluated(s.graph, c.subject);
  p->object_to_world = ob_eval->object_to_world();
  if (ob_eval->pose && ob_eval->type == OB_ARMATURE) {
    const int64_t n = BLI_listbase_count(&ob_eval->pose->chanbase);
    /* The bone layout (names and order) is part of the cache. If it changed without a tag we
     * missed (it should not), everything cached so far is wrong: start over. */
    bool same = (c.bone_names.size() == n);
    if (same) {
      int64_t i = 0;
      for (const bPoseChannel &pchan : ob_eval->pose->chanbase) {
        if (c.bone_names[i++] != pchan.name) {
          same = false;
          break;
        }
      }
    }
    if (!same) {
      clear_frames(c, true);
      c.bone_names.clear();
      for (const bPoseChannel &pchan : ob_eval->pose->chanbase) {
        c.bone_names.append(pchan.name);
      }
    }
    p->pose_mats = Array<float4x4>(n);
    p->heads = Array<float3>(n);
    p->tails = Array<float3>(n);
    const float4x4 &mat = ob_eval->object_to_world();
    int64_t i = 0;
    for (const bPoseChannel &pchan : ob_eval->pose->chanbase) {
      p->pose_mats[i] = float4x4(pchan.pose_mat);
      p->heads[i] = math::transform_point(mat, float3(pchan.pose_head));
      p->tails[i] = math::transform_point(mat, float3(pchan.pose_tail));
      i++;
    }
  }
  return p;
}

/** Up to four strongest bone influences per vertex of the EVALUATED mesh. */
static Array<BoneInfluences4> capture_influences(Cache &c, const Mesh &mesh)
{
  const Span<MDeformVert> dverts = mesh.deform_verts();
  if (dverts.is_empty()) {
    return {};
  }
  const ListBaseT<bDeformGroup> *groups = BKE_id_defgroup_list_get(&mesh.id);
  Map<std::string, int> bone_index;
  for (const int64_t i : c.bone_names.index_range()) {
    bone_index.add(c.bone_names[i], int(i));
  }
  Vector<int> group_to_bone;
  if (groups) {
    for (const bDeformGroup &dg : *groups) {
      group_to_bone.append(bone_index.lookup_default(dg.name, -1));
    }
  }
  Array<BoneInfluences4> out(dverts.size());
  for (const int64_t v : dverts.index_range()) {
    const MDeformVert &dv = dverts[v];
    BoneInfluences4 &o = out[v];
    for (int k = 0; k < dv.totweight; k++) {
      const MDeformWeight &dw = dv.dw[k];
      if (dw.def_nr >= uint(group_to_bone.size()) || dw.weight <= 0.0f) {
        continue;
      }
      const int bone = group_to_bone[dw.def_nr];
      if (bone < 0) {
        continue;
      }
      /* Insert into the four strongest, sorted descending. */
      int slot = 4;
      while (slot > 0 && dw.weight > o.weight[slot - 1]) {
        slot--;
      }
      if (slot < 4) {
        for (int m = 3; m > slot; m--) {
          o.weight[m] = o.weight[m - 1];
          o.bone[m] = o.bone[m - 1];
        }
        o.weight[slot] = dw.weight;
        o.bone[slot] = uint16_t(bone);
      }
    }
    const float sum = o.weight[0] + o.weight[1] + o.weight[2] + o.weight[3];
    if (sum > 0.0f) {
      for (float &w : o.weight) {
        w /= sum;
      }
    }
  }
  return out;
}

/** After this many frames with new sharp parts the mesh is split at every corner, that fits all.
 */
constexpr int SPLIT_GROW_MAX = 3;

/** The flags as a plain array, empty when the mesh has none set. */
static Array<bool> sharp_flags(const Mesh &mesh, const char *name, const bke::AttrDomain domain)
{
  const VArraySpan<bool> sharp = *mesh.attributes().lookup<bool>(name, domain);
  return sharp.contains(true) ? Array<bool>(sharp) : Array<bool>();
}

/** Free custom normals (the Set Mesh Normal node) follow no sharp flags. */
static bool has_free_normals(const Mesh &mesh)
{
  const std::optional<bke::AttributeMetaData> meta = mesh.attributes().lookup_meta_data(
      "custom_normal");
  return meta && meta->data_type == bke::AttrType::Float3;
}

/** True when \a topo is split at every sharp part of \a mesh. */
static bool split_covers(const MeshTopology &topo, const Mesh &mesh)
{
  if (topo.split_all) {
    return true;
  }
  if (has_free_normals(mesh)) {
    return false;
  }
  auto covers = [&](const Span<bool> split, const char *name, const bke::AttrDomain domain) {
    const VArraySpan<bool> sharp = *mesh.attributes().lookup<bool>(name, domain);
    for (const int64_t i : sharp.index_range()) {
      if (sharp[i] && (split.is_empty() || !split[i])) {
        return false;
      }
    }
    return true;
  };
  return covers(topo.split_sharp_edges, "sharp_edge", bke::AttrDomain::Edge) &&
         covers(topo.split_sharp_faces, "sharp_face", bke::AttrDomain::Face);
}

/** A unit normal as three signed 10 bit numbers, x in the low bits. */
static uint32_t pack_normal(const float3 &n)
{
  auto axis = [](const float v) {
    return uint32_t(int(std::lround(std::clamp(v, -1.0f, 1.0f) * 511.0f))) & 0x3ffu;
  };
  return axis(n.x) | (axis(n.y) << 10) | (axis(n.z) << 20);
}

/**
 * The drawn vertices of a mesh with sharp parts (#MeshTopology::split_verts). Corners of a vertex
 * belong to one fan when their faces are joined by a smooth edge: two smooth faces and an edge not
 * marked sharp. The rule reads the shading flags and not the normals, so it gives the same result
 * in every pose. Free custom normals can differ inside a fan, every corner is a vertex then.
 *
 * \a previous: the topology of the same mesh when it had other sharp parts, they are added to the
 * new ones. So a mesh whose sharp parts change with the pose has a few topologies, not one per
 * frame.
 */
static void split_topology(const Mesh &mesh, const MeshTopology *previous, MeshTopology &topo)
{
  const OffsetIndices<int> faces = mesh.faces();
  const Span<int> corner_verts = mesh.corner_verts();
  const Span<int> corner_edges = mesh.corner_edges();
  Array<bool> sharp_edge = sharp_flags(mesh, "sharp_edge", bke::AttrDomain::Edge);
  Array<bool> sharp_face = sharp_flags(mesh, "sharp_face", bke::AttrDomain::Face);
  if (previous) {
    auto add = [](Array<bool> &flags, const Span<bool> old) {
      if (flags.is_empty()) {
        flags = Array<bool>(old);
        return;
      }
      for (const int64_t i : old.index_range()) {
        flags[i] |= old[i];
      }
    };
    add(sharp_edge, previous->split_sharp_edges);
    add(sharp_face, previous->split_sharp_faces);
    topo.split_grown = previous->split_grown + 1;
  }
  topo.split_all = topo.split_grown > SPLIT_GROW_MAX || has_free_normals(mesh);
  if (topo.split_all) {
    topo.split_verts = Array<int>(corner_verts);
    topo.split_corners = Array<int>(corner_verts.size());
    threading::parallel_for(corner_verts.index_range(), 8192, [&](const IndexRange range) {
      for (const int64_t i : range) {
        topo.split_corners[i] = int(i);
      }
    });
    topo.split_triangles = Array<int3>(mesh.corner_tris());
    return;
  }

  Array<int> parent(corner_verts.size());
  for (const int64_t i : parent.index_range()) {
    parent[i] = int(i);
  }
  auto root = [&](int i) {
    while (parent[i] != i) {
      parent[i] = parent[parent[i]];
      i = parent[i];
    }
    return i;
  };
  /* The two sides of every edge: the corner at the start of the edge in each face. */
  Array<int2> sides(mesh.edges_num, int2(-1));
  Array<int> uses(mesh.edges_num, 0);
  Array<int> corner_face(corner_verts.size());
  for (const int f : faces.index_range()) {
    for (const int corner : faces[f]) {
      corner_face[corner] = f;
      const int e = corner_edges[corner];
      if (uses[e] < 2) {
        sides[e][uses[e]] = corner;
      }
      uses[e]++;
    }
  }
  auto next = [&](const int corner) {
    const IndexRange face = faces[corner_face[corner]];
    return corner == int(face.last()) ? int(face.first()) : corner + 1;
  };
  for (const int e : IndexRange(mesh.edges_num)) {
    if (uses[e] != 2 || (!sharp_edge.is_empty() && sharp_edge[e])) {
      continue;
    }
    const int a = sides[e][0], b = sides[e][1];
    if (!sharp_face.is_empty() && (sharp_face[corner_face[a]] || sharp_face[corner_face[b]])) {
      continue;
    }
    for (const int corner_a : {a, next(a)}) {
      for (const int corner_b : {b, next(b)}) {
        if (corner_verts[corner_a] == corner_verts[corner_b]) {
          parent[root(corner_a)] = root(corner_b);
        }
      }
    }
  }
  Array<int> drawn(corner_verts.size(), -1);
  Vector<int> verts, corners;
  for (const int64_t i : corner_verts.index_range()) {
    const int r = root(int(i));
    if (drawn[r] < 0) {
      drawn[r] = int(verts.size());
      verts.append(corner_verts[i]);
      corners.append(int(i));
    }
    drawn[i] = drawn[r];
  }
  topo.split_verts = verts.as_span();
  topo.split_corners = corners.as_span();
  const Span<int3> corner_tris = mesh.corner_tris();
  topo.split_triangles = Array<int3>(corner_tris.size());
  for (const int64_t k : corner_tris.index_range()) {
    topo.split_triangles[k] = int3(
        drawn[corner_tris[k].x], drawn[corner_tris[k].y], drawn[corner_tris[k].z]);
  }
  topo.split_sharp_edges = std::move(sharp_edge);
  topo.split_sharp_faces = std::move(sharp_face);
}

static MeshPtr extract_meshes(Cache &c, Slot &s)
{
  std::shared_ptr<MeshFrames> mf = std::make_shared<MeshFrames>();
  mf->subdiv_cap = c.mesh_subdiv_cap;
  mf->meshes = Array<MeshFrame>(c.targets.size());
  uint64_t bytes = sizeof(MeshFrames);
  for (const int64_t i : c.targets.index_range()) {
    MeshTarget &t = c.targets[i];
    Object *ob_eval = t.ob ? DEG_get_evaluated(s.graph, t.ob) : nullptr;
    Mesh *mesh = ob_eval ? BKE_object_get_evaluated_mesh(ob_eval) : nullptr;
    if (!mesh) {
      bytes += sizeof(MeshFrame);
      continue;
    }
    BKE_mesh_wrapper_ensure_mdata(mesh);
    MeshFrame &m = mf->meshes[i];
    m.object_to_world = ob_eval->object_to_world();
    const Span<float3> positions = mesh->vert_positions();
    m.positions = Array<float3>(positions);
    /* World space bounds. */
    if (!positions.is_empty()) {
      float3 lo = math::transform_point(m.object_to_world, positions[0]);
      float3 hi = lo;
      for (const float3 &p : positions.drop_front(1)) {
        const float3 w = math::transform_point(m.object_to_world, p);
        lo = math::min(lo, w);
        hi = math::max(hi, w);
      }
      m.bounds_min = lo;
      m.bounds_max = hi;
    }
    /* Topology can change per frame (Mask, Geometry Nodes, Build): hash the corner vertices and
     * the face layout, keep triangles per topology. */
    const int3 counts(int(mesh->verts_num), int(mesh->corners_num), int(mesh->faces_num));
    const Span<int> corner_verts = mesh->corner_verts();
    const Span<int> face_offsets = mesh->face_offsets();
    uint64_t key = hash_value(14695981039346656037ull, counts);
    key = hash_bytes(key, corner_verts.data(), size_t(corner_verts.size()) * sizeof(int));
    key = hash_bytes(key, face_offsets.data(), size_t(face_offsets.size()) * sizeof(int));
    /* Without normals a mesh is taken as flat shaded: no split, no normals computed. */
    const bke::MeshNormalDomain domain = c.mesh_normals ? mesh->normals_domain() :
                                                          bke::MeshNormalDomain::Face;
    key = hash_value(key, int(domain));
    if (domain == bke::MeshNormalDomain::Corner) {
      /* The split goes by edges. Which of them are sharp is not in the key, see #split_covers. */
      const Span<int> corner_edges = mesh->corner_edges();
      key = hash_value(key, mesh->edges_num);
      key = hash_bytes(key, corner_edges.data(), size_t(corner_edges.size()) * sizeof(int));
    }
    TopologyPtr found;
    if (t.last && t.last_key == key) {
      found = t.last;
    }
    else if (const std::weak_ptr<const MeshTopology> *w = t.topo_by_key.lookup_ptr(key)) {
      found = w->lock();
    }
    TopologyPtr outgrown;
    if (found && domain == bke::MeshNormalDomain::Corner && !split_covers(*found, *mesh)) {
      outgrown = std::move(found);
      found = nullptr;
    }
    if (!found) {
      std::shared_ptr<MeshTopology> topo = std::make_shared<MeshTopology>();
      topo->id = c.next_topology_id++;
      topo->counts = counts;
      const Span<int3> corner_tris = mesh->corner_tris();
      topo->triangles = Array<int3>(corner_tris.size());
      for (const int64_t k : corner_tris.index_range()) {
        topo->triangles[k] = int3(corner_verts[corner_tris[k].x],
                                  corner_verts[corner_tris[k].y],
                                  corner_verts[corner_tris[k].z]);
      }
      if (domain == bke::MeshNormalDomain::Corner) {
        split_topology(*mesh, outgrown.get(), *topo);
      }
      if (c.capture_weights) {
        const double tw = now_ms();
        topo->influences = capture_influences(c, *mesh);
        c.weight_capture_ms += now_ms() - tw;
        c.weight_captures++;
      }
      c.topologies_created++;
      /* Drop registry entries whose topology no stored frame uses any more. */
      if (t.topo_by_key.size() > 16) {
        Vector<uint64_t> dead_keys;
        for (auto item : t.topo_by_key.items()) {
          if (item.value.expired()) {
            dead_keys.append(item.key);
          }
        }
        for (const uint64_t k : dead_keys) {
          t.topo_by_key.remove(k);
        }
        Vector<uint32_t> dead_ids;
        for (auto item : t.topo_by_id.items()) {
          if (item.value.expired()) {
            dead_ids.append(item.key);
          }
        }
        for (const uint32_t k : dead_ids) {
          t.topo_by_id.remove(k);
        }
      }
      t.topo_by_key.add_overwrite(key, topo);
      t.topo_by_id.add_overwrite(topo->id, topo);
      found = topo;
    }
    t.last = found;
    t.last_key = key;
    m.topology = found;
    /* The mesh's own normals, so ghosts shade as the mesh does. */
    if (domain == bke::MeshNormalDomain::Point) {
      const Span<float3> normals = mesh->vert_normals();
      m.normals.reinitialize(normals.size());
      threading::parallel_for(normals.index_range(), 4096, [&](const IndexRange range) {
        for (const int64_t k : range) {
          m.normals[k] = pack_normal(normals[k]);
        }
      });
    }
    else if (domain == bke::MeshNormalDomain::Corner) {
      const Span<float3> normals = mesh->corner_normals();
      const Span<int> corners = m.topology->split_corners;
      m.normals.reinitialize(corners.size());
      threading::parallel_for(corners.index_range(), 4096, [&](const IndexRange range) {
        for (const int64_t k : range) {
          m.normals[k] = pack_normal(normals[corners[k]]);
        }
      });
    }
    bytes += sizeof(MeshFrame) + m.positions.size() * sizeof(float3) +
             m.normals.size() * sizeof(uint32_t);
  }
  mf->bytes = bytes;
  return mf;
}

/** Evaluate one frame of a slot and clear its recalc flags. */
static void evaluate_slot(Cache &c, Slot &s, const int frame)
{
  DEG_evaluate_on_framechange(s.graph, float(frame));
  DEG_ids_clear_recalc(s.graph, false);
  s.never_evaluated = false;
  /* The graph's scene copy is (re)made from the user's scene during an evaluation, after the
   * frame was set on the old copy, so right after it was made it still holds the user's frame.
   * Drivers that read the scene frame through a scene property then see the wrong frame. A second
   * evaluation of the same frame, with the right frame in the copy, fixes it. This happens once
   * per build or per tag on the scene, not per frame. */
  if (const Scene *scene_eval = DEG_get_evaluated_scene(s.graph)) {
    if (scene_eval->r.cfra != frame) {
      c.scene_frame_reevals++;
      DEG_evaluate_on_framechange(s.graph, float(frame));
      DEG_ids_clear_recalc(s.graph, false);
    }
  }
  if (s.with_meshes && apply_cap(c, s)) {
    c.cap_reapplied++;
    DEG_evaluate_on_framechange(s.graph, float(frame));
    DEG_ids_clear_recalc(s.graph, false);
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Sync (invalidation)
 * \{ */

/**
 * Flags that do not change a pose or a mesh shape. ID_RECALC_SYNC_TO_EVAL alone is what switching
 * between object and pose mode sends (it only copies the object's mode); an edit that changes a
 * value always comes with a flag of its own (animation, transform, geometry, parameters).
 */
constexpr uint BENIGN_FLAGS = ID_RECALC_POINT_CACHE | ID_RECALC_EDITORS | ID_RECALC_SELECT |
                              ID_RECALC_BASE_FLAGS | ID_RECALC_SHADING | ID_RECALC_TAG_FOR_UNDO |
                              ID_RECALC_FRAME_CHANGE | ID_RECALC_AUDIO |
                              ID_RECALC_SEQUENCER_STRIPS | ID_RECALC_COMPOSITOR |
                              ID_RECALC_NTREE_OUTPUT | ID_RECALC_SOURCE | ID_RECALC_SYNC_TO_EVAL;
constexpr uint ANIM_ONLY_FLAGS = ID_RECALC_ANIMATION | ID_RECALC_SYNC_TO_EVAL |
                                 ID_RECALC_PARAMETERS;

static std::string hex(const uint v)
{
  char b[16];
  snprintf(b, sizeof(b), "%x", v);
  return b;
}

/**
 * The original ID of a flagged graph ID, or nullptr. Found by name in Main and accepted only if it
 * is the very pointer the graph holds, so a deleted ID (whose pointer the graph still holds) is
 * never dereferenced.
 *
 * An ID the graph has not evaluated yet (a mesh that was hidden and shown again, before the next
 * fill) has an empty copy: no type and no name, so there is nothing to look up. The callers then
 * assume a change.
 */
static const ID *find_original(Cache &c,
                               const short type,
                               const std::string &name_with_code,
                               const ID *held)
{
  if (name_with_code.size() <= 2) {
    return nullptr;
  }
  const ID *id = BKE_libblock_find_name(c.bmain, type, name_with_code.c_str() + 2);
  return (id == held) ? id : nullptr;
}

/** What the tag analysis decided; applied after a possible rebuild. */
struct Decision {
  bool all_poses = false;
  bool all_meshes = false;
  Vector<Interval> spans_poses;
  Vector<Interval> spans_meshes;
};

/** Read the recalc flags of both graphs and decide what they invalidate (no frame is touched). */
static void analyze_tags(Cache &c, SyncReport &rep, Decision &d)
{
  /* 1. Read the recalc flags of both graphs (graph owned copies only). */
  struct Flagged {
    short type = 0;
    uint flags = 0;
    std::string name;
    const ID *id_orig = nullptr; /* Used as a key only, never dereferenced. */
  };
  /* Keyed by the original ID's address, used as a key only (never dereferenced): the graph's
   * copies do not carry a usable session uid. */
  Map<uintptr_t, Flagged> flagged;
  Depsgraph *ancestors_graph = nullptr;
  for (Slot &s : c.slots) {
    if (!s.graph || s.never_evaluated) {
      continue;
    }
    if (!ancestors_graph) {
      ancestors_graph = s.graph;
    }
    DEG_foreach_ID(s.graph, [&](ID *id_orig) {
      const ID *cow = DEG_get_evaluated_id(s.graph, id_orig);
      if (!cow || cow == id_orig) {
        return; /* Not copied on evaluation: no per graph flags (images, ...). */
      }
      if (cow->recalc == 0) {
        return;
      }
      if (!id_type_matters(GS(cow->name)) && !c.driver_sources.contains(uintptr_t(id_orig))) {
        return;
      }
      Flagged &f = flagged.lookup_or_add_default(uintptr_t(id_orig));
      f.type = GS(cow->name);
      f.flags |= cow->recalc;
      f.name = cow->name;
      f.id_orig = id_orig;
    });
  }

  /* Which IDs the pose depends on. Built on first use only: walking the ancestors of a rig with
   * hundreds of custom shape objects costs more than the whole input compare (1.3 ms of 1.5), and
   * a selection tag on the subject never needs it. */
  Set<const ID *> pose_inputs;
  bool pose_inputs_built = false;
  const ID *subject_data = c.subject_is_armature ? c.subject->data : nullptr;
  auto is_pose_id = [&](const ID *id) {
    if (id == &c.subject->id || (subject_data && id == subject_data)) {
      return true;
    }
    if (!pose_inputs_built) {
      pose_inputs_built = true;
      pose_inputs.add(&c.subject->id);
      if (ancestors_graph) {
        DEG_foreach_ancestor_ID(
            ancestors_graph, &c.subject->id, [&](ID *anc) { pose_inputs.add(anc); });
      }
    }
    return pose_inputs.contains(id);
  };
  auto affects_poses = [&](const Flagged &f) { return is_pose_id(f.id_orig); };

  bool any_action_change = false;
  bool keyed_dirty = false;
  bool subject_tagged = false;
  Vector<const Flagged *> anim_only_owners;

  for (const Flagged &f : flagged.values()) {
    const uint rf = f.flags & ~BENIGN_FLAGS;
    /* A property a driver reads can be one that only sends a benign flag (object color is a
     * shading tag): then every tag on the subject asks for the input compare. */
    if ((f.id_orig == &c.subject->id && !c.inputs.driver_reads[0].is_empty()) ||
        (subject_data && f.id_orig == subject_data && !c.inputs.driver_reads[1].is_empty()))
    {
      subject_tagged = true;
    }
    if (rf == 0) {
      continue;
    }
    rep.detail += f.name + "=0x" + hex(f.flags) + (affects_poses(f) ? "(pose)" : "(mesh)") + ";";
    if (f.type == ID_SCE) {
      /* The scene is an ancestor of every object and gets a parameters tag from many edits that
       * move nothing (active object, 3D cursor, frame range, render settings). It counts only
       * when a driver in the graph reads it. Python expressions that reach the scene through bpy
       * are not seen. */
      bool read_by_pose_driver = false;
      bool read_by_mesh_driver = false;
      for (Slot &s : c.slots) {
        if (!s.graph || s.never_evaluated) {
          continue;
        }
        /* Read from the evaluated copies: the original may be freed (a deleted material or image
         * is not in #Cache::closure_ids). */
        const ID *scene_cow = DEG_get_evaluated_id(s.graph, f.id_orig);
        DEG_foreach_ID(s.graph, [&](ID *owner) {
          const ID *owner_cow = DEG_get_evaluated_id(s.graph, owner);
          if (!owner_cow || owner_cow == owner) {
            return;
          }
          const AnimData *adt = BKE_animdata_from_id(owner_cow);
          if (!adt) {
            return;
          }
          for (const FCurve &fcu : adt->drivers) {
            if (!fcu.driver) {
              continue;
            }
            for (const DriverVar &dvar : fcu.driver->variables) {
              /* A context property variable reads the active scene without a target ID. */
              bool reads = (dvar.type == DVAR_TYPE_CONTEXT_PROP);
              for (int t = 0; t < int(dvar.num_targets); t++) {
                reads |= (dvar.targets[t].id == scene_cow);
              }
              if (reads) {
                (is_pose_id(owner) ? read_by_pose_driver : read_by_mesh_driver) = true;
              }
            }
          }
        });
      }
      if (read_by_pose_driver) {
        d.all_poses = true;
      }
      else if (read_by_mesh_driver) {
        d.all_meshes = true;
      }
      else {
        rep.detail += "scene_not_read;";
      }
      continue;
    }
    if (f.type == ID_AC) {
      keyed_dirty = true;
      continue; /* Handled below, per graph, against the graph's own copy. */
    }
    const bool is_subject_obj = (f.id_orig == &c.subject->id);
    const bool is_subject_data = (subject_data && f.id_orig == subject_data);
    /* A subject that is not an armature has geometry the hash does not cover: only transform,
     * parameter and animation tags (a moved or keyed object) are judged by it. */
    constexpr uint object_only = ID_RECALC_TRANSFORM | ID_RECALC_ANIMATION | ID_RECALC_PARAMETERS;
    if (is_subject_data || (is_subject_obj && (c.subject_is_armature || (rf & ~object_only) == 0)))
    {
      /* The subject and its armature data are judged by the evaluation inputs. Animation
       * flagged on the object goes through the animation data check as before. */
      subject_tagged = true;
      if ((rf & ID_RECALC_ANIMATION) && f.id_orig == &c.subject->id) {
        anim_only_owners.append(&f);
      }
      continue;
    }
    if ((rf & ~ANIM_ONLY_FLAGS) == 0) {
      anim_only_owners.append(&f);
      continue;
    }
    (affects_poses(f) ? d.all_poses : d.all_meshes) = true;
  }

  /* 2. Actions: compare the original with every graph's evaluated copy (see diff_actions). */
  Set<uintptr_t> actions_done;
  Vector<Interval> action_spans_poses, action_spans_meshes;
  for (Slot &s : c.slots) {
    if (!s.graph || s.never_evaluated) {
      continue;
    }
    DEG_foreach_ID(s.graph, [&](ID *id_orig) {
      /* The type comes from the copy, the original may be freed already. */
      const ID *cow = DEG_get_evaluated_id(s.graph, id_orig);
      /* Any flag counts for an action: inserting a key tags it with ID_RECALC_SYNC_TO_EVAL only
       * (animation without flush), which is benign for every other ID type. */
      if (!cow || cow == id_orig || GS(cow->name) != ID_AC || cow->recalc == 0) {
        return;
      }
      const std::string name = cow->name;
      const ID *orig = find_original(c, ID_AC, name, id_orig);
      const bool poses = is_pose_id(id_orig);
      if (!orig) {
        d.all_poses = true;
        return;
      }
      bool all = false;
      bool changed = false;
      Vector<Interval> spans;
      std::string why;
      diff_actions(*const_cast<bAction *>(reinterpret_cast<const bAction *>(cow)),
                   *const_cast<bAction *>(reinterpret_cast<const bAction *>(orig)),
                   spans,
                   all,
                   changed,
                   why);
      rep.detail += "action_diff:" + name +
                    (changed ?
                         (all ? ":all(" + why + ")" : ":spans=" + std::to_string(spans.size())) :
                         std::string(":none")) +
                    ";";
      if (!changed) {
        return;
      }
      any_action_change = true;
      keyed_dirty = true;
      rep.animation_changed = true;
      /* Spans are scene frames only for an action assigned directly and used nowhere
       * else in another time; otherwise every pose (the Action constraint has no relation that
       * would make the action a pose input, so is_pose_id() cannot be trusted here). */
      if (!c.scene_time_actions.contains(uintptr_t(id_orig)) ||
          c.other_time_actions.contains(uintptr_t(id_orig)))
      {
        d.all_poses = true;
        rep.detail += "action_not_scene_time;";
        return;
      }
      if (all || c.graph_has_nla) {
        (poses ? d.all_poses : d.all_meshes) = true;
      }
      else {
        for (const Interval &iv : spans) {
          (poses ? d.spans_poses : d.spans_meshes).append(iv);
        }
      }
    });
  }

  /* 3. Animation tag without an action change that explains it (NLA, driver, action switched). */
  for (const Flagged *f : anim_only_owners) {
    bool changed = true;
    bool dummy_nla = false;
    const ID *orig = find_original(c, f->type, f->name, f->id_orig);
    if (orig) {
      Vector<double> sig = adt_signature(orig, dummy_nla);
      const Vector<double> *old_sig = c.adt_sigs.lookup_ptr(uintptr_t(f->id_orig));
      changed = !old_sig || *old_sig != sig;
      if (changed) {
        keyed_dirty = true;
        rep.animation_changed = true;
      }
      c.adt_sigs.add_overwrite(uintptr_t(f->id_orig), std::move(sig));
    }
    /* The "nothing explains this animation tag" safety net is not used for the subject: object
     * mode switches tag it for animation too and the evaluation inputs judge it. */
    const bool is_subject = (f->id_orig == &c.subject->id);
    if (changed || (!any_action_change && !is_subject)) {
      (affects_poses(*f) ? d.all_poses : d.all_meshes) = true;
      rep.detail += "unexplained_anim:" + f->name + ";";
    }
  }

  /* 4. The subject's evaluation inputs (hashed with the keyed set of the last sync). */
  if (subject_tagged) {
    c.inputs_compares++;
    const uint64_t now = eval_inputs_hash(*c.subject, c.inputs);
    if (!c.inputs.valid || now != c.inputs.hash) {
      d.all_poses = true;
      c.inputs_changed++;
      rep.detail += "inputs_changed;";
    }
    else {
      c.inputs_unchanged++;
      rep.inputs_unchanged = true;
      rep.detail += "inputs_unchanged;";
    }
    c.inputs.hash = now;
  }
  if (keyed_dirty) {
    /* The assigned animation changed: recompute which channels are keyed and the hash with them
     * (the old frames are dropped by the decision above, new ones are made with the new set). */
    eval_inputs_refresh_keyed(*c.subject, c.inputs);
    c.inputs.hash = eval_inputs_hash(*c.subject, c.inputs);
    c.inputs.valid = true;
  }
}

/** Check the bone layout of the original pose against the cached one. */
static void check_bone_layout(Cache &c, SyncReport &rep)
{
  /* Bone names live in the original pose. A rename changes no pose value, so it is only a rename
   * in the cache's list. A different bone count drops all frames. */
  if (c.subject->pose && !c.bone_names.is_empty()) {
    const int64_t n = BLI_listbase_count(&c.subject->pose->chanbase);
    if (n != c.bone_names.size()) {
      clear_frames(c, true);
      c.bone_names.clear();
      rep.all_frames = true;
      rep.detail += "bone_count_changed;";
    }
    else {
      int64_t i = 0;
      bool renamed = false;
      for (const bPoseChannel &pchan : c.subject->pose->chanbase) {
        if (c.bone_names[i] != pchan.name) {
          c.bone_names[i] = pchan.name;
          renamed = true;
        }
        i++;
      }
      if (renamed) {
        rep.detail += "bone_renamed;";
        log_change(c, INT32_MIN, INT32_MAX, false, true);
      }
    }
  }
}

static void apply_decision(Cache &c, SyncReport &rep, const Decision &d)
{
  if (d.all_poses) {
    clear_frames(c, false);
    rep.all_frames = true;
    c.invalidations_all++;
    return;
  }
  if (d.all_meshes) {
    drop_all_meshes(c);
    rep.all_meshes = true;
    c.invalidations_meshes++;
  }
  auto drop_spans = [&](const Vector<Interval> &spans, const bool meshes_only) {
    for (const Interval &iv : spans) {
      const int a = iv.a <= -INF ? INT32_MIN : int(std::floor(iv.a));
      const int b = iv.b >= INF ? INT32_MAX : int(std::ceil(iv.b));
      const int n = drop_range(c, a, b, meshes_only);
      if (!meshes_only) {
        rep.ranged_frames += n;
      }
    }
  };
  drop_spans(d.spans_poses, false);
  drop_spans(d.spans_meshes, true);
  if (!d.spans_poses.is_empty() || !d.spans_meshes.is_empty()) {
    c.invalidations_ranged++;
  }
}

/** Readers index meshes by #mesh_target_names(), tell them when that list changed. */
static void log_layout_if_targets_changed(Cache &c, const Span<std::string> old_targets)
{
  bool same = old_targets.size() == c.targets.size();
  for (int64_t i = 0; same && i < old_targets.size(); i++) {
    same = old_targets[i] == c.targets[i].name;
  }
  if (!same) {
    log_change(c, INT32_MIN, INT32_MAX, false, true);
  }
}

static SyncReport sync_cache(Cache &c)
{
  SyncReport rep;
  c.sync_count++;
  if (!resolve(c)) {
    rep.dead = true;
    return rep;
  }
  /* A locked interface means a job thread (physics or geometry nodes bake, render with a locked
   * interface) evaluates and changes the same scene. The window manager updates no graph then,
   * and evaluating a private one reads the same original data. The tags stay for a later sync. */
  if (const wmWindowManager *wm = static_cast<const wmWindowManager *>(c.bmain->wm.first());
      wm && wm->runtime && wm->runtime->is_interface_locked)
  {
    rep.deferred = true;
    return rep;
  }
  /* Base lookups below need a synced view layer (asserts otherwise, stale bases in a release
   * build) and a fill can run before the window manager resynced it. */
  BKE_view_layer_synced_ensure(*c.bmain, c.scene, c.view_layer);

  /* Time remapping (frame_map_old/new) changes the time of every frame and only tags the scene
   * for a frame change, so it is checked by value. */
  if (c.framelen_seen >= 0.0f && c.scene->r.framelen != c.framelen_seen) {
    clear_frames(c, false);
    rep.all_frames = true;
    rep.detail += "time_remap_changed;";
    c.invalidations_all++;
  }
  c.framelen_seen = c.scene->r.framelen;
  /* The frame rate moves everything read from a file by time (Mesh Cache, Alembic and USD through
   * the Mesh Sequence Cache and Transform Cache) and no driver has to read the scene for that. */
  const float fps = float(c.scene->frames_per_second());
  if (c.fps_seen >= 0.0f && fps != c.fps_seen) {
    clear_frames(c, false);
    rep.all_frames = true;
    rep.detail += "frame_rate_changed;";
    c.invalidations_all++;
  }
  c.fps_seen = fps;

  /* Does the graph need a rebuild? Relations changed, a target mesh is gone, or the visibility
   * of a mesh that depends on the subject changed (a ghost target appears or disappears). */
  bool rebuild = false;
  for (Slot &s : c.slots) {
    if (s.graph && DEG_relations_need_update(s.graph)) {
      rebuild = true;
      rep.detail += "relations_need_update;";
    }
  }
  if (c.targets_collected) {
    for (const MeshTarget &t : c.targets) {
      if (!t.ob) {
        rebuild = true;
        rep.detail += "target_gone:" + t.name + ";";
      }
    }
    /* Base flags are tagged as benign, so visibility is checked here by value. */
    for (const Candidate &cand : c.candidates) {
      const Object *ob = reinterpret_cast<const Object *>(
          BKE_libblock_find_session_uid(c.bmain, ID_OB, cand.uid));
      if (!ob) {
        continue; /* Gone: a relations tag rebuilds, and the target list above catches targets. */
      }
      const Base *base = BKE_view_layer_base_find(c.view_layer, const_cast<Object *>(ob));
      const bool visible = base && (base->flag & BASE_ENABLED_AND_VISIBLE_IN_DEFAULT_VIEWPORT);
      if (visible != cand.visible) {
        rebuild = true;
        rep.detail += "visibility_changed:" + std::string(ob->id.name + 2) + ";";
      }
      /* Not every change of this reaches the graph as a relations tag (an ocean bake does not,
       * and an excluded mesh is not in the graph). */
      ExclusionReason reason;
      const bool excluded = object_exclusion_reason(*c.scene, *const_cast<Object *>(ob), reason);
      if ((excluded ? int(reason) : -1) != cand.excluded_reason) {
        rebuild = true;
        rep.detail += "exclusion_changed:" + std::string(ob->id.name + 2) + ";";
      }
    }
  }

  if (rebuild && !can_build_graphs(c)) {
    /* The tags stay on the graphs, a later sync handles them. */
    rep.deferred = true;
    return rep;
  }

  /* Analyze the tags with the graphs as they are. If an ID of the closure was deleted the old
   * graph holds a dangling pointer to it: do not read the graph then, the signature differs. */
  bool closure_alive = true;
  if (rebuild) {
    for (const auto &entry : c.closure_ids) {
      if (!BKE_libblock_find_session_uid(c.bmain, entry.first, entry.second)) {
        closure_alive = false;
        break;
      }
    }
  }
  Decision decision;
  if (!rebuild || closure_alive) {
    analyze_tags(c, rep, decision);
  }
  else {
    rep.detail += "closure_id_gone;";
    decision.all_poses = true;
  }

  if (rebuild) {
    Vector<std::string> old_targets;
    for (const MeshTarget &t : c.targets) {
      old_targets.append(t.name);
    }
    c.targets_collected = false;
    if (c.slots[1].graph) {
      collect_targets(c);
    }
    for (int i = 0; i < 2; i++) {
      if (c.slots[i].graph) {
        build_slot(c, i, true);
      }
    }
    log_layout_if_targets_changed(c, old_targets);
    const Signature old_sig = c.sig;
    take_baseline(c); /* Also stores the new signature. */
    rep.rebuilt = true;
    if (!old_sig.valid || !c.sig.valid || old_sig.poses != c.sig.poses) {
      decision.all_poses = true;
      c.rebuilds_dropped++;
      rep.detail += "closure_changed;";
    }
    else if (old_sig.all != c.sig.all) {
      decision.all_meshes = true;
      c.rebuilds_dropped++;
      rep.detail += "mesh_closure_changed;";
    }
    else {
      c.rebuilds_kept++;
      rep.kept_after_rebuild = true;
      rep.detail += "closure_same;";
    }
    /* The bone layout may have changed without a change of the closure. */
    check_bone_layout(c, rep);
    apply_decision(c, rep, decision);
    return rep;
  }

  check_bone_layout(c, rep);
  apply_decision(c, rep, decision);

  /* The flags are consumed. */
  for (Slot &s : c.slots) {
    if (s.graph && !s.never_evaluated) {
      DEG_ids_clear_recalc(s.graph, false);
    }
  }
  return rep;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Fill
 * \{ */

/** Frames of the level that are wanted and missing, nearest to the center first. */
static void collect_missing(const Cache &c, const Level level, Vector<int> &r_order)
{
  Set<int> seen;
  auto want = [&](const int f) {
    if (!frame_has(c, level, f) && seen.add(f)) {
      r_order.append(f);
    }
  };
  if (level == Level::Poses) {
    for (int f = c.range_start; f <= c.range_end; f++) {
      want(f);
    }
    if (c.has_wanted_meshes && c.wanted_neighbors) {
      for (const int m : c.wanted_meshes) {
        want(m - 1);
        want(m + 1);
      }
    }
  }
  else if (c.has_wanted_meshes) {
    for (const int m : c.wanted_meshes) {
      want(m);
    }
  }
  else {
    for (int f = c.range_start; f <= c.range_end; f++) {
      want(f);
    }
  }
  const int center = c.center;
  std::sort(r_order.begin(), r_order.end(), [&](const int a, const int b) {
    const int da = std::abs(a - center);
    const int db = std::abs(b - center);
    return da != db ? da < db : a < b;
  });
}

/* Eviction rank of a stored mesh frame. Frames that are no longer in the explicit wanted set go
 * first (farthest first), then wanted ones by distance. Otherwise stale frames near the center
 * keep the budget full and the wanted frames are refused while the fill reports nothing
 * missing. */
static int64_t eviction_rank(const Cache &c, const int frame)
{
  const int64_t d = std::abs(int64_t(frame) - int64_t(c.center));
  const bool unwanted = c.has_wanted_meshes && !c.wanted_meshes.contains(frame);
  return unwanted ? d + (int64_t(1) << 40) : d;
}

/**
 * Can a mesh frame at \a frame of about \a bytes be stored under the budget? Evictable are stored
 * mesh frames of a strictly higher eviction rank than \a frame (unwanted first, then farther from
 * the center).
 */
static bool mesh_fits(const Cache &c, const int frame, const int64_t bytes)
{
  if (c.mesh_budget <= 0) {
    return true;
  }
  if (bytes > c.mesh_budget) {
    return false;
  }
  const int64_t r_new = eviction_rank(c, frame);
  int64_t freeable = 0;
  for (auto item : c.frames.items()) {
    if (item.value.meshes && eviction_rank(c, item.key) > r_new && item.key != frame) {
      freeable += int64_t(item.value.meshes->bytes);
    }
  }
  return c.mesh_bytes - freeable + bytes <= c.mesh_budget;
}

/** Evict the stored mesh frame of the highest eviction rank. False when there is none. */
static bool evict_farthest_mesh(Cache &c, const int keep_frame)
{
  int best = 0;
  int64_t best_d = -1;
  for (auto item : c.frames.items()) {
    if (!item.value.meshes || item.key == keep_frame) {
      continue;
    }
    const int64_t d = eviction_rank(c, item.key);
    if (d > best_d || (d == best_d && item.key > best)) {
      best_d = d;
      best = item.key;
    }
  }
  if (best_d < 0) {
    return false;
  }
  drop_slot_meshes(c, *c.frames.lookup_ptr(best));
  log_change(c, best, best, false, false);
  return true;
}

/** Fill wanted frames of one level. \a max_frames limits the frames evaluated (<= 0: no limit). */
static FillResult fill_cache(Cache &c,
                             const Level level,
                             const double budget_ms,
                             const int max_frames)
{
  FillResult res;
  const double t0 = now_ms();
  res.sync = sync_cache(c);
  res.sync_ms = now_ms() - t0;
  if (res.sync.dead) {
    return res;
  }
  res.rebuilt = res.sync.rebuilt;
  if (res.sync.deferred) {
    res.deferred = true;
    return res;
  }

  const int slot_index = (level == Level::PosesAndMeshes) ? 1 : 0;
  Slot &s = c.slots[slot_index];
  if (!s.graph || s.camera_hide_pending) {
    if (!can_build_graphs(c) || (s.camera_hide_pending && !scene_is_idle(c))) {
      res.deferred = true;
      return res;
    }
    res.build_ms = build_slot(c, slot_index, s.graph != nullptr);
    take_baseline(c);
    if (s.camera_hide_pending) {
      res.deferred = true;
      return res;
    }
  }

  Vector<int> order;
  collect_missing(c, level, order);
  /* Inspect again before every batch of evaluations: not every edit that adds simulation data or
   * a frame reading node changes relations. */
  if (!order.is_empty() && !inspect_slot(c, s) && s.with_meshes && can_build_graphs(c)) {
    /* A target became excluded without a relations change: leave it out and go on. */
    Vector<std::string> old_targets;
    for (const MeshTarget &t : c.targets) {
      old_targets.append(t.name);
    }
    c.targets_collected = false;
    collect_targets(c);
    res.build_ms += build_slot(c, slot_index, true);
    take_baseline(c);
    if (s.blocked.is_empty()) {
      drop_all_meshes(c);
      log_layout_if_targets_changed(c, old_targets);
    }
    order.clear();
    collect_missing(c, level, order);
  }
  if (!s.blocked.is_empty()) {
    res.not_cacheable = true;
    res.frames_missing = int(order.size());
    res.total_ms = now_ms() - t0;
    return res;
  }

  Vector<int> stored;
  double last_dt = 0.0;
  for (const int frame : order) {
    if (max_frames > 0 && res.frames_filled >= max_frames) {
      break;
    }
    const double elapsed = now_ms() - t0;
    /* The cost of the next frame: the last frame of this call if there was one, else the stored
     * estimate (0: not known yet, the first frame is then evaluated to learn it). */
    const double est = (res.frames_filled > 0) ? last_dt : c.ema_frame_ms[slot_index];
    if (budget_ms > 0.0 && est > 0.0 && elapsed + est > budget_ms) {
      /* Wait in proportion to the cost: a frame a little over the budget (a heavy mesh with its
       * normals) every second call, not every fourth, which would fill several times slower. */
      const int wait = int(std::clamp(est / budget_ms, 1.0, double(STARVED_BEFORE_FORCE)));
      if (res.frames_filled == 0 && c.starved_calls[slot_index] >= wait) {
        res.forced_progress = true; /* Evaluate one anyway. */
      }
      else {
        res.skipped_for_budget = int(order.size()) - res.frames_filled;
        break;
      }
    }
    if (level == Level::PosesAndMeshes && c.mesh_budget > 0 && c.mesh_frame_bytes_est > 0 &&
        !mesh_fits(c, frame, c.mesh_frame_bytes_est))
    {
      /* Nearest first: everything after this one is farther and does not fit either. */
      res.mesh_frames_refused += int(order.size()) - res.frames_filled;
      c.mesh_full = true;
      if (c.mesh_frame_bytes_est > c.mesh_budget) {
        res.budget_too_small = true;
      }
      break;
    }
    const double tf = now_ms();
    evaluate_slot(c, s, frame);
    const double t_eval = now_ms();
    /* Built outside the map: extract_poses() may clear the map after a bone layout change. */
    PosePtr poses = extract_poses(c, s);
    MeshPtr meshes;
    if (level == Level::PosesAndMeshes) {
      meshes = extract_meshes(c, s);
    }
    const double t_extract = now_ms();
    FrameSlot &fs = c.frames.lookup_or_add_default(frame);
    if (!fs.poses) {
      std::shared_ptr<PoseFrame> p = std::const_pointer_cast<PoseFrame>(poses);
      p->version = ++c.version_counter;
      fs.poses = poses;
      c.pose_bytes += pose_block_bytes(*poses);
    }
    bool refused = false;
    if (meshes) {
      c.mesh_frame_bytes_est = int64_t(meshes->bytes);
      if (c.mesh_budget > 0 && !mesh_fits(c, frame, int64_t(meshes->bytes))) {
        refused = true;
        res.mesh_frames_refused++;
        c.mesh_full = true;
        if (int64_t(meshes->bytes) > c.mesh_budget) {
          res.budget_too_small = true;
        }
      }
      else {
        if (c.mesh_budget > 0) {
          while (c.mesh_bytes + int64_t(meshes->bytes) > c.mesh_budget) {
            if (!evict_farthest_mesh(c, frame)) {
              break;
            }
            res.mesh_frames_evicted++;
          }
        }
        drop_slot_meshes(c, fs);
        std::shared_ptr<MeshFrames> m = std::const_pointer_cast<MeshFrames>(meshes);
        m->version = ++c.version_counter;
        fs.meshes = meshes;
        c.mesh_bytes += int64_t(meshes->bytes);
      }
    }
    stored.append(frame);
    const double dt = now_ms() - tf;
    res.eval_ms += t_eval - tf;
    res.extract_ms += t_extract - t_eval;
    res.store_ms += (tf + dt) - t_extract;
    last_dt = dt;
    if (!c.first_eval_pending[slot_index]) {
      c.ema_frame_ms[slot_index] = c.ema_frame_ms[slot_index] > 0.0 ?
                                       0.5 * c.ema_frame_ms[slot_index] + 0.5 * dt :
                                       dt;
    }
    c.first_eval_pending[slot_index] = false;
    res.worst_frame_ms = std::max(res.worst_frame_ms, dt);
    res.frames_filled++;
    if (refused) {
      break; /* The farther frames would be refused as well. */
    }
  }
  /* One revision for the whole call, with the stored frames as spans. */
  if (!stored.is_empty()) {
    std::sort(stored.begin(), stored.end());
    int a = stored[0], b = stored[0];
    c.revision++;
    for (const int f : stored.as_span().drop_front(1)) {
      if (f == b + 1) {
        b = f;
        continue;
      }
      LogEntry e;
      e.revision = c.revision;
      e.a = a;
      e.b = b;
      c.log.append(e);
      a = b = f;
    }
    LogEntry e;
    e.revision = c.revision;
    e.a = a;
    e.b = b;
    c.log.append(e);
    while (c.log.size() > LOG_MAX) {
      c.log_floor = c.log[0].revision;
      c.log.remove(0);
    }
  }
  if (res.frames_filled > 0) {
    c.starved_calls[slot_index] = 0;
  }
  else if (res.skipped_for_budget > 0) {
    c.starved_calls[slot_index]++;
  }
  if (res.forced_progress) {
    c.starved_calls[slot_index] = 0;
  }
  res.frames_missing = std::max(0,
                                int(order.size()) - res.frames_filled - res.mesh_frames_refused);
  res.total_ms = now_ms() - t0;
  return res;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Lifetime: registry, hooks
 * \{ */

static void free_cache_ptr(Cache *cache)
{
  if (!cache) {
    return;
  }
  free_graphs(*cache);
  Vector<std::unique_ptr<Cache>> &list = registry();
  for (const int64_t i : list.index_range()) {
    if (list[i].get() == cache) {
      list.remove_and_reorder(i);
      return;
    }
  }
}

void free_cache(const Handle handle)
{
  free_cache_ptr(lookup(handle));
}

void free_all()
{
  Vector<std::unique_ptr<Cache>> &list = registry();
  for (std::unique_ptr<Cache> &c : list) {
    free_graphs(*c);
  }
  list.clear();
}

int caches_num()
{
  return int(registry().size());
}

bool is_alive(const Handle handle)
{
  return lookup(handle) != nullptr;
}

/** The slot that answers for the pose: the pose graph if built, else the meshes graph. */
static const Slot &pose_slot(const Cache &c)
{
  return c.slots[c.slots[0].graph ? 0 : 1];
}

bool mesh_over_budget(const Handle handle)
{
  const Cache *c = lookup(handle);
  return c && c->mesh_budget > 0 && c->mesh_frame_bytes_est > c->mesh_budget;
}

bool is_cacheable(const Handle handle)
{
  const Cache *c = lookup(handle);
  return !c || pose_slot(*c).blocked.is_empty();
}

Vector<Exclusion> exclusions(const Handle handle)
{
  const Cache *c = lookup(handle);
  if (!c) {
    return {};
  }
  return pose_slot(*c).blocked.is_empty() ? c->excluded : pose_slot(*c).blocked;
}

static void hook_free_all(Main * /*bmain*/,
                          PointerRNA ** /*pointers*/,
                          const int /*num*/,
                          void * /*arg*/)
{
  /* Runs before Main is replaced or freed, so the graphs' destructors still see live memory. */
  free_all();
}

static void atexit_free_all(void * /*user_data*/)
{
  free_all();
}

/* No undo or redo events here. Memfile steps call free_all() themselves (hook in
 * memfile_undo.cc), the other undo types keep Main and arrive as update tags. */
constexpr int HOOKS_NUM = 3;
static bCallbackFuncStore hook_stores[HOOKS_NUM];
static const eCbEvent hook_events[HOOKS_NUM] = {
    BKE_CB_EVT_LOAD_PRE, BKE_CB_EVT_EXIT_PRE, BKE_CB_EVT_LOAD_FACTORY_STARTUP_POST};
static bool hooks_registered = false;

/* Registered the first time a cache is created, so no startup code is touched. */
static void ensure_hooks()
{
  if (hooks_registered) {
    return;
  }
  hooks_registered = true;
  /* Test builds only: the negative control of the lifetime tests. */
  if (test_switch("BFA_MC_NO_HOOKS")) {
    return;
  }
  for (int i = 0; i < HOOKS_NUM; i++) {
    hook_stores[i].alloc = false;
    hook_stores[i].func = hook_free_all;
    hook_stores[i].arg = nullptr;
    BKE_callback_add(&hook_stores[i], hook_events[i]);
  }
  BKE_blender_atexit_register(atexit_free_all, nullptr);
}

Handle find(Main *bmain, const Scene *scene, const ViewLayer *view_layer, const Object *subject)
{
  for (std::unique_ptr<Cache> &c : registry()) {
    /* The session uid too: a new object can get the address of a deleted one before the cache of
     * the old one is purged. */
    if (c->bmain == bmain && c->scene == scene && c->view_layer == view_layer &&
        c->subject == subject && (!subject || c->subject_uid == subject->id.session_uid))
    {
      return Handle{c->handle_id};
    }
  }
  return Handle{};
}

Handle ensure(Main *bmain, Scene *scene, ViewLayer *view_layer, Object *subject)
{
  if (const Handle existing = find(bmain, scene, view_layer, subject); !existing.is_null()) {
    return existing;
  }
  ensure_hooks();
  std::unique_ptr<Cache> c = std::make_unique<Cache>();
  c->handle_id = g_next_handle_id++;
  c->bmain = bmain;
  c->scene = scene;
  c->scene_uid = scene->id.session_uid;
  c->view_layer = view_layer;
  c->view_layer_name = view_layer->name;
  c->subject = subject;
  c->subject_uid = subject->id.session_uid;
  c->subject_name = subject->id.name + 2;
  c->subject_is_armature = (subject->type == OB_ARMATURE);
  c->range_start = scene->r.sfra;
  c->range_end = scene->r.efra;
  c->center = scene->r.cfra;
  const Handle h{c->handle_id};
  registry().append(std::move(c));
  return h;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Public API
 * \{ */

void set_range(const Handle handle, const int start, const int end)
{
  if (Cache *c = lookup(handle)) {
    c->range_start = start;
    c->range_end = std::max(start, end);
  }
}

void get_range(const Handle handle, int &r_start, int &r_end)
{
  r_start = r_end = 0;
  if (const Cache *c = lookup(handle)) {
    r_start = c->range_start;
    r_end = c->range_end;
  }
}

void set_wanted_meshes(const Handle handle, const Span<int> frames, const bool with_neighbors)
{
  if (Cache *c = lookup(handle)) {
    c->has_wanted_meshes = true;
    c->wanted_neighbors = with_neighbors;
    c->wanted_meshes = Vector<int>(frames);
    c->mesh_full = false;
  }
}

void clear_wanted_meshes(const Handle handle)
{
  if (Cache *c = lookup(handle)) {
    c->has_wanted_meshes = false;
    c->wanted_neighbors = false;
    c->wanted_meshes.clear();
    c->mesh_full = false;
  }
}

void set_center(const Handle handle, const int frame)
{
  if (Cache *c = lookup(handle)) {
    if (c->center != frame) {
      c->center = frame;
      c->mesh_full = false;
    }
  }
}

void set_mesh_budget(const Handle handle, const int64_t bytes)
{
  Cache *c = lookup(handle);
  if (!c) {
    return;
  }
  c->mesh_budget = std::max<int64_t>(0, bytes);
  c->mesh_full = false;
  /* Shrinking the budget evicts now, farthest first. */
  while (c->mesh_budget > 0 && c->mesh_bytes > c->mesh_budget) {
    if (!evict_farthest_mesh(*c, INT32_MIN)) {
      break;
    }
  }
}

void set_mesh_subdiv_cap(const Handle handle, const int cap)
{
  Cache *c = lookup(handle);
  if (!c || c->mesh_subdiv_cap == cap) {
    return;
  }
  c->mesh_subdiv_cap = cap;
  drop_all_meshes(*c);
}

void set_mesh_normals(const Handle handle, const bool enable)
{
  Cache *c = lookup(handle);
  if (!c || c->mesh_normals == enable) {
    return;
  }
  c->mesh_normals = enable;
  /* The topologies are split for the normals, those of the other choice must not be reused. */
  for (MeshTarget &t : c->targets) {
    t.topo_by_key.clear();
    t.topo_by_id.clear();
    t.last.reset();
  }
  /* The frames are smaller or larger now, #drop_all_meshes forgets their size. */
  c->mesh_full = false;
  drop_all_meshes(*c);
}

void set_capture_weights(const Handle handle, const bool enable)
{
  Cache *c = lookup(handle);
  if (!c || c->capture_weights == enable) {
    return;
  }
  c->capture_weights = enable;
  /* Topologies made without weights must not be reused (and the reverse: weights cost memory). */
  for (MeshTarget &t : c->targets) {
    t.topo_by_key.clear();
    t.topo_by_id.clear();
    t.last.reset();
  }
  drop_all_meshes(*c);
}

SyncReport sync(const Handle handle)
{
  Cache *c = lookup(handle);
  if (!c) {
    SyncReport r;
    r.dead = true;
    return r;
  }
  SyncReport rep = sync_cache(*c);
  if (rep.dead) {
    free_cache_ptr(c);
  }
  return rep;
}

double build(const Handle handle, const Level level)
{
  Cache *c = lookup(handle);
  if (!c) {
    return 0.0;
  }
  const SyncReport r = sync_cache(*c);
  if (r.dead) {
    free_cache_ptr(c);
    return 0.0;
  }
  const int slot = (level == Level::PosesAndMeshes) ? 1 : 0;
  double ms = 0.0;
  if (!c->slots[slot].graph && !r.deferred && can_build_graphs(*c)) {
    ms = build_slot(*c, slot, false);
    take_baseline(*c);
  }
  return ms;
}

FillResult fill(const Handle handle, const Level level, const double budget_ms)
{
  Cache *c = lookup(handle);
  if (!c) {
    FillResult r;
    r.sync.dead = true;
    return r;
  }
  FillResult res = fill_cache(*c, level, budget_ms, 0);
  if (res.sync.dead) {
    free_cache_ptr(c);
  }
  return res;
}

AdvanceResult advance_all(const double budget_ms)
{
  static uint64_t cursor = 0;
  AdvanceResult out;
  const double t0 = now_ms();
  /* Purge dead caches first. */
  Vector<std::unique_ptr<Cache>> &list = registry();
  for (int64_t i = list.size() - 1; i >= 0; i--) {
    if (!resolve(*list[i])) {
      free_cache_ptr(list[i].get());
      out.caches_purged++;
    }
  }
  if (list.is_empty()) {
    return out;
  }
  const uint64_t start = cursor++;
  bool progress = true;
  while (progress && now_ms() - t0 < budget_ms) {
    progress = false;
    for (int64_t k = 0; k < list.size(); k++) {
      const double remaining = budget_ms - (now_ms() - t0);
      if (remaining <= 0.0) {
        break;
      }
      Cache *c = list[(start + k) % list.size()].get();
      out.caches_visited++;
      /* Poses first, then meshes (unless the byte budget is full). */
      Vector<int> missing;
      collect_missing(*c, Level::Poses, missing);
      Level level = Level::Poses;
      /* Meshes are only advanced for an explicit wanted set (ghosts), never for a whole range. */
      if (missing.is_empty() && !c->mesh_full && c->has_wanted_meshes) {
        collect_missing(*c, Level::PosesAndMeshes, missing);
        level = Level::PosesAndMeshes;
      }
      if (missing.is_empty()) {
        continue;
      }
      /* A blocked level is visited too: the sync notices when the reason is gone. */
      /* A cache that did not move since the last visit could skip the sync, but sync is cheap. */
      const FillResult r = fill_cache(*c, level, remaining, 1);
      out.frames_filled += r.frames_filled;
      if (r.frames_filled > 0) {
        progress = true;
      }
    }
  }
  for (std::unique_ptr<Cache> &c : list) {
    Vector<int> missing;
    collect_missing(*c, Level::Poses, missing);
    int slot_index = 0;
    if (missing.is_empty() && !c->mesh_full && c->has_wanted_meshes) {
      collect_missing(*c, Level::PosesAndMeshes, missing);
      slot_index = 1;
    }
    if (!missing.is_empty() && c->slots[slot_index].blocked.is_empty()) {
      out.work_left = true;
      break;
    }
  }
  out.used_ms = now_ms() - t0;
  return out;
}

void invalidate_frames(const Handle handle, const int start, const int end, const bool meshes_only)
{
  if (Cache *c = lookup(handle)) {
    drop_range(*c, start, end, meshes_only);
  }
}

void invalidate_all(const Handle handle)
{
  if (Cache *c = lookup(handle)) {
    clear_frames(*c, false);
  }
}

bool frame_ready(const Handle handle, const Level level, const int frame)
{
  const Cache *c = lookup(handle);
  return c && frame_has(*c, level, frame);
}

Vector<int> cached_frames(const Handle handle, const Level level)
{
  Vector<int> out;
  if (const Cache *c = lookup(handle)) {
    for (auto item : c->frames.items()) {
      if (frame_has(*c, level, item.key)) {
        out.append(item.key);
      }
    }
    std::sort(out.begin(), out.end());
  }
  return out;
}

FrameData frame_data(const Handle handle, const int frame)
{
  FrameData out;
  if (const Cache *c = lookup(handle)) {
    if (const FrameSlot *fs = c->frames.lookup_ptr(frame)) {
      out.poses = fs->poses;
      out.meshes = fs->meshes;
    }
  }
  return out;
}

uint64_t frame_version(const Handle handle, const Level level, const int frame)
{
  const Cache *c = lookup(handle);
  const FrameSlot *fs = c ? c->frames.lookup_ptr(frame) : nullptr;
  if (!fs) {
    return 0;
  }
  if (level == Level::PosesAndMeshes) {
    return fs->meshes ? fs->meshes->version : 0;
  }
  return fs->poses ? fs->poses->version : 0;
}

uint64_t revision(const Handle handle)
{
  const Cache *c = lookup(handle);
  return c ? c->revision : 0;
}

bool changes_since(const Handle handle, const uint64_t since_revision, ChangeSet &r_changes)
{
  r_changes = ChangeSet();
  const Cache *c = lookup(handle);
  if (!c) {
    r_changes.everything = true;
    return false;
  }
  r_changes.revision = c->revision;
  if (since_revision >= c->revision) {
    return true;
  }
  if (since_revision < c->log_floor) {
    r_changes.everything = true;
    return true;
  }
  Vector<int2> raw;
  for (const LogEntry &e : c->log) {
    if (e.revision <= since_revision) {
      continue;
    }
    if (e.all) {
      r_changes.everything = true;
    }
    r_changes.layout_changed |= e.layout;
    raw.append(int2(e.a, e.b));
  }
  std::sort(raw.begin(), raw.end(), [](const int2 &a, const int2 &b) { return a.x < b.x; });
  for (const int2 &sp : raw) {
    if (!r_changes.spans.is_empty() && sp.x <= r_changes.spans.last().y + 1 &&
        r_changes.spans.last().y != INT32_MAX)
    {
      r_changes.spans.last().y = std::max(r_changes.spans.last().y, sp.y);
    }
    else {
      r_changes.spans.append(sp);
    }
  }
  return true;
}

Vector<std::string> bone_names(const Handle handle)
{
  const Cache *c = lookup(handle);
  return c ? c->bone_names : Vector<std::string>();
}

Vector<std::string> mesh_target_names(const Handle handle)
{
  Vector<std::string> names;
  if (const Cache *c = lookup(handle)) {
    for (const MeshTarget &t : c->targets) {
      names.append(t.name);
    }
  }
  return names;
}

Vector<uint32_t> part_uids(const Handle handle)
{
  const Cache *c = lookup(handle);
  return c ? c->part_uids : Vector<uint32_t>();
}

TopologyPtr triangles(const Handle handle, const int mesh_index, const uint32_t topo_id)
{
  const Cache *c = lookup(handle);
  if (!c || mesh_index < 0 || mesh_index >= c->targets.size()) {
    return nullptr;
  }
  if (const std::weak_ptr<const MeshTopology> *w = c->targets[mesh_index].topo_by_id.lookup_ptr(
          topo_id))
  {
    return w->lock();
  }
  return nullptr;
}

Stats stats(const Handle handle)
{
  Stats st;
  st.caches_total = caches_num();
  const Cache *cp = lookup(handle);
  if (!cp) {
    return st;
  }
  const Cache &c = *cp;
  st.range_start = c.range_start;
  st.range_end = c.range_end;
  st.frames_cached = c.frames.size();
  for (const FrameSlot &fs : c.frames.values()) {
    st.pose_frames += fs.poses != nullptr;
    st.mesh_frames += fs.meshes != nullptr;
  }
  st.pose_bytes = c.pose_bytes;
  st.mesh_bytes = c.mesh_bytes;
  /* Topologies alive: distinct ones still referenced. */
  Set<const MeshTopology *> topos;
  for (const FrameSlot &fs : c.frames.values()) {
    if (fs.meshes) {
      for (const MeshFrame &m : fs.meshes->meshes) {
        if (m.topology && topos.add(m.topology.get())) {
          st.topology_bytes += int64_t(m.topology->split_triangles.size() * sizeof(int3) +
                                       m.topology->split_verts.size() * 2 * sizeof(int) +
                                       m.topology->split_sharp_edges.size() +
                                       m.topology->split_sharp_faces.size());
          st.topology_bytes += int64_t(m.topology->triangles.size() * sizeof(int3) +
                                       m.topology->influences.size() * sizeof(BoneInfluences4));
        }
      }
    }
  }
  st.topologies_alive = topos.size();
  st.bone_count = c.bone_names.size();
  st.mesh_target_count = c.targets.size();
  st.subdiv_cap = c.mesh_subdiv_cap;
  st.revision = c.revision;
  for (int i = 0; i < 2; i++) {
    const Slot &s = c.slots[i];
    st.slot_alive[i] = s.graph != nullptr;
    st.slot_builds[i] = s.builds;
    st.slot_rebuilds[i] = s.rebuilds;
    st.slot_build_ms[i] = s.build_ms;
    if (s.graph) {
      st.slot_relations_need_update[i] = DEG_relations_need_update(s.graph);
      st.slot_update_count[i] = int64_t(DEG_get_update_count(s.graph));
      st.slot_active[i] = DEG_is_active(s.graph);
    }
    st.ema_frame_ms[i] = c.ema_frame_ms[i];
  }
  st.syncs = c.sync_count;
  st.invalidations_all = c.invalidations_all;
  st.invalidations_ranged = c.invalidations_ranged;
  st.invalidations_meshes = c.invalidations_meshes;
  st.cap_reapplied = c.cap_reapplied;
  st.scene_frame_reevals = c.scene_frame_reevals;
  st.inspect_ms = c.inspect_ms;
  st.inspections = c.inspections;
  st.inputs_compares = c.inputs_compares;
  st.inputs_unchanged = c.inputs_unchanged;
  st.inputs_changed = c.inputs_changed;
  st.rebuilds_kept = c.rebuilds_kept;
  st.rebuilds_dropped = c.rebuilds_dropped;
  st.topologies_created = c.topologies_created;
  st.weight_capture_ms = c.weight_capture_ms;
  st.weight_captures = c.weight_captures;
  st.graph_has_nla = c.graph_has_nla;
  st.mesh_budget_bytes = c.mesh_budget;
  st.mesh_full = c.mesh_full;
  st.capture_weights = c.capture_weights;
  return st;
}

/** \} */

}  // namespace blender::ed::motion_cache
