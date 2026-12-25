/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * Puppet pose tool (BFA), part 2b-1 (#7368): the control scan, the re-entry cache and the Level
 * rule that decides which part the pointer is over.
 *
 * Runtime only, nothing here is saved in a .blend file or touches DNA.
 *
 * What the scan measures. For every control of the rig (a visible pose bone with a free location
 * or rotation channel) each free channel is nudged a little, the rig and its meshes are evaluated,
 * and the displacement of every skin vertex is read. `W[c][v]` is the largest displacement of
 * vertex v over the channels of control c, divided by the largest displacement of that control
 * anywhere (0..1). This is the prototype's influence scan ("Puppet UX spec, section 3.2; not in
 * this tree"), ported without names: no bone name, no add-on, no map is read.
 *
 * Invariants:
 * - The evaluation runs on a PRIVATE depsgraph (`DEG_graph_new`, never made active). It never
 *   writes back to the original data and never touches the evaluated copies of the viewport
 *   depsgraph, so what the 3D views show is not changed while a scan runs.
 * - The nudge is written to the ORIGINAL pose channel and restored in the same function, with no
 *   event handling in between (a scan slice runs on the main thread, see puppet_scan.cc), so
 *   nobody else can see it. The tag that makes the private graph re-read it is
 *   `DEG_id_tag_update_for_side_effect_request` on that graph only, not `DEG_id_tag_update` or
 *   `DEG_graph_id_tag_update`, so no other graph and no `ID::recalc` flag of the original data is
 *   touched.
 * - EVALUATING A PRIVATE GRAPH IS NOT SIDE-EFFECT FREE: simulation caches are shared. The
 *   evaluated copy of a cloth, soft body, dynamic paint or particle modifier uses the point cache
 *   of the ORIGINAL object (`MOD_cloth.cc`: "Share the cache with the original object's
 *   modifier"), and the simulation code reads, validates and writes it without asking whether the
 *   graph is the active one. Two rules keep the user's cache alone: (1) the tag is a side-effect
 *   REQUEST, not a user edit: a user edit flushes along the relations and resets the point cache
 *   (`BKE_object_eval_ptcache_reset`) of every simulation on the rig, which marks a baked or
 *   simulated cache "outdated"; (2) a mesh that has a simulation (`BKE_ptcache_object_has`) is
 * left out of the scan and keeps the section hover of part 2a. Do not add a mesh to the scan
 * without checking both, and do not tag with a user-edit source.
 * - The baseline (the unnudged rig) is taken through the same tag and evaluation as every nudge,
 *   never from the first evaluation of the graph: that one runs the animation system and gives the
 *   KEYED pose, while a tagged evaluation uses the original pose channels, which can hold an
 *   unkeyed tweak. Mixing the two makes every control measure the tweak.
 * - Everything is measured in the space of the ARMATURE object, from its REST pose: the scale of
 *   the rig object, its rotation, and the pose it has when the scan starts do not change the
 *   result. (A rig is a "standing figure" when its rest pose is taller than it is deep along the
 *   armature's own Z axis.)
 * - Pose channels with Axis-Angle rotation get no rotation nudge (their rotation is a 4D vector
 *   that the nudge does not touch): such a bone is measured by its free location channels only.
 * - The result is a plain table (names, indices, floats) keyed by the `session_uid` of the rig. It
 *   holds no pointer into Blender data.
 */

#pragma once

#include <string>

#include "BLI_array.hh"
#include "BLI_math_vector_types.hh"
#include "BLI_vector.hh"

#include "puppet_pick.hh"

namespace blender {

struct Object;
struct bContext;

/* Constants of the prototype (spec sections 3.2 and 5.2), kept with the same names. */

/** A control is offered at a vertex when its influence is at least this. */
constexpr float PUPPET_PICK_MIN = 0.35f;
/** A control with real reach (`mass >= PUPPET_DEFAULT_MASS`) is offered from this influence on. */
constexpr float PUPPET_PICK_MIN_BROAD = 0.12f;
constexpr float PUPPET_DEFAULT_MASS = 0.03f;

/** Weights of one mesh of the rig, for all controls (see #PuppetControls). */
struct PuppetControlMesh {
  uint ob_uid = 0;
  /** Vertex count of the evaluated mesh the scan was made on. */
  int verts_num = 0;
  /** Control major, sparse (influence >= 0.02): range of control c is `ctrl_offsets[c..c+1]`. */
  Array<int> ctrl_offsets;
  /** Ascending vertex indices and their influence. */
  Vector<int> ctrl_verts;
  Vector<float> ctrl_weights;
  /** Vertex major (influence >= #PUPPET_PICK_MIN_BROAD): the controls offered at a vertex. */
  Array<int> vert_offsets;
  Vector<int> vert_controls;
  Vector<float> vert_weights;

  float weight_at(int control, int vertex) const;
};

/** The finished scan of one rig. */
struct PuppetControls {
  /** What the scan depends on (see #puppet_scan_fingerprint). */
  uint64_t fingerprint = 0;
  /** Bumps whenever a scan finishes, the highlight batches compare it. */
  uint64_t version = 0;
  /** Controls that are offered (after the filters and the near-duplicate removal), small to big.
   */
  Vector<std::string> names;
  /**
   * Share of the reference region that the control reaches: sum of its influence over the
   * vertices, divided by the vertex count of the reference region (spec section 3.2, "mass").
   */
  Vector<float> mass;
  /** Per control: its core lies on a hand cluster (a finger or the palm), see #PuppetCluster. */
  Vector<uint8_t> on_hand;
  Vector<PuppetControlMesh> meshes;

  /* Numbers of the scan, for tests and tuning. */
  int controls_measured = 0;
  int controls_dropped_duplicate = 0;
  int controls_dropped_broad = 0;
  int evaluations = 0;
  double scan_ms = 0.0;
  /** Last use, for the least recently used eviction (the cache keeps 4 rigs). */
  uint64_t last_use = 0;
};

/**
 * Hash of everything the scan depends on besides the skin table: the bones (names, parents, flags,
 * rest matrices, B-Bone segments and handles, the visibility of the bones that are controls), the
 * pose channels (rotation mode, locks, custom shape, constraints with their targets and spaces,
 * names of custom properties), the drivers (what they drive, from which targets, how), the
 * original mesh shapes, the Armature modifier options (deform flags, vertex group mask), the shape
 * keys (values only of keys that are not animated) and the scale and rotation of the mesh
 * objects. NOT in it: the pose, the frame, pins, selection, the transform of the rig object, the
 * location of the objects, the visibility of bones that are not controls (a Rigify user toggles
 * those all day) and the values of custom properties (a switch that is animated would rescan on
 * every frame). Spec section 13.2 "Fingerprint", same split except that the property values are
 * left out. A change outside this list is reached by "Rebuild Puppet" (#puppet_scan_rebuild).
 */
uint64_t puppet_scan_fingerprint(Object *ob_arm, Span<PuppetRigMesh> meshes);

/** The finished scan for this rig, null while there is none (not started, running or failed). */
const PuppetControls *puppet_controls_find(const Object *ob_arm);

/** What the scan of a rig is doing (for tests and the status line). */
enum class PuppetScanState : uint8_t { None, Running, Ready, Failed, Cancelled };
PuppetScanState puppet_scan_state(const Object *ob_arm);

/**
 * Make sure a scan exists or is running for this rig. Cheap when nothing changed (stamp compare,
 * like the skin table). Starts the "Building Puppet" job when the scan is missing or its
 * fingerprint changed. Call from the hover with the skin table of the same meshes.
 */
void puppet_scan_ensure(const bContext *C,
                        Object *ob_arm,
                        Span<PuppetRigMesh> meshes,
                        const PuppetSkin &skin);

/** A scan is running (any rig). */
bool puppet_scan_running();

/** What the "Building Puppet" panel shows (part "Feedback", #7368). */
struct PuppetScanProgress {
  /** `session_uid` of the armature object that is being built. */
  uint arm_uid = 0;
  /** 0..1, the share of the controls that are measured. */
  float progress = 0.0f;
  /** Seconds since the job started. */
  double elapsed = 0.0;
};
/**
 * The running scan, for the panel. False when none runs, and false as soon as a stop was asked
 * for (Esc, the status bar button, `G.is_break`): the panel goes at once, before the job ends at
 * its next tick, and never shows 100 % for a stopped scan.
 */
bool puppet_scan_progress(PuppetScanProgress &r_progress);
/** Esc: stop the running scan at its next slice; the hover does not start it again (see above). */
void puppet_scan_stop();

/**
 * "Rebuild Puppet": throw away the table, the failed and cancelled marks of this rig and stop its
 * scan. The caller then runs #puppet_scan_ensure to start the new one.
 */
void puppet_scan_rebuild(const bContext *C, Object *ob_arm);

/** The tool was chosen again: a scan the user cancelled with Esc may start again. */
void puppet_scan_forget_cancel(const Object *ob_arm);

/** Undo and redo: a scan the user stopped may start again (the kill by undo looks the same). */
void puppet_scan_clear_cancelled();

/** Free every scan, cancel nothing (the job system kills the jobs first). File load and exit. */
void puppet_scan_free_all();

/* -------------------------------------------------------------------- */
/** \name Level Rule (puppet_level.cc)
 * \{ */

/** The tool settings the rule reads: level 0..100, 100 = Full Body, and the automatic switch. */
struct PuppetLevel {
  int level = 50;
  bool automatic = true;
  /** Tool setting "Hands": the Puppet (solver) moves them, or the rig's own controls do. */
  bool hands_puppet = true;
};

/**
 * Compute what the pointer is over from the hover (hit point and section) and the Level.
 *
 * - Level 100: the whole group is lit (a hand, or the broadest control that is not the body).
 * - Otherwise the controls that reach the skin point are listed small to big with the body (the
 *   section tint of part 2a) appended; Level is a share of that list, and automatic picks the
 *   most useful local control. The body entry lights the section (a finger, when it is part of a
 *   hand cluster, with the hand dimmed around it).
 * `io` is both the previous result (hysteresis) and the new one.
 */
void puppet_part_compute(const PuppetSkin &skin,
                         const PuppetControls *controls,
                         uint mesh_uid,
                         int vertex,
                         int section,
                         const PuppetLevel &level,
                         PuppetPart &io);

/** Redraw the 3D view region the pointer is over (a Level step changes what it shows). */
void puppet_hover_tag_redraw(const bContext *C);

/**
 * The Level of the tool settings of the active area, false when Puppet is not the tool.
 * BFA - `create` false is for drawing code (#7368): it never creates the stored settings group,
 * and returns the defaults when nothing is stored yet.
 */
bool puppet_tool_level_get(const bContext *C, PuppetLevel &r_level, bool create = true);
/** Write Level and Auto back to the tool settings (the header shows them). */
void puppet_tool_level_set(const bContext *C, int level, bool automatic);

/**
 * The defaults of the display settings, in one place: #PuppetDisplay (what the draw code uses when
 * nothing is stored) and the property definitions of `POSE_OT_puppet_display` (`pose_puppet.cc`,
 * what the popover shows before the first edit) both read these, so the look before and after the
 * first edit cannot drift apart. They are the prototype's (`puppet_window.py`, `look.py`), except
 * for Tightness (0.8, "a bit crisper").
 */
constexpr bool PUPPET_DISPLAY_DEFAULT_CRISP = false;
constexpr float PUPPET_DISPLAY_DEFAULT_TIGHTNESS = 0.8f;
constexpr float PUPPET_DISPLAY_DEFAULT_OPACITY = 1.0f;
constexpr bool PUPPET_DISPLAY_DEFAULT_SECTIONS = true;
constexpr float PUPPET_DISPLAY_DEFAULT_TINT_STRENGTH = 0.6f;
constexpr bool PUPPET_DISPLAY_DEFAULT_BONE_COLORS = false;
constexpr bool PUPPET_DISPLAY_DEFAULT_LEVEL_POPUP = true;

/**
 * The display settings of the Puppet tool (part 2b-2, #7368): how the highlight looks. They are
 * the properties of the hidden operator `pose.puppet_display`, kept in the tool of the workspace
 * (so per workspace, saved in the file, no DNA), drawn in the Overlays popover. The defaults are
 * the prototype's (see the defaults above). Never rename or drop a property of
 * the operator, they are stored in files.
 */
struct PuppetDisplay {
  /** Highlight style: false = Soft (the gradient), true = Crisp (firm patch with an outline). */
  bool crisp = PUPPET_DISPLAY_DEFAULT_CRISP;
  /** Crisp only: how firm the edge is, 0..1. */
  float tightness = PUPPET_DISPLAY_DEFAULT_TIGHTNESS;
  /** "Highlight": strength of the whole highlight, 0..2. */
  float opacity = PUPPET_DISPLAY_DEFAULT_OPACITY;
  /** "Highlight sections": tint the body section under the pointer. */
  bool highlight_sections = PUPPET_DISPLAY_DEFAULT_SECTIONS;
  /** "Tint strength" of that section tint, 0..1. */
  float tint_strength = PUPPET_DISPLAY_DEFAULT_TINT_STRENGTH;
  /** "Bone Colors": a control is lit in its bone's color instead of the level color. */
  bool bone_colors = PUPPET_DISPLAY_DEFAULT_BONE_COLORS;
  /** "Level Pop-up": a small panel at the pointer shows the Level when it changes. */
  bool level_popup = PUPPET_DISPLAY_DEFAULT_LEVEL_POPUP;
};

/**
 * The display settings of the tool of the active area. Fills the defaults and returns false when
 * Puppet is not the tool or nothing was stored yet (it never creates the stored group, so merely
 * drawing does not change the file).
 */
bool puppet_tool_display_get(const bContext *C, PuppetDisplay &r_display);

/** The share (0..1) of position `pos` in a list of `count`, as the header shows it. */
float puppet_level_share(int pos, int count);

/** The level color: blue for the smallest, orange for the broadest (spec section 8). */
float3 puppet_level_color(int pos, int count);

/**
 * The same color for a share `t` (0..1) of the list: the highlight and the Level pop-up (bar and
 * handle, part "Feedback", #7368) must show one color for one level, so both read this ramp.
 */
float3 puppet_level_color_at(float t);

/** \} */

}  // namespace blender
