/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edanimation
 *
 * BFA - Motion View: the motion cache, public API. BFA-only.
 *
 * What it is: a runtime-only cache of the pose (and optionally the mesh shape) of one subject at
 * many frames. The subject is an armature object with the meshes it deforms, or a plain animated
 * object. The cache owns private depsgraphs that are built once and kept alive, so frames are
 * evaluated without moving the scene frame, without a hidden scene and without the user's graph
 * noticing. Nothing is added to Main and nothing is saved to the file.
 *
 * What it is for: motion paths, path handles and onion skin ghosts read frames from here. A path
 * is one bone point (head, tail or the pose matrix origin) read over many frames.
 *
 * How readers use it:
 * - A reader holds a #Handle, never a pointer. A handle stays safe to use after undo, file load or
 *   free: every call with a dead handle does nothing and returns an empty result.
 * - Frames are immutable shared blocks (#PosePtr, #MeshPtr). A reader that copied a pointer keeps
 *   valid data even if the frame is invalidated or evicted meanwhile.
 * - #revision() changes whenever anything is stored or invalidated; #changes_since() tells which
 *   frames. #frame_version() is a per frame counter that changes when the frame is replaced.
 * - Filling is done by #fill() (one call) or by #advance_all() (all caches, time boxed, meant for
 *   a window-manager timer). Both run on the main thread, never from drawing.
 * - Reading never consumes update tags. Only #sync(), #fill(), #build() and #advance_all() do,
 *   and they may rebuild a depsgraph, so they must not run inside a draw. Between an edit and the
 *   next of these calls a reader still gets the frames of before the edit; call #sync() from the
 *   timer or event handler before the redraw that reads.
 * - Arrays of a frame are indexed by #bone_names() and #mesh_target_names() as they were when
 *   the frame was stored. Reread both when #changes_since() reports `layout_changed` or
 *   `everything`. BoneInfluences4::bone indexes the bone order of the topology's capture.
 * - #advance_all() and #fill() with a budget can overshoot it by a graph build and by the first
 *   frame after it (there is no time estimate yet), tens of ms on a large rig.
 *
 * What the cache refuses to evaluate:
 * Evaluating a private graph at another frame must not write or reset the user's simulation
 * caches, and must not give results that depend on the user's playhead. Before anything is
 * evaluated the content of the private graph is inspected. A mesh that carries or depends on such
 * data is left out of the meshes (the rest of the character is still cached). If the pose itself
 * depends on it the subject is not cacheable. See #exclusions() and #is_cacheable(), which are
 * known after the graph of the level was built (#build() or #fill()).
 *
 * The scene itself brings objects into every graph, its camera and the cameras bound to markers,
 * and with them whatever those cameras depend on (a camera tracking a cloth prop). When such an
 * object is the only problem, and neither the subject nor a mesh depends on it or on the camera,
 * the graph is built again without those cameras. A subject is only refused because of such an
 * object when this did not get rid of it, and then #Exclusion::through_scene is set.
 *
 * Known limits
 * ------------
 * - Python drivers or frame change handlers that read the scene frame are not detected: their
 *   frames are wrong.
 * - Particle hair on a body leaves that body out of the meshes (ghosts).
 * - Simulation modifiers count even when they are disabled.
 *
 * The rules are documented in anim_motion_cache.cc (ownership, lifetime, invalidation) and in
 * anim_motion_cache_exclude.cc (what is refused). There is no drawing and no UI in this module.
 */

#pragma once

#include <cstdint>
#include <memory>
#include <string>

#include "BLI_array.hh"
#include "BLI_math_matrix_types.hh"
#include "BLI_math_vector_types.hh"
#include "BLI_span.hh"
#include "BLI_vector.hh"

namespace blender {

struct Main;
struct Object;
struct Scene;
struct ViewLayer;

namespace ed::motion_cache {

/** What a fill produces. Poses are cheap (armature only graph), meshes are the expensive part. */
enum class Level : int {
  /** Object matrix, and for armatures head, tail and pose matrix of every bone. */
  Poses = 1,
  /** Poses plus the evaluated shape of the meshes the subject deforms. */
  PosesAndMeshes = 2,
};

/**
 * Stable reference to a cache. The id is never reused during a session. The cache behind it may be
 * freed at any time (undo, file load, free, subject deleted): every API call checks it.
 */
struct Handle {
  uint64_t id = 0;
  bool is_null() const
  {
    return id == 0;
  }
  bool operator==(const Handle &other) const
  {
    return id == other.id;
  }
};

/** Why an object is never evaluated by the cache. */
enum class ExclusionReason : int8_t {
  Cloth = 0,
  SoftBody = 1,
  Particles = 2,
  /** Rigid body object or constraint, or member of the rigid body world. */
  RigidBody = 3,
  /** Fluid domain, flow or effector. */
  Fluid = 4,
  /** Dynamic paint canvas or brush. */
  DynamicPaint = 5,
  /** Ocean modifier with a baked cache. */
  OceanCache = 6,
  /** Any other owner of a point cache. */
  PointCache = 7,
  /** Build modifier: reads the user's scene frame. */
  BuildModifier = 8,
  /** Geometry nodes that read the user's scene frame (Scene Time node, implicit frame input). */
  SceneTime = 9,
  /** Geometry nodes simulation zone or bake node. */
  SimulationNodes = 10,
  /** Armature with the iTaSC solver in simulation mode: every frame depends on the one before. */
  IkSimulation = 11,
};

/** One object the cache leaves out, or one that makes the subject not cacheable. */
struct Exclusion {
  /** Name of the object left out. */
  std::string object;
  /** Name of the object that has the property: equal to #object, or one it depends on. */
  std::string cause;
  ExclusionReason reason = ExclusionReason::PointCache;
  /** Neither the subject nor a mesh depends on the cause: the scene brought it into the graph
   * (its camera or another scene level user), not the rig. */
  bool through_scene = false;
};

/** Up to four strongest bone influences of one vertex (indices into the cache's bone order). */
struct BoneInfluences4 {
  uint16_t bone[4] = {0, 0, 0, 0};
  /** Normalized to a sum of 1 (all zero for a vertex without influence). */
  float weight[4] = {0.0f, 0.0f, 0.0f, 0.0f};
};

/**
 * The shape-independent part of an evaluated mesh: triangles, and optionally the deform weights.
 * One per distinct topology of a mesh target, shared by every stored frame with that topology and
 * freed when none of them is stored any more. Immutable once published.
 */
struct MeshTopology {
  /** Unique within the cache, never reused. */
  uint32_t id = 0;
  int3 counts = int3(0); /* Vertices, corners, faces. */
  /** Triangles as vertex indices, from the last evaluation with this topology. */
  Array<int3> triangles;
  /** One entry per vertex, empty unless weight capture was on when the topology was created. */
  Array<BoneInfluences4> influences;
  /**
   * Only for meshes with both smooth and sharp parts: a vertex has one normal per smooth fan of
   * corners around it, so it is drawn once per fan. #split_verts maps a drawn vertex to its mesh
   * vertex, #split_corners to one corner of its fan, #split_triangles are #triangles in drawn
   * vertices. All empty for other meshes, their drawn vertices are the mesh vertices.
   * Which parts are sharp can change with every frame (Smooth by Angle after an Armature
   * modifier), and a topology per frame would cost far more memory than the frames themselves.
   */
  Array<int> split_verts;
  Array<int> split_corners;
  Array<int3> split_triangles;
  /** The sharp edges and faces the split was made for. Frames with fewer sharp parts use it too, a
   * finer split only repeats vertices. Empty with #split_all, where every corner is a vertex. */
  Array<bool> split_sharp_edges;
  Array<bool> split_sharp_faces;
  bool split_all = false;
  /** How often sharp parts were added by a later frame, see #split_topology. */
  int split_grown = 0;
};
using TopologyPtr = std::shared_ptr<const MeshTopology>;

struct MeshFrame {
  float4x4 object_to_world = float4x4::identity();
  /** Evaluated vertex positions in object space (not world), the matrix is kept next to them. */
  Array<float3> positions;
  /** Object space normals of the drawn vertices (see #MeshTopology::split_verts), packed as
   * signed 10 bit per axis (#gpu::VertAttrType::SNORM_10_10_10_2). Empty for a mesh that is flat
   * shaded everywhere, its faces are its normals. */
  Array<uint32_t> normals;
  /* Also empty with #set_mesh_normals off. */
  /** World space bounds of the positions (valid when positions is not empty). */
  float3 bounds_min = float3(0.0f);
  float3 bounds_max = float3(0.0f);
  /** Null when the target had no evaluated mesh at this frame. */
  TopologyPtr topology;
};

/** Poses of one frame. Arrays are indexed like the cache's bone names. */
struct PoseFrame {
  float4x4 object_to_world = float4x4::identity();
  /** Armature space pose matrix of every bone (`pchan->pose_mat`). */
  Array<float4x4> pose_mats;
  /** World space bone head and tail (`pose_head` / `pose_tail` through the object matrix). */
  Array<float3> heads;
  Array<float3> tails;
  /** Changes whenever this block is replaced (unique within the cache). */
  uint64_t version = 0;
};
using PosePtr = std::shared_ptr<const PoseFrame>;

/** Meshes of one frame, indexed like the cache's mesh targets. */
struct MeshFrames {
  /** The subdivision cap the meshes were evaluated with (-1: none). */
  int subdiv_cap = -1;
  Array<MeshFrame> meshes;
  uint64_t bytes = 0;
  uint64_t version = 0;
};
using MeshPtr = std::shared_ptr<const MeshFrames>;

/** One cached frame as a reader sees it. A null member means "not cached". */
struct FrameData {
  PosePtr poses;
  MeshPtr meshes;
};

struct SyncReport {
  /** The subject, scene or view layer is gone: the caller must free the cache. */
  bool dead = false;
  /** A rebuild is needed but a render or another job runs: nothing was consumed, try later. */
  bool deferred = false;
  /** Keys, curves or the assigned animation of an ID in the graphs changed (readers that show
   * keys reread them, also when no stored frame was dropped). */
  bool animation_changed = false;
  /** The private graphs were rebuilt (relations changed). */
  bool rebuilt = false;
  /** A rebuild kept the stored frames because the dependency closure did not change. */
  bool kept_after_rebuild = false;
  /** Every frame lost its poses and meshes. */
  bool all_frames = false;
  /** Meshes of every frame were dropped, poses kept. */
  bool all_meshes = false;
  /** Number of frames that lost their poses because of key edits (ranged invalidation). */
  int ranged_frames = 0;
  /** The evaluation inputs of the subject were hashed (a tag on the subject without a relations
   * change) and the hash was equal, so the tag invalidated nothing. */
  bool inputs_unchanged = false;
  /** Which tags were seen and how they were classified (for tests and debugging). */
  std::string detail;
};

struct FillResult {
  int frames_filled = 0;
  int frames_missing = 0;
  bool rebuilt = false;
  /** The subject cannot be evaluated privately, nothing was filled. See #exclusions(). */
  bool not_cacheable = false;
  /** A graph could not be built now because a render or another job is running, try again later.
   */
  bool deferred = false;
  double total_ms = 0.0;
  double build_ms = 0.0;
  double worst_frame_ms = 0.0;
  /* Where the time of a fill goes (measurement only): sync(), evaluation (including the extra
   * evaluations of one frame), copying out of the graph, storing in the frame map. */
  double sync_ms = 0.0;
  double eval_ms = 0.0;
  double extract_ms = 0.0;
  double store_ms = 0.0;
  /** Frames not evaluated because the time estimate said they would not fit the budget. */
  int skipped_for_budget = 0;
  /** A frame was evaluated although the estimate did not fit, to guarantee progress. */
  bool forced_progress = false;
  /** Mesh frames evicted to stay under the memory budget. */
  int mesh_frames_evicted = 0;
  /** Mesh frames not stored because they are farther from the center than everything cached and
   * the memory budget is full, or one frame alone is larger than the whole budget. */
  int mesh_frames_refused = 0;
  /** One mesh frame alone is larger than the memory budget: nothing mesh related can be cached. */
  bool budget_too_small = false;
  SyncReport sync;
};

/** Result of #advance_all(). */
struct AdvanceResult {
  double used_ms = 0.0;
  int frames_filled = 0;
  int caches_visited = 0;
  /** Caches freed because their subject, scene or view layer is gone. */
  int caches_purged = 0;
  /** At least one cache still has wanted frames missing that can be filled. */
  bool work_left = false;
};

/** What changed in a cache after a revision, see #changes_since(). */
struct ChangeSet {
  uint64_t revision = 0;
  /** The log does not reach back to the asked revision, or everything changed: reread all. */
  bool everything = false;
  /** Frame spans (inclusive) that were stored, replaced or invalidated since the revision. */
  Vector<int2> spans;
  /** The bone layout, the mesh target list or a topology changed (reread the lists). */
  bool layout_changed = false;
};

/** Counters and sizes of one cache (tests, debugging, memory display). */
struct Stats {
  int range_start = 0, range_end = 0;
  int64_t frames_cached = 0, pose_frames = 0, mesh_frames = 0;
  int64_t pose_bytes = 0, mesh_bytes = 0, topology_bytes = 0;
  int64_t bone_count = 0, mesh_target_count = 0;
  int64_t subdiv_cap = -1;
  uint64_t revision = 0;
  bool slot_alive[2] = {false, false};
  int64_t slot_builds[2] = {0, 0}, slot_rebuilds[2] = {0, 0};
  double slot_build_ms[2] = {0.0, 0.0};
  bool slot_relations_need_update[2] = {false, false};
  int64_t slot_update_count[2] = {0, 0};
  bool slot_active[2] = {false, false};
  int64_t syncs = 0, invalidations_all = 0, invalidations_ranged = 0, invalidations_meshes = 0;
  int64_t cap_reapplied = 0, scene_frame_reevals = 0;
  int64_t inputs_compares = 0, inputs_unchanged = 0, inputs_changed = 0;
  int64_t rebuilds_kept = 0, rebuilds_dropped = 0;
  int64_t topologies_created = 0, topologies_alive = 0;
  double weight_capture_ms = 0.0;
  int64_t weight_captures = 0;
  double ema_frame_ms[2] = {0.0, 0.0};
  bool graph_has_nla = false;
  int64_t mesh_budget_bytes = 0;
  /** The budget refused a wanted mesh frame. */
  bool mesh_full = false;
  bool capture_weights = false;
  int64_t caches_total = 0;
  /** Time spent inspecting graphs before evaluation, and how often. */
  double inspect_ms = 0.0;
  int64_t inspections = 0;
};

/** Find the cache of a subject, or a null handle. */
Handle find(Main *bmain, const Scene *scene, const ViewLayer *view_layer, const Object *subject);
/** Find or create (no graph is built yet, graphs are built by the first fill that needs them). */
Handle ensure(Main *bmain, Scene *scene, ViewLayer *view_layer, Object *subject);
/** True while the handle points to a live cache. */
bool is_alive(Handle handle);
void free_cache(Handle handle);
void free_all();
int caches_num();

/** False when the pose of the subject must not be evaluated privately (nothing is cached). True
 * for a dead handle and before the first graph was built. */
bool is_cacheable(Handle handle);

/** True when the last mesh frame built was larger than the whole budget: no onion skin of the
 * subject can be kept. Stays true until the budget grows or all meshes are dropped (a change to
 * the whole mesh, a key edit drops only its range), the next frame built then tells again. */
bool mesh_over_budget(Handle handle);
/** The objects left out of the meshes, or the reasons why the subject is not cacheable. */
Vector<Exclusion> exclusions(Handle handle);

/** Wanted pose frames: the inclusive range [start, end]. Default is the scene frame range. */
void set_range(Handle handle, int start, int end);
void get_range(Handle handle, int &r_start, int &r_end);
/**
 * Wanted mesh frames (ghosts): an explicit, usually small and spaced set. Replaces the previous
 * set. With \a with_pose_neighbors the pose frames f-1 and f+1 of every mesh frame are filled
 * too (a ghost needs them for the speed of its bones). Until this is called the wanted mesh
 * frames are the whole range.
 */
void set_wanted_meshes(Handle handle, Span<int> frames, bool with_pose_neighbors);
/** Forget the explicit mesh set: the wanted mesh frames are the range again. */
void clear_wanted_meshes(Handle handle);
/** The frame fills start from (nearest first), also used by advance_all(). */
void set_center(Handle handle, int frame);
/**
 * Memory budget for the mesh frames in bytes (0: unlimited). Meshes are evicted farthest from the
 * center first, frames outside the explicit wanted set before all others, see #fill().
 * Counts vertex positions and normals only, not the shared topologies (Stats::topology_bytes).
 */
void set_mesh_budget(Handle handle, int64_t bytes);
/**
 * Cap viewport subdivision of the meshes (-1: no cap). Drops the cached meshes when changed. The
 * cap is set on the evaluated scene of the private graph, so the first frame after a graph build
 * or a scene change is evaluated twice (once without the cap).
 */
void set_mesh_subdiv_cap(Handle handle, int cap);
/**
 * Keep the normals of the meshes (#MeshFrame::normals), on by default. Without them a reader has
 * the faces only, frames take less memory and are stored sooner. Changing it drops the cached
 * meshes.
 */
void set_mesh_normals(Handle handle, bool enable);
/**
 * Capture the evaluated deform weights (up to four strongest bone influences per vertex) once per
 * topology. Off by default and free when off. Changing it drops the cached meshes.
 */
void set_capture_weights(Handle handle, bool enable);

/**
 * Consume the update tags the private graphs received since the last call and invalidate frames
 * accordingly (see anim_motion_cache.cc). Cheap when nothing happened. Called by fill().
 */
SyncReport sync(Handle handle);

/** Build the private graph of the level now (fill() does it on demand). Returns the time in ms. */
double build(Handle handle, Level level);

/**
 * Fill missing wanted frames of the level, nearest to the center first, and stop after
 * \a budget_ms (<= 0: no limit, fill everything). With a budget the stored time estimate of the
 * level decides: a frame that would not fit is skipped, not started. Progress guarantee: after
 * one to three calls in a row that filled nothing only because of that rule, the next one
 * evaluates one frame anyway (`forced_progress`): after one for a frame under twice the budget,
 * after three for one of three times the budget or more. The very first call has no estimate and
 * evaluates one frame to learn it. Must run on the main thread, never from drawing.
 */
FillResult fill(Handle handle, Level level, double budget_ms);

/**
 * Advance the wanted frames of every live cache, round robin, nearest first, for at most
 * \a budget_ms (same estimate rule as #fill(), one frame at a time per cache). Poses before
 * meshes. Frees caches whose subject is gone. Meant to be called from a window-manager timer on
 * the main thread, no timer is registered by this module.
 */
AdvanceResult advance_all(double budget_ms);

/** Drop frames (inclusive range). Meshes only, or poses and meshes. */
void invalidate_frames(Handle handle, int start, int end, bool meshes_only);
void invalidate_all(Handle handle);

bool frame_ready(Handle handle, Level level, int frame);
/** All cached frames of the level, sorted. */
Vector<int> cached_frames(Handle handle, Level level);
/** The cached frame (both members null when nothing is cached). The blocks are immutable. */
FrameData frame_data(Handle handle, int frame);
/** Per frame counter of the block of the level, 0 when the frame is not cached. */
uint64_t frame_version(Handle handle, Level level, int frame);
/** Changes whenever a frame is stored, replaced or invalidated, and on layout changes. */
uint64_t revision(Handle handle);
/**
 * What changed since \a since_revision. Returns false (and sets everything) when the handle is
 * dead. The log is bounded: older revisions answer "everything".
 */
bool changes_since(Handle handle, uint64_t since_revision, ChangeSet &r_changes);

Vector<std::string> bone_names(Handle handle);
/** Targets (mesh objects) in the order of MeshFrames::meshes. Names only, no pointers. */
Vector<std::string> mesh_target_names(Handle handle);
/**
 * `ID::session_uid` of the subject and of every object that depends on it: props, eyes, hair, also
 * those that are hidden, excluded or no mesh. Collected with the mesh targets, so empty until the
 * meshes were asked for.
 */
Vector<uint32_t> part_uids(Handle handle);
/**
 * The topology (triangles, weights) of mesh target \a mesh_index with the id stored in a mesh
 * frame. Null when no stored frame uses it any more. A frame's MeshFrame::topology holds it
 * directly, this accessor is for readers that only kept the id.
 */
TopologyPtr triangles(Handle handle, int mesh_index, uint32_t topo_id);

Stats stats(Handle handle);

}  // namespace ed::motion_cache
}  // namespace blender
