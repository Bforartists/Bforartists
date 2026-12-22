/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * Puppet pose tool (BFA), part 2b-1 (#7368): the control scan ("Building Puppet") and its cache.
 * What is measured and the invariants are in `puppet_scan.hh`; this file says how it runs.
 *
 * Why the evaluation runs on the main thread, in slices
 * -----------------------------------------------------
 * Each nudge needs the rig and its meshes evaluated again. A depsgraph evaluation re-reads the
 * ORIGINAL data (copy-on-evaluation), and the nudge has to be written to the original pose
 * channel, because the evaluated copies cannot be re-evaluated without the depsgraph copying the
 * original again (there is no public way to tag one bone, and changing the depsgraph is out of
 * scope for this tool). A worker thread that evaluates would therefore read data the user can edit
 * at the same time (moving a bone, undo, deleting the rig), which is a data race. So the scan is
 * a `wmJob` (status bar progress "Building Puppet", the stop button, killed by File > Open, undo
 * and quit) whose worker thread does nothing but wait, while the real work runs in the job's
 * main-thread timer step (`scan_job_timer_step`), a slice of a few milliseconds per timer tick.
 * Between two slices the event loop runs, so hover, navigation and drawing stay alive; inside a
 * slice nothing else can run, so the nudged value is never seen by anyone.
 *
 * What a slice may keep from the one before: only plain numbers and names. The rig, its meshes and
 * the view layer are re-checked at the start of every slice (`job_still_valid`: still in Main with
 * the same `session_uid`, rig still in Pose Mode, view layer still in the scene), and a pose
 * channel is looked up by name each time it is used (no `bPoseChannel *` is kept: a pose rebuild
 * between two slices would leave it dangling). Undo and file load kill the job before they
 * replace data (`WM_jobs_kill_all` in `ed_undo_step`/`wm_file_read`).
 *
 * The pose changes under a running scan (the user poses the rig, the timeline plays): this is
 * normal and does not restart the scan. The fingerprint deliberately has no pose in it (spec
 * 13.2), so the job notices the new evaluation (the stamp of the meshes), waits until the pose has
 * been quiet for a moment (a transform, a scrub or a playback changes it all the time, and the
 * scan must not compete with that), takes the baseline again (`job_take_baseline`: the same update
 * path as a nudge) and continues with the next control. Controls measured before stay valid: they
 * were measured at another pose, which the spec accepts. The scan also waits while the animation
 * plays
 * (`ED_screen_animation_playing`) and resumes when it stops. A modal operator that edits the pose
 * (transform) is detected by its effect, the stamps changing, not by looking into the window
 * manager's handlers, which has no public API.
 *
 * Duty cycle: a slice does work up to a budget (`PUPPET_SCAN_SLICE_MS`), but checks the budget
 * with the measured cost of one evaluation, so it does not start an evaluation that would end far
 * after it. When one evaluation alone is longer than the budget (heavy rigs: Corrective Smooth,
 * Surface Deform, heavy Geometry Nodes) the scan waits as long as it worked after each slice, so
 * it takes at most half of the time and the UI never falls below half speed. The first slices
 * (graph build, baseline, planning) are separate ticks for the same reason.
 *
 * Threads: nothing is copied for the worker thread, because it touches no Blender data. It reads
 * `PuppetScanJob::finished` and `::progress` (atomics, written by the main thread) and writes the
 * progress into its own `wmJobWorkerStatus`; it exits when the main thread says finished or when
 * the job is stopped or killed. It publishes the address of its status in an atomic pointer, which
 * the main thread reads for the stop button. Everything else - the private depsgraph, the nudges,
 * the arrays of displacements, the finished table, the cache - is created, used and freed on the
 * main thread (`scan_job_free` runs there too).
 *
 * Stopping: three sources, all read by the timer step on the main thread, which then ends the
 * job in that same tick (no table stored, `cancelled` remembered so the hover does not start it
 * again): the stop button (`worker->stop`), `stop_requested` (Esc in the Puppet tool keymap, the
 * `pose.puppet_scan_stop` item) and `G.is_break`. The last one is what a physical Esc key sets
 * (`wm_event_system.cc`, for every Esc in the application, whatever area the mouse is over), and
 * what greys the status bar bar (`interface_template_running_jobs.cc`): without reading it the
 * bar went grey but the scan ran on to the end. The flag is shared and sticky (nobody clears it
 * after a menu was closed with Esc), so it is cleared once when a scan starts, like the upstream
 * jobs (bake, remesh) do, and only a flag set while the scan runs counts. The stop leaves the
 * bar at once and the worker does not report 100 % for a scan that was stopped.
 *
 * The finished table is moved into the cache (`ScanStorage`) on the main thread.
 *
 * Cache: keyed by the `session_uid` of the rig, four rigs, least recently used first out. The
 * fingerprint (see #puppet_scan_fingerprint) says whether a stored table is still valid, so
 * leaving and entering the tool or Pose Mode finds it again and does not scan. "Rebuild Puppet"
 * (`pose.puppet_rebuild`, #puppet_scan_rebuild) throws the table of the rig away and scans again.
 */

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>

#include "MEM_guardedalloc.h"

#include "BLI_kdtree_new.hh"
#include "BLI_listbase.hh"
#include "BLI_map.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_rotation_c.hh"
#include "BLI_math_vector.hh"
#include "BLI_time.hh"

#include "BLT_translation.hh"

#include "DNA_action_types.h"
#include "DNA_anim_types.h"
#include "DNA_armature_types.h"
#include "DNA_constraint_types.h"
#include "DNA_key_types.h"
#include "DNA_mesh_types.h"
#include "DNA_modifier_types.h"
#include "DNA_object_types.h"
#include "DNA_scene_types.h"
#include "DNA_windowmanager_types.h"

#include "BKE_action.hh"
#include "BKE_anim_data.hh"
#include "BKE_constraint.h"
#include "BKE_context.hh"
#include "BKE_global.hh"
#include "BKE_main.hh"
#include "BKE_object.hh"
#include "BKE_object_types.hh"
#include "BKE_pointcache.h"
#include "BKE_scene.hh"

#include "DEG_depsgraph.hh"
#include "DEG_depsgraph_build.hh"
#include "DEG_depsgraph_query.hh"

#include "ANIM_armature.hh"

#include "ED_screen.hh"

#include "WM_api.hh"
#include "WM_types.hh"

#include "puppet_hud.hh" /* BFA - "Building Puppet" panel (#7368) */
#include "puppet_scan.hh"

namespace blender {

/* -------------------------------------------------------------------- */
/** \name Constants
 * \{ */

/** Location nudge = this share of the head height, rotation nudge in radians (spec 3.2). */
static constexpr float PUPPET_LOC_NUDGE_REL = 0.01f;
static constexpr float PUPPET_ROT_NUDGE = 0.04f;
/** Controls whose influence vectors are this alike (cosine) and of similar mass count as one. */
static constexpr float PUPPET_DEDUPE_COS = 0.995f;
/** Influence below this is not stored (the tint is drawn from 0.02 up, see the highlight). */
static constexpr float PUPPET_STORE_MIN = 0.02f;
/**
 * Which controls are measured and offered. The prototype scanned the head and the fingers, found
 * by a head bone name and a hand map; this port has neither (spec 16 "X5"):
 * - a control is measured when it sits in the head region (the top fifth of a standing figure; the
 *   whole rig for a bust or a hand, which have no region) or on skin that belongs to a hand
 *   cluster (see #PuppetCluster, found from the shape of the deform-bone tree),
 * - and it is offered when its core is in the head region and it reaches no more than 1.5 times
 * the region (the head control is the broadest), or when its core is on the hand and it reaches no
 *   more than 0.35 of the region (a finger, the palm).
 * Anything else is a limb or the trunk and belongs to the body tool (sections).
 */
static constexpr float PUPPET_MASS_HAND_MAX = 0.35f;
static constexpr float PUPPET_MASS_REGION_MAX = 1.5f;
/** A control is a hand control when this share of its core (influence above one half) is hand. */
static constexpr float PUPPET_HAND_SHARE = 0.7f;
/**
 * A standing figure: taller than 2.2 times its depth (spec section 3.2, the fallback of the
 * prototype's head region when there is no head bone, which this port never looks for). Measured
 * on the REST pose in the space of the armature (see #job_setup), so a posed, sitting or crouching
 * character, or one whose rig object is rotated, is still a standing figure.
 */
static constexpr float PUPPET_TALL_RATIO = 2.2f;
/**
 * A standing figure is also not wider than it is tall: a person with the arms out is about as wide
 * as tall (measured 0.98 to 1.00 on the T-pose test rigs), a quadruped is longer than tall (1.18
 * for the horse, 1.36 for the dog, which are "tall" by the ratio above because they are narrow).
 */
static constexpr float PUPPET_FIGURE_SPREAD_MAX = 1.1f;
/**
 * A rig that is not a standing figure is a bust, a head, a foot or a wing when its longest side is
 * at most this many times its shortest (measured: heads 1.4-1.5, wings 2.1-2.3, a foot 2.6): it is
 * measured whole. Anything longer (a quadruped 4.3-4.9, a figure modelled lying down 5+) is
 * neither: only the hand clusters are measured and everything else keeps the section hover of
 * part 2a.
 */
static constexpr float PUPPET_BUST_RATIO = 3.0f;
static constexpr float PUPPET_REGION_SHARE = 0.2f;
/** A rig whose skin is more than this share hand is a hand, not a figure with hands. */
static constexpr float PUPPET_MOSTLY_HAND = 0.4f;
/** A control that moves more than this share of a standing figure is the body: its other
 * channels are not measured (they could only add more of the same). */
static constexpr float PUPPET_BODY_SHARE = 0.45f;
/** Cache size (rigs). */
static constexpr int PUPPET_SCAN_CACHE_MAX = 4;
/** Timer step of the job in seconds and default work per step in milliseconds. */
static constexpr double PUPPET_SCAN_TICK = 0.02;
static constexpr double PUPPET_SCAN_SLICE_MS = 12.0;
/** The scan waits this long (seconds) after the pose changed before it measures again. */
static constexpr double PUPPET_SCAN_QUIET = 0.25;

/** \} */

/* -------------------------------------------------------------------- */
/** \name Cache
 * \{ */

struct ScanEntry {
  PuppetControls controls;
  bool has_controls = false;
  /** The fingerprint the rig has now (computed when a stamp changed). */
  uint64_t fp_wanted = 0;
  bool fp_valid = false;
  Vector<PuppetMeshStamp> stamps;
  /** The user stopped the scan of this fingerprint (Esc, stop button): do not start it again. */
  bool cancelled = false;
  uint64_t cancelled_fp = 0;
  /** The scan could not run (private graph gave other meshes): do not try again. */
  bool failed = false;
  uint64_t failed_fp = 0;
};

struct ScanStorage {
  Map<uint, ScanEntry> entries;
  uint64_t use_counter = 0;
  uint64_t version_counter = 0;
};

static ScanStorage *g_scan_storage = nullptr;

static ScanStorage &scan_storage()
{
  if (g_scan_storage == nullptr) {
    g_scan_storage = MEM_new<ScanStorage>(__func__);
  }
  return *g_scan_storage;
}

void puppet_scan_free_all()
{
  MEM_delete(g_scan_storage);
  g_scan_storage = nullptr;
}

float PuppetControlMesh::weight_at(const int control, const int vertex) const
{
  const int a = ctrl_offsets[control];
  const int b = ctrl_offsets[control + 1];
  const int *begin = ctrl_verts.data() + a;
  const int *end = ctrl_verts.data() + b;
  const int *it = std::lower_bound(begin, end, vertex);
  if (it != end && *it == vertex) {
    return ctrl_weights[it - ctrl_verts.data()];
  }
  return 0.0f;
}

const PuppetControls *puppet_controls_find(const Object *ob_arm)
{
  if (g_scan_storage == nullptr) {
    return nullptr;
  }
  const ScanEntry *e = g_scan_storage->entries.lookup_ptr(ob_arm->id.session_uid);
  if (e == nullptr || !e->has_controls || !e->fp_valid || e->controls.fingerprint != e->fp_wanted)
  {
    return nullptr;
  }
  return &e->controls;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Fingerprint
 * \{ */

static inline void hash_mix(uint64_t &h, const uint64_t v)
{
  h ^= v + 0x9e3779b97f4a7c15ull + (h << 6) + (h >> 2);
}

static void hash_float(uint64_t &h, const float f)
{
  uint32_t bits;
  std::memcpy(&bits, &f, sizeof(bits));
  hash_mix(h, bits);
}

static void hash_str(uint64_t &h, const char *str)
{
  uint64_t x = 1469598103934665603ull;
  for (; *str; str++) {
    x = (x ^ uint8_t(*str)) * 1099511628211ull;
  }
  hash_mix(h, x);
}

/** The channels of a pose bone that the scan can nudge: free location and free rotation. */
static void pchan_free_channels(const bPoseChannel &pchan, bool &r_loc, bool &r_rot)
{
  r_loc = false;
  r_rot = false;
  for (int i = 0; i < 3; i++) {
    r_loc |= (pchan.protectflag & (OB_LOCK_LOCX << i)) == 0;
    /* Axis-Angle has no channel here: its rotation is a 4D vector that the nudge does not touch.
     */
    r_rot |= pchan.rotmode != ROT_MODE_AXISANGLE && (pchan.protectflag & (OB_LOCK_ROTX << i)) == 0;
  }
}

/** A pose bone that the scan measures when the rig has custom shapes (`has_shapes`) or not. */
static bool pchan_is_control(const bPoseChannel &pchan, const bool has_shapes)
{
  if (has_shapes && pchan.custom == nullptr) {
    return false;
  }
  bool loc, rot;
  pchan_free_channels(pchan, loc, rot);
  return loc || rot;
}

/** What a driver drives and how: the static parts only (values and the result are animated). */
static void hash_driver(uint64_t &h, const FCurve &fcu)
{
  hash_str(h, fcu.rna_path().c_str());
  hash_mix(h, uint64_t(fcu.array_index));
  if (fcu.driver == nullptr) {
    return;
  }
  hash_mix(h, uint64_t(int(fcu.driver->type)));
  hash_str(h, fcu.driver->expression);
  for (const DriverVar &var : fcu.driver->variables) {
    hash_str(h, var.name);
    hash_mix(h, uint64_t(int(var.type)));
    for (int i = 0; i < var.num_targets && i < 8; i++) {
      const DriverTarget &tar = var.targets[i];
      if (tar.id) {
        hash_str(h, tar.id->name);
      }
      if (tar.rna_path) {
        hash_str(h, tar.rna_path);
      }
      hash_str(h, tar.pchan_name);
      hash_mix(h, uint64_t(int(tar.transChan)));
      hash_mix(h, uint64_t(int(tar.options)));
    }
  }
}

uint64_t puppet_scan_fingerprint(Object *ob_arm, Span<PuppetRigMesh> meshes)
{
  uint64_t h = 0x5c4a17;
  const bArmature *arm = id_cast<bArmature *>(ob_arm->data);
  /* The rig object is NOT in it: not its place, and not its rotation or scale either (an animated
   * object transform would rescan on every frame). The scan measures in the space of the armature,
   * so what the object does in the world does not change the result. */

  bool has_shapes = false;
  if (ob_arm->pose != nullptr) {
    for (const bPoseChannel &pchan : ob_arm->pose->chanbase) {
      if (pchan.custom != nullptr) {
        has_shapes = true;
        break;
      }
    }
    for (bPoseChannel &pchan : ob_arm->pose->chanbase) {
      hash_str(h, pchan.name);
      hash_mix(h, uint64_t(pchan.rotmode));
      hash_mix(h, uint64_t(pchan.protectflag));
      if (pchan.custom != nullptr) {
        hash_str(h, pchan.custom->id.name);
      }
      if (const Bone *bone = pchan.bone_get(*ob_arm)) {
        if (bone->parent) {
          hash_str(h, bone->parent->name);
        }
        /* Only the flags that change what the scan sees: selection and display flags are left
         * out, they change all the time. */
        hash_mix(h, uint64_t(bone->flag & (BONE_NO_DEFORM | BONE_CONNECTED | BONE_HIDDEN_P)));
        /* Visibility only for the bones the scan measures: toggling the collections of the
         * deform, mechanism or tweak bones (done all day on a Rigify rig) must not rescan. */
        if (pchan_is_control(pchan, has_shapes)) {
          hash_mix(h, animrig::bone_is_visible(arm, bone) ? 1 : 0);
        }
        for (int r = 0; r < 4; r++) {
          for (int c = 0; c < 4; c++) {
            hash_float(h, bone->arm_mat[r][c]);
          }
        }
        /* B-Bones (Rigify faces are B-Bones): segments and handles shape the deformation. */
        hash_mix(h, uint64_t(bone->segments));
        hash_mix(h, uint64_t(int(bone->bbone_flag)));
        hash_mix(h, uint64_t(int(bone->bbone_prev_type)));
        hash_mix(h, uint64_t(int(bone->bbone_next_type)));
        hash_mix(h, uint64_t(int(bone->bbone_prev_flag)));
        hash_mix(h, uint64_t(int(bone->bbone_next_flag)));
        if (bone->bbone_prev) {
          hash_str(h, bone->bbone_prev->name);
        }
        if (bone->bbone_next) {
          hash_str(h, bone->bbone_next->name);
        }
      }
      /* Constraints: kind, whether it is switched off, name, what they point at and in which
       * space. The influence is animatable, so it is not part of the key. */
      for (bConstraint &con : pchan.constraints) {
        hash_mix(h, uint64_t(con.type));
        hash_mix(h, uint64_t(con.flag & CONSTRAINT_OFF));
        hash_str(h, con.name);
        hash_mix(h, uint64_t(int(con.ownspace)));
        hash_mix(h, uint64_t(int(con.tarspace)));
        ListBaseT<bConstraintTarget> targets = {nullptr, nullptr};
        if (BKE_constraint_targets_get(&con, &targets) > 0) {
          for (const bConstraintTarget &ct : targets) {
            if (ct.tar) {
              hash_str(h, ct.tar->id.name);
            }
            hash_str(h, ct.subtarget);
            hash_mix(h, uint64_t(int(ct.space)));
          }
        }
        /* Read-only: frees the list without copying anything back. */
        BKE_constraint_targets_flush(&con, &targets, true);
      }
      /* Custom properties: their names, not their values (an animated switch would rescan on
       * every frame). */
      if (pchan.prop != nullptr && pchan.prop->type == IDP_GROUP) {
        for (const IDProperty &prop : pchan.prop->data.group) {
          hash_str(h, prop.name);
          hash_mix(h, uint64_t(prop.type));
        }
      }
    }
  }
  /* Drivers of the rig: what they drive, from what, and how. */
  if (const AnimData *adt = BKE_animdata_from_id(&ob_arm->id)) {
    for (const FCurve &fcu : adt->drivers) {
      hash_driver(h, fcu);
    }
  }

  /* The skin: shape (original positions) and the way the objects sit on the rig. The weights and
   * the modifier stack are in the fingerprint of the skin table, which the caller mixes in. */
  hash_mix(h, uint64_t(meshes.size()));
  for (const PuppetRigMesh &rm : meshes) {
    hash_mix(h, rm.ob_orig->id.session_uid);
    for (int i = 0; i < 3; i++) {
      hash_float(h, rm.ob_orig->scale[i]);
      hash_float(h, rm.ob_orig->rot[i]);
    }
    /* The Armature modifier options that change the influence: Preserve Volume and the others
     * of the deform flags (Invert Vertex Group included), and the vertex group that masks it. */
    for (const ModifierData &md : rm.ob_orig->modifiers) {
      if (md.type == eModifierType_Armature) {
        const ArmatureModifierData &amd = reinterpret_cast<const ArmatureModifierData &>(md);
        hash_mix(h, uint64_t(amd.deformflag));
        hash_str(h, amd.defgrp_name);
      }
    }
    const Mesh *mesh = id_cast<Mesh *>(rm.ob_orig->data);
    hash_mix(h, uint64_t(mesh->verts_num));
    for (const float3 &co : mesh->vert_positions()) {
      hash_float(h, co.x);
      hash_float(h, co.y);
      hash_float(h, co.z);
    }
    /* Shape keys: their names and, when nothing animates them, their values. A key that has
     * animation data (drivers from the pose are the normal case: corrective shapes) changes with
     * every pose, so only the way it is driven counts, never its value. */
    if (const Key *key = mesh->key) {
      const bool animated = key->adt != nullptr;
      for (const KeyBlock &kb : key->block) {
        hash_str(h, kb.name);
        hash_str(h, kb.vgroup);
        if (!animated) {
          hash_float(h, kb.curval);
          hash_mix(h, uint64_t(kb.relative));
        }
      }
      if (animated) {
        for (const FCurve &fcu : key->adt->drivers) {
          hash_driver(h, fcu);
        }
      }
    }
  }
  return h;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Job
 * \{ */

struct ScanMeshInfo {
  Object *ob = nullptr;
  uint uid = 0;
  int verts_num = 0;
  /** Offset of the vertices of this mesh in the concatenated arrays. */
  int offset = 0;
  /**
   * From the space of the mesh object to the space of the ARMATURE object, rotation and scale
   * only (a displacement is a direction). Everything the scan measures is in armature units, so
   * the scale of the rig object (0.01, 100) changes neither the nudge nor the result.
   */
  float4x4 obmat = float4x4::identity();
  /** The evaluated positions of the unnudged rig at the current pose (object space). */
  Array<float3> base;
};

/**
 * One nudge: one channel at a time as the prototype does (the default), or - with the env var
 * `BFA_PUPPET_SCAN_COMBINED`, a test and tuning switch read only when `BFA_PUPPET_DEBUG` is set -
 * the free location channels together and the free rotation channels together (each axis with its
 * own share so that two axes can never cancel exactly): about a third of the evaluations,
 * measured to give about the same influence (see the report of #7368). `vec` is the direction in
 * local axes: armature units for a location, a rotation vector for a rotation.
 */
struct ScanChannel {
  bool rotation = false;
  float vec[3] = {0.0f, 0.0f, 0.0f};
};

/** What is measured of one control. By name: no pose channel pointer is kept across slices. */
struct ScanControlPlan {
  std::string name;
  Vector<ScanChannel> channels;
};

/** One measured control: sparse influence over the concatenated vertices, plus its size. */
struct ScanRow {
  std::string name;
  Vector<int> verts;
  Vector<float> weights;
  float weight_sum = 0.0f;
  /** Centre height of the vertices with influence above one half (rest pose, armature space). */
  float center_z = 0.0f;
  /** Share of the vertices with influence above one half that belong to a hand cluster. */
  float cluster_share = 0.0f;
};

/** Which part of the rig is measured (decided from the REST pose, see #job_setup). */
enum class ScanRegion : uint8_t {
  /** A standing figure: the head region (top fifth) and the hand clusters. */
  Figure,
  /** A bust, a head or a hand: everything. */
  Whole,
  /** Anything else (a quadruped, a figure modelled lying down): the hand clusters only. */
  HandsOnly,
};

struct PuppetScanJob {
  Main *bmain = nullptr;
  wmWindowManager *wm = nullptr;
  Scene *scene = nullptr;
  ViewLayer *view_layer = nullptr;
  Object *ob_arm = nullptr;
  uint arm_uid = 0;
  uint64_t fingerprint = 0;

  Vector<ScanMeshInfo> meshes;
  int verts_total = 0;
  /** Main viewport update counts of the meshes when last looked at, to see the pose change. */
  Vector<uint64_t> seen_update;
  /** The pose changed since the baseline was taken. */
  bool pose_dirty = false;

  Depsgraph *graph = nullptr;
  /** What the private graph was built from, to build the relations again (see below). */
  Vector<ID *> ids;
  /** Init: graph, Setup: baseline and region, Plan: the controls, Run: the nudges. */
  enum class State : uint8_t { Init, Setup, Plan, Run, Done } state = State::Init;

  Vector<ScanControlPlan> plan;
  int next_control = 0;
  int next_channel = 0;
  Array<float> best2;
  bool body_level = false;

  ScanRegion region = ScanRegion::Whole;
  /** Reference height of the nudge and of the head region, in armature units. */
  float head_h = 1.0f;
  float floor_z = 0.0f;
  int ref_verts = 1;
  bool any_cluster = false;

  Vector<ScanRow> rows;
  /** Per concatenated vertex: the hand cluster of its owner section, -1 for none (see
   * #PuppetCluster). */
  Array<int> vertex_cluster;
  /** Per concatenated vertex: its REST position in armature space (see #job_setup). */
  Array<float3> rest_co;
  bool per_channel = false;
  int controls_skipped_far = 0;
  int meshes_skipped_cache = 0;

  /* Numbers. */
  int evaluations = 0;
  int rebases = 0;
  int skipped_body = 0;
  double started = 0.0;
  double busy_ms = 0.0;
  double slice_start = 0.0;
  /** The first slices (graph build, baseline and planning) are blocks of this total length, and
   * the longest of them. */
  double init_ms = 0.0;
  double init_block_ms = 0.0;
  double slice_ms = PUPPET_SCAN_SLICE_MS;
  /** Moving average of one nudge (nudge, evaluation, measure) in seconds. */
  double eval_avg_s = 0.0;
  /** No work before this time (seconds): the pose is changing, or the duty cycle. */
  double resume_at = 0.0;

  /** The Esc key of the tool keymap (`pose.puppet_scan_stop`) asked for the end. */
  bool stop_requested = false;
  /** Set by the worker; read on the main thread for the stop button. */
  std::atomic<wmJobWorkerStatus *> worker = nullptr;
  /** Main thread says "finished" to the waiting worker. */
  std::atomic<bool> finished = false;
  /** The table was stored (as opposed to stopped, failed or stale). */
  bool completed = false;
  /** Test hook (`BFA_PUPPET_BREAK_TICK`): set `G.is_break` at this tick, like a physical Esc. */
  int debug_break_tick = -1;
  int ticks = 0;
  bool debug_break_done = false;
  std::atomic<float> progress = 0.0f;
};

/** The running job (one at a time), so the cache can say "running". */
static PuppetScanJob *g_running_job = nullptr;

PuppetScanState puppet_scan_state(const Object *ob_arm)
{
  const uint key = ob_arm->id.session_uid;
  if (g_running_job != nullptr && g_running_job->arm_uid == key && !g_running_job->finished) {
    return PuppetScanState::Running;
  }
  if (g_scan_storage == nullptr) {
    return PuppetScanState::None;
  }
  const ScanEntry *e = g_scan_storage->entries.lookup_ptr(key);
  if (e == nullptr) {
    return PuppetScanState::None;
  }
  if (puppet_controls_find(ob_arm) != nullptr) {
    return PuppetScanState::Ready;
  }
  if (e->fp_valid && e->cancelled && e->cancelled_fp == e->fp_wanted) {
    return PuppetScanState::Cancelled;
  }
  if (e->fp_valid && e->failed && e->failed_fp == e->fp_wanted) {
    return PuppetScanState::Failed;
  }
  return PuppetScanState::None;
}

static bool object_in_main(const Main *bmain, const Object *ob, const uint uid)
{
  for (const Object &candidate : bmain->objects) {
    if (&candidate == ob) {
      return candidate.id.session_uid == uid;
    }
  }
  return false;
}

/** All the checks a slice makes before it touches anything, see the file header. */
static bool job_still_valid(PuppetScanJob *job)
{
  /* The job keeps the scene and the view layer as raw pointers and nothing kills it when a view
   * layer is deleted, and a graph built from a freed view layer would read freed memory. */
  if (BLI_findindex(&job->bmain->scenes, job->scene) < 0 ||
      BLI_findindex(&job->scene->view_layers, job->view_layer) < 0)
  {
    return false;
  }
  if (!object_in_main(job->bmain, job->ob_arm, job->arm_uid)) {
    return false;
  }
  if ((job->ob_arm->mode & OB_MODE_POSE) == 0 || job->ob_arm->pose == nullptr) {
    return false;
  }
  const bArmature *arm = id_cast<bArmature *>(job->ob_arm->data);
  if (arm->edbo != nullptr) {
    return false;
  }
  for (const ScanMeshInfo &mi : job->meshes) {
    if (!object_in_main(job->bmain, mi.ob, mi.uid)) {
      return false;
    }
  }
  return true;
}

/**
 * The viewport evaluated the meshes again: the pose changed under the scan. That does not stop
 * the scan (see the file header): it is noted, and the scan waits until the pose has been quiet.
 */
static void job_check_pose_change(PuppetScanJob *job, const double now)
{
  Depsgraph *main_graph = BKE_scene_get_depsgraph(job->scene, job->view_layer);
  if (main_graph == nullptr) {
    return;
  }
  bool changed = false;
  for (int i = 0; i < job->meshes.size(); i++) {
    const Object *ob_eval = DEG_get_evaluated(main_graph, job->meshes[i].ob);
    const uint64_t update = ob_eval ? uint64_t(ob_eval->runtime->last_update_geometry) : 0;
    if (update != job->seen_update[i]) {
      job->seen_update[i] = update;
      changed = true;
    }
  }
  if (changed) {
    job->pose_dirty = true;
    job->resume_at = std::max(job->resume_at, now + PUPPET_SCAN_QUIET);
  }
}

/** Free the private graph (also the job's free callback, so a kill never leaks it). */
static void job_free_graph(PuppetScanJob *job)
{
  if (job->graph != nullptr) {
    DEG_graph_free(job->graph);
    job->graph = nullptr;
  }
}

static void scan_job_free(void *customdata)
{
  PuppetScanJob *job = static_cast<PuppetScanJob *>(customdata);
  if (puppet_debug_enabled()) {
    std::printf("PUPPET_SCAN|job_gone\n");
    std::fflush(stdout);
  }
  job_free_graph(job);
  if (g_running_job == job) {
    g_running_job = nullptr;
    /* BFA - a killed job (undo, file load) takes the panel away too (#7368). */
    puppet_hud_scan_ended();
  }
  MEM_delete(job);
}

/**
 * Tag the rig and evaluate the private graph. The one update path of the baseline AND of every
 * nudge: the evaluation of an animated rig differs from the one before when a pose edit is not
 * keyed. The first evaluation of a graph runs the animation system, a geometry tag afterwards
 * only copies the original data again (the animation relations do not flush), so the baseline
 * must come through this function too, or it is the KEYED pose and the nudges are the unkeyed
 * one, and every control then measures the tweak.
 *
 * The tag is a side-effect REQUEST, not a user edit (`DEG_graph_id_tag_update` would be one): a
 * user edit flushes along the relations to the point caches of every simulation on the rig and
 * marks them outdated, and cloth shares that cache with the original object (see the invariants
 * in `puppet_scan.hh`).
 */
static void job_evaluate_tagged(PuppetScanJob *job)
{
  /* Any operator that changes relations (a mode change, a constraint, an object added anywhere)
   * tags the relations of ALL depsgraphs, ours included, while no slice runs. Evaluating a graph
   * with tagged relations is not allowed (it asserts, and in a release build it would walk stale
   * relations), so they are built again from the same IDs first. The checks at the start of the
   * slice have already made sure that those IDs are alive. */
  if (DEG_relations_need_update(job->graph)) {
    DEG_graph_build_from_ids(job->graph, job->ids);
  }
  DEG_id_tag_update_for_side_effect_request(job->graph, &job->ob_arm->id, ID_RECALC_GEOMETRY);
  DEG_evaluate_on_refresh(job->graph);
  job->evaluations++;
}

/**
 * Add the squared displacement of every vertex (armature space) to `best2` (max). Returns false
 * when the evaluated meshes do not have the vertex counts the scan started with.
 */
static bool job_measure(PuppetScanJob *job)
{
  for (const ScanMeshInfo &mi : job->meshes) {
    const Object *ob_eval = DEG_get_evaluated(job->graph, mi.ob);
    const Mesh *mesh = ob_eval ? BKE_object_get_evaluated_mesh(ob_eval) : nullptr;
    if (mesh == nullptr || mesh->verts_num != mi.verts_num) {
      return false;
    }
    const Span<float3> positions = mesh->vert_positions();
    float *best = job->best2.data() + mi.offset;
    for (const int v : positions.index_range()) {
      const float3 d = math::transform_direction(mi.obmat, positions[v] - mi.base[v]);
      const float d2 = math::dot(d, d);
      if (d2 > best[v]) {
        best[v] = d2;
      }
    }
  }
  return true;
}

/**
 * Evaluate the rig as it is now, through the update path of the nudges (#job_evaluate_tagged), and
 * keep the positions as the baseline. `first`: also learn the vertex counts (init), else they must
 * be the same as before.
 */
static bool job_take_baseline(PuppetScanJob *job, const bool first)
{
  job_evaluate_tagged(job);
  for (ScanMeshInfo &mi : job->meshes) {
    const Object *ob_eval = DEG_get_evaluated(job->graph, mi.ob);
    const Mesh *mesh = ob_eval ? BKE_object_get_evaluated_mesh(ob_eval) : nullptr;
    if (mesh == nullptr || mesh->verts_num == 0) {
      return false;
    }
    if (first) {
      mi.verts_num = mesh->verts_num;
      mi.base = Array<float3>(mesh->vert_positions());
    }
    else {
      if (mesh->verts_num != mi.verts_num) {
        return false;
      }
      mi.base.as_mutable_span().copy_from(mesh->vert_positions());
    }
  }
  return true;
}

/** Init block 1: the private graph and its first evaluation (the animation runs here). */
static bool job_init_graph(PuppetScanJob *job)
{
  Depsgraph *graph = DEG_graph_new(job->bmain, job->scene, job->view_layer, DAG_EVAL_VIEWPORT);
  job->graph = graph;
  job->ids.append(&job->ob_arm->id);
  for (const ScanMeshInfo &mi : job->meshes) {
    job->ids.append(&mi.ob->id);
  }
  DEG_graph_build_from_ids(graph, job->ids);
  DEG_evaluate_on_framechange(graph, BKE_scene_frame_get(job->scene));
  job->evaluations++;
  return true;
}

/**
 * Init block 2: the baseline, the rest pose of the skin, the hand clusters and which part of the
 * rig is measured.
 *
 * Tallness and the head region come from the REST pose in the space of the ARMATURE, not from the
 * evaluated pose in the world: the character may be sitting, crouching or lying in the pose it has
 * when the scan starts, and the rig object may be rotated, but its rest pose is how it was built.
 * The positions of the original mesh are the rest pose when the evaluated mesh has the same vertex
 * count (the Armature modifier is what poses them); a modifier that changes the count
 * (Subdivision, Mirror before the Armature one) leaves only the evaluated positions, which are
 * posed: then the pose at the start of the scan is the best that is known.
 */
static bool job_setup(PuppetScanJob *job)
{
  if (!job_take_baseline(job, true)) {
    return false;
  }
  job->pose_dirty = false;

  const float4x4 arm_world = job->ob_arm->object_to_world();
  const float4x4 arm_inv = math::invert(arm_world);
  int total = 0;
  for (ScanMeshInfo &mi : job->meshes) {
    const Object *ob_eval = DEG_get_evaluated(job->graph, mi.ob);
    mi.offset = total;
    total += mi.verts_num;
    mi.obmat = arm_inv * float4x4(ob_eval->object_to_world());
    mi.obmat[3] = float4(0.0f, 0.0f, 0.0f, 1.0f);
  }
  job->verts_total = total;
  job->best2 = Array<float>(total, 0.0f);

  /* Rest positions in armature space, and their extent. */
  job->rest_co = Array<float3>(total);
  float3 lo(FLT_MAX), hi(-FLT_MAX);
  for (const ScanMeshInfo &mi : job->meshes) {
    const Object *ob_eval = DEG_get_evaluated(job->graph, mi.ob);
    const float4x4 to_arm = arm_inv * float4x4(ob_eval->object_to_world());
    const Mesh *orig = id_cast<Mesh *>(mi.ob->data);
    const bool orig_is_rest = orig->verts_num == mi.verts_num;
    const Span<float3> source = orig_is_rest ? orig->vert_positions() : mi.base.as_span();
    for (const int v : IndexRange(mi.verts_num)) {
      const float3 co = math::transform_point(to_arm, source[v]);
      job->rest_co[mi.offset + v] = co;
      lo = math::min(lo, co);
      hi = math::max(hi, co);
    }
  }

  /* Where the skin belongs to a hand: the cluster of the section that owns each vertex (the
   * deform-bone tree shape, no names, see #PuppetCluster). Empty when the rig has none. */
  job->vertex_cluster = Array<int>(total, -1);
  job->any_cluster = false;
  if (const PuppetSkin *skin = puppet_skin_find(job->ob_arm)) {
    for (const ScanMeshInfo &mi : job->meshes) {
      for (const PuppetSkinMesh &sm : skin->meshes) {
        if (sm.ob_uid != mi.uid || sm.verts_num != mi.verts_num) {
          continue;
        }
        for (const int v : IndexRange(mi.verts_num)) {
          const int owner = sm.owner[v];
          if (owner >= 0 && owner < skin->section_cluster.size() &&
              skin->section_cluster[owner] >= 0)
          {
            job->vertex_cluster[mi.offset + v] = skin->section_cluster[owner];
            job->any_cluster = true;
          }
        }
      }
    }
  }
  const float3 extent = hi - lo;
  const float height = extent.z;
  const float depth = std::min(extent.x, extent.y);
  /* A standing figure is tall AND mostly not hand: a hand held up is as tall as it is thin, but
   * it IS a hand cluster, and a figure has hands that are a small part of it. */
  int hand_verts = 0;
  for (const int c : job->vertex_cluster) {
    hand_verts += c >= 0 ? 1 : 0;
  }
  const bool mostly_hand = float(hand_verts) > PUPPET_MOSTLY_HAND * float(std::max(total, 1));
  const float longest = std::max(extent.x, std::max(extent.y, extent.z));
  const float shortest = std::min(extent.x, std::min(extent.y, extent.z));
  if (mostly_hand) {
    job->region = ScanRegion::Whole;
  }
  else if (height > PUPPET_TALL_RATIO * depth &&
           std::max(extent.x, extent.y) <= PUPPET_FIGURE_SPREAD_MAX * height)
  {
    job->region = ScanRegion::Figure;
  }
  else if (longest <= PUPPET_BUST_RATIO * std::max(shortest, 1.0e-6f)) {
    job->region = ScanRegion::Whole;
  }
  else {
    job->region = ScanRegion::HandsOnly;
  }

  switch (job->region) {
    case ScanRegion::Figure: {
      job->floor_z = hi.z - PUPPET_REGION_SHARE * height;
      job->head_h = hi.z - job->floor_z;
      int in_region = 0;
      for (const float3 &co : job->rest_co) {
        in_region += co.z >= job->floor_z ? 1 : 0;
      }
      job->ref_verts = std::max(in_region, 1);
      break;
    }
    case ScanRegion::Whole:
      job->head_h = longest;
      job->ref_verts = std::max(total, 1);
      break;
    case ScanRegion::HandsOnly:
      /* The size of a head of this body, as for a figure: a fifth of its length. */
      job->head_h = PUPPET_REGION_SHARE * longest;
      job->ref_verts = std::max(int(PUPPET_REGION_SHARE * float(total)), 1);
      break;
  }
  job->head_h = std::max(job->head_h, 1.0e-4f);
  return true;
}

/**
 * Init block 3: the controls: visible pose bones that have a free location or rotation channel
 * and, when the rig has custom shapes, a shape (spec 3.2). Nothing is excluded by name.
 */
static void job_plan(PuppetScanJob *job)
{
  const bArmature *arm = id_cast<bArmature *>(job->ob_arm->data);
  bool has_shapes = false;
  for (const bPoseChannel &pchan : job->ob_arm->pose->chanbase) {
    if (pchan.custom != nullptr) {
      has_shapes = true;
      break;
    }
  }
  /* What skin a control sits on: the nearest skin vertex (rest pose) to the middle of its bone at
   * rest. A k-d tree: a linear search per bone is bones x vertices. */
  std::unique_ptr<KDTree<float3>> tree;
  if (job->any_cluster && job->region != ScanRegion::Whole) {
    tree = std::make_unique<KDTree<float3>>(job->rest_co.as_span());
  }

  job->per_channel = true;
  if (puppet_debug_enabled() && std::getenv("BFA_PUPPET_SCAN_COMBINED") != nullptr) {
    job->per_channel = false;
  }
  const float share[3] = {1.0f, 0.8f, 0.6f};
  for (const bPoseChannel &pchan : job->ob_arm->pose->chanbase) {
    const Bone *bone = pchan.bone_get(*job->ob_arm);
    if (bone == nullptr || !animrig::bone_is_visible(arm, bone)) {
      continue;
    }
    if (!pchan_is_control(pchan, has_shapes)) {
      continue;
    }
    ScanControlPlan plan;
    ScanChannel loc, rot;
    loc.rotation = false;
    rot.rotation = true;
    bool any_loc = false, any_rot = false;
    for (int i = 0; i < 3; i++) {
      if ((pchan.protectflag & (OB_LOCK_LOCX << i)) == 0) {
        loc.vec[i] = share[i];
        any_loc = true;
        if (job->per_channel) {
          ScanChannel one;
          one.vec[i] = 1.0f;
          plan.channels.append(one);
        }
      }
    }
    if (pchan.rotmode != ROT_MODE_AXISANGLE) {
      for (int i = 0; i < 3; i++) {
        if ((pchan.protectflag & (OB_LOCK_ROTX << i)) == 0) {
          rot.vec[i] = share[i];
          any_rot = true;
          if (job->per_channel) {
            ScanChannel one;
            one.rotation = true;
            one.vec[i] = 1.0f;
            plan.channels.append(one);
          }
        }
      }
    }
    if (!job->per_channel) {
      if (any_loc) {
        plan.channels.append(loc);
      }
      if (any_rot) {
        plan.channels.append(rot);
      }
    }
    if (plan.channels.is_empty()) {
      continue;
    }
    /* Which controls are worth measuring (the prototype measured the head and the fingers): the
     * control sits in the head region, or on skin that belongs to a hand. A bust, a hand has no
     * region and measures everything; a rig that is neither measures the hand clusters only. */
    if (job->region != ScanRegion::Whole) {
      const float3 centre = (float3(bone->arm_head) + float3(bone->arm_tail)) * 0.5f;
      bool wanted = job->region == ScanRegion::Figure && centre.z >= job->floor_z;
      if (!wanted && tree) {
        const int nearest = tree->find_nearest(centre);
        wanted = nearest >= 0 && job->vertex_cluster[nearest] >= 0;
      }
      if (!wanted) {
        job->controls_skipped_far++;
        continue;
      }
    }
    plan.name = pchan.name;
    job->plan.append(std::move(plan));
  }
}

/** The channels of one pose bone that a nudge touches, to put back exactly. */
struct PchanSnapshot {
  float loc[3];
  float quat[4];
  float eul[3];
  explicit PchanSnapshot(const bPoseChannel &pchan)
  {
    std::memcpy(loc, pchan.loc, sizeof(loc));
    std::memcpy(quat, pchan.quat, sizeof(quat));
    std::memcpy(eul, pchan.eul, sizeof(eul));
  }
  void restore(bPoseChannel &pchan) const
  {
    std::memcpy(pchan.loc, loc, sizeof(loc));
    std::memcpy(pchan.quat, quat, sizeof(quat));
    std::memcpy(pchan.eul, eul, sizeof(eul));
  }
};

static void pchan_nudge(bPoseChannel &pchan,
                        const PchanSnapshot &snap,
                        const ScanChannel &channel,
                        const float amount)
{
  if (!channel.rotation) {
    for (int i = 0; i < 3; i++) {
      pchan.loc[i] = snap.loc[i] + channel.vec[i] * amount;
    }
    return;
  }
  /* Rotation about the local axes, composed onto the start value (as the prototype does). */
  float rotvec[3] = {channel.vec[0] * amount, channel.vec[1] * amount, channel.vec[2] * amount};
  const float angle = std::sqrt(rotvec[0] * rotvec[0] + rotvec[1] * rotvec[1] +
                                rotvec[2] * rotvec[2]);
  if (angle < 1.0e-12f) {
    return;
  }
  const float axis[3] = {rotvec[0] / angle, rotvec[1] / angle, rotvec[2] / angle};
  float dq[4];
  axis_angle_normalized_to_quat(dq, axis, angle);
  if (pchan.rotmode == ROT_MODE_QUAT) {
    mul_qt_qtqt(pchan.quat, snap.quat, dq);
  }
  else {
    float q0[4], q1[4];
    eulO_to_quat(q0, snap.eul, pchan.rotmode);
    mul_qt_qtqt(q1, q0, dq);
    quat_to_compatible_eulO(pchan.eul, snap.eul, pchan.rotmode, q1);
  }
}

/** Sparse row from the squared displacements in `best2`, and the peak. False when nothing moved.
 */
static bool job_make_row(PuppetScanJob *job, const ScanControlPlan &plan, ScanRow &r_row)
{
  float peak2 = 0.0f;
  for (const float d2 : job->best2) {
    peak2 = std::max(peak2, d2);
  }
  if (peak2 < 1.0e-12f) {
    return false;
  }
  const float inv = 1.0f / std::sqrt(peak2);
  r_row.name = plan.name;
  double z_sum = 0.0;
  int z_count = 0;
  int in_cluster = 0;
  for (const ScanMeshInfo &mi : job->meshes) {
    for (const int v : IndexRange(mi.verts_num)) {
      const float w = std::min(std::sqrt(job->best2[mi.offset + v]) * inv, 1.0f);
      if (w < PUPPET_STORE_MIN) {
        continue;
      }
      r_row.verts.append(mi.offset + v);
      r_row.weights.append(w);
      r_row.weight_sum += w;
      if (w >= 0.5f) {
        z_sum += job->rest_co[mi.offset + v].z;
        z_count++;
        in_cluster += job->vertex_cluster[mi.offset + v] >= 0 ? 1 : 0;
      }
    }
  }
  r_row.center_z = z_count > 0 ? float(z_sum / z_count) : 0.0f;
  r_row.cluster_share = z_count > 0 ? float(in_cluster) / float(z_count) : 0.0f;
  return !r_row.verts.is_empty();
}

enum class ScanChannelResult : uint8_t {
  Ok,
  /** The evaluated meshes are not what the scan started with: it cannot go on. */
  Failed,
  /** The pose channel is gone (the pose was rebuilt): not a failure, the rig changed. */
  Stale,
};

/** Measure the next channel. */
static ScanChannelResult job_scan_channel(PuppetScanJob *job)
{
  const ScanControlPlan &plan = job->plan[job->next_control];
  const ScanChannel channel = plan.channels[job->next_channel];
  /* By name, every time: a pose channel pointer from an earlier slice may be gone. */
  bPoseChannel *pchan = BKE_pose_channel_find_name(job->ob_arm->pose, plan.name.c_str());
  if (pchan == nullptr) {
    return ScanChannelResult::Stale;
  }
  const PchanSnapshot snap(*pchan);

  /* Armature units: head_h was measured in the space of the armature, and a pose channel location
   * is in the same units whatever the scale of the rig object is. */
  const float amount = channel.rotation ? PUPPET_ROT_NUDGE : PUPPET_LOC_NUDGE_REL * job->head_h;
  /* The nudge is on the original pose channel only while the private graph evaluates. */
  pchan_nudge(*pchan, snap, channel, amount);
  job_evaluate_tagged(job);
  const bool ok = job_measure(job);
  snap.restore(*pchan);
  if (!ok) {
    return ScanChannelResult::Failed;
  }
  /* A standing figure: a control that moves most of the figure is the body. */
  if (job->region == ScanRegion::Figure && job->next_channel == 0) {
    int moved = 0;
    float peak2 = 0.0f;
    for (const float d2 : job->best2) {
      peak2 = std::max(peak2, d2);
    }
    const float lim2 = peak2 * 0.0025f; /* 5 percent of the peak displacement */
    for (const float d2 : job->best2) {
      moved += (d2 > lim2 && peak2 > 1.0e-12f) ? 1 : 0;
    }
    job->body_level = float(moved) > PUPPET_BODY_SHARE * float(job->verts_total);
  }
  return ScanChannelResult::Ok;
}

/** Remove the near-duplicates and the controls that are not offered, sort small to big. */
static void job_finish(PuppetScanJob *job, ScanEntry &entry, ScanStorage &storage)
{
  const double finish_t0 = BLI_time_now_seconds();
  PuppetControls result;
  result.controls_measured = int(job->rows.size());
  result.evaluations = job->evaluations;

  const float n_all = float(std::max(job->verts_total, 1));
  const float n_ref = float(job->ref_verts);

  struct Kept {
    int row;
    float mass;
    float mean;
  };
  Vector<Kept> kept;
  Vector<float> norms;

  for (const int i : job->rows.index_range()) {
    const ScanRow &row = job->rows[i];
    const float mass = row.weight_sum / n_ref;
    const float mean = row.weight_sum / n_all;
    /* Which controls are offered: a control in the head region that reaches no more than 1.5
     * times the region (PUPPET_MASS_REGION_MAX), or one on a hand that reaches no more than
     * PUPPET_MASS_HAND_MAX. A bust is all "head region"; a rig that is neither a figure nor a bust
     * only has hands. */
    const bool in_region = job->region == ScanRegion::Whole ||
                           (job->region == ScanRegion::Figure && row.center_z >= job->floor_z);
    const bool on_hand = row.cluster_share >= PUPPET_HAND_SHARE;
    const bool offered = (in_region && mass <= PUPPET_MASS_REGION_MAX) ||
                         (on_hand && mass <= PUPPET_MASS_HAND_MAX);
    if (!offered) {
      result.controls_dropped_broad++;
      continue;
    }
    /* Near duplicates: cosine of the influence vectors above the limit and a similar mean. */
    float norm2 = 0.0f;
    for (const float w : row.weights) {
      norm2 += w * w;
    }
    const float norm = std::sqrt(norm2) + 1.0e-9f;
    bool duplicate = false;
    for (const int k : kept.index_range()) {
      const Kept &other = kept[k];
      if (std::abs(mean - other.mean) >= 0.05f * std::max(other.mean, 1.0e-3f)) {
        continue;
      }
      /* Dot product of two sorted sparse vectors. */
      const ScanRow &o = job->rows[other.row];
      float dot = 0.0f;
      int a = 0, b = 0;
      while (a < row.verts.size() && b < o.verts.size()) {
        if (row.verts[a] == o.verts[b]) {
          dot += row.weights[a] * o.weights[b];
          a++;
          b++;
        }
        else if (row.verts[a] < o.verts[b]) {
          a++;
        }
        else {
          b++;
        }
      }
      if (dot / (norm * norms[k]) > PUPPET_DEDUPE_COS) {
        duplicate = true;
        break;
      }
    }
    if (duplicate) {
      result.controls_dropped_duplicate++;
      continue;
    }
    kept.append({i, mass, mean});
    norms.append(norm);
  }
  /* Small to big: a candidate list at one vertex is then already ordered (spec 5.2). */
  std::stable_sort(
      kept.begin(), kept.end(), [](const Kept &a, const Kept &b) { return a.mass < b.mass; });

  const int controls_num = int(kept.size());
  for (const Kept &k : kept) {
    result.names.append(job->rows[k.row].name);
    result.mass.append(k.mass);
    result.on_hand.append(job->rows[k.row].cluster_share >= PUPPET_HAND_SHARE ? 1 : 0);
  }
  for (const ScanMeshInfo &mi : job->meshes) {
    PuppetControlMesh cm;
    cm.ob_uid = mi.uid;
    cm.verts_num = mi.verts_num;
    cm.ctrl_offsets = Array<int>(controls_num + 1, 0);
    Array<int> vert_counts(mi.verts_num, 0);
    for (const int c : IndexRange(controls_num)) {
      cm.ctrl_offsets[c] = int(cm.ctrl_verts.size());
      const ScanRow &row = job->rows[kept[c].row];
      for (const int i : row.verts.index_range()) {
        const int v = row.verts[i] - mi.offset;
        if (v < 0 || v >= mi.verts_num) {
          continue;
        }
        cm.ctrl_verts.append(v);
        cm.ctrl_weights.append(row.weights[i]);
        if (row.weights[i] >= PUPPET_PICK_MIN_BROAD) {
          vert_counts[v]++;
        }
      }
    }
    cm.ctrl_offsets[controls_num] = int(cm.ctrl_verts.size());
    /* Vertex major lists, controls in ascending order (= mass order). */
    cm.vert_offsets = Array<int>(mi.verts_num + 1, 0);
    for (const int v : IndexRange(mi.verts_num)) {
      cm.vert_offsets[v + 1] = cm.vert_offsets[v] + vert_counts[v];
    }
    cm.vert_controls.resize(cm.vert_offsets[mi.verts_num]);
    cm.vert_weights.resize(cm.vert_offsets[mi.verts_num]);
    Array<int> fill(mi.verts_num, 0);
    for (const int c : IndexRange(controls_num)) {
      for (int i = cm.ctrl_offsets[c]; i < cm.ctrl_offsets[c + 1]; i++) {
        if (cm.ctrl_weights[i] < PUPPET_PICK_MIN_BROAD) {
          continue;
        }
        const int v = cm.ctrl_verts[i];
        const int at = cm.vert_offsets[v] + fill[v]++;
        cm.vert_controls[at] = c;
        cm.vert_weights[at] = cm.ctrl_weights[i];
      }
    }
    result.meshes.append(std::move(cm));
  }

  result.fingerprint = job->fingerprint;
  result.version = ++storage.version_counter;
  result.last_use = ++storage.use_counter;
  result.scan_ms = (BLI_time_now_seconds() - job->started) * 1000.0;
  entry.controls = std::move(result);
  entry.has_controls = true;
  entry.failed = false;
  entry.cancelled = false;

#ifndef NDEBUG
  if (const char *dump_path = std::getenv("BFA_PUPPET_DUMP")) {
    /* Debug builds only (a release build has no such switch: it would write to any path from the
     * environment). The influence of every offered control as dense float32, preceded by its
     * name, to compare two scans. */
    if (FILE *f = std::fopen(dump_path, "wb")) {
      for (int c = 0; c < int(entry.controls.names.size()); c++) {
        std::fprintf(f, "%s\n", entry.controls.names[c].c_str());
        const ScanRow *found = nullptr;
        for (const ScanRow &row : job->rows) {
          if (row.name == entry.controls.names[c]) {
            found = &row;
          }
        }
        Array<float> dense(job->verts_total, 0.0f);
        if (found) {
          for (const int i : found->verts.index_range()) {
            dense[found->verts[i]] = found->weights[i];
          }
        }
        std::fwrite(dense.data(), sizeof(float), dense.size(), f);
        std::fprintf(f, "\n");
      }
      std::fclose(f);
    }
  }
#endif
  if (puppet_debug_enabled()) {
    if (std::getenv("BFA_PUPPET_DEBUG_CONTROLS")) {
      /* For tuning only: every measured control with its size and height, kept or not. */
      for (const ScanRow &row : job->rows) {
        std::printf("PUPPET_CTRL|%s|mass=%.4f|cz=%.3f|n=%d\n",
                    row.name.c_str(),
                    row.weight_sum / n_ref,
                    row.center_z,
                    int(row.verts.size()));
      }
      for (const std::string &name : entry.controls.names) {
        std::printf("PUPPET_KEPT|%s\n", name.c_str());
      }
    }
    const PuppetControls &c = entry.controls;
    std::printf(
        "PUPPET_SCAN|done|wall_ms=%.1f|busy_ms=%.1f|init_ms=%.1f|init_block_ms=%.1f|evals=%d|"
        "rebases=%d|measured=%d|kept=%d|dup=%d|broad=%d|skipped_body=%d|skipped_far=%d|"
        "skipped_cache=%d|mode=%s|verts=%d|ref_verts=%d|tall=%d|region=%d|head_h=%.4f|finish_ms=%."
        "1f\n",
        c.scan_ms,
        job->busy_ms + (BLI_time_now_seconds() - job->slice_start) * 1000.0,
        job->init_ms,
        job->init_block_ms,
        job->evaluations,
        job->rebases,
        c.controls_measured,
        int(c.names.size()),
        c.controls_dropped_duplicate,
        c.controls_dropped_broad,
        job->skipped_body,
        job->controls_skipped_far,
        job->meshes_skipped_cache,
        job->per_channel ? "per_channel" : "combined",
        job->verts_total,
        job->ref_verts,
        job->region == ScanRegion::Figure ? 1 : 0,
        int(job->region),
        job->head_h,
        (BLI_time_now_seconds() - finish_t0) * 1000.0);
    std::fflush(stdout);
  }
}

/** Stop the scan for good: free the graph, tell the worker to leave. */
static void job_end(PuppetScanJob *job)
{
  job_free_graph(job);
  job->state = PuppetScanJob::State::Done;
  job->finished = true;
  /* BFA - the "Building Puppet" panel goes at once, after a stop as well as at the end (#7368). */
  puppet_hud_scan_ended();
}

static void job_fail(PuppetScanJob *job, ScanEntry &entry)
{
  entry.failed = true;
  entry.failed_fp = job->fingerprint;
  job_end(job);
}

static void job_run_slice(PuppetScanJob *job)
{
  const double t0 = BLI_time_now_seconds();
  job->slice_start = t0;
  ScanStorage &storage = scan_storage();
  ScanEntry *entry = storage.entries.lookup_ptr(job->arm_uid);

  /* The stop button (the worker publishes the address of its status) and Esc in the tool keymap.
   * Not `G.is_break`: see the file header. */
  const wmJobWorkerStatus *worker = job->worker.load(std::memory_order_acquire);
  if (puppet_debug_enabled() && !job->debug_break_done && job->debug_break_tick >= 0 &&
      job->ticks++ >= job->debug_break_tick)
  {
    /* Test hook: what a physical Esc does in `wm_event_system.cc` (simulated events skip it). */
    job->debug_break_done = true;
    G.is_break = true;
  }
  const bool user_stop = job->stop_requested || G.is_break || (worker != nullptr && worker->stop);
  if (entry == nullptr || user_stop || !job_still_valid(job)) {
    /* Esc or the stop button: remember it so the hover does not start the scan again. A stale
     * job (mode left, object gone) just ends, the hover may start a fresh one when it is
     * needed. */
    if (entry != nullptr && user_stop) {
      entry->cancelled = true;
      entry->cancelled_fp = job->fingerprint;
    }
    if (puppet_debug_enabled()) {
      std::printf("PUPPET_SCAN|stopped|user=%d|evals=%d\n", user_stop ? 1 : 0, job->evaluations);
      std::fflush(stdout);
    }
    job_end(job);
    return;
  }

  /* The pose changes and the animation plays: wait (see the file header). */
  job_check_pose_change(job, t0);
  if (t0 < job->resume_at || ED_screen_animation_playing(job->wm) != nullptr) {
    return;
  }

  /* The first blocks: one per tick, so none of them is longer than it has to be. */
  if (job->state != PuppetScanJob::State::Run) {
    bool ok = true;
    switch (job->state) {
      case PuppetScanJob::State::Init:
        ok = job_init_graph(job);
        job->state = PuppetScanJob::State::Setup;
        break;
      case PuppetScanJob::State::Setup:
        ok = job_setup(job);
        job->state = PuppetScanJob::State::Plan;
        break;
      case PuppetScanJob::State::Plan:
        job_plan(job);
        job->state = PuppetScanJob::State::Run;
        break;
      default:
        break;
    }
    const double block_ms = (BLI_time_now_seconds() - t0) * 1000.0;
    job->init_ms += block_ms;
    job->init_block_ms = std::max(job->init_block_ms, block_ms);
    job->busy_ms += block_ms;
    if (!ok) {
      job_fail(job, *entry);
    }
    return;
  }

  /* The pose changed since the baseline: take it again (one evaluation, the same update path as
   * the nudges) and go on with the next control. */
  if (job->pose_dirty) {
    if (!job_take_baseline(job, false)) {
      job_fail(job, *entry);
      return;
    }
    job->pose_dirty = false;
    job->rebases++;
  }

  const double budget = job->slice_ms / 1000.0;
  while (job->state == PuppetScanJob::State::Run) {
    if (job->next_control >= job->plan.size()) {
      job_finish(job, *entry, storage);
      job->completed = true;
      job_end(job);
      /* One redraw of the views: the highlight may be waiting for the result. The job has no
       * context to narrow it to the region under the pointer, and it is one notifier at the end,
       * not one per tick. */
      WM_main_add_notifier(NC_SPACE | ND_SPACE_VIEW3D, nullptr);
      break;
    }
    if (job->next_channel == 0) {
      job->best2.fill(0.0f);
      job->body_level = false;
    }
    const double c0 = BLI_time_now_seconds();
    const ScanChannelResult result = job_scan_channel(job);
    if (result != ScanChannelResult::Ok) {
      if (result == ScanChannelResult::Failed) {
        job_fail(job, *entry);
      }
      else {
        job_end(job);
      }
      break;
    }
    const double nudge_s = BLI_time_now_seconds() - c0;
    job->eval_avg_s = job->eval_avg_s == 0.0 ? nudge_s : 0.7 * job->eval_avg_s + 0.3 * nudge_s;
    job->next_channel++;
    const ScanControlPlan &plan = job->plan[job->next_control];
    if (job->body_level) {
      job->skipped_body++;
      job->next_channel = int(plan.channels.size());
    }
    if (job->next_channel >= plan.channels.size()) {
      ScanRow row;
      if (!job->body_level && job_make_row(job, plan, row)) {
        job->rows.append(std::move(row));
      }
      job->next_control++;
      job->next_channel = 0;
      job->progress = float(job->next_control) / float(std::max<int>(job->plan.size(), 1));
    }
    /* Do not start a nudge that would end far after the budget. */
    if (BLI_time_now_seconds() - t0 + job->eval_avg_s > budget) {
      break;
    }
  }
  const double end = BLI_time_now_seconds();
  job->busy_ms += (end - t0) * 1000.0;
  /* One nudge alone is longer than the budget (a heavy rig): the slice cannot be shorter, so wait
   * as long as it worked. The scan then takes at most half of the time and the UI keeps at least
   * half of its speed. */
  if (job->eval_avg_s > budget) {
    job->resume_at = std::max(job->resume_at, end + (end - t0));
  }
}

static void scan_job_timer_step(void *customdata)
{
  PuppetScanJob *job = static_cast<PuppetScanJob *>(customdata);
  if (job->state == PuppetScanJob::State::Done) {
    return;
  }
  job_run_slice(job);
  /* BFA - redraw only the window composites, and only when the percentage changed (#7368). */
  if (job->state != PuppetScanJob::State::Done) {
    puppet_hud_scan_tick(job->wm, job->progress);
  }
}

/** The worker thread: it only waits (see the file header), and shows the progress. */
static void scan_job_run(void *customdata, wmJobWorkerStatus *worker_status)
{
  PuppetScanJob *job = static_cast<PuppetScanJob *>(customdata);
  job->worker.store(worker_status, std::memory_order_release);
  /* Leaves when the main thread is done, or when the job is stopped (stop button) or killed
   * (undo, file load, quit): the kill waits for this thread, so it must never wait for the main
   * thread. A slice cannot be running at that moment, both happen on the main thread. */
  while (!job->finished && !worker_status->stop) {
    worker_status->progress = job->progress;
    worker_status->do_update = true;
    BLI_time_sleep_ms(5);
  }
  /* 100 % only for a scan that finished: a stopped one just leaves. */
  if (job->completed) {
    worker_status->progress = 1.0f;
  }
}

/** Main thread, when the job ended without finishing: the stop button (or Esc, or a kill by undo,
 * where the undo callback clears the flag again). Remember it so the hover does not restart. */
static void scan_job_canceled(void *customdata)
{
  PuppetScanJob *job = static_cast<PuppetScanJob *>(customdata);
  if (job->completed || g_scan_storage == nullptr) {
    return;
  }
  /* A job that ended on its own because it was stale (state Done, not completed) is not a user
   * action. */
  const wmJobWorkerStatus *worker = job->worker.load(std::memory_order_acquire);
  if (job->state == PuppetScanJob::State::Done && !(worker && worker->stop)) {
    return;
  }
  if (ScanEntry *e = g_scan_storage->entries.lookup_ptr(job->arm_uid)) {
    e->cancelled = true;
    e->cancelled_fp = job->fingerprint;
  }
}

static void scan_job_start(const bContext *C,
                           Object *ob_arm,
                           Span<PuppetRigMesh> meshes,
                           const uint64_t fingerprint)
{
  wmWindowManager *wm = CTX_wm_manager(C);
  wmWindow *win = CTX_wm_window(C);
  if (wm == nullptr || win == nullptr) {
    return;
  }
  /* One scan at a time: a job of another rig, or an older fingerprint of this one, goes first. */
  WM_jobs_kill_type(wm, nullptr, WM_JOB_TYPE_PUPPET_SCAN);
  /* A stale Esc from before must not stop this scan (see the file header). */
  G.is_break = false;

  PuppetScanJob *job = MEM_new<PuppetScanJob>(__func__);
  job->bmain = CTX_data_main(C);
  job->wm = wm;
  job->scene = CTX_data_scene(C);
  job->view_layer = CTX_data_view_layer(C);
  job->ob_arm = ob_arm;
  job->arm_uid = ob_arm->id.session_uid;
  job->fingerprint = fingerprint;
  job->started = BLI_time_now_seconds();
  if (puppet_debug_enabled()) {
    if (const char *ms = std::getenv("BFA_PUPPET_SCAN_SLICE_MS")) {
      job->slice_ms = std::max(1.0, std::atof(ms));
    }
    if (const char *bt = std::getenv("BFA_PUPPET_BREAK_TICK")) {
      job->debug_break_tick = std::atoi(bt);
    }
  }
  for (const PuppetRigMesh &rm : meshes) {
    /* A mesh with a simulation (cloth, soft body, dynamic paint, particles) shares its point
     * caches with the evaluated copy, and evaluating it from a private graph reads and writes the
     * user's cache (see the invariants in `puppet_scan.hh`). It is left out: it keeps the section
     * hover of part 2a, and a cloth read from its cache gives no displacement anyway. */
    if (BKE_ptcache_object_has(job->scene, rm.ob_orig, 0)) {
      job->meshes_skipped_cache++;
      continue;
    }
    ScanMeshInfo mi;
    mi.ob = rm.ob_orig;
    mi.uid = rm.ob_orig->id.session_uid;
    job->meshes.append(std::move(mi));
    job->seen_update.append(uint64_t(rm.stamp.update));
  }
  if (job->meshes.is_empty()) {
    /* Nothing to measure: remember it, or every hover would try again. */
    if (ScanEntry *e = scan_storage().entries.lookup_ptr(job->arm_uid)) {
      e->failed = true;
      e->failed_fp = fingerprint;
    }
    if (puppet_debug_enabled()) {
      std::printf("PUPPET_SCAN|nothing|skipped_cache=%d\n", job->meshes_skipped_cache);
      std::fflush(stdout);
    }
    MEM_delete(job);
    return;
  }
  g_running_job = job;
  puppet_hud_scan_started(); /* BFA - "Building Puppet" panel (#7368) */

  /* The scene is the owner: the status bar template lists the progress of the jobs of a scene
   * (name, bar, stop button) without a hunk in the interface code. `N_`: the name is translated
   * where the status bar draws it, the extractor needs to see the literal here.
   * The timer sends NO notifier (note 0): a note is sent on every tick and the 3D views redraw
   * completely for it, which cost all the views a frame every 20 ms for the whole scan. The
   * progress bar of the status bar has its own `NC_WM | ND_JOB` from `WM_JOB_PROGRESS`. */
  wmJob *wm_job = WM_jobs_get(
      wm, win, job->scene, N_("Building Puppet"), WM_JOB_PROGRESS, WM_JOB_TYPE_PUPPET_SCAN);
  WM_jobs_customdata_set(wm_job, job, scan_job_free);
  WM_jobs_timer(wm_job, PUPPET_SCAN_TICK, 0, 0, scan_job_timer_step);
  WM_jobs_callbacks_ex(
      wm_job, scan_job_run, nullptr, nullptr, nullptr, nullptr, scan_job_canceled);
  WM_jobs_start(wm, wm_job);
  if (puppet_debug_enabled()) {
    std::printf("PUPPET_SCAN|start|meshes=%d\n", int(job->meshes.size()));
    std::fflush(stdout);
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Ensure
 * \{ */

bool puppet_scan_running()
{
  return g_running_job != nullptr && !g_running_job->finished;
}

void puppet_scan_stop()
{
  if (puppet_scan_running()) {
    g_running_job->stop_requested = true;
  }
}

bool puppet_scan_progress(PuppetScanProgress &r_progress)
{
  const PuppetScanJob *job = g_running_job;
  if (job == nullptr || job->finished) {
    return false;
  }
  /* The same three sources the slice reads (see the file header): the job ends at its next tick,
   * the panel must not wait for it. */
  const wmJobWorkerStatus *worker = job->worker.load(std::memory_order_acquire);
  if (job->stop_requested || G.is_break || (worker != nullptr && worker->stop)) {
    return false;
  }
  r_progress.arm_uid = job->arm_uid;
  r_progress.progress = job->progress;
  r_progress.elapsed = BLI_time_now_seconds() - job->started;
  return true;
}

void puppet_scan_clear_cancelled()
{
  if (g_scan_storage == nullptr) {
    return;
  }
  for (ScanEntry &e : g_scan_storage->entries.values()) {
    e.cancelled = false;
  }
}

void puppet_scan_forget_cancel(const Object *ob_arm)
{
  if (g_scan_storage == nullptr) {
    return;
  }
  if (ScanEntry *e = g_scan_storage->entries.lookup_ptr(ob_arm->id.session_uid)) {
    e->cancelled = false;
  }
}

void puppet_scan_rebuild(const bContext *C, Object *ob_arm)
{
  /* The running job first (its end marks the entry as cancelled, which the reset below clears). */
  if (wmWindowManager *wm = CTX_wm_manager(C)) {
    WM_jobs_kill_type(wm, nullptr, WM_JOB_TYPE_PUPPET_SCAN);
  }
  if (g_scan_storage == nullptr) {
    return;
  }
  if (ScanEntry *e = g_scan_storage->entries.lookup_ptr(ob_arm->id.session_uid)) {
    e->controls = PuppetControls();
    e->has_controls = false;
    e->cancelled = false;
    e->failed = false;
    /* The fingerprint is computed again by the next #puppet_scan_ensure. */
    e->fp_valid = false;
    e->stamps.clear();
  }
}

void puppet_scan_ensure(const bContext *C,
                        Object *ob_arm,
                        Span<PuppetRigMesh> meshes,
                        const PuppetSkin &skin)
{
  ScanStorage &s = scan_storage();
  const uint key = ob_arm->id.session_uid;

  ScanEntry *entry = s.entries.lookup_ptr(key);
  if (entry == nullptr) {
    if (s.entries.size() >= PUPPET_SCAN_CACHE_MAX) {
      uint oldest_key = 0;
      uint64_t oldest_use = UINT64_MAX;
      for (const auto item : s.entries.items()) {
        const uint64_t use = item.value.has_controls ? item.value.controls.last_use : 0;
        if (use < oldest_use) {
          oldest_use = use;
          oldest_key = item.key;
        }
      }
      s.entries.remove(oldest_key);
    }
    entry = &s.entries.lookup_or_add_default(key);
  }

  /* The fingerprint is only computed again when a mesh was evaluated again (stamps), like the
   * skin table. */
  Vector<PuppetMeshStamp> stamps;
  for (const PuppetRigMesh &rm : meshes) {
    stamps.append(rm.stamp);
  }
  if (!entry->fp_valid || entry->stamps.as_span() != stamps.as_span()) {
    uint64_t fp = puppet_scan_fingerprint(ob_arm, meshes);
    hash_mix(fp, skin.fingerprint);
    entry->fp_wanted = fp;
    entry->fp_valid = true;
    entry->stamps = std::move(stamps);
  }
  const uint64_t fp = entry->fp_wanted;

  if (entry->has_controls && entry->controls.fingerprint == fp) {
    entry->controls.last_use = ++s.use_counter;
    return;
  }
  if (g_running_job != nullptr && g_running_job->arm_uid == key && !g_running_job->finished &&
      g_running_job->fingerprint == fp)
  {
    return;
  }
  if ((entry->cancelled && entry->cancelled_fp == fp) || (entry->failed && entry->failed_fp == fp))
  {
    return;
  }
  if (entry->has_controls) {
    /* The rig changed: the old table is of no use. */
    entry->controls = PuppetControls();
    entry->has_controls = false;
  }
  scan_job_start(C, ob_arm, meshes, fp);
}

/** \} */

}  // namespace blender
