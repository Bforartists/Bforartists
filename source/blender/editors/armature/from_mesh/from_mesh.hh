/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): find the centre lines of a mesh and build a posable armature
 * along them. Bforartists only, so everything lives in this folder to keep merges simple.
 *
 * Layout of the folder (each file starts with the Python file it is the port of):
 * - `from_mesh_gather.cc`   selected objects -> plain triangle arrays (the only scene access).
 * - `from_mesh_bvh.cc`      #SurfaceBVH: nearest point, ray cast and overlap on plain triangles.
 * - `from_mesh_contract.cc` centre line by mesh contraction (`skeleton_contract.py`).
 * - `from_mesh_voxel.cc`    voxel inside test; voxel thinning (`skeleton_voxel.py`), Auto's
 *                           measure of how branched a shape is.
 * - `from_mesh_blob.cc`     centre line of blobby shapes, from large to small.
 * - `from_mesh_graph.cc`    graph type, inside radii, joining pieces, refining (`graph.py`).
 * - `from_mesh_pieces.cc`   assemblies of separate rigid parts (`pieces.py`).
 * - `from_mesh_weights.cc`  smooth and rigid vertex weights (`weights.py`).
 * - `from_mesh_build.cc`    bone list -> armature object.
 *
 * Rules for everything except the gather function and the build function: plain inputs and
 * outputs (Span, Vector, float3), no context, no window manager, no object or scene access. The
 * results do not depend on the number of threads or on hash order: every parallel loop writes to
 * its own output slot, every reduction runs in a fixed order.
 */

#pragma once

#include <string>

#include "BLI_array.hh"
#include "BLI_function_ref.hh"
#include "BLI_math_matrix_types.hh"
#include "BLI_math_vector_types.hh"
#include "BLI_span.hh"
#include "BLI_vector.hh"

struct BVHTree;

namespace blender {

struct Depsgraph;
struct Main;
struct Object;
struct Scene;
struct ViewLayer;

namespace ed::armature::from_mesh {

/** Progress callback of the long steps: gets 0..1, returns false to stop the step. */
using ProgressFn = FunctionRef<bool(float)>;

/* -------------------------------------------------------------------- */
/** \name Input
 * \{ */

/**
 * The coordinate frame the analysis runs in. The analysis is a long chain of float decisions and
 * a tiny change of the input (the shape moved far from the origin, scaled, turned) used to give
 * another rig. The frame removes everything that is not the shape: origin at the centre of the
 * bounding box, size 1 (box diagonal), axes of the active object stood upright (#analysis_axes),
 * then turned about their Z so that the long axis of the surface is X. All of it is computed in
 * double, so the same shape gives the same input numbers wherever it sits in the scene and at
 * whatever scale (a turn only to within the float rounding of the object matrix).
 * `world = centre + scale * (x * axis[0] + y * axis[1] + z * axis[2])`. Every rule of the analysis
 * that means "up", "lowest" or "front" means these axes.
 *
 * BFA - same mesh, same rig (#7373): "up" is the axis of the object that points up most in the
 * world. An imported model often carries an unapplied quarter turn (its own Y is up) and used to
 * be analyzed lying on its back. The price: a mesh tipped over by a quarter turn in Object Mode is
 * rigged as the lying shape it is, one that only leans is rigged as if it stood.
 */
struct AnalysisFrame {
  double3 centre = double3(0.0);
  double scale = 1.0;
  /** The frame's X, Y and Z axes in world space (a turn, no scale). */
  double3 axis[3] = {double3(1.0, 0.0, 0.0), double3(0.0, 1.0, 0.0), double3(0.0, 0.0, 1.0)};

  float3 point_to_frame(const float3 &world) const;
  float3 point_to_world(const float3 &frame) const;
  float3 dir_to_frame(const float3 &world) const;
  float3 dir_to_world(const float3 &frame) const;
};

/**
 * BFA - cleanup (#7373): what the gather step did to the analysis copy of the mesh. The user's
 * mesh is never changed; vertices that lie on each other (a game model split along its texture
 * seams) are one vertex in the copy, so that shells, assemblies, garments and the centre line see
 * the surface the user sees.
 */
struct CleanupStats {
  /** Vertices of the selection that were merged into another one. */
  int vertices_merged = 0;
  /** Triangles dropped because two corners became one vertex, and exact copies of a triangle. */
  int degenerate_triangles = 0;
  int duplicate_triangles = 0;
  /** Separate surface pieces (shells) before and after the merge. */
  int shells_before = 0;
  int shells_after = 0;
};

/** All selected meshes as one triangle mesh in the analysis frame (see #AnalysisFrame). */
struct GatheredMesh {
  Vector<float3> positions;
  Vector<int3> tris;
  /** First vertex of every object in `positions`, plus the total count at the end. */
  Vector<int> object_offsets;
  /**
   * BFA - cleanup: first vertex of every object in the evaluated mesh (before the merge), plus the
   * total at the end, and for every vertex there the vertex of `positions` it became. Weights are
   * written to every original vertex through this map. Equal to the identity when nothing merged.
   */
  Vector<int> source_offsets;
  Vector<int> source_to_analysis;
  CleanupStats cleanup;
  AnalysisFrame frame;
};

/**
 * BFA - cleanup: vertices closer than this share of the size of the shape (box diagonal) are one
 * vertex in the analysis. Measured on 195 + 86 test shapes: the distance of a vertex to its
 * nearest other vertex is below 1e-7 for split seams (exactly coincident), then nothing between
 * 1e-6 and 1e-5, and the real geometry starts at 1e-4 (the first real gaps: the cut of a
 * fingertip, lips). 1e-5 takes all split seams and no real feature. See CLEAN1.md.
 */
constexpr float CLEANUP_MERGE_DISTANCE = 1e-5f;

/**
 * Coordinates and matrix entries beyond this size (and every not-a-number) are refused before the
 * analysis, also when only their product in world space is beyond it. The code below squares
 * coordinates: 1e20 overflowed a float (3e38), 1e13 leaves the squares (1e26) far inside it. Real
 * scenes stay far below: a planet modeled in millimeters is 6e9.
 */
constexpr float INPUT_COORDINATE_LIMIT = 1e13f;

/**
 * The first of \a objects whose evaluated mesh, original mesh or object matrix holds a value that
 * is not a number or is beyond #INPUT_COORDINATE_LIMIT, else null. One pass over the positions.
 */
const Object *find_invalid_input(const Depsgraph &depsgraph, Span<Object *> objects);

/**
 * Read the evaluated meshes, so modifiers count. Objects without a mesh get an empty range.
 * \a reference is the object whose axes the analysis frame takes (the active object; the
 * first one when it is null or not in \a objects).
 * \a weld_objects: the objects are parts of one model, `object_offsets` has one range for all of
 * them and vertices that lie on each other are merged across objects.
 * The only step that reads scene data, everything after it works on plain arrays.
 */
GatheredMesh gather_meshes(const Depsgraph &depsgraph,
                           Span<Object *> objects,
                           const Object *reference,
                           bool weld_objects = false);

/**
 * BFA - same mesh, same rig (#7373): the turn of an object matrix (scale and shear taken out, a
 * mirrored matrix gets the proper turn closest to the identity) without the quarter or half turn
 * that stands the mesh upright: of the object's six directions the one that points up most in the
 * world becomes Z. Taking it off again only swaps and negates coordinates, which is exact in
 * float, so an import with its own Y up is analyzed as if the turn had been applied. What is left,
 * turning on the spot and leaning, is followed: it must not change which side is left. Exactly the
 * identity for an object without a turn and for a plain import turn.
 */
float3x3 analysis_axes(const float4x4 &object_to_world);

/** Borrowed view of a triangle mesh. */
struct TriMeshRef {
  Span<float3> positions;
  Span<int3> tris;
};

/** Named number for the test hook and the notes (seconds of a step, a counter, ...). */
struct NamedValue {
  const char *name;
  double value;
};

/** \} */

/* -------------------------------------------------------------------- */
/** \name Surface queries
 * \{ */

/**
 * BVH over triangles for nearest point, ray cast and overlap tests. A thin wrapper of
 * #BVHTree with the callbacks, so that the rest of the code needs no `BLI_kdopbvh` details.
 * Queries are const and thread safe. Keeps pointers into the arrays it was built from.
 */
class SurfaceBVH {
 public:
  struct Nearest {
    int tri = -1;
    float distance = 0.0f;
    float3 point = float3(0.0f);
  };
  struct Hit {
    int tri = -1;
    float distance = 0.0f;
    float3 point = float3(0.0f);
    float3 normal = float3(0.0f);
  };

  /**
   * \param tri_subset: build over these triangles only (all when empty).
   * \param epsilon: every triangle box is grown by this (overlap tests of touching shells).
   */
  SurfaceBVH(Span<float3> positions,
             Span<int3> tris,
             Span<int> tri_subset = {},
             float epsilon = 0.0f);
  ~SurfaceBVH();
  SurfaceBVH(const SurfaceBVH &) = delete;
  SurfaceBVH &operator=(const SurfaceBVH &) = delete;

  /** Nearest surface point within `max_distance`. `tri` is -1 when none. */
  Nearest nearest(const float3 &co, float max_distance = 1e30f) const;
  /** First hit of the ray (`direction` normalized) closer than `max_distance`. */
  Hit ray_cast(const float3 &origin, const float3 &direction, float max_distance = 1e30f) const;
  /** True when the boxes of any triangle pair of the two trees overlap. */
  bool overlaps(const SurfaceBVH &other) const;

  /** Plain arrays the callbacks read. */
  struct Data;

 private:
  Data *data_;
  BVHTree *tree_ = nullptr;
};

/** \} */

/* -------------------------------------------------------------------- */
/** \name Centre line by mesh contraction
 * \{ */

/** Raw centre line: nodes with the radius of the method (mean distance of their vertices), edges.
 */
struct CentreLine {
  Vector<float3> positions;
  Vector<float> radii;
  Vector<int2> edges;
  /** False when the progress callback stopped the step. */
  bool finished = true;
  Vector<NamedValue> timing;
  Vector<NamedValue> info;
};

/**
 * Settings of #contract_centre_line. Names and defaults follow `skeleton_contract.DEFAULTS`
 * (round 3). The comment of each says what it does; the numbers come from the measurements of
 * the Python prototype (FINDINGS of stage 1 and 2).
 */
struct ContractSettings {
  /** 0 = few branches (strong pruning) .. 1 = keep nearly everything. */
  float detail = 0.6f;
  /** Contraction steps that always run (a thin shape is finished long before). */
  int max_iter = 40;
  /**
   * BFA - round 5: more steps, up to this many, while the area left is still above #thick_area. A
   * thick flat shape (a gingerbread man, a cookie, an eagle's wings) is a sheet after 40 steps
   * with 60 to 70 % of its area left; the face collapse then leaves hubs that swallow the head. 80
   * was measured: the gingerbread's head is found on 65 of 65 Variation numbers (62 of 65 with 40
   * steps), the sum of the Variation 0 times of the 86 test units does not grow (+0.2 %), because
   * only 6 of them are above the area limit.
   */
  int max_iter_thick = 80;
  /**
   * Area share that decides about the extra steps. Measured after 40 steps: gingerbread 0.66,
   * eagle 0.70, starfish 0.64, dragon 0.62, flower 0.60, scarf 0.57; everything the maintainer
   * likes and that works (wrench 0.52, teddy 0.34, octopus 0.27, bodies 0.2 to 0.3) is below 0.55.
   */
  float thick_area = 0.55f;
  /** Growth of the contraction weight per step. */
  float growth = 2.0f;
  /**
   * Variation number hook: multiplies #growth. 1 = the smart default; the Variation list of
   * `graph.variation_params` gives 1.3, 0.75, ... for the other solutions.
   */
  float growth_factor = 1.0f;
  /** Initial and largest contraction weight. */
  float weight_start = 1e-2f;
  float weight_max = 10.0f;
  /** Largest hold weight (squared) and the exponent of the area ratio that makes it. */
  float hold_max = 1e8f;
  float hold_power = 2.0f;
  /** Stop when the total area is below this share of the start area. */
  float area_stop = 1e-2f;
  /** Conjugate gradient iterations per step and its stop value. */
  int cg_iterations = 60;
  float cg_tolerance = 1e-5f;
  /** Node spacing after the collapse, in local radii, but not below `min_spacing` of the diagonal.
   */
  float spacing = 0.6f;
  float min_spacing = 0.003f;
  /** Multiplies the spur threshold (calibrates the radius choice). */
  float prune_scale = 1.0f;
};

/**
 * Au et al. 2008 contraction, edge collapse, spur pruning. Pieces that are not connected are NOT
 * joined (the graph step decides). World space in, world space out.
 */
CentreLine contract_centre_line(const TriMeshRef &mesh,
                                const ContractSettings &settings,
                                ProgressFn progress = {});

/** \} */

/* -------------------------------------------------------------------- */
/** \name Centre line by voxel thinning
 * \{ */

/** Settings of #voxel_centre_line, names and defaults follow `skeleton_voxel.skeletonize`. */
struct VoxelSettings {
  /** 0..1, 0.75 is the Python default of the tool (Detail 0.6 maps to it in `graph.centre_line`).
   */
  float detail = 0.75f;
  /** Voxel size = thin thickness / thin_div: the thinnest tube is about this many voxels across.
   */
  float thin_div = 2.5f;
  /** Most inside voxels allowed, the voxel size grows until the volume fits. */
  int budget = 6000000;
  /** Keep every n-th node of a chain. */
  int keep_every = 2;
  /** Smoothing rounds along chains. */
  int smooth = 2;
  /** Seed of the thickness samples (repeatable). */
  int seed = 1;
  /** Number of surface points the thickness (and so the voxel size) is measured at. */
  int thin_samples = 6000;
  /**
   * The same for the thin-shape decision (#plan_voxel_grid). With 6000 the first percentile rests
   * on about 60 samples and the flower's ratio moved between 2.10 and 2.33 over five seeds (limit
   * 2.25); with 200000 it stays within 2.16 to 2.22 (measured), and the parallel rays cost about
   * 0.1 s on the largest shape. The voxel size keeps #thin_samples so that rigs made by voxel
   * thinning do not change.
   */
  int plan_samples = 200000;
  /**
   * Most voxels the medial sheet of the distance field may have (the deepest two layers, counted
   * before thinning) before the voxel size is made coarser. A plate of a few voxels thickness
   * keeps a sheet of about its area / (2 voxel^2) voxels and the later steps are slow in that
   * number. Normal shapes stay below 90000 (a ribbon); a box of thin plates has 1030000.
   */
  int max_sheet_voxels = 250000;
  /**
   * A voxel size that was already made coarser for a big sheet in an earlier run on the same mesh
   * (0 = none): the later runs of a Variation start there and skip the fine grid that would only
   * be thrown away again.
   */
  float min_voxel_size = 0.0f;
  /** Spurs shorter than this many voxels are noise; negative = 12 * (1 - detail). */
  float noise_voxels = -1.0f;
  /** Chains between two junctions shorter than this many voxels become one junction. */
  float junction_voxels = 4.0f;
  /**
   * Variation hook: the voxel grid is turned by this angle (radians) around `turn_axis`,
   * thinned, and the result turned back. 0 = no turn.
   */
  float turn_angle = 0.0f;
  float3 turn_axis = float3(0.0f, 0.0f, 1.0f);
};

/** The voxel size the thinning would use, without running it. */
struct VoxelPlan {
  /** First percentile of the local thickness. */
  float thin = 0.0f;
  float voxel_size = 0.0f;
  /** thin / voxel_size: below #VOXEL_GRID_MIN_RATIO the grid is too coarse for the thinnest part.
   */
  float ratio = 0.0f;
  float diagonal = 0.0f;
};

/**
 * Voxel thinning is useless when the budget forces voxels so large that the thinnest part is
 * less than this many voxels across (a flower with thin petals: 4866 ends, 27.7 s, thrown away).
 * Value from round 3 of the prototype, thin_div is 2.5.
 */
constexpr float VOXEL_GRID_MIN_RATIO = 2.25f;

VoxelPlan plan_voxel_grid(const TriMeshRef &mesh, const VoxelSettings &settings);

/**
 * BFA - large to small Blob (#7373): the solid voxels of the mesh on the grid `origin`, voxel size
 * `h`, `dims` cells: the keys `(x * dims.y + y) * dims.z + z` of the voxels inside any shell, open
 * shells capped, sorted. The same fill the thinning uses.
 */
Vector<int64_t> inside_voxel_keys(const TriMeshRef &mesh,
                                  const double3 &origin,
                                  double h,
                                  const int3 &dims);

CentreLine voxel_centre_line(const TriMeshRef &mesh,
                             const VoxelSettings &settings,
                             ProgressFn progress = {});

/** \} */

/* -------------------------------------------------------------------- */
/** \name Centre line of blobby shapes, from large to small (`from_mesh_blob.cc`)
 * \{ */

struct BlobSettings {
  /** Detail of the operator, 0.3 Low, 0.6 Medium, 0.9 High. */
  float detail = 0.6f;
  /** BFA - polish round 13 (#7373): the operator's Sensitivity, 1 = as Detail alone. */
  float sensitivity = 1.0f;
  /** Variation: a turned grid and a little larger or smaller core balls (0 = the default). */
  int variation = 0;
  float turn_angle = 0.0f;
  float3 turn_axis = float3(0.0f, 0.0f, 1.0f);
  /** The mirror plane `dot(normal, p) = d` of a symmetric shape: the grid is made symmetric. */
  bool mirrored = false;
  float3 mirror_normal = float3(1.0f, 0.0f, 0.0f);
  float mirror_d = 0.0f;
};

/**
 * The centre line of a blobby shape built like a person rigs it: the biggest ball first, then what
 * sticks out of it clearly (ears, snout, fingers, a second ball), one size at a time. A shape that
 * is too thin to be a blob (a plate) gives no line and sets `r_thin`.
 */
CentreLine blob_centre_line(const TriMeshRef &mesh,
                            const BlobSettings &settings,
                            bool &r_thin,
                            ProgressFn progress = {});

/** \} */

/* -------------------------------------------------------------------- */
/** \name Graph
 * \{ */

/**
 * Centre line as a graph. Nodes can be added (split edges) but are never deleted: a node
 * without edges is dead. Neighbour lists are sorted, so loops over them are repeatable.
 */
struct Graph {
  Vector<float3> P;
  /** Radius of the centre-line method. */
  Vector<float> R;
  /** True inside radius: distance to the nearest surface point. */
  Vector<float> Rin;
  /** Nearest triangle per node (set by #inside_radii), -1 = unknown. */
  Vector<int> face;
  Vector<Vector<int>> adj;
  /**
   * Symmetric centre line only (see #symmetrize_graph): mirror partner of every node (a node on
   * the plane is its own partner), the nodes of the half the tree is grown on plus the plane
   * nodes, and the plane nodes. Empty on a plain graph; nodes added later are in none of them.
   */
  Vector<int> partner;
  Vector<bool> primary;
  Vector<bool> on_plane;

  bool is_primary(const int i) const
  {
    return i < primary.size() && primary[i];
  }
  bool is_on_plane(const int i) const
  {
    return i < on_plane.size() && on_plane[i];
  }

  int size() const
  {
    return P.size();
  }
  int add_node(const float3 &p, float r, float rin);
  void link(int a, int b);
  void unlink(int a, int b);
  /** Insert a node on the edge (a, b) at fraction t from a. */
  int split_edge(int a, int b, float t);
  /** Connected pieces as lists of node ids, in order of their lowest node id. Dead nodes are not
   * listed. */
  Vector<Vector<int>> pieces() const;
  /** Nodes with exactly one neighbour. */
  int ends() const;
  /** Nodes with three or more neighbours. */
  int branch_points() const;
  float total_length() const;
};

Graph graph_from_centre_line(const CentreLine &line);

/** True inside radius and nearest triangle of every live node. */
void inside_radii(Graph &graph, const SurfaceBVH &bvh);

/**
 * After joining: Rin = max(inside radius, floor * radius of the centre-line method). The end
 * nodes of a short rod lie on its cap, where the inside radius is 0.
 */
void finish_radii(Graph &graph, float floor = 0.6f);

struct RefineSettings {
  /** Edges longer than this many local radii are cut into pieces of about that length. */
  float spacing = 1.0f;
  int rounds = 3;
  /** Rays per cross-section. */
  int rays = 12;
  /** No cutting beyond this node count. */
  int max_nodes = 6000;
};

/** Put the nodes of a contraction graph into the middle of the tube. */
void refine_centre(Graph &graph, const SurfaceBVH &bvh, const RefineSettings &settings = {});

/**
 * Join the pieces of a graph the way the tool does: shells of the mesh that touch (boxes grown by
 * a quarter of the median inside radius of the shell) or centre lines closer than the thinner
 * piece's thickness. Returns the number of joins.
 */
int join_graph_pieces(Graph &graph, const TriMeshRef &mesh);

/** Shell (connected mesh piece) label per triangle: the lowest vertex id of the shell. */
Vector<int> face_shells(const TriMeshRef &mesh);

/**
 * Pairs (a < b) of shells whose surfaces touch or overlap: BVH trees of the shells, each grown
 * by `eps[label]`, and the pairs whose boxes overlap. `eps` has one value per label in
 * `labels`. Returns false (and no pairs) when there are more than `max_shells` shells.
 */
bool touching_shells(const TriMeshRef &mesh,
                     Span<int> face_label,
                     Span<int> labels,
                     Span<float> eps,
                     Vector<int2> &r_pairs,
                     int max_shells = 80);

/**
 * Join pieces that touch, overlap or are close, so unrelated objects stay apart. Two pieces are
 * joined when their meshes touch (`touch` pairs of shell labels, may be empty) or when the gap
 * between the two centre lines, seen from their surfaces, is at most `gap_factor` times the
 * thinner piece's thickness. Returns the number of joins.
 *
 * `air_length` (may be empty: no test) gives the length of the stretch of a segment that runs
 * through empty space, 0 when it stays on the object (#AirTest::length). A pair of pieces that is
 * near across the air is linked at the closest place where the link stays on the object, when
 * there is one.
 */
int join_pieces(Graph &graph,
                Span<int> face_label,
                Span<int2> touch,
                float gap_factor = 1.0f,
                FunctionRef<float(const float3 &, const float3 &)> air_length = {});

/** \} */

/* -------------------------------------------------------------------- */
/** \name Assemblies of rigid parts
 * \{ */

/** One bone of the weights step. A bone is a capsule: the segment with a radius at each end. */
struct WeightBone {
  float3 head;
  float3 tail;
  /** Radius at the head used for the weights (own thickness for the first bone of a limb). */
  float radius_head = 0.0f;
  float radius_tail = 0.0f;
  /** Bones with the same joint id at head or tail share that joint (they blend there). */
  int joint_head = -1;
  int joint_tail = -1;
  /** BFA - review 20 (#7373): a finger or toe bone, #smooth_weights never leaves it empty. */
  bool digit = false;
};

/** Result of #detect_assembly: which shells are separate rigid parts that touch. */
struct Assembly {
  Vector<int> face_label;
  Vector<int> labels;
  Vector<int2> touch;
  Vector<bool> closed;
  /** The biggest connected group of touching shells. */
  Vector<int> group;
  Vector<Vector<int>> groups;
};

/**
 * The selection without the shells that ride on a body (clothes lying on a core shell, thin
 * membranes between other shells): the centre-line analysis runs on this mesh, the weights of
 * ALL vertices come from the bones that result (they only look at the distance to the bones).
 */
struct BodyMesh {
  Vector<float3> positions;
  Vector<int3> tris;
  /** For every vertex of this mesh, its index in the mesh it was taken from. */
  Vector<int> source;
  /** Shells left out of the analysis. */
  int skin_shells = 0;
};

/**
 * BFA - cleanup (#7373): a small shell that was left out of the analysis because it sits on a much
 * larger shell (a button, an eye, a tooth, a hair tuft, an armour plate). It follows the bones of
 * the shell it sits on. The record stays in the result, so a later step (the head) can find the
 * eyes among them. Frame space in the analysis, world space after #frame_result_to_world.
 */
struct SetAsideShell {
  float3 centre = float3(0.0f);
  float3 box_min = float3(0.0f);
  float3 box_max = float3(0.0f);
  float area = 0.0f;
  int vertices = 0;
  /** Smallest distance of the shell to the large shell it sits on. */
  float distance = 0.0f;
  /** Farthest distance of its vertices outside the large shell (how far it sticks out). */
  float reach = 0.0f;
};

/**
 * Finds the shells that ride on a body (see #SKIN_LAYER and #MEMBRANE_RHO in from_mesh_pieces.cc)
 * and returns the mesh without them. False when nothing is left out (or too little would
 * remain): the analysis then uses the whole selection. Not called for Separate Pieces, nor for a
 * selection that is an assembly of rigid parts (#detect_assembly): thin plates of a box, a paper
 * plane or a sword blade touch two other shells and would be taken for membranes.
 */
bool extract_body_mesh(const TriMeshRef &mesh, float diagonal, BodyMesh &r_body);

/**
 * BFA - cleanup (#7373): small shells that sit on, in or very near a much larger shell (buttons,
 * eyes, teeth, hair tufts, armour plates, straps, pockets) get no centre line of their own: the
 * returned mesh is the selection without them, their weights come from the bones of the shell
 * they sit on, and `r_set_aside` records where they were. The rule is measured quantities only
 * (see #SMALL_SHELL_AREA_SHARE in from_mesh_pieces.cc). False when no shell is set aside. Not
 * called for Separate Pieces, where every shell is a part.
 */
bool extract_small_shells(const TriMeshRef &mesh,
                          float diagonal,
                          BodyMesh &r_body,
                          Vector<SetAsideShell> &r_set_aside);

/** One bone of an assembly rig. Parents come first. */
struct PieceBone {
  float3 head;
  float3 tail;
  float radius = 0.0f;
  int parent = -1;
  /** Shell label of the part, -1 for the root bone. */
  int shell = -1;
  /** BFA - pieces and presets (#7373): the direction of the part's second side (the roll). */
  float3 roll = float3(0.0f);
};

struct AssemblyRig {
  Vector<PieceBone> bones;
  /** Bone index per vertex. */
  Vector<int> vertex_bone;
  int groups = 0;
  int contacts = 0;
};

/**
 * Is the mesh an assembly (3 or more closed shells that touch, as one connected group)? `forced`
 * accepts any number of shells and open ones. Returns false when it is not.
 * BFA - `patches_merged`: the surface pieces the cleanup merged away along split seams (0 = not
 * asked, only Auto asks). A model that lost many and whose parts are blocks, not sticks, is an
 * organic body made of a few touching shells and not an assembly (see the rule in the .cc).
 * BFA - `rigid_choice` (Weights Rigid with Shape Auto, #7373): two or more shells are enough, open
 * or apart; a body with small parts (one shell with most of the area, parts sunk into a core) and
 * a game model of touching shells (`patches_merged`, see the rule in the .cc) still are no
 * assembly.
 * BFA - `group_small` ("Group Small Parts"): tiny loose parts count as one with the larger part
 * they sit on (see #group_small_shells in the .cc).
 * BFA - `whole_objects` (Shape Prop, #7373): first vertex of some objects and the end of the last
 * one. Each of these objects is one part, however many loose pieces it has.
 * BFA - `most_parts` (Shape Prop, #7373): `group_small` goes on with larger parts while more than
 * this many are left, and more than that is no assembly. 0 for no limit.
 */
bool detect_assembly(const TriMeshRef &mesh,
                     float diagonal,
                     bool forced,
                     Assembly &r_assembly,
                     int patches_merged = 0,
                     bool rigid_choice = false,
                     bool group_small = false,
                     Span<int> whole_objects = {},
                     int most_parts = 0);

/**
 * BFA - pieces and presets (#7373): the tree a person would build over separate parts, from the
 * large parts to the small ones. Starting at `root`, the largest part that touches the tree is
 * added next and hangs on the largest part of the tree it touches: the head carries the eyes,
 * ears and snout side by side (an eye never hangs on an ear), the body carries the head and the
 * legs. Parts of equal size (a pair of eyes, four legs) touch the same parts and so get the same
 * parent. `comp` are the parts of one connected group, `vol` their sizes, `adj` what touches
 * what; `r_order` is the order the parts were added in, `r_parent` their parents.
 */
void attach_parts(Span<int> comp,
                  int root,
                  Span<float> vol,
                  Span<Vector<int>> adj,
                  Vector<int> &r_order,
                  MutableSpan<int> r_parent);

/** One bone per shell, joints at the contacts, the shell that stands on the ground is the root. */
AssemblyRig build_assembly_rig(const TriMeshRef &mesh, const Assembly &assembly, float diagonal);

/** \} */

/* -------------------------------------------------------------------- */
/** \name Weights
 * \{ */

constexpr int MAX_INFLUENCES = 4;

/** Up to #MAX_INFLUENCES bones per vertex, weights sum to 1, bone -1 = unused slot. */
struct VertexWeights {
  Array<int4> bone;
  Array<float4> weight;
};

/**
 * Smooth weights: every vertex follows the bone whose capsule is closest and, with exponentially
 * falling weights, the bones that share a joint with it. `blend` x the thinner radius is the
 * falloff length.
 */
VertexWeights smooth_weights(Span<float3> vertices, Span<WeightBone> bones, float blend = 0.5f);

/** A palm, finger, thumb or toe bone, by its name in the rig (also `A.toe.01.L` of a piece). */
bool is_digit_bone(const std::string &name);

/** Each shell (label per vertex) follows the one bone most of its vertices are nearest to. */
VertexWeights rigid_weights(Span<float3> vertices, Span<WeightBone> bones, Span<int> vertex_label);

/** Index of the nearest capsule (distance minus radius) of every vertex. */
Array<int> nearest_bones(Span<float3> vertices, Span<WeightBone> bones);

/** Shell label per vertex (lowest vertex id) from the triangles. */
Vector<int> vertex_shells(const TriMeshRef &mesh);

/** \} */

/* -------------------------------------------------------------------- */
/** \name Armature object
 * \{ */

/** Decides the bone collection and the bone color. */
enum class BoneGroup : int8_t {
  Root,
  /* Symmetrical shapes. */
  Center,
  Left,
  Right,
  /* BFA - smart parts (#7373): the bones of a recognized hand, on a symmetric shape. */
  LeftHand,
  RightHand,
  /* Shapes without a mirror plane. */
  Main,
  Limbs,
};

/** One bone of the result, in the analysis frame (see #frame_result_to_world for world space).
 * Parents come before their children. */
struct BoneSpec {
  std::string name;
  float3 head;
  float3 tail;
  /** Thickness of the shape at both ends. */
  float radius_head = 0.0f;
  float radius_tail = 0.0f;
  /** Index into the same list, -1 for a root. */
  int parent = -1;
  /** The head is the parent's tail. Off for limbs that start at the surface of the body. */
  bool connect = false;
  BoneGroup group = BoneGroup::Main;
  /**
   * For the weights: bones with the same joint id blend there (-1: joints are found by equal
   * positions). `weight_radius_head` is the radius of the capsule at the head, the first bone of a
   * limb starts with the limb's own thickness, not the parent's (Python `rh_w`); 0 = radius_head.
   */
  int joint_head = -1;
  int joint_tail = -1;
  float weight_radius_head = 0.0f;
  /**
   * BFA - smart parts (#7373): the direction the bone's Z axis should point to (roll), so that
   * the fingers of a hand bend about one axis. Zero = the default (the front of the shape).
   */
  float3 roll_axis = float3(0.0f);
  /**
   * BFA - the root bone (green, Root collection) never deforms: a bone that carries no part of the
   * shape broke the automatic weights. Set at the end of the analysis, read by the build and by
   * every weight path.
   */
  bool no_deform = false;
  /**
   * BFA - face extras (#7373): a nose, brow or eye bone. It deforms, but takes no part in any
   * weighting; it gets its weights last (see #apply_face_weights).
   */
  bool face = false;
};

struct BuildParams {
  bool use_bone_colors = true;
  bool show_in_front = true;
  /** `eArmature_Drawtype` of the armature (Octahedral, Stick, B-Bone, Envelope, Wire). */
  int display_type = 0;
};

/**
 * Make an armature object from the bones. `object_to_world` has no scale. On symmetrical shapes
 * its YZ plane is the mirror plane, so that X-Mirror works on the result.
 */
Object *build_armature_object(Main &bmain,
                              Scene &scene,
                              ViewLayer &view_layer,
                              const char *name,
                              const float4x4 &object_to_world,
                              Span<BoneSpec> bones,
                              const BuildParams &params);

/** \} */

}  // namespace ed::armature::from_mesh
}  // namespace blender
