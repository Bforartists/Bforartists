/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * Puppet pose tool (BFA), slice 2a (#7368): the skin table and the pick under the mouse.
 *
 * Runtime only, nothing here is saved in a .blend file. The table is read by the picking code
 * (`puppet_pick`) and by the highlight drawing (`puppet_highlight.cc`).
 */

#pragma once

#include <string>

#include "BLI_array.hh"
#include "BLI_math_vector_types.hh"
#include "BLI_vector.hh"

#include "DNA_ID.h"

namespace blender {

struct ARegion;
struct Depsgraph;
struct Mesh;
struct Object;
struct View3D;
struct bContext;

/**
 * Weights of one deformed mesh object: which sections (deforming bones) own each vertex.
 * Indexed like the vertices of the EVALUATED mesh (a modifier after the Armature one that adds
 * vertices keeps working as long as the evaluated mesh still carries deform weights).
 */
struct PuppetSkinMesh {
  /** `session_uid` of the mesh object. */
  uint ob_uid = 0;
  int verts_num = 0;
  /** Per vertex, the range in `sections` / `weights` (`verts_num + 1` entries). */
  Array<int> offsets;
  Vector<int> sections;
  Vector<float> weights;
  /** Per vertex, the section with the largest weight, -1 when no deform bone owns it. */
  Array<int> owner;

  /** Weight of `section` at vertex `v`, 0 when it has none. */
  float weight_at(int v, int section) const;
};

/**
 * "Did the evaluation produce something new" stamp of one rig mesh. Comparing it is a few integer
 * compares, so the per-mouse-move path does not have to look at the mesh data at all.
 *
 * `update` is `Object::runtime->last_update_geometry` (the depsgraph update count of the last
 * geometry evaluation of the object, the same field the draw manager uses to detect changed
 * geometry). Any change that alters positions or weights (posing, weight painting, group edits,
 * modifier edits, undo) re-evaluates the object and so bumps it. The depsgraph and mesh pointers
 * are part of the stamp because a new depsgraph (file load, undo) restarts the counter and a
 * pointer can be reused; a stale stamp can only cost a re-check, never skip a needed one, because
 * every new evaluation changes at least `update` within one depsgraph.
 */
struct PuppetMeshStamp {
  const Depsgraph *depsgraph = nullptr;
  const Mesh *mesh = nullptr;
  uint64_t update = 0;

  bool operator==(const PuppetMeshStamp &other) const
  {
    return depsgraph == other.depsgraph && mesh == other.mesh && update == other.update;
  }
  bool operator!=(const PuppetMeshStamp &other) const
  {
    return !(*this == other);
  }
};

/**
 * A group of sections that hang together like a hand: a deform bone with at least four finger
 * chains below it (part 2b-1, #7368). Found from the shape of the deform-bone tree alone, never
 * from names, so any rig that has such a bone gets the "hand dims, finger lights" look; a rig
 * whose hand has no deform bone with weights simply has no cluster.
 */
struct PuppetCluster {
  /** The section that all rays hang on (the hand bone). */
  int root = -1;
  /** Every section of the cluster, the root included. */
  Vector<int> sections;
  /** One entry per child chain of the root (a finger, a palm bone): the sections of that chain. */
  Vector<Vector<int>> rays;
};

/** Everything measured for one armature object. */
struct PuppetSkin {
  /** See #puppet_skin_fingerprint: when it differs from the current one the table is rebuilt. */
  uint64_t fingerprint = 0;
  /** Bumps on every rebuild, the highlight batches compare it. */
  uint64_t version = 0;
  /**
   * Stamps (see #PuppetMeshStamp) of the meshes at the last check, in the order of the rig meshes.
   * While they all match, nothing was re-evaluated and the fingerprint is not computed again.
   */
  Vector<PuppetMeshStamp> stamps;
  /** One entry per section = one deforming bone that owns vertices (Rigify: the DEF- bones). */
  Vector<std::string> section_names;
  /** Clusters (see #PuppetCluster), and per section its cluster and ray (-1 for none). */
  Vector<PuppetCluster> clusters;
  Vector<int> section_cluster;
  Vector<int> section_ray;
  Vector<PuppetSkinMesh> meshes;
  /** Use counter for the least recently used eviction (the cache keeps 4 armatures). */
  uint64_t last_use = 0;
  /** Time of the last build in milliseconds (for tests and tuning). */
  double build_ms = 0.0;
};

/** One mesh object that is deformed by the armature through an Armature modifier. */
struct PuppetRigMesh {
  /** Evaluated object and its evaluated mesh. */
  Object *ob_eval = nullptr;
  const Mesh *mesh_eval = nullptr;
  Object *ob_orig = nullptr;
  PuppetMeshStamp stamp;
};

/** Result of a pick, also the input of slice 3 (grab point and section). */
struct PuppetHit {
  Object *ob_orig = nullptr;
  Object *ob_eval = nullptr;
  /** Triangle index in `Mesh::corner_tris()` of the evaluated mesh. */
  int tri = -1;
  /** Hit point in world space and in the space of the hit object. */
  float3 co_world = float3(0.0f);
  float3 co_local = float3(0.0f);
  /** Barycentric weights of the hit on the corners of the triangle. */
  float3 bary = float3(0.0f);
  /** The section under the mouse (index into `PuppetSkin::section_names`), -1 for none. */
  int section = -1;
  /**
   * The skin point (part 2b-1): the corner of the hit triangle with the largest barycentric
   * weight, in the evaluated mesh of the object `mesh_uid` (`session_uid` of the original). This
   * is what the control scan is read at, like the prototype's "nearest vertex to the ray hit".
   */
  int vertex = -1;
  uint mesh_uid = 0;
  std::string bone;
  /** Distance from the ray start in world space. */
  float dist = 0.0f;
  /** Duration of the table build when this pick had to build it, else 0 (milliseconds). */
  double build_ms = 0.0;
};

/** The active object when it is an armature in Pose Mode (the only case Puppet works on). */
Object *puppet_active_pose_armature(const bContext *C);

/**
 * The visible meshes of this scene that an Armature modifier of `ob_arm` deforms, from the
 * evaluated depsgraph.
 */
Vector<PuppetRigMesh> puppet_rig_meshes(Depsgraph *depsgraph, const View3D *v3d, Object *ob_arm);

/**
 * The skin table of an armature, built when missing or when the fingerprint changed.
 * `r_build_ms` receives the build time, 0 when the table was reused. Null when the rig has no
 * mesh with deform weights.
 */
const PuppetSkin *puppet_skin_ensure(Object *ob_arm,
                                     Span<PuppetRigMesh> meshes,
                                     double *r_build_ms = nullptr);

/** The table of an armature without building it (draw code), null when there is none. */
const PuppetSkin *puppet_skin_find(const Object *ob_arm);

/**
 * Find the section under the mouse (region coordinates) of the active armature.
 * Perspective and orthographic views, any object transform. False when nothing is hit.
 */
bool puppet_pick(const bContext *C, ARegion *region, const int mval[2], PuppetHit &r_hit);

/**
 * One thing to tint (part 2b-1). Either a set of sections (one section, one finger, a hand) or
 * the reach of one scanned control. Weights are read from the skin table / the scan, never copied
 * here, so a layer is only a small key. `key` changes whenever the tint has to be built again.
 */
struct PuppetLayer {
  enum class Kind : uint8_t { None, Sections, Control };
  Kind kind = Kind::None;
  /** For #Kind::Control: index into `PuppetControls::names`. */
  int control = -1;
  /** For #Kind::Sections: the sections, indices into `PuppetSkin::section_names`. */
  Vector<int> sections;
  /** Colour source: false = the theme's "object selected", true = `level_color`. */
  bool use_level_color = false;
  float3 level_color = float3(0.0f);
  /** Dimmed context layer (the hand around a lit finger): grey-blue, lower opacity. */
  bool dimmed = false;

  bool operator==(const PuppetLayer &other) const
  {
    return kind == other.kind && control == other.control &&
           sections.as_span() == other.sections.as_span() &&
           use_level_color == other.use_level_color && level_color == other.level_color &&
           dimmed == other.dimmed;
  }
  bool operator!=(const PuppetLayer &other) const
  {
    return !(*this == other);
  }
};

/** What the pointer is over once Level is applied: up to two layers and where it sits on Level. */
struct PuppetPart {
  /** Drawn first, only when a finger is lit inside a hand (see #PuppetCluster). */
  PuppetLayer context;
  PuppetLayer main;
  /** Position of the chosen candidate in the offered list (controls, then the body), -1 for none.
   */
  int pos = -1;
  /** Length of that list (the body entry included), 0 when no control reaches this skin point. */
  int count = 0;
  /** Level is 100: the whole group is lit, the list is not used. */
  bool full_body = false;
  /** The control that was chosen last (hysteresis of the Level rule), -1 for none. */
  int control = -1;
};

/**
 * The section the mouse is over, shared by every 3D view. Only the view (region) the mouse is in
 * draws it, see `PuppetHover::region`.
 */
struct PuppetHover {
  /** `session_uid` of the armature object, 0 for none. */
  uint arm_uid = 0;
  int section = -1;
  /** The skin point under the mouse (see #PuppetHit::vertex), -1 for none. */
  uint mesh_uid = 0;
  int vertex = -1;
  /** The result of the Level rule for this point, see #puppet_part_update. */
  PuppetPart part;
  /** What `part` was computed from, so it is only computed again when one of these changes. */
  uint64_t part_key = 0;
  /**
   * The region the mouse was over when the hover was set: only that region draws the tint.
   * Used for POINTER COMPARISON ONLY. The region can be freed (view closed, Quad View toggled,
   * workspace change) while this stays set, so it is never dereferenced. Code that has to touch it
   * first looks it up among the live regions (see `puppet_tag_redraw_region`).
   */
  const ARegion *region = nullptr;
  /**
   * BFA - the hover is DISPLAY ONLY (#7368): it was put back (or kept) for the highlight preview
   * while the pointer is on this view's header, or on the strip of the 3D region under it, and is
   * not the part under the pointer. Nothing may act on it: Ctrl + wheel (`pose.puppet_level`) and
   * any press or drag there pick again or pass through. #puppet_hover_set (a real pick) clears it.
   */
  bool preview_only = false;
  /**
   * BFA - the last hover that really lit a part ("last visible hover", #7368): where the pointer
   * was, in which region and when. The highlight preview while a display setting is changed
   * draws it again when the pointer is on the header of that view (see #puppet_highlight_draw),
   * after the pointer crossed empty background on its way there. Pointer comparison only for
   * `region`, like #PuppetHover::region. Not a second hover: nothing reads it but the restore.
   */
  struct LastVisible {
    uint arm_uid = 0;
    int section = -1;
    uint mesh_uid = 0;
    int vertex = -1;
    const ARegion *region = nullptr;
    /** `BLI_time_now_seconds()` of the last move that lit this part. */
    double time = 0.0;
    /**
     * `BLI_time_now_seconds()` of the last pick in this region (lit or empty): when the pointer
     * left the viewport towards the header. The preview limit is `left - time`, the walk from the
     * part to the header, however long the pointer then stays on the header or in a popover.
     */
    double left = 0.0;
  } last_visible;
};
PuppetHover &puppet_hover();

/** Clear the hover without allocating the storage (safe while Blender shuts down). */
void puppet_hover_clear();

/** Free every table and the hover state (file load, exit). */
void puppet_pick_free_all();

/** Free the storage itself (exit). */
void puppet_pick_exit();

/** Register the callbacks that clear the runtime data on file load and undo. */
void puppet_pick_callbacks_register();

/** True when the env var `BFA_PUPPET_DEBUG` is set: tests read the pick from stdout. */
bool puppet_debug_enabled();

}  // namespace blender
