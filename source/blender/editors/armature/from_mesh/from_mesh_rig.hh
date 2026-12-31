/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301), part 2: the rules that turn a centre line into a rig.
 * Declarations of the files `from_mesh_symmetry.cc`, `from_mesh_tree.cc`, `from_mesh_chains.cc`
 * and `from_mesh_pipeline.cc`. Everything is plain data (no context, no window manager): the
 * only scene access of the whole tool stays in `from_mesh_gather.cc` and `from_mesh_build.cc`.
 *
 * Python reference (round 3 after the review, `code_patched/bfa_quick_rig`): `symmetry.py`,
 * `graph.py` (hubs, roots, trees, through child, junction placing, method choice, variation),
 * `chains.py` (chains, joints, spacing, palm, pairs, roles, names, bones) and `pipeline.py`.
 * The specification is `PORT_SPEC.md` of the review; where it and the code differ, the code was
 * ported and the difference is named in `port/PORT_NOTES.md`.
 *
 * Invariants:
 * - World space in and out. Inside the pipeline a symmetric shape lives in a frame turned about Z
 *   so that its mirror plane is `x = d` (#Frame); bones are turned back at the end.
 * - Nothing here depends on the number of threads or on hash order.
 */

#pragma once

#include <array>
#include <map>
#include <optional>
#include <string>

#include "BLI_function_ref.hh"

#include "from_mesh.hh"

namespace blender::ed::armature::from_mesh {

/* -------------------------------------------------------------------- */
/** \name Options and result of the whole analysis
 * \{ */

/* BFA - Blocks (#7373): box-like parts cut from one mesh, see from_mesh_blocks.cc. */
/* BFA - Prop (#7373): the user says it is a made thing, see `analyse_rig_prop`. */
enum class Shape : int { Auto = 0, Limbs = 1, Blob = 2, Pieces = 3, Blocks = 4, Prop = 5 };
enum class Spacing : int { Auto = 0, Even = 1, Follow = 2 };
enum class RootMode : int { Lowest = 0, Thickest = 1, Cursor = 2 };

/**
 * How close to an even joint a side branch has to be to hang on it (share of the even bone
 * length). Decided 2026-12-18 as a compromise between an even spine and a pose without stretch:
 * the review's rule forced a joint at every branch (uneven spine), pure even spacing stretched the
 * mesh at the base of branches that hang from the middle of a bone. 0 = the review's rule.
 */
constexpr float EVEN_BRANCH_SNAP = 0.25f;

struct RigOptions {
  Shape shape = Shape::Auto;
  float detail = 0.6f;
  /**
   * BFA - polish round 13 (#7373): Shape Blob only: the sizes a feature needs for a bone of its
   * own are divided by this, on top of Detail. 1 = as Detail alone; every other shape keeps 1.
   */
  float blob_sensitivity = 1.0f;
  /** BFA - review 20 (#7373): set by the analysis itself, never by the user: Shape Blob found no
   * place inside the mesh, the center line of Limbs and Sheets is used. */
  bool blob_as_plate = false;
  /** 0 = Auto: a bone count per chain from its length. Else one bone per this many mean radii. */
  float bone_length = 0.0f;
  int max_bones = 400;
  /** Douglas-Peucker tolerance in local radii. */
  float straighten = 1.0f;
  Spacing spacing = Spacing::Auto;
  RootMode root = RootMode::Lowest;
  bool symmetry = true;
  int variation = 0;
  bool palm = true;
  /**
   * BFA - smart parts (#7373): look for hands and build them from a template. Off = the rig is
   * bone for bone what the tool made before the parts existed.
   */
  bool recognize_parts = true;
  /**
   * BFA - rigid parts (#7373): Weights is Rigid and Shape is Auto. A selection of several separate
   * parts is then built as one bone per part (see #detect_assembly, `rigid_choice`), also where
   * the parts are open or apart. A single connected body, a body with small parts and a game model
   * of touching shells (a low-poly character or animal) keep their normal rig.
   */
  bool rigid_parts = false;
  /**
   * BFA - "Group Small Parts" (#7373): tiny loose parts (screws, spokes) count as one with the
   * larger part they sit on when separate pieces are looked for (see #detect_assembly).
   */
  bool group_small_parts = false;
  /** BFA - Auto picks Blocks (#7373): with Shape Auto, try Blocks first (see the Auto rules in
   * from_mesh_pipeline.cc). Off when that rig was rejected after all and the run is repeated
   * without it. */
  bool auto_blocks = true;
  /** Fraction of the size (box diagonal) that counts as "on the mirror plane". */
  float symmetry_tolerance = 0.012f;

  bool operator==(const RigOptions &other) const = default;
};

/** BFA - center lines kept while Shape Auto compares shapes (#7373), see from_mesh_pipeline.cc. */
struct CentreMemo;

/** What the analysis needs to know about the rigged mesh. */
struct AnalysisInput {
  TriMeshRef mesh;
  /** First vertex of every object and the total at the end, and the object names (piece bones). */
  Span<int> object_offsets;
  Span<std::string> object_names;
  /** X of #analysis_axes and the object's origin (plane candidate), in the analysis frame. */
  float3 local_x = float3(1.0f, 0.0f, 0.0f);
  float3 object_origin = float3(0.0f);
  /** The same X axis and the world origin, a second candidate. */
  float3 world_x = float3(1.0f, 0.0f, 0.0f);
  float3 world_origin = float3(0.0f);
  bool has_cursor = false;
  float3 cursor = float3(0.0f);
  /**
   * BFA - surface pieces (shells) the cleanup merged away along split seams (pieces before the
   * merge minus pieces after it). A game model of a few touching shells loses hundreds (every face
   * of a quad modelled wolf was one), a real assembly of rigid parts loses none however many parts
   * it has. Review 8: the count before the merge also counted those parts, so a robot of 50
   * separate boxes was taken for a body.
   */
  int patches_merged = 0;
  /** BFA - models made of many objects (#7373): `mesh` is the objects of one figure welded
   * together. Shape Auto then does not give up legs, see #legs_for_parts. Not set for a made thing
   * whose objects the user rigs as Parts. */
  bool figure_of_parts = false;
  /**
   * BFA - pieces and presets (#7373): the triangles of the shells that were left out of `mesh`
   * (small shells, clothes). No bone comes from them; the foot recognition asks whether the toes
   * are hidden in a shoe.
   */
  TriMeshRef left_out;
  /**
   * BFA - face extras (#7373): the triangles of the other selected meshes, empty below Detail
   * High. No bone of the body comes from them; eyes that are objects of their own are looked for
   * here.
   *
   * With Shape Prop (#7373) they are the other objects that are parts of the thing instead, at
   * every Detail: `others_offsets` is the first vertex of each in `others` and the total at the
   * end, `others_names` their names.
   */
  TriMeshRef others;
  Span<int> others_offsets;
  Span<std::string> others_names;
  /** BFA - set by #analyse_rig itself: the center lines this run has made already (#7373). */
  CentreMemo *memo = nullptr;
};

/** What the mirror step found, for the summary line (the operator turns it into translated text).
 */
enum class SymmetryStatus : int {
  /** The option is off. */
  Off,
  /** No mirror plane found: a plain rig. */
  Plain,
  /** A plane was found but the mirrored centre line did not hold (see #SymmetryRefusal). */
  NotEnough,
  /** The rig is mirror symmetric. */
  Symmetric,
  /** Separate rigid pieces: no mirror step. */
  Pieces,
};

/** Where the normal of the mirror plane came from. */
enum class PlaneNormalSource : int { LocalX, WorldX, LocalY, WorldY };
/** Where the offset of the mirror plane came from. */
enum class PlaneOffsetSource : int { Origin, BoxMiddle, AreaCentre };
/** Why a found plane was not used. */
enum class SymmetryRefusal : int { None, HalfOutside, FallsApart };

/** What had to be done when the chosen method found no centre line (see #analyse_rig). */
enum class FallbackKind : int {
  /** The method that was asked for worked. */
  None,
  /** The other centre line method (Limbs after Blob, Blob after Limbs). */
  OtherMethod,
  /** One bone per separate piece of the mesh. */
  Pieces,
  /** One bone along the longest direction of the shape. */
  SingleBone,
  /**
   * BFA - Separate Pieces was chosen, but the selection has no separate parts that touch: the
   * centre line made the rig and the user is told (#7373, option report).
   */
  NoPieces,
  /**
   * BFA - Blocks was chosen and the mesh is not made of blocks (see #BlocksRefusal): the rig is
   * the one Auto makes.
   */
  NoBlocks,
};

/** BFA - why the Blocks shape did not take the mesh (#7373). */
enum class BlocksRefusal : int {
  None,
  /** Its faces do not stand square on three directions. */
  NotBoxy,
  /** More separate shells than the cut looks at. */
  TooManyShells,
  /** Less than three parts. */
  TooFewParts,
  /** Parts of the shape are too far from all others to hang on them. */
  Apart,
  /** One surface with few parts: arms or legs are welded flush to the body. */
  Flush,
  /** The parts do not fill their boxes. */
  TooRound,
};

/**
 * BFA - smart parts (#7373): what was recognized, for the summary line. One entry per group of
 * equal hands (a mirrored pair is one entry with `count` 2).
 */
struct RecognizedHand {
  int count = 1;
  /** Fingers without the thumb, as built (0 for a mitten). */
  int fingers = 0;
  bool thumb = false;
  /** A mitten: one hand bone and a thumb, because the hand has no fingers or Detail is Low. */
  bool mitten = false;
  /** The selection is a hand and nothing else. */
  bool separate = false;
  /** The piece of the rig the hands belong to: equal hands of two pieces stay two entries. */
  int piece = 0;
};

/**
 * BFA - face extras (#7373): the bone of a nose, brow or eye and where it has its weight, see
 * from_mesh_face.cc.
 */
struct FaceFeature {
  /** The full bone name. */
  std::string name;
  float3 head = float3(0.0f), tail = float3(0.0f);
  /** A share of the head weight: full up to `inner` from the segment `from` - `to`, none beyond
   * `outer`, at most `strength` (0: none). */
  float3 from = float3(0.0f), to = float3(0.0f);
  float inner = 0.0f, outer = 0.0f, strength = 0.0f;
  /** An eyeball: shells wholly within this radius about `from` follow the bone alone (0: none). */
  float eyeball = 0.0f;
};

/** BFA - heads (#7373): a head that was recognized, see from_mesh_head.cc. */
struct RecognizedHead {
  /** The bones are called `<prefix>head`, `<prefix>jaw`, `<prefix>ear.L`. What the summary says is
   * read from the bones that are left at the end: Max Bones and Weights Rigid take some away. */
  std::string prefix;
  /** BFA - heads round 2 (#7373): the head of a four-legged animal (from_mesh_animal.cc). */
  bool animal = false;
  /** BFA - heads round 2 (#7373): the mouth line of a head with a jaw, for the weight split (see
   * from_mesh_jaw.cc): the hinge of the jaw, the corner of the mouth in front of it and a point
   * straight above the hinge, all in the mirror plane. */
  bool has_mouth = false;
  float3 mouth_hinge = float3(0.0f), mouth_corner = float3(0.0f), mouth_above = float3(0.0f);
  /** An open mouth: bone heat already keeps the two jaws apart. */
  bool open_mouth = false;
  /** BFA - face extras (#7373): the nose, brow and eye bones of this head (Detail High). */
  Vector<FaceFeature> face;
};

/**
 * BFA - smart parts (#7373): the feet that were recognized, for the summary line. One entry per
 * group of equal feet (a mirrored pair is one entry with `count` 2).
 */
struct RecognizedFoot {
  int count = 1;
  /** Toes found, as built at Detail High (0 = no separate toes: one toe bone). */
  int toes = 0;
  /** BFA - pieces and presets (#7373): toe bones of a foot without separate toes (1, or 2 at
   * High). */
  int toe_bones = 1;
  /** The piece of the rig the feet belong to. */
  int piece = 0;
};

/** BFA - puppet jaws (#7373): the mouth at one place along it, heights from the hinge. */
struct MouthStation {
  /** Distance in front of the hinge. */
  float s = 0.0f;
  /** Bottom of the lower jaw, its lip, the mouth line, the lip and the top of the upper jaw. */
  float lo = 0.0f, lip_low = 0.0f, middle = 0.0f, lip_up = 0.0f, hi = 0.0f;
  /** 1 = nothing is under the lower jaw here, 0 = a neck is, `lo` is where it starts. Between: a
   * chin over a neck. */
  float free_below = 1.0f;
};

/** BFA - puppet jaws (#7373): an open mouth with a lower and an upper jaw bone, see
 * from_mesh_mouth.cc. */
struct PuppetMouth {
  /** Full bone names: the two jaws and the bone of the skull that holds them. */
  std::string jaw, upper, carrier;
  /** The hinge both jaws turn about, and its frame: forward and up in the mirror plane, side. */
  float3 hinge = float3(0.0f), forward = float3(0.0f, -1.0f, 0.0f), up = float3(0.0f, 0.0f, 1.0f),
         side = float3(1.0f, 0.0f, 0.0f);
  /** Lengths: head height at the mouth, the corner of the mouth and the tips from the hinge, half
   * the width of the jaws, their thickness. */
  float depth = 0.0f, corner = 0.0f, length_low = 0.0f, length_up = 0.0f, half_width = 0.0f,
        thick_low = 0.0f, thick_up = 0.0f;
  /** Back to front. */
  Vector<MouthStation> stations;
};

/** BFA - the measures the Shape Auto rules decide with (#7373), see from_mesh_auto.cc. */
struct ShapeMeasures {
  /** Radius of the largest ball that fits inside, as a share of the box diagonal. */
  float thickness = 0.0f;
  /** Length of the edges where faces meet at about 90 degrees, as a share of all bending edges. */
  float square_edges = 0.0f;
  /** Shells with more than 5 % of the area of the largest one, and all shells. */
  int large_shells = 0;
  int shells = 0;
};

ShapeMeasures measure_shape(const TriMeshRef &mesh);

/** BFA - why Auto took a shape, where a rule of its own did (#7373, summary line). */
enum class AutoRule : int {
  None,
  /** Separate Pieces: many box-like parts. */
  BoxParts,
  /** Separate Pieces: thin parts with square edges. */
  Thing,
  /** Blob: one thick lump. */
  Lump,
  /** Blob: a character of several large shells. */
  Shells,
};

/** A plane the mesh is mirror symmetric about, see #find_planes. */
struct MirrorPlane {
  /** Horizontal unit normal and offset: `dot(normal, p) = d`. */
  float3 normal = float3(1.0f, 0.0f, 0.0f);
  float d = 0.0f;
  /** Share of the surface samples whose mirror image lies on the surface (within the tolerance).
   */
  float share = 0.0f;
  PlaneNormalSource normal_source = PlaneNormalSource::WorldX;
  PlaneOffsetSource offset_source = PlaneOffsetSource::Origin;
  /** The tolerance the plane was accepted with, and whether it is the loose one (a hand-modelled
   * mesh: the mirror image is within #SYMMETRY_LOOSE x the tolerance, not within the tolerance).
   * The centre line and the chains use this tolerance. */
  float tolerance = 0.0f;
  bool loose = false;
};

/** Result of #analyse_rig. `bones` has parents before children, in world space. */
struct RigResult {
  Vector<BoneSpec> bones;
  /** Only for assemblies of rigid parts: bone index per vertex of the gathered mesh, else empty.
   */
  Vector<int> vertex_bone;
  /** BFA - Prop (#7373): the bone of every object of AnalysisInput::others_offsets. */
  Vector<int> other_bones;
  /** BFA - rigid parts: the pieces rig was made because Weights is Rigid (summary line). */
  bool pieces_for_rigid_weights = false;
  /** BFA - large to small Blob (#7373): Blob was wanted, the thin shape was built as Limbs and
   * Sheets. */
  bool blob_thin = false;
  /** "AUTO" picks are reported as the method that ran: "LIMBS", "BLOB" or "PIECES". */
  std::string method;
  bool symmetric = false;
  /** What the user is told about the symmetry: status and the facts of the message. */
  SymmetryStatus symmetry_status = SymmetryStatus::Off;
  SymmetryRefusal symmetry_refusal = SymmetryRefusal::None;
  /** Mirror plane of a symmetric rig, world space: normal (horizontal, unit) and offset. */
  float3 plane_normal = float3(1.0f, 0.0f, 0.0f);
  float plane_d = 0.0f;
  /** BFA - puppet jaws (#7373): every plane the mesh qualifies for, the rig uses one or (a plain
   * rig) none of them. `planes_known` false: nobody has looked. In the analysis frame only. */
  Vector<MirrorPlane> planes;
  bool planes_known = false;
  int chains = 0;
  /** Set when no method found a centre line and the next best rig was made. */
  FallbackKind fallback = FallbackKind::None;
  /** BFA - Auto picks Blocks (#7373): Shape was Auto and the Blocks rig was taken (summary line).
   */
  bool blocks_by_auto = false;
  /** BFA - the Auto rule that chose the shape (summary line). */
  AutoRule auto_rule = AutoRule::None;
  /** BFA - few bones for props (#7373): the small rig of a made thing, Detail still counts. */
  bool prop = false;
  /** BFA - few bones for props (#7373): it hangs, so the root bone is where it hangs from and not
   * on the ground below it. */
  bool hangs = false;
  /** BFA - the center line is the thinned one, which no choice of the Shape option gives. */
  bool thinned_line = false;
  /** BFA - Auto picks Blocks (#7373): the blocks are a figure beyond doubt, with a head and legs
   * (#build_blocks_rig). */
  bool clear_figure = false;
  /** BFA - Auto picks Blocks (#7373): a figure made of blocks whose head is no part of the mesh.
   * An object that sits on top of it is the head. */
  bool head_apart = false;
  /** BFA - why Blocks was not used (with #FallbackKind::NoBlocks). */
  BlocksRefusal blocks_refusal = BlocksRefusal::None;
  /** False when the progress callback stopped the run. */
  bool finished = true;
  Vector<NamedValue> timing;
  Vector<NamedValue> info;
  /** BFA - smart parts (#7373): the hands that were recognized. */
  Vector<RecognizedHand> hands;
  /** BFA - smart parts (#7373): the feet that were recognized. */
  Vector<RecognizedFoot> feet;
  /** BFA - heads (#7373): the heads that got a template. */
  Vector<RecognizedHead> heads;
  /** BFA - puppet jaws (#7373): the open mouth, at most one. */
  Vector<PuppetMouth> mouths;
  /**
   * BFA - cleanup (#7373): small shells that follow the bones of the shell they sit on (see
   * #extract_small_shells). Kept for later steps (the eyes for the head).
   */
  Vector<SetAsideShell> set_aside;
};

/** Bones, plane and radii of a result made in the analysis frame, converted to world space. */
void frame_result_to_world(RigResult &result, const AnalysisFrame &frame);

/** Boundary edges exist: an open mesh (trousers, a boot). */
bool has_boundary_edges(const TriMeshRef &mesh);

/**
 * BFA - the Blocks shape (#7373, from_mesh_blocks_rig.cc): the rig of a mesh made of box-like
 * parts, method "BLOCKS", with one bone per vertex in RigResult::vertex_bone. No root bone yet.
 * No bones and RigResult::blocks_refusal set when the mesh is not made of blocks.
 */
RigResult build_blocks_rig(const AnalysisInput &input,
                           const RigOptions &options,
                           ProgressFn progress);

/**
 * The whole analysis: assembly check, mirror plane, centre line (Auto picks the method), graph
 * clean-up, symmetric centre line, hubs, roots, trees, junction placing, chains, palm, pairs,
 * roles, names and bones. `variation` > 0 tries other solutions (see `analyse_rig` in the .cc).
 * Does not touch the scene.
 */
RigResult analyse_rig(const AnalysisInput &input, const RigOptions &options, ProgressFn progress);

/**
 * BFA - face extras (#7373, from_mesh_face.cc): at Detail High, add `nose`, `brow.L/R` and
 * `eye.L/R` to the recognized human heads of a finished rig, only those that are found in the
 * mesh and only as far as Max Bones allows. Appends bones and nothing else.
 */
void add_face_bones(RigResult &R, const AnalysisInput &input, const RigOptions &options);

/** \} */

/* -------------------------------------------------------------------- */
/** \name Mirror plane and symmetric centre line (`symmetry.py`)
 * \{ */

struct PlaneCandidate {
  float3 normal;
  float3 origin;
  PlaneNormalSource source;
};

constexpr float SYMMETRY_SHARE_MIN = 0.95f;
/** BFA - hand-modelled game meshes are mirror symmetric to the eye but not to 1.2 % of the size
 * (the zombie, the robot, a deer and a bull with its horns: 0.79 to 0.91 of the surface samples
 * within 1.2 %, 0.96 to 1.00 within 2.5 %). Measured on the 281 test units: 168 are symmetric
 * within 1.2 % (share 0.95), 187 within 2.5 %. A shape that only the loose tolerance accepts
 * still has to pass the half support test of #symmetrize_graph. */
constexpr float SYMMETRY_LOOSE = 2.1f;
/** Share needed at the loose tolerance (the robot of the test set reaches 0.94, a stag with
 * different antlers 0.86, a snake 0.86). */
constexpr float SYMMETRY_LOOSE_SHARE_MIN = 0.93f;

/**
 * The planes the shape is mirror symmetric about, X class first (candidates as given), then the
 * Y class (their horizontal perpendicular, a character that faces along X). Only planes that
 * qualify are returned (at most two); empty = a plain rig.
 */
Vector<MirrorPlane> find_planes(const TriMeshRef &mesh,
                                const SurfaceBVH &bvh,
                                float diag,
                                float tolerance,
                                Span<PlaneCandidate> candidates);

/** Rotation about Z that turns the plane normal into +X (plane `x = d` in the frame). */
struct Frame {
  float theta = 0.0f;
  float c = 1.0f;
  float s = 0.0f;
  explicit Frame(const float3 &normal);
  float3 to_frame(const float3 &p) const;
  float3 to_world(const float3 &p) const;
};

/**
 * BFA - share (by radius) of the points that lie inside the mesh or near its surface (within the
 * support distance of their radius): the test whether a mirrored chain has the shape around it.
 */
float support_share(const TriMeshRef &mesh,
                    const SurfaceBVH &bvh,
                    Span<float3> points,
                    Span<float> radii);

/**
 * Share (by radius) of the points of a mirrored chain that must lie inside the mesh or near its
 * surface for the twin to be made. Measured over the 281 units (168 twin candidates): 110 have
 * 0.95 to 1.00 (the other half of a symmetric mesh), 53 have 0.80 or less (the twin would hang in
 * the air or run through a thin part), only 5 lie between 0.80 and 0.95 (3 in 0.80 to 0.85, one in
 * each of 0.85 to 0.90 and 0.90 to 0.95). Any limit from 0.80 to 0.95 gives the same rigs on these
 * units; 0.85 is in the middle of the gap.
 */
constexpr float CHAIN_SUPPORT_MIN = 0.85f;

/**
 * BFA - a side bone with both ends within this share of the size of the plane lies ON the plane:
 * its mirror twin is the same bone (#7373, review 10 D1). Measured on the 166 symmetric rigs of
 * the 281 units: the 28 side bones with both ends within 0.0001 of the plane (exactly on it)
 * belong to 8 rigs; then comes a gap: one pair at 0.0028 (the hand bell, two bones 0.006 apart,
 * still one on top of the other), the next at 0.0088 and above (a limb pair close to the middle,
 * not a duplicate). 0.004 takes the 28 and the pair at 0.0028, and leaves the rest.
 */
constexpr float SYMMETRY_PLANE_BAND = 0.004f;

/** Two bones that coincide within this share of the size (or a tenth of the shorter bone, the
 * larger) are one bone twice: the exact twin tolerance of #symmetry_violations. */
constexpr float TWIN_BONE_FLOOR = 2e-4f;

struct SymmetryInfo {
  SymmetryRefusal reason = SymmetryRefusal::None;
};

/**
 * BFA - the final check of a symmetric rig (#7373, review 10): how many bones break each rule a
 * mirrored rig must keep. Every count must be 0, else the rig is not output (the plain rig is made
 * instead, see #analyse_rig).
 */
struct SymmetryViolations {
  /** Two deform bones with the same head and the same tail (one lies on the other). */
  int duplicates = 0;
  /** A `.L` or `.R` bone with both ends on the plane: its twin is the same bone. */
  int side_on_plane = 0;
  /** A `.L` or `.R` bone whose exact mirror twin does not exist. */
  int no_twin = 0;
  /** Twins whose parents are not twins (nor the same middle bone). */
  int twin_parent = 0;
  /** A bone without a side suffix with an end off the plane. */
  int middle_off_plane = 0;
  /** A `.L` bone on a `.R` parent or the reverse. */
  int cross_parent = 0;
  /** A bone without a side suffix on a `.L` or `.R` parent. */
  int middle_on_side = 0;

  int total() const
  {
    return duplicates + side_on_plane + no_twin + twin_parent + middle_off_plane + cross_parent +
           middle_on_side;
  }
};

/** Check the bones of a symmetric result (plane in `plane_normal` / `plane_d`, `size`: box
 * diagonal in the same units). */
SymmetryViolations symmetry_violations(const RigResult &rig, float size);

/**
 * Make the centre line exactly symmetric about the plane `x = x0` (graph in the frame). Replaces
 * the graph in place and fills Graph::partner / primary / on_plane; returns false (graph
 * untouched) when the mesh does not support the mirrored half.
 * BFA - #7373, for a Blob only: `prefer_half` is the half to keep (0 = by volume), `leg_pairs`
 * keeps thin legs off the plane, `no_loops` keeps the tree a tree (one way per limb).
 */
bool symmetrize_graph(Graph &g,
                      const TriMeshRef &mesh,
                      const SurfaceBVH &bvh,
                      float x0,
                      float tol,
                      SymmetryInfo &info,
                      int prefer_half = 0,
                      bool leg_pairs = false,
                      bool no_loops = false);

/** \} */

/* -------------------------------------------------------------------- */
/** \name Hubs, roots, trees and junction placing (`graph.py`)
 * \{ */

/**
 * Junctions closer than one local radius become one hub. `x0`: x of the mirror plane (a hub within
 * 0.6 radii of it is put on it). `only`: on a symmetric centre line, merge only hubs ON the plane.
 * Returns the number of merges.
 */
int merge_hubs(Graph &g,
               const SurfaceBVH *bvh,
               float factor,
               std::optional<float> x0 = std::nullopt,
               const Vector<bool> *only = nullptr);

int choose_root(const Graph &g,
                Span<int> comp,
                RootMode mode,
                const float3 *cursor,
                float ground_band = 0.08f);

/** Rooted tree over one piece of a graph. Node ids are those of the graph (which can grow). */
struct Tree {
  Graph *g = nullptr;
  int root = -1;
  /** -1 = root, -2 = dead (removed). */
  Vector<int> parent;
  Vector<Vector<int>> children;
  /** The child that continues the chain through the node, -1 = not decided. */
  Vector<int> through;
  /** Exit nodes made by #place_junctions: the point where a limb leaves its parent's volume. */
  Vector<bool> placed;
  /** Symmetric centre line: junctions where two mirror twins end the chain. */
  Vector<bool> stops;
  bool has_mirror = false;
  float mirror = 0.0f;
  /** BFA - review 21 (#7373): several pairs of limbs can hang on one node (the Blob rules for side
   * limbs added some), a fork looks for the twin of a limb among all of them. */
  bool leg_pairs = false;
  /** Set after #place_junctions: from here on the fold-back rule applies. */
  bool final = false;

  void grow();
  Vector<int> order() const;
  int insert_on_edge(int u, int v, float t);
};

Tree make_tree(Graph &g, int root);
int through_child(Tree &T, int j);
int place_junctions(Tree &T);

/** \} */

/* -------------------------------------------------------------------- */
/** \name Chains and bones (`chains.py`)
 * \{ */

enum class LinkMode : int8_t { Centre, Offset };

struct Chain {
  /** Node ids from the attach node (or the root) to the tip. */
  Vector<int> nodes;
  int parent = -1;
  int attach = -1;
  Vector<float3> pts;
  Vector<float> rad;
  /** Node id per joint, -1 = made by subdivision, <= -2 = mirrored joint. */
  Vector<int> jn;
  int pairs = -1;
  /** 0, 'L' or 'R'. */
  char side = 0;
  std::string name;
  int attach_joint = -1;
  bool exit_ok = false;
  LinkMode link_mode = LinkMode::Centre;
  bool even = false;
  int n_bends = 0;
  /** "", "leg", "arm", "wing", "neck", "snout", "tail", "head", "spine". */
  std::string role;
  int min_bones = 0;
  Vector<int> anchor_nodes;
  bool head_last = false;
  /** Main chain only: bones from this joint on are named `tail` (see #assign_roles), -1 = none. */
  int tail_from = -1;
  /** Fixed name instead of limb.A (the palm). */
  std::string name_override;

  float length() const;
};

struct ChainParams {
  float straighten = 1.0f;
  float bone_length = 0.0f;
  int max_bones = 400;
  float noise = 0.0f;
  /** Leaf chains shorter than this many own mean radii are stubs. */
  float min_len = 0.0f;
  /** 0.03 x size: joints closer than 0.7 x this are merged. */
  float floor_len = 0.0f;
  float size = 1.0f;
  /** Detail of the operator: below 0.6 small limbs are removed by their share of the piece. */
  float detail = 0.6f;
  int main_min = 0;
  Spacing spacing = Spacing::Auto;
  float branch_snap = EVEN_BRANCH_SNAP;
  /** Variation: multiplies the bone length from the start (larger = fewer bones). */
  float bone_scale = 1.0f;
  /** BFA - large to small Blob (#7373): joints at the narrowings of a chain, not on an even grid.
   */
  bool blob = false;
};

Vector<Chain> build_piece_chains(Tree &T, const ChainParams &params);

/** Number of palms made. */
int make_palms(Vector<Chain> &chains, Span<float3> V, float size, float bone_length);

/** `keep_pairs`: keep the pairs that exist and look for more; `pair_tol` (when >= 0) is the
 * pairing distance, `tol` stays the "on the plane" distance. */
int symmetrize_chains(
    Vector<Chain> &chains, float x0, float tol, bool keep_pairs = false, float pair_tol = -1.0f);

/**
 * BFA - make the chains of a symmetric rig exactly symmetric: unpaired chains inside the middle
 * volume go onto the plane, left over limbs are paired without a distance limit, a limb that
 * still has no twin gets its mirror image (when the mesh is there, else it is removed with what
 * hangs on it), right chains are exact mirror images of the left ones. Returns the number of
 * chains changed or removed.
 */
int enforce_chain_symmetry(Vector<Chain> &chains,
                           float x0,
                           float tol,
                           float size,
                           int max_bones,
                           FunctionRef<bool(const Chain &)> mirror_supported);

/**
 * Roles of a symmetric rig (leg, arm, wing, neck, snout, tail, head), stored in Chain::role.
 * Returns true when any role was given. `ground_z`: lowest point of the shape. `V`: the mesh
 * vertices in the same frame (wing test).
 */
bool assign_roles(Vector<Chain> &chains,
                  float x0,
                  float tol,
                  std::optional<float> ground_z,
                  float size,
                  Span<float3> V);

void name_chains(Vector<Chain> &chains, const std::string &prefix, bool has_roles);

/** Joint ids for the weights: bones that share a joint blend there (Python `jh` / `jt` keys). */
using JointIds = std::map<std::array<int, 4>, int>;

/** Bones of one piece (parents are indices in this list, -1 for a root). */
struct PieceBones {
  Vector<BoneSpec> bones;
  /** Chain index per bone, -1 for the root stub. */
  Vector<int> chain;
  Vector<char> side;
  /** BFA - smart parts (#7373): 1 for the bones of a recognized hand (own bone collection), else
   * 0. May be shorter than `bones`: the missing entries are 0. */
  Vector<char> part;
};

PieceBones make_bones(
    const Vector<Chain> &chains,
    bool root_stub,
    const std::string &prefix,
    std::optional<float> ground_z,
    int piece_index,
    JointIds &joints,
    /* BFA - hands round 2: box diagonal of the shape (0 = never split the stub). Without a
     * default: its only caller always passes the size (review 9, small item). */
    float size,
    /* BFA - the root stub rework (#7373): share of a segment inside the mesh, 0..1. Asked only
     * for a long stub; an empty function counts as air (a handle with the body hanging on it). */
    FunctionRef<float(const float3 &, const float3 &)> segment_inside_share);

/** Share (nine samples) of the segment `a` to `b` that lies inside the mesh. */
float segment_inside_share(const TriMeshRef &mesh,
                           const SurfaceBVH &bvh,
                           const float3 &a,
                           const float3 &b);

std::string letters(int i);

/** \} */

}  // namespace blender::ed::armature::from_mesh
