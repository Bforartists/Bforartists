/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): the whole analysis as one function without scene access. C++
 * port of `pipeline.py` and of the method choice and variation of `graph.py` (round 3 after the
 * review).
 *
 * Steps (shares of the progress bar in #STEP_WEIGHTS, measured on the prototype):
 *   gather (done by the caller) -> separate rigid pieces -> mirror plane -> centre line (Auto
 *   picks contraction or voxel thinning) -> graph clean-up -> symmetric centre line -> hubs ->
 *   per piece: root, tree, junction placing, chains, palm, mirror pairs, roles, names, bones.
 *
 * Shape choice (Auto): the measured rules of #pick_by_rules come first (Blocks, Separate Pieces
 * or Blob). A figure of several objects that would get no legs takes the other of Limbs and Blob
 * (#legs_for_parts). Where no rule fits, the center line method is picked, as the spec:
 * - The pick is made at the default Detail 0.6; the picked method then runs at the asked Detail.
 * - Contraction runs first; more than 12 ends there: contraction is taken, voxel thinning is not
 *   run. The voxel grid plan with a ratio below #VOXEL_GRID_MIN_RATIO: contraction (the grid
 *   cannot resolve the thinnest part). Else voxel thinning runs and is taken when its end count
 *   lies in [low, E_c + max(3, 0.25 E_c)], low = E_c for closed meshes, 0 for open ones.
 *
 * Variation: number v > 0 tries candidates until one differs enough from the default result; the
 * default result is cached per input. Candidate 0 is the prototype's (turned voxel grid, other
 * contraction strength, second-best method). The next candidates keep that centre line (it is the
 * expensive step: seconds on a flower or a dense tree) and vary the cheap chain rules instead (how
 * straight the bones run, how many there are); only #VARIATION_NEW_CENTRE_AT asks for a second
 * centre line. A Variation run costs one centre line more than the default run, at most two.
 *
 * Work that does not depend on the variation number (BVH, mirror plane, the thin-shape decision of
 * Auto) is done once per #analyse_rig call (#SharedWork).
 *
 * Differences to Python: the random generators are not numpy's (variation numbers above 5 give
 * other angles than Python, the mirror samples are other points); the variation cache key is a
 * hash of the vertex positions, the options and the matrices instead of Python's tuple.
 */

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <limits>
#include <memory>
#include <queue>
#include <vector>

#include "BLI_bounds_types.hh"
#include "BLI_map.hh"
#include "BLI_math_geom_c.hh"
#include "BLI_math_vector.hh"
#include "BLI_rand.hh"
#include "BLI_set.hh"

#include "from_mesh_blocks.hh"
#include "from_mesh_intern.hh"
#include "from_mesh_mouth.hh"
#include "from_mesh_parts.hh"
#include "from_mesh_prop.hh"
#include "from_mesh_rig.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** Share of the analysis time of every step (measured on the prototype, FINDINGS_R3 section 2). */
constexpr float W_PIECES = 0.01f, W_CENTRE = 0.78f, W_GRAPH = 0.06f, W_SYMMETRY = 0.02f,
                W_CHAINS = 0.12f;
constexpr float W_GATHER = 0.01f;

/** Auto decides the method at this Detail (the operator's default). */
constexpr float AUTO_PICK_DETAIL = 0.6f;
/** BFA - large to small Blob (#7373): a leaf chain shorter than this many of its mean radii is a
 * stub. */
constexpr float BLOB_MIN_LENGTH = 1.0f;
/** More ends than this in the contraction graph: not a blob, voxel thinning is not run. */
constexpr int VOXEL_MAX_ENDS = 12;
/** Auto takes voxel thinning when it finds at most this many (or the share) more ends. */
constexpr int AUTO_END_WINDOW = 3;
constexpr float AUTO_END_SHARE = 0.25f;

/**
 * Detail also sets how finely a chain is cut into bones: the bone count of a chain is multiplied
 * by 2^(DETAIL_BONE_GAIN * (Detail - 0.6)), so Low (0.3) gives about 0.66 x and High (0.9) about
 * 1.5 x the bones of Medium on every chain that is longer than one bone. Before this, Detail
 * changed only which limbs exist, and shapes whose limbs were all above the thresholds (a spine
 * with fixed limbs) did not react to the presets. 2.0 was chosen from the measured bone counts of
 * the 58 shapes and 28 real meshes (port/stable/STABLE.md): at 1.0 half of the shapes stayed
 * under a 25 % spread between Low and High. A fixed bone length (`bone_length` > 0) is not
 * changed: the user asked for that length.
 */
constexpr float DETAIL_BONE_GAIN = 2.0f;

/** Candidates tried per Variation number (the prototype tried 8, each with its own centre line).
 */
constexpr int VARIATION_ATTEMPTS = 8;
/**
 * Candidates before this one keep the centre line of the Variation number; this one and the later
 * ones take a second centre line (#second_centre_number). Without it a centre line
 * that gives an unusable bone count could never be left. Costs a second centre line, only when
 * the first four candidates all failed.
 */
constexpr int VARIATION_NEW_CENTRE_AT = 4;
constexpr int VARIATION_STEP = 7;
constexpr float VARIATION_BONES_LO = 0.7f, VARIATION_BONES_HI = 1.4f;
constexpr float VARIATION_MIN_DIFF = 0.02f;
constexpr int VARIATION_CACHE_SIZE = 8;

constexpr float VARIATION_TURN_DEG[6] = {0.0f, 18.0f, -22.0f, 31.0f, -13.0f, 41.0f};
constexpr float VARIATION_SL[6] = {1.0f, 1.3f, 0.75f, 1.5f, 0.6f, 1.2f};
constexpr bool VARIATION_SECOND[6] = {false, false, true, false, true, false};

struct VariationParams {
  float turn;
  float growth_factor;
  bool second;
};

static VariationParams variation_params(const int v)
{
  if (v <= 0) {
    return {0.0f, 1.0f, false};
  }
  if (v < 6) {
    return {VARIATION_TURN_DEG[v] * float(M_PI) / 180.0f, VARIATION_SL[v], VARIATION_SECOND[v]};
  }
  RandomNumberGenerator rng(1000 + v);
  const float angle = (-45.0f + 90.0f * rng.get_float()) * float(M_PI) / 180.0f;
  const float factor = 0.6f + 0.9f * rng.get_float();
  const bool second = rng.get_float() < 0.4f;
  return {angle, factor, second};
}

/**
 * Number of the second centre line of Variation `v`: the first of v + 4 * STEP, v + 5 * STEP, ...
 * whose method choice ("second-best method") differs from the one of `v`. When the four candidates
 * of the first centre line all have an unusable bone count, the method is the usual cause (the
 * second-best method of the dragon or the eagle is voxel thinning with 370 to 390 bones against
 * 51 and 11); a second centre line with the same method failed the same way, and the run then
 * returned such a rig.
 */
static int second_centre_number(const int v)
{
  const bool second = variation_params(v).second;
  for (int k = VARIATION_NEW_CENTRE_AT; k < VARIATION_NEW_CENTRE_AT + 16; k++) {
    if (variation_params(v + VARIATION_STEP * k).second != second) {
      return v + VARIATION_STEP * k;
    }
  }
  return v + VARIATION_STEP * VARIATION_NEW_CENTRE_AT;
}

/**
 * What a candidate changes in the cheap chain stages. Candidate 0 of a number changes nothing
 * here (identity), later ones draw both factors from their number.
 */
struct StyleParams {
  /** Multiplies the straightening tolerance (larger = fewer, straighter bones). */
  float straighten = 1.0f;
  /** Multiplies the bone length (larger = fewer bones). */
  float bone_scale = 1.0f;
};

/** Range of the factors of #StyleParams (log-uniform): +-45 % keeps the bone count usable. */
constexpr float STYLE_STRAIGHTEN_LO = 0.5f, STYLE_STRAIGHTEN_HI = 2.0f;
constexpr float STYLE_BONE_SCALE_LO = 0.8f, STYLE_BONE_SCALE_HI = 1.3f;

static StyleParams style_params(const int number)
{
  RandomNumberGenerator rng(3000 + number);
  auto log_uniform = [&](const float lo, const float hi) {
    return lo * std::pow(hi / lo, rng.get_float());
  };
  StyleParams out;
  out.straighten = log_uniform(STYLE_STRAIGHTEN_LO, STYLE_STRAIGHTEN_HI);
  out.bone_scale = log_uniform(STYLE_BONE_SCALE_LO, STYLE_BONE_SCALE_HI);
  return out;
}

/** Progress of one step inside the whole analysis (0..1). Returns false when stopped. */
class StepProgress {
 public:
  StepProgress(ProgressFn cb, const float lo, const float hi) : cb_(cb), lo_(lo), hi_(hi) {}

  bool at(const float start, const float width, const float sub = 0.0f)
  {
    if (stopped_) {
      return false;
    }
    if (cb_) {
      const float f = lo_ + (hi_ - lo_) * (start + width * std::min(std::max(sub, 0.0f), 1.0f));
      if (!cb_(f)) {
        stopped_ = true;
      }
    }
    return !stopped_;
  }
  bool stopped() const
  {
    return stopped_;
  }

 private:
  ProgressFn cb_;
  float lo_, hi_;
  bool stopped_ = false;
};

/** FNV-1a over raw bytes. */
static uint64_t hash_bytes(uint64_t h, const void *data, const size_t size)
{
  const uint8_t *p = static_cast<const uint8_t *>(data);
  for (size_t i = 0; i < size; i++) {
    h = (h ^ p[i]) * 1099511628211ull;
  }
  return h;
}
constexpr uint64_t HASH_START = 1469598103934665603ull;

struct CentreChoice {
  CentreLine line;
  /** "LIMBS" or "BLOB". */
  std::string method;
  float voxel_size = 0.0f;
  bool finished = true;
  /** BFA - large to small Blob (#7373): Blob was wanted, the shape is too thin for it. */
  bool thin = false;
  /** BFA - the line was made from large to small (`from_mesh_blob.cc`). A `BLOB` without this is
   * the thinned line, which Auto keeps for the shapes the other one would lose limbs of. */
  bool large_to_small = false;
  /** What the Auto pick looked at (reported in the result info; -1 = not run). */
  int ends_limbs = -1;
  int ends_voxel = -1;
};

}  // namespace

/**
 * BFA - Shape Auto compares the rigs of several shapes (#7373), and they are made of the same few
 * center lines: the contraction of Limbs is also the first step of Auto, the Blob line is made by
 * Auto and by Blob. The center line is most of the time of a run, so every line is made once and
 * kept until the run ends. The key covers the mesh the line is made of (small shells may have been
 * left out) and every setting that is not at its default, so a kept line is the line that would be
 * made again.
 */
struct CentreMemo {
  struct Entry {
    uint64_t key;
    CentreLine line;
    bool thin;
  };
  Vector<Entry> entries;
};

namespace {

/** Progress for a part [lo, hi] of a longer run. */
struct ScaledProgress {
  ProgressFn parent;
  float lo, hi;
  bool operator()(const float f) const
  {
    return parent ? parent(lo + (hi - lo) * std::min(std::max(f, 0.0f), 1.0f)) : true;
  }
};

/**
 * Work that does not depend on the variation number, made once per #analyse_rig call and reused by
 * every candidate. `voxel_viable` is the thin-shape decision of Auto: it is made once (the first
 * candidate asks, the others reuse it) instead of 8 times.
 */
struct SharedWork {
  /** -1 = not decided yet. */
  int voxel_viable = -1;
  float thin_ratio = 0.0f;
  /** Mirror plane: asked once (`plane_done`). `planes`: every plane the shape qualifies for (X
   * class first), `plane` the one in use (#choose_plane decides it from the rigs). */
  bool plane_done = false;
  bool plane_checked = false;
  Vector<MirrorPlane> planes;
  std::optional<MirrorPlane> plane;
  /** The centre line of one number, kept for the candidates that reuse it (-1 = none). */
  int centre_number = -1;
  CentreChoice centre;
  /** The cleaned-up graph of that centre line (`graph_number` = the number it was made for, -1 =
   * none): the candidates that share the centre line start from a copy of it. */
  int graph_number = -1;
  Graph graph;
  /** Voxel size of a Variation candidate that had to make the grid coarser for a big sheet (0 =
   * none; never set by the default centre line, see #centre_line_stage). */
  float voxel_min_size = 0.0f;
  std::unique_ptr<SurfaceBVH> bvh;
  /** BFA - see #CentreMemo; `mesh_key` stands for the mesh of this analysis. */
  CentreMemo *memo = nullptr;
  uint64_t mesh_key = 0;

  SharedWork(const AnalysisInput &in) : memo(in.memo)
  {
    if (memo != nullptr) {
      const int64_t sizes[2] = {in.mesh.positions.size(), in.mesh.tris.size()};
      mesh_key = hash_bytes(HASH_START, sizes, sizeof(sizes));
      mesh_key = hash_bytes(mesh_key, in.mesh.positions.data(), in.mesh.positions.size_in_bytes());
      mesh_key = hash_bytes(mesh_key, in.mesh.tris.data(), in.mesh.tris.size_in_bytes());
    }
  }
};

/**
 * The center line `make` gives, or the one kept from an earlier call with the same settings.
 * `settings` starts with a number for the method. A run that was stopped is not kept.
 */
static CentreLine remembered_line(const SharedWork *shared,
                                  const Span<float> settings,
                                  bool &r_thin,
                                  const FunctionRef<CentreLine(bool &r_thin)> make)
{
  if (shared == nullptr || shared->memo == nullptr) {
    return make(r_thin);
  }
  const uint64_t key = hash_bytes(shared->mesh_key, settings.data(), settings.size_in_bytes());
  for (const CentreMemo::Entry &entry : shared->memo->entries) {
    if (entry.key == key) {
      r_thin = entry.thin;
      return entry.line;
    }
  }
  CentreLine line = make(r_thin);
  if (line.finished) {
    shared->memo->entries.append({key, line, r_thin});
  }
  return line;
}

static CentreLine contraction_line(const TriMeshRef &mesh,
                                   const ContractSettings &cs,
                                   const SharedWork *shared,
                                   ProgressFn progress)
{
  bool thin = false;
  return remembered_line(shared, {1.0f, cs.detail, cs.growth_factor}, thin, [&](bool & /*thin*/) {
    return contract_centre_line(mesh, cs, progress);
  });
}

/** Thin-shape decision of Auto (see #VOXEL_GRID_MIN_RATIO), made once per call. */
static bool voxel_grid_viable(SharedWork *shared, const TriMeshRef &mesh)
{
  if (shared != nullptr && shared->voxel_viable >= 0) {
    return shared->voxel_viable != 0;
  }
  const VoxelPlan plan = plan_voxel_grid(mesh, VoxelSettings());
  const bool viable = plan.ratio >= VOXEL_GRID_MIN_RATIO;
  if (shared != nullptr) {
    shared->voxel_viable = viable ? 1 : 0;
    shared->thin_ratio = plan.ratio;
  }
  return viable;
}

static int count_ends_raw_joined(const CentreLine &line)
{
  Graph g = graph_from_centre_line(line);
  join_pieces(g, {}, {}, 1.0f);
  return g.ends();
}

/**
 * BFA - large to small Blob (#7373): the centre line of the method Blob (chosen, or picked by
 * Auto). A plate is not a blob: it gets the contraction line of Limbs and Sheets.
 */
static CentreChoice blob_stage(const TriMeshRef &mesh,
                               const float detail,
                               const int variation,
                               const float3 &turn_axis,
                               const SharedWork *shared,
                               ProgressFn progress,
                               /* BFA - polish round 13 (#7373): Shape Blob chosen by the user. */
                               const float sensitivity = 1.0f)
{
  CentreChoice out;
  out.method = "BLOB";
  out.large_to_small = true;
  const VariationParams vp = variation_params(variation);
  BlobSettings bs;
  bs.detail = detail;
  bs.sensitivity = sensitivity;
  if (variation > 0) {
    bs.variation = variation;
    bs.turn_angle = vp.turn;
    bs.turn_axis = turn_axis;
  }
  if (shared != nullptr && shared->plane.has_value()) {
    bs.mirrored = true;
    bs.mirror_normal = shared->plane->normal;
    bs.mirror_d = shared->plane->d;
  }
  out.line = remembered_line(
      shared,
      {2.0f,
       bs.detail,
       bs.sensitivity,
       float(bs.variation),
       bs.turn_angle,
       bs.turn_axis.x,
       bs.turn_axis.y,
       bs.turn_axis.z,
       bs.mirrored ? 1.0f : 0.0f,
       bs.mirror_normal.x,
       bs.mirror_normal.y,
       bs.mirror_normal.z,
       bs.mirror_d},
      out.thin,
      [&](bool &r_thin) { return blob_centre_line(mesh, bs, r_thin, progress); });
  if (out.thin) {
    ContractSettings cs;
    cs.detail = std::max(detail, AUTO_PICK_DETAIL);
    if (variation > 0) {
      cs.growth_factor = vp.growth_factor;
    }
    out.method = "LIMBS";
    out.large_to_small = false;
    out.line = contraction_line(mesh, cs, shared, progress);
  }
  out.finished = out.line.finished;
  for (const NamedValue &v : out.line.info) {
    if (std::string(v.name) == "voxel_size") {
      out.voxel_size = float(v.value);
    }
  }
  return out;
}

/** The centre line by voxel thinning. */
static CentreChoice thinning_stage(const TriMeshRef &mesh,
                                   const float detail,
                                   const int variation,
                                   const float3 &turn_axis,
                                   SharedWork *shared,
                                   ProgressFn progress)
{
  CentreChoice out;
  out.method = "BLOB";
  VoxelSettings vs;
  vs.detail = std::min(1.0f, std::max(0.0f, 0.75f + 0.625f * (detail - 0.6f)));
  if (variation > 0) {
    vs.turn_angle = variation_params(variation).turn;
    vs.turn_axis = turn_axis;
  }
  if (shared != nullptr) {
    vs.min_voxel_size = shared->voxel_min_size;
  }
  bool thin = false;
  out.line = remembered_line(
      shared,
      {3.0f,
       vs.detail,
       vs.turn_angle,
       vs.turn_axis.x,
       vs.turn_axis.y,
       vs.turn_axis.z,
       vs.min_voxel_size},
      thin,
      [&](bool & /*thin*/) { return voxel_centre_line(mesh, vs, progress); });
  out.finished = out.line.finished;
  if (!out.finished) {
    return out;
  }
  for (const NamedValue &v : out.line.info) {
    if (std::string(v.name) == "voxel_size") {
      out.voxel_size = float(v.value);
    }
    /* Not remembered from the default centre line (number 0): a Variation call makes it only
     * when the default is not in the cache yet, so the candidates would start on another grid
     * depending on what ran before in the session, and the same number would give another rig.
     */
    if (std::string(v.name) == "sheet_coarsened" && v.value > 0.0 && shared != nullptr &&
        variation > 0)
    {
      shared->voxel_min_size = out.voxel_size;
    }
  }
  return out;
}

/**
 * BFA - whether Auto builds its Blob from large to small. Not when that line has fewer ends than
 * the thinned one (a tail, ears or antennae would get no bone; Auto only takes a thinned line that
 * is not frayed, so its ends are real), and not when the core is a disc (the cap of a mushroom):
 * the thinned line is kept then.
 */
static bool blob_keeps_limbs(const CentreChoice &blob, const int ends_voxel)
{
  if (blob.thin) {
    return false;
  }
  for (const NamedValue &v : blob.line.info) {
    if (std::string(v.name) == "flat_core") {
      return false;
    }
  }
  /* One point makes one bone, which has two ends. */
  int ends = blob.line.positions.size() == 1 ? 2 : count_ends_raw_joined(blob.line);
  /* BFA - review 20 (#7373): the ends the rules for side limbs added do not count. A fly got two
   * pairs of legs from the ground up, was built from large to small and lost its third pair. */
  for (const NamedValue &v : blob.line.info) {
    if (std::string(v.name) == "added_ends") {
      ends -= int(v.value);
    }
  }
  return ends >= ends_voxel;
}

static CentreChoice centre_line_stage(const TriMeshRef &mesh,
                                      const Shape shape,
                                      float detail,
                                      const bool open_mesh,
                                      const int variation,
                                      const float3 &turn_axis,
                                      SharedWork *shared,
                                      ProgressFn progress,
                                      const float blob_sensitivity = 1.0f)
{
  if (shape == Shape::Blob) {
    return blob_stage(mesh, detail, variation, turn_axis, shared, progress, blob_sensitivity);
  }
  /* The methods never prune harder than the default (0.6); Detail below it removes limbs by
   * their size afterwards (chains). BFA - large to small Blob has sizes of its own for Low. */
  const float wanted_detail = detail;
  detail = std::max(detail, AUTO_PICK_DETAIL);
  if (shape == Shape::Auto && std::abs(detail - AUTO_PICK_DETAIL) > 1e-6f) {
    const ScaledProgress first{progress, 0.0f, 0.5f};
    const CentreChoice pick = centre_line_stage(
        mesh, Shape::Auto, AUTO_PICK_DETAIL, open_mesh, variation, turn_axis, shared, first);
    if (!pick.finished) {
      return pick;
    }
    const ScaledProgress second{progress, 0.5f, 1.0f};
    if (pick.method == "BLOB") {
      return pick.large_to_small ?
                 blob_stage(mesh, wanted_detail, variation, turn_axis, shared, second) :
                 thinning_stage(mesh, detail, variation, turn_axis, shared, second);
    }
    return centre_line_stage(
        mesh, Shape::Limbs, detail, false, variation, turn_axis, shared, second);
  }
  const VariationParams vp = variation_params(variation);
  CentreChoice out;
  CentreLine contraction;
  const bool is_auto = shape == Shape::Auto;
  if (shape == Shape::Auto || shape == Shape::Limbs) {
    ContractSettings cs;
    cs.detail = detail;
    if (variation > 0) {
      cs.growth_factor = vp.growth_factor;
    }
    const ScaledProgress p{progress, 0.0f, is_auto ? 0.5f : 1.0f};
    contraction = contraction_line(mesh, cs, shared, p);
    if (!contraction.finished) {
      out.finished = false;
      return out;
    }
  }
  std::string pick = "LIMBS";
  bool run_voxel = false;
  int ends_limbs = 0;
  if (is_auto) {
    ends_limbs = count_ends_raw_joined(contraction);
    out.ends_limbs = ends_limbs;
    run_voxel = ends_limbs <= VOXEL_MAX_ENDS;
    if (run_voxel) {
      /* A shape too thin for the voxel budget is not even tried (flower: 27.7 s for 4866 ends
       * that were thrown away). Decided once per call, not once per candidate. */
      if (!voxel_grid_viable(shared, mesh)) {
        run_voxel = false;
      }
    }
    pick = "LIMBS";
  }
  CentreChoice voxel;
  if (run_voxel) {
    voxel = thinning_stage(
        mesh, detail, variation, turn_axis, shared, ScaledProgress{progress, 0.5f, 0.9f});
    if (!voxel.finished) {
      out.finished = false;
      return out;
    }
    const int ends_voxel = count_ends_raw_joined(voxel.line);
    out.ends_voxel = ends_voxel;
    const float lim = float(ends_limbs) +
                      std::max<float>(AUTO_END_WINDOW, AUTO_END_SHARE * float(ends_limbs));
    /* On an OPEN mesh contraction makes fans of ends at the open rims, so "voxel thinning must
     * find at least as many ends" is dropped there. */
    const float low = open_mesh ? 0.0f : float(ends_limbs);
    pick = (low <= float(ends_voxel) && float(ends_voxel) <= lim) ? "BLOB" : "LIMBS";
    if (vp.second) {
      pick = pick == "BLOB" ? "LIMBS" : "BLOB";
    }
    /* BFA - a voxel centre line without an edge is no centre line (a small convex shape that
     * thins down to nothing: a boot, a star, a chair of 200 triangles). On an open mesh the
     * "at least as many ends" test is off, and 0 ends passed it, so the empty line was picked
     * and the tool refused. The contraction line is used then. */
    if (voxel.line.edges.is_empty()) {
      pick = "LIMBS";
    }
  }
  /* BFA - large to small Blob (#7373): the picked Blob is built from large to small when that
   * keeps the limbs, see #blob_keeps_limbs. */
  if (pick == "BLOB") {
    CentreChoice blob = blob_stage(
        mesh, wanted_detail, variation, turn_axis, shared, ScaledProgress{progress, 0.9f, 1.0f});
    if (!blob.finished || blob_keeps_limbs(blob, out.ends_voxel)) {
      blob.ends_limbs = out.ends_limbs;
      blob.ends_voxel = out.ends_voxel;
      return blob;
    }
    voxel.ends_limbs = out.ends_limbs;
    voxel.ends_voxel = out.ends_voxel;
    return voxel;
  }
  out.method = pick;
  out.line = std::move(contraction);
  return out;
}

/** Name of a piece bone: the object name, with .001 ... when the object has several shells. */
static std::string piece_name(const AnalysisInput &in, const Assembly &as, const int shell)
{
  auto object_of = [&](const int vertex) {
    int o = 0;
    for (int i = 0; i + 1 < in.object_offsets.size(); i++) {
      if (in.object_offsets[i] <= vertex) {
        o = i;
      }
    }
    return o;
  };
  Vector<int> labels;
  for (const Vector<int> &g : as.groups) {
    labels.extend(g);
  }
  const int obj = object_of(shell);
  int index = 0, same = 0;
  for (const int l : labels) {
    if (object_of(l) == obj) {
      if (l == shell) {
        index = same;
      }
      same++;
    }
  }
  const std::string base = obj < in.object_names.size() ? in.object_names[obj] : "piece";
  if (same == 1) {
    return base;
  }
  char num[16];
  std::snprintf(num, sizeof(num), ".%03d", index + 1);
  return base + num;
}

/** One bone per part of the assembly `as` of the mesh of `in`, method "PIECES". */
static void fill_assembly_rig(RigResult &R,
                              const AnalysisInput &in,
                              const Assembly &as,
                              const float diag)
{
  const AssemblyRig rig = build_assembly_rig(in.mesh, as, diag);
  for (const int i : rig.bones.index_range()) {
    const PieceBone &pb = rig.bones[i];
    BoneSpec b;
    b.name = pb.shell < 0 ? "root" : piece_name(in, as, pb.shell);
    b.head = pb.head;
    b.tail = pb.tail;
    b.radius_head = b.radius_tail = b.weight_radius_head = pb.radius;
    b.parent = pb.parent;
    b.roll_axis = pb.roll;
    b.connect = false;
    b.joint_head = 2 * i;
    b.joint_tail = 2 * i + 1;
    /* BFA - only the extra root of the assembly (several groups) is a handle in the Root
     * collection; a part at the base is a part of the shape and deforms. A single group gets
     * its root from #ensure_root_bone. The first part of a group is Main, the others Limbs. */
    b.group = pb.shell < 0 ? BoneGroup::Root : pb.parent < 0 ? BoneGroup::Main : BoneGroup::Limbs;
    b.no_deform = pb.shell < 0;
    R.bones.append(std::move(b));
  }
  R.vertex_bone = rig.vertex_bone;
  R.method = "PIECES";
  R.symmetric = false;
  R.symmetry_status = SymmetryStatus::Pieces;
  R.chains = rig.bones.size();
}

/** Summary of the default result for the variation check. */
struct Summary {
  int bones = 0;
  int chains = 0;
  Vector<float3> joints;
  float diag = 1.0f;
};

static Summary summarize(const RigResult &R, const float diag)
{
  Summary s;
  s.bones = R.bones.size();
  s.chains = R.chains;
  s.diag = diag;
  for (const BoneSpec &b : R.bones) {
    s.joints.append(b.head);
  }
  for (const BoneSpec &b : R.bones) {
    s.joints.append(b.tail);
  }
  return s;
}

static float joint_diff(Span<float3> a, Span<float3> b, const float diag)
{
  double sa = 0.0, sb = 0.0;
  for (const float3 &p : a) {
    float best = 1e30f;
    for (const float3 &q : b) {
      best = std::min(best, math::distance_squared(p, q));
    }
    sa += std::sqrt(best);
  }
  for (const float3 &q : b) {
    float best = 1e30f;
    for (const float3 &p : a) {
      best = std::min(best, math::distance_squared(p, q));
    }
    sb += std::sqrt(best);
  }
  return float(0.5 * (sa / double(a.size()) + sb / double(b.size())) / diag);
}

struct CacheEntry {
  uint64_t key;
  Summary summary;
};
static Vector<CacheEntry> &base_cache()
{
  static Vector<CacheEntry> cache;
  return cache;
}

/** What the default result depends on: the vertex positions and every option except Variation. */
static uint64_t input_key(const AnalysisInput &in, const RigOptions &o)
{
  uint64_t h = HASH_START;
  auto mix = [&](const void *data, const size_t size) { h = hash_bytes(h, data, size); };
  mix(in.mesh.positions.data(), in.mesh.positions.size() * sizeof(float3));
  mix(in.mesh.tris.data(), in.mesh.tris.size() * sizeof(int3));
  mix(in.left_out.positions.data(), in.left_out.positions.size() * sizeof(float3));
  mix(&o.shape, sizeof(o.shape));
  mix(&o.detail, sizeof(o.detail));
  mix(&o.blob_sensitivity, sizeof(o.blob_sensitivity));
  mix(&o.bone_length, sizeof(o.bone_length));
  mix(&o.max_bones, sizeof(o.max_bones));
  mix(&o.straighten, sizeof(o.straighten));
  mix(&o.spacing, sizeof(o.spacing));
  mix(&o.root, sizeof(o.root));
  mix(&o.symmetry, sizeof(o.symmetry));
  mix(&o.recognize_parts, sizeof(o.recognize_parts));
  mix(&o.rigid_parts, sizeof(o.rigid_parts));
  mix(&o.group_small_parts, sizeof(o.group_small_parts));
  /* BFA - the rest of what the centre line and the mirror plane read from the input: a cached
   * candidate must never be reused after one of them changed. */
  mix(&in.has_cursor, sizeof(in.has_cursor));
  mix(&in.world_x, sizeof(in.world_x));
  mix(&in.world_origin, sizeof(in.world_origin));
  mix(&o.symmetry_tolerance, sizeof(o.symmetry_tolerance));
  mix(&in.cursor, sizeof(in.cursor));
  mix(&in.local_x, sizeof(in.local_x));
  mix(&in.object_origin, sizeof(in.object_origin));
  if (in.figure_of_parts) {
    mix(&in.figure_of_parts, sizeof(in.figure_of_parts));
  }
  return h;
}

/**
 * BFA - one bone along the longest direction of the shape (the axis of most spread of the
 * vertices), the rig of last resort for a closed ordinary mesh that has no centre line (a small
 * convex shape) or whose blob is one point. The head is the lower end. A compact shape (a cube, a
 * bean) has no longest direction: the bone stands upright. With a mirror plane it lies on it.
 * Empty when all vertices lie on one point.
 */
static RigResult single_bone_rig(const AnalysisInput &in, const std::optional<MirrorPlane> &plane)
{
  RigResult R;
  R.method = "SINGLE";
  R.symmetry_status = SymmetryStatus::Plain;
  const Span<float3> V = in.mesh.positions;
  if (V.is_empty()) {
    return R;
  }
  double3 mean(0.0);
  for (const float3 &p : V) {
    mean += double3(p);
  }
  mean /= double(V.size());
  double cov[3][3] = {};
  for (const float3 &p : V) {
    const double3 d = double3(p) - mean;
    for (int i = 0; i < 3; i++) {
      for (int j = 0; j < 3; j++) {
        cov[i][j] += d[i] * d[j];
      }
    }
  }
  /* Power iteration for the axis of most spread; a start that is not an axis of symmetry. */
  double3 axis(0.577, 0.5771, 0.5769);
  for (int it = 0; it < 64; it++) {
    double3 next(0.0);
    for (int i = 0; i < 3; i++) {
      next[i] = cov[i][0] * axis[0] + cov[i][1] * axis[1] + cov[i][2] * axis[2];
    }
    const double len = math::length(next);
    if (len < 1e-30) {
      break;
    }
    axis = next / len;
  }
  /* BFA - large to small Blob (#7373): the spread along the axis against the spread across it. A
   * shape less than 1.3 times as long as it is wide has no axis of its own. */
  if (plane.has_value()) {
    const double3 normal = double3(plane->normal);
    axis -= normal * math::dot(axis, normal);
    /* Nothing left: the longest direction runs across the plane, the bone stands upright. */
    axis = math::length(axis) < 0.5 ? double3(0.0) : math::normalize(axis);
  }
  double along = 0.0, across = 0.0;
  for (const float3 &p : V) {
    const double3 d = double3(p) - mean;
    const double t = math::dot(d, axis);
    along += t * t;
    across += math::length_squared(d - axis * t);
  }
  if (math::length(axis) < 0.5 || along < 1.69 * 0.5 * across) {
    axis = double3(0.0, 0.0, 1.0);
  }
  if (plane.has_value()) {
    const double3 normal = double3(plane->normal);
    mean -= normal * (math::dot(mean, normal) - double(plane->d));
    R.symmetry_status = SymmetryStatus::Symmetric;
    R.symmetric = true;
    R.plane_normal = plane->normal;
    R.plane_d = plane->d;
  }
  if (axis.z < 0.0) {
    axis = -axis;
  }
  double lo = 1e300, hi = -1e300, radius = 0.0;
  for (const float3 &p : V) {
    const double3 d = double3(p) - mean;
    const double t = math::dot(d, axis);
    lo = std::min(lo, t);
    hi = std::max(hi, t);
    radius += math::length(d - axis * t);
  }
  radius /= double(V.size());
  if (!(hi - lo > 1e-9)) {
    return R;
  }
  BoneSpec b;
  /* BFA - not "root": the root bone of every rig is a handle of its own (#ensure_root_bone), this
   * one carries the shape. */
  b.name = "body";
  b.head = float3(mean + axis * lo);
  b.tail = float3(mean + axis * hi);
  b.radius_head = b.radius_tail = b.weight_radius_head = float(radius);
  b.parent = -1;
  b.connect = false;
  b.group = BoneGroup::Main;
  b.joint_head = 0;
  b.joint_tail = 1;
  R.bones.append(std::move(b));
  R.chains = 1;
  return R;
}

/**
 * BFA - loose pieces (#7373): a piece of the center line that touches nothing else hangs on the
 * nearest bone instead of on the root, the rule separate pieces already follow (see
 * #build_assembly_rig). Only the longest piece and pieces clearly longer than this one can carry
 * it, so two equal pieces (a pair of eyes) never hang on each other; the longest stays on the
 * root. On a symmetric rig a piece of one side hangs on that side or on the middle, a middle
 * piece on the middle only, so that the rig stays mirrored. A piece with a wide gap to everything
 * (the arms of a character whose torso is another object) stays on the root: hung on the nearest
 * bone, one arm swung the other. Only parents change, no bone moves.
 *
 * \a all_bones has the root at 0, \a bone_chain is -1 for bones that do not deform, pieces come
 * longest first and \a piece_first is the first bone of each.
 */
static void hang_loose_pieces(MutableSpan<BoneSpec> all_bones,
                              const Span<int> bone_chain,
                              const Span<char> bone_side,
                              const Span<int> piece_first,
                              const Span<double> piece_length,
                              const float diagonal,
                              const bool symmetric)
{
  /* "Clearly longer", as #LARGER_PART of separate pieces does for volumes. */
  constexpr double LONGER_PIECE = 1.2;
  /* Farther than this share of the size from every other bone and a piece hangs on nothing. */
  constexpr float MAX_GAP = 0.15f;
  for (const int piece : piece_first.index_range().drop_front(1)) {
    const int first = piece_first[piece];
    const int end = piece + 1 < piece_first.size() ? piece_first[piece + 1] :
                                                     int(all_bones.size());
    char side = 'C';
    for (int i = first; i < end; i++) {
      if (bone_chain[i] >= 0) {
        side = bone_side[i];
        break;
      }
    }
    int best = -1;
    float best_distance = math::square(MAX_GAP * diagonal);
    for (const int other : IndexRange(piece)) {
      if (other != 0 && !(piece_length[other] > LONGER_PIECE * piece_length[piece])) {
        continue;
      }
      for (int c = piece_first[other]; c < piece_first[other + 1]; c++) {
        if (bone_chain[c] < 0 || (symmetric && bone_side[c] != 'C' && bone_side[c] != side)) {
          continue;
        }
        for (int i = first; i < end; i++) {
          for (const float3 &point : {all_bones[i].head, all_bones[i].tail}) {
            const float d = dist_squared_to_line_segment_v3(
                point, all_bones[c].head, all_bones[c].tail);
            if (d < best_distance) {
              best_distance = d;
              best = c;
            }
          }
        }
      }
    }
    if (best >= 0) {
      for (int i = first; i < end; i++) {
        if (all_bones[i].parent == 0) {
          all_bones[i].parent = best;
          all_bones[i].connect = false;
        }
      }
    }
  }
}

/**
 * BFA - heads round 2 (#7373): shoulders and head of a standing body without a mirror plane. The
 * analysis frame turns the long side of the shape to X, which says nothing about left and front:
 * this works on a copy turned to the axes of the object, and takes it over only when the body has
 * two shoulders, so every other rig stays exactly as it was.
 */
static void place_plain_body(const PartsContext &piece,
                             const float3 &object_x,
                             const Vector<Chain> &chains,
                             PieceBones &pb,
                             JointIds &joints,
                             Vector<RecognizedHead> &report)
{
  if (math::length(float2(object_x.x, object_x.y)) < 0.5f) {
    return; /* The object lies on its side: its X says nothing. */
  }
  const Frame turn(math::normalize(float3(object_x.x, object_x.y, 0.0f)));
  auto turned = [&](Span<float3> points) {
    Vector<float3> out(points.size());
    for (const int i : points.index_range()) {
      out[i] = turn.to_frame(points[i]);
    }
    return out;
  };
  const Vector<float3> positions = turned(piece.positions);
  const Vector<float3> left_out = turned(piece.left_out_positions);
  PartsContext ctx = piece;
  ctx.positions = positions;
  ctx.left_out_positions = left_out;
  Vector<Chain> turned_chains = chains;
  for (Chain &c : turned_chains) {
    c.pts = turned(c.pts);
  }
  PieceBones body = pb;
  for (BoneSpec &b : body.bones) {
    b.head = turn.to_frame(b.head);
    b.tail = turn.to_frame(b.tail);
    b.roll_axis = turn.to_frame(b.roll_axis);
  }
  const SurfaceBVH bvh(positions, piece.tris);
  const std::optional<PlainShoulders> shoulders = place_plain_shoulders(
      ctx, bvh, turned_chains, body, joints);
  if (!shoulders) {
    return;
  }
  const int heads = report.size();
  place_heads(ctx, turned_chains, shoulders, body, joints, report);
  for (BoneSpec &b : body.bones) {
    b.head = turn.to_world(b.head);
    b.tail = turn.to_world(b.tail);
    b.roll_axis = turn.to_world(b.roll_axis);
  }
  for (RecognizedHead &h : report.as_mutable_span().drop_front(heads)) {
    h.mouth_hinge = turn.to_world(h.mouth_hinge);
    h.mouth_corner = turn.to_world(h.mouth_corner);
    h.mouth_above = turn.to_world(h.mouth_above);
  }
  pb = std::move(body);
}

/**
 * One complete analysis. `centre_number` is the variation number the centre line is made with (0 =
 * the default centre line); `style` changes the chain stages only; `shared` carries what does not
 * depend on the number.
 */
static RigResult analyse_once(const AnalysisInput &in,
                              const RigOptions &opts,
                              const int centre_number,
                              const StyleParams &style,
                              SharedWork &shared,
                              ProgressFn progress)
{
  RigResult R;
  StepProgress steps(progress, 0.0f, 1.0f);
  /* Esc: every step boundary asks the callback and leaves at once when it says stop. */
  auto stopped = [&]() {
    if (steps.stopped()) {
      R.finished = false;
      return true;
    }
    return false;
  };
  const TriMeshRef &mesh = in.mesh;
  double t0 = now_seconds();
  steps.at(0.0f, W_GATHER);
  if (!shared.bvh) {
    shared.bvh = std::make_unique<SurfaceBVH>(mesh.positions, mesh.tris);
  }
  const SurfaceBVH &bvh = *shared.bvh;
  float3 lo = mesh.positions[0], hi = mesh.positions[0];
  for (const float3 &p : mesh.positions) {
    lo = math::min(lo, p);
    hi = math::max(hi, p);
  }
  const float diag = math::distance(lo, hi);
  const float zmin = lo.z;
  R.timing.append({"gather", now_seconds() - t0});

  /* Separate rigid parts: one bone per part. */
  const float s_pieces = W_GATHER;
  steps.at(s_pieces, W_PIECES);
  if (stopped()) {
    return R;
  }
  if (opts.shape == Shape::Auto || opts.shape == Shape::Pieces) {
    t0 = now_seconds();
    Assembly as;
    /* BFA - Auto knows how many surface pieces the cleanup merged away (see #detect_assembly). */
    /* BFA - rigid parts (#7373): Auto with Weights Rigid also takes a selection of several
     * separate parts for pieces when the usual rules decline it (the maintainer: the Rigid rig
     * only needs one bone per part, the Automatic one was bloated and changing Weights did not
     * rebuild it). A single body has no second part, a body with small parts is still a body. */
    bool found = detect_assembly(mesh,
                                 diag,
                                 opts.shape == Shape::Pieces,
                                 as,
                                 opts.shape == Shape::Auto ? in.patches_merged : 0,
                                 false,
                                 opts.group_small_parts);
    /* The organic-body guard (a game model of touching shells is a body) holds here too: a
     * low-poly character or animal with Weights Rigid keeps its limbs, knees and hands, a rig of
     * six to twenty pieces could not be posed. */
    const bool rigid_parts =
        !found && opts.shape == Shape::Auto && opts.rigid_parts &&
        detect_assembly(mesh, diag, false, as, in.patches_merged, true, opts.group_small_parts);
    if (found || rigid_parts) {
      R.pieces_for_rigid_weights = rigid_parts;
      fill_assembly_rig(R, in, as, diag);
      R.timing.append({"pieces", now_seconds() - t0});
      return R;
    }
    R.timing.append({"pieces", now_seconds() - t0});
  }

  /* The mirror plane is looked for BEFORE the centre line: a turned voxel grid (Variation) must
   * be turned about the plane's normal to stay symmetric. */
  std::optional<MirrorPlane> plane;
  const float sym_tol_base = opts.symmetry_tolerance * diag;
  if (opts.symmetry) {
    t0 = now_seconds();
    Vector<PlaneCandidate> cands;
    cands.append({in.local_x, in.object_origin, PlaneNormalSource::LocalX});
    cands.append({in.world_x, in.world_origin, PlaneNormalSource::WorldX});
    if (!shared.plane_done) {
      shared.planes = find_planes(mesh, bvh, diag, sym_tol_base, cands);
      if (!shared.planes.is_empty()) {
        shared.plane = shared.planes[0];
      }
      shared.plane_done = true;
    }
    plane = shared.plane;
    R.timing.append({"plane", now_seconds() - t0});
  }
  /* BFA - a plane found with the loose tolerance (hand-modelled mesh) also builds its centre line
   * and chains with that tolerance. */
  const float sym_tol = (plane.has_value() && plane->tolerance > 0.0f) ? plane->tolerance :
                                                                         sym_tol_base;
  const float3 axis = plane.has_value() ? plane->normal : float3(0, 0, 1);
  const float s_centre = s_pieces + W_PIECES;
  steps.at(s_centre, W_CENTRE);
  if (stopped()) {
    return R;
  }
  t0 = now_seconds();
  const ScaledProgress centre_cb{progress, s_centre, s_centre + W_CENTRE};
  auto centre_fn = [&](const float f) { return centre_cb(f); };
  CentreChoice cc;
  if (shared.centre_number == centre_number && shared.centre.finished) {
    /* A candidate of the same number: the centre line is the expensive step and stays. */
    cc = shared.centre;
  }
  else {
    cc = centre_line_stage(mesh,
                           opts.shape == Shape::Pieces ? Shape::Auto :
                           opts.blob_as_plate          ? Shape::Limbs :
                                                         opts.shape,
                           opts.detail,
                           has_boundary_edges(mesh),
                           centre_number,
                           axis,
                           &shared,
                           ProgressFn(centre_fn),
                           opts.blob_sensitivity);
    if (cc.finished) {
      shared.centre_number = centre_number;
      shared.centre = cc;
    }
  }
  if (!cc.finished) {
    R.finished = false;
    return R;
  }
  R.method = cc.method;
  R.thinned_line = cc.method == "BLOB" && !cc.large_to_small;
  /* Said only when the user asked for Blob (Auto may pick what it wants). */
  R.blob_thin = cc.thin && opts.shape == Shape::Blob;
  /* BFA - large to small Blob (#7373): a compact blob is one point, which makes one bone. */
  if (cc.large_to_small && cc.line.positions.size() == 1) {
    RigResult lone = single_bone_rig(in, plane);
    if (!lone.bones.is_empty()) {
      lone.method = "BLOB";
      /* BFA - polish round 13 (#7373): the one bone stays inside too. Measured in the frame of the
       * mirror plane, the bone stays on it. */
      const Frame turned(plane.has_value() ? plane->normal : float3(1.0f, 0.0f, 0.0f));
      Vector<float3> positions;
      for (const float3 &p : mesh.positions) {
        positions.append(turned.to_frame(p));
      }
      for (BoneSpec &b : lone.bones) {
        b.head = turned.to_frame(b.head);
        b.tail = turned.to_frame(b.tail);
      }
      const SurfaceBVH turned_bvh(positions, mesh.tris);
      PartsContext pc;
      pc.positions = positions;
      pc.tris = mesh.tris;
      pc.diagonal = diag;
      pc.symmetric = lone.symmetric;
      pc.x0 = lone.symmetric ? plane->d : 0.0f;
      keep_blob_bones_inside(pc, turned_bvh, lone.bones);
      for (BoneSpec &b : lone.bones) {
        b.head = turned.to_world(b.head);
        b.tail = turned.to_world(b.tail);
      }
      return lone;
    }
  }
  R.timing.append({"centre_line", now_seconds() - t0});
  R.info.append({"ends_limbs", double(cc.ends_limbs)});
  R.info.append({"ends_voxel", double(cc.ends_voxel)});
  R.info.append({"centre_nodes", double(cc.line.positions.size())});

  const float s_graph = s_centre + W_CENTRE;
  steps.at(s_graph, W_GRAPH);
  if (stopped()) {
    return R;
  }
  t0 = now_seconds();
  /* BFA - the graph clean-up (radii, joining the pieces) depends on the centre line only, so the
   * candidates of a Variation that share a centre line start from a copy of it: on a mesh with a
   * big centre line (a thinned sheet: 20000 nodes) it took half a second per candidate. */
  Graph g;
  if (shared.graph_number == centre_number && shared.centre_number == centre_number) {
    g = shared.graph;
  }
  else {
    g = graph_from_centre_line(cc.line);
    inside_radii(g, bvh);
    join_graph_pieces(g, mesh);
    finish_radii(g);
    if (cc.method == "LIMBS") {
      refine_centre(g, bvh);
      finish_radii(g);
    }
    shared.graph = g;
    shared.graph_number = centre_number;
  }
  R.timing.append({"graph", now_seconds() - t0});

  /* Mirror symmetry FIRST: the analysis runs in a frame where the plane is x = x0 and the centre
   * line is made exactly symmetric before tree, chains and bones exist. */
  const float s_sym = s_graph + W_GRAPH;
  steps.at(s_sym, W_SYMMETRY);
  if (stopped()) {
    return R;
  }
  t0 = now_seconds();
  R.symmetry_status = opts.symmetry ? SymmetryStatus::Plain : SymmetryStatus::Off;
  std::optional<Frame> frame;
  Vector<float3> Vf;
  std::unique_ptr<SurfaceBVH> bvh_f;
  Vector<float3> pre_roots;
  float3 cursor = in.cursor;
  bool symmetric = false;
  /* BFA - review 21 (#7373): the Blob rules for side limbs added legs or a body bone. */
  bool leg_pairs = false;
  float x0 = 0.0f;
  if (opts.symmetry && plane.has_value()) {
    frame = Frame(plane->normal);
    Graph gf = g;
    for (float3 &p : gf.P) {
      p = frame->to_frame(p);
    }
    Vf = Vector<float3>(mesh.positions.size());
    for (const int i : mesh.positions.index_range()) {
      Vf[i] = frame->to_frame(mesh.positions[i]);
    }
    bvh_f = std::make_unique<SurfaceBVH>(Vf, mesh.tris);
    /* Hubs are merged first (a hub near the plane goes on it), then the centre line is made
     * symmetric. The root is chosen on this graph and moved to the nearest plane node later: the
     * symmetric graph has new hubs (the legs meet below the hip) that the "nearest to all the
     * feet" rule would pick, and a main chain that started there ran into the tail. */
    int hubs = merge_hubs(gf, bvh_f.get(), 1.0f, plane->d);
    const float3 cur_f = in.has_cursor ? frame->to_frame(in.cursor) : float3(0.0f);
    for (const Vector<int> &comp : gf.pieces()) {
      pre_roots.append(gf.P[choose_root(gf, comp, opts.root, in.has_cursor ? &cur_f : nullptr)]);
    }
    const TriMeshRef mesh_f{Vf, mesh.tris};
    SymmetryInfo sinfo;
    /* BFA - review 20 (#7373): of two twin limbs in Blob only one has a line, its half is the one
     * to keep (see #symmetrize_graph). */
    int prefer_half = 0;
    for (const NamedValue &v : cc.line.info) {
      if (std::string(v.name) == "twin_side") {
        prefer_half = int(v.value);
      }
      leg_pairs |= std::string(v.name) == "added_ends";
    }
    if (symmetrize_graph(gf,
                         mesh_f,
                         *bvh_f,
                         plane->d,
                         sym_tol,
                         sinfo,
                         prefer_half,
                         leg_pairs,
                         cc.large_to_small))
    {
      g = std::move(gf);
      inside_radii(g, *bvh_f);
      finish_radii(g);
      /* BFA - the radii are measured on the mesh, which is a little different on the two sides
       * (the loose tolerance accepts hand-modelled meshes): twin nodes get the mean of the two, so
       * every later decision that reads a radius (junctions, pruning, even spacing) is the same
       * on both sides. */
      for (int i = 0; i < g.size(); i++) {
        const int m = g.partner[i];
        if (m > i) {
          g.R[i] = g.R[m] = 0.5f * (g.R[i] + g.R[m]);
          g.Rin[i] = g.Rin[m] = 0.5f * (g.Rin[i] + g.Rin[m]);
        }
      }
      symmetric = true;
      x0 = plane->d;
      hubs += merge_hubs(g, bvh_f.get(), 1.0f, plane->d, &g.on_plane);
      if (in.has_cursor) {
        cursor = cur_f;
      }
      R.symmetry_status = SymmetryStatus::Symmetric;
    }
    else {
      frame.reset();
      R.symmetry_status = SymmetryStatus::NotEnough;
      R.symmetry_refusal = sinfo.reason;
    }
  }
  R.timing.append({"symmetry", now_seconds() - t0});
  t0 = now_seconds();
  if (!symmetric) {
    merge_hubs(g, &bvh, 1.0f);
  }
  R.timing.append({"hubs", now_seconds() - t0});

  /* From here on V and the bvh are those of the frame when the rig is symmetric. */
  const Span<float3> V = symmetric ? Span<float3>(Vf) : mesh.positions;
  Vector<float3> left_out_positions = in.left_out.positions;
  if (symmetric) {
    for (float3 &p : left_out_positions) {
      p = frame->to_frame(p);
    }
  }

  Vector<Vector<int>> pieces = g.pieces();
  Vector<double> lengths;
  for (const Vector<int> &c : pieces) {
    double len = 0.0;
    for (const int a : c) {
      for (const int b : g.adj[a]) {
        if (a < b) {
          len += math::distance(g.P[a], g.P[b]);
        }
      }
    }
    lengths.append(len);
  }
  Vector<int> order(pieces.size());
  for (const int i : order.index_range()) {
    order[i] = i;
  }
  std::stable_sort(order.begin(), order.end(), [&](const int a, const int b) {
    return lengths[a] > lengths[b];
  });
  const bool multi = pieces.size() > 1;
  R.symmetric = symmetric;
  Vector<BoneSpec> all_bones;
  Vector<int> bone_chain;
  Vector<char> bone_side;
  /* BFA - smart parts (#7373): 1 for the bones of a recognized hand. */
  Vector<char> bone_part;
  if (multi) {
    all_bones.append(BoneSpec());
    bone_chain.append(-1);
    bone_side.append(0);
    bone_part.append(0);
  }
  JointIds joints;
  Vector<float3> piece_roots;
  Vector<float> piece_root_radii;
  /* First bone of every piece that was built, and the length of its centre line. */
  Vector<int> piece_first;
  Vector<double> piece_length;
  const float s_chains = s_sym + W_SYMMETRY;
  int total_chains = 0;
  for (const int oi : order.index_range()) {
    const Vector<int> &comp = pieces[order[oi]];
    /* BFA - Max Bones holds for the whole rig: the pieces are done longest first, and when the
     * bones already made use the budget the shorter ones are left out (they were the noise of a
     * thinned sheet, hundreds of them gave 514 bones against a limit of 30). */
    const int budget = opts.max_bones - int(all_bones.size());
    if (oi > 0 && budget <= 0) {
      break;
    }
    steps.at(s_chains, W_CHAINS, float(oi) / float(order.size()));
    if (stopped()) {
      return R;
    }
    int root = choose_root(g, comp, opts.root, in.has_cursor ? &cursor : nullptr);
    if (symmetric) {
      /* The tree of a symmetric centre line starts ON the plane (it is made on one half and
       * mirrored), at the plane node nearest to this piece's pre-chosen root. */
      Vector<int> near;
      for (const int i : comp) {
        if (g.is_on_plane(i)) {
          near.append(i);
        }
      }
      if (!near.is_empty() && !pre_roots.is_empty()) {
        float3 ref = pre_roots[0];
        float best_piece = 1e30f;
        for (const float3 &q : pre_roots) {
          float m = 1e30f;
          for (const int i : comp) {
            m = std::min(m, math::distance(g.P[i], q));
          }
          if (m < best_piece) {
            best_piece = m;
            ref = q;
          }
        }
        int best = near[0];
        float bd = 1e30f;
        for (const int i : near) {
          const float d = math::distance(g.P[i], ref);
          if (d < bd) {
            bd = d;
            best = i;
          }
        }
        root = best;
      }
    }
    Tree tree = make_tree(g, root);
    if (symmetric) {
      tree.has_mirror = true;
      tree.mirror = x0;
      tree.leg_pairs = leg_pairs;
    }
    place_junctions(tree);
    ChainParams cp;
    cp.straighten = opts.straighten * style.straighten;
    cp.bone_scale = style.bone_scale;
    if (opts.bone_length <= 0.0f) {
      cp.bone_scale *= std::exp2(-DETAIL_BONE_GAIN * (opts.detail - AUTO_PICK_DETAIL));
    }
    cp.bone_length = opts.bone_length;
    /* BFA - the share of one piece, but never more than what is left of Max Bones. */
    cp.max_bones = std::min(std::max<int>(8, opts.max_bones / std::max<int>(pieces.size(), 1)),
                            std::max(budget, 1));
    cp.noise = cc.method == "BLOB" ? cc.voxel_size * 1.2f : 0.0f;
    /* Leaf chains shorter than (0.8 + 2.5 x (1 - max(detail, 0.6))) x their mean radius are stubs;
     * Detail below 0.6 prunes by limb size instead (chains). */
    cp.min_len = 2.5f * (1.0f - std::max(opts.detail, AUTO_PICK_DETAIL)) + 0.8f;
    /* BFA - large to small Blob (#7373): its features already stick out clearly, only a chain
     * shorter than its own radius is a stub (a knot, a bump). */
    cp.blob = cc.large_to_small;
    if (cp.blob) {
      cp.min_len = BLOB_MIN_LENGTH;
    }
    cp.floor_len = 0.03f * diag;
    cp.size = diag;
    cp.detail = opts.detail;
    cp.main_min = symmetric ? 3 : 0;
    cp.spacing = opts.spacing;
    cp.branch_snap = EVEN_BRANCH_SNAP;
    Vector<Chain> ch = build_piece_chains(tree, cp);
    if (opts.palm) {
      make_palms(ch, V, diag, opts.bone_length);
    }
    const std::string prefix = multi ? letters(oi) + "." : "";
    bool has_roles = false;
    if (symmetric) {
      Vector<float> radii;
      for (const Chain &c : ch) {
        for (const int n : c.nodes) {
          if (n >= 0) {
            radii.append(g.Rin[n]);
          }
        }
      }
      std::sort(radii.begin(), radii.end());
      float median = 0.0f;
      if (!radii.is_empty()) {
        const int m = radii.size();
        median = m % 2 ? radii[m / 2] : 0.5f * (radii[m / 2 - 1] + radii[m / 2]);
      }
      const float tol = std::max(sym_tol, 0.35f * median);
      symmetrize_chains(ch, x0, tol);
      const TriMeshRef mesh_sup{Vf, mesh.tris};
      enforce_chain_symmetry(ch, x0, tol, diag, cp.max_bones, [&](const Chain &c) {
        return support_share(mesh_sup, *bvh_f, c.pts, c.rad) >= CHAIN_SUPPORT_MIN;
      });
      has_roles = assign_roles(ch, x0, tol, zmin, diag, V);
      if (has_roles) {
        /* The last joint of a leg goes down to the sole (1 % of the size above the lowest point of
         * the shape): the centre line ends in the middle of the foot. */
        for (Chain &c : ch) {
          if (c.role == "leg") {
            c.pts.last().z = std::min(c.pts.last().z, zmin + 0.01f * diag);
          }
        }
      }
    }
    name_chains(ch, prefix, has_roles);
    total_chains += ch.size();
    /* BFA - review 20 (#7373): with a body bone the limbs can join the main line beside the root
     * (ears of a head), the root keeps its bone to the ground then. */
    bool body_bone = false;
    for (const NamedValue &v : cc.line.info) {
      body_bone |= std::string(v.name) == "body_bone";
    }
    const bool stub = tree.children[root].size() >= (body_bone ? 1 : 2);
    PieceBones pb = make_bones(
        ch,
        stub,
        prefix,
        opts.root == RootMode::Lowest ? std::optional<float>(zmin) : std::nullopt,
        oi,
        joints,
        diag,
        [&](const float3 &a, const float3 &b) {
          const TriMeshRef mesh_stub{V, mesh.tris};
          return segment_inside_share(mesh_stub, symmetric ? *bvh_f : bvh, a, b);
        });
    /* BFA - smart parts (#7373): hands are read from the surface and replace the bones beyond the
     * wrist; the rest of the rig stays as the chains made it. */
    if (opts.recognize_parts) {
      PartsContext pc;
      pc.positions = V;
      pc.tris = mesh.tris;
      pc.left_out_positions = left_out_positions;
      pc.left_out_tris = in.left_out.tris;
      pc.diagonal = diag;
      pc.ground = zmin;
      pc.symmetric = symmetric;
      pc.x0 = x0;
      pc.detail = opts.detail;
      pc.piece_index = oi;
      pc.multi = multi;
      pc.prefix = prefix;
      recognize_hands(pc, ch, pb, joints, R.hands);
      /* BFA - feet round (#7373): the same for the end of a leg. */
      recognize_feet(pc, ch, pb, joints, R.feet);
      /* BFA - feet round (#7373): the leg of a body with a recognized hand or foot gets its joint
       * at the knee, the arm of a hand its elbow. Part of Recognize Parts: the two bones are a
       * template like the hand, and with the option off the rig stays the one the tool made
       * before the parts existed. */
      shape_limb_joints(pc, ch, pb, joints);
      /* BFA - shoulders (#7373): the arm chain starts where it meets the body's centre line, the
       * shoulder is measured on the surface. */
      place_shoulders(pc, symmetric ? *bvh_f : bvh, ch, pb, joints);
      /* BFA - heads (#7373): the head of a standing body stands above its shoulders. */
      if (symmetric) {
        const int64_t heads_before = R.heads.size();
        place_heads(pc, ch, std::nullopt, pb, joints, R.heads);
        if (R.heads.size() == heads_before) {
          /* BFA - heads round 2 (#7373): the head of a four-legged animal. */
          place_animal_head(pc, ch, pb, joints, R.heads);
        }
      }
      else {
        /* BFA - heads round 2 (#7373): a posed body or one with a weapon. */
        place_plain_body(pc, in.local_x, ch, pb, joints, R.heads);
      }
      /* BFA - pieces and presets (#7373): a joint of a recognized part that lies outside the mesh
       * (an ankle of a thin foot, a finger root) is pulled inside, last, after every template. */
      pull_part_joints_inside(pc, symmetric ? *bvh_f : bvh, pb);
    }
    const int off = all_bones.size();
    piece_first.append(off);
    piece_length.append(lengths[order[oi]]);
    for (const int i : pb.bones.index_range()) {
      BoneSpec b = std::move(pb.bones[i]);
      b.parent = b.parent >= 0 ? b.parent + off : (multi ? 0 : -1);
      if (b.parent == 0 && multi) {
        b.connect = false;
      }
      all_bones.append(std::move(b));
      bone_chain.append(pb.chain[i]);
      bone_side.append(pb.side[i]);
      bone_part.append(i < pb.part.size() ? pb.part[i] : 0);
    }
    piece_roots.append(g.P[root]);
    piece_root_radii.append(g.Rin[root]);
  }
  if (multi && cc.method == "LIMBS") {
    hang_loose_pieces(
        all_bones, bone_chain, bone_side, piece_first, piece_length, diag, symmetric);
  }
  if (multi) {
    /* Under the root of the biggest piece (pieces are sorted longest first). */
    Vector<float> rr = piece_root_radii;
    std::sort(rr.begin(), rr.end());
    const int m = rr.size();
    const float median = m % 2 ? rr[m / 2] : 0.5f * (rr[m / 2 - 1] + rr[m / 2]);
    BoneSpec &b = all_bones[0];
    b.name = "root";
    b.head = float3(piece_roots[0].x, piece_roots[0].y, zmin);
    b.tail = float3(piece_roots[0].x, piece_roots[0].y, zmin + std::max(median, 1e-3f));
    b.radius_head = b.radius_tail = b.weight_radius_head = median;
    b.parent = -1;
    b.connect = false;
    b.joint_head =
        joints.emplace(std::array<int, 4>{-1, 3, 0, 0}, int(joints.size())).first->second;
    b.joint_tail =
        joints.emplace(std::array<int, 4>{-1, 3, 1, 0}, int(joints.size())).first->second;
  }
  /* Bone groups: Root = the stub (a handle, no chain); symmetric rigs: Center / Left / Right;
   * else Main (chain 0) and Limbs. BFA - a bone without a parent is no longer Root by that fact:
   * the first body bone of a rig without a stub is a part of the shape (see #ensure_root_bone). */
  for (const int i : all_bones.index_range()) {
    BoneSpec &b = all_bones[i];
    if (bone_chain[i] < 0) {
      b.group = BoneGroup::Root;
      b.no_deform = true;
    }
    else if (symmetric) {
      /* BFA - smart parts (#7373): the bones of a hand have a collection of their own. */
      const bool hand = bone_part[i] == 1;
      b.group = bone_side[i] == 'L' ? (hand ? BoneGroup::LeftHand : BoneGroup::Left) :
                bone_side[i] == 'R' ? (hand ? BoneGroup::RightHand : BoneGroup::Right) :
                                      BoneGroup::Center;
    }
    else {
      b.group = bone_chain[i] == 0 ? BoneGroup::Main : BoneGroup::Limbs;
    }
  }
  /* BFA - polish round 13 (#7373): only Low keeps very long bones. Before the Blob pass, which
   * looks at the new joints too. */
  if (opts.detail >= HAND_DEPTH_MEDIUM_FROM) {
    PartsContext pc;
    pc.positions = V;
    pc.tris = mesh.tris;
    pc.diagonal = diag;
    pc.symmetric = symmetric;
    pc.x0 = x0;
    split_long_bones(pc, symmetric ? *bvh_f : bvh, all_bones, joints, opts.max_bones);
  }
  /* BFA - polish round 13 (#7373): no joint of a Blob rig in the air, last, after every step that
   * moves joints (the leg ends go down to the sole, mirrored chains, loose pieces). A plate under
   * the shape Blob has its line from Limbs and Sheets and is meant too. */
  if (cc.method == "BLOB" || opts.shape == Shape::Blob) {
    PartsContext pc;
    pc.positions = V;
    pc.tris = mesh.tris;
    pc.diagonal = diag;
    pc.symmetric = symmetric;
    pc.x0 = x0;
    if (!keep_blob_bones_inside(pc, symmetric ? *bvh_f : bvh, all_bones) && cc.method == "BLOB" &&
        opts.shape == Shape::Blob)
    {
      /* BFA - review 20 (#7373): two loose arms without a body between them got a rig in the empty
       * middle. No blob to follow there: treated like a plate. */
      RigOptions plate = opts;
      plate.blob_as_plate = true;
      SharedWork own_work(in);
      R = analyse_once(in, plate, centre_number, style, own_work, progress);
      R.blob_thin = R.method == "LIMBS";
      return R;
    }
  }
  steps.at(s_chains, W_CHAINS, 1.0f);
  if (frame.has_value()) {
    for (BoneSpec &b : all_bones) {
      b.head = frame->to_world(b.head);
      b.tail = frame->to_world(b.tail);
      b.roll_axis = frame->to_world(b.roll_axis);
    }
    /* BFA - heads round 2 (#7373): the mouth line goes back with the bones. */
    for (RecognizedHead &h : R.heads) {
      h.mouth_hinge = frame->to_world(h.mouth_hinge);
      h.mouth_corner = frame->to_world(h.mouth_corner);
      h.mouth_above = frame->to_world(h.mouth_above);
    }
    R.plane_normal = plane->normal;
    R.plane_d = plane->d;
  }
  R.bones = std::move(all_bones);
  R.chains = total_chains;
  R.finished = !steps.stopped();
  return R;
}

}  // namespace

void frame_result_to_world(RigResult &result, const AnalysisFrame &frame)
{
  for (BoneSpec &b : result.bones) {
    b.head = frame.point_to_world(b.head);
    b.tail = frame.point_to_world(b.tail);
    /* BFA - smart parts (#7373): the roll hint of a hand bone is a direction (zero stays zero). */
    b.roll_axis = frame.dir_to_world(b.roll_axis);
    const float s = float(frame.scale);
    b.radius_head *= s;
    b.radius_tail *= s;
    b.weight_radius_head *= s;
  }
  /* BFA - heads round 2 (#7373): the mouth line of the jaw weight split. */
  for (RecognizedHead &h : result.heads) {
    h.mouth_hinge = frame.point_to_world(h.mouth_hinge);
    h.mouth_corner = frame.point_to_world(h.mouth_corner);
    h.mouth_above = frame.point_to_world(h.mouth_above);
    /* BFA - face extras (#7373). */
    for (FaceFeature &f : h.face) {
      const float s = float(frame.scale);
      f.head = frame.point_to_world(f.head);
      f.tail = frame.point_to_world(f.tail);
      f.from = frame.point_to_world(f.from);
      f.to = frame.point_to_world(f.to);
      f.inner *= s;
      f.outer *= s;
      f.eyeball *= s;
    }
  }
  /* BFA - puppet jaws (#7373): the mouth goes to world space with the bones. */
  for (PuppetMouth &m : result.mouths) {
    const float s = float(frame.scale);
    m.hinge = frame.point_to_world(m.hinge);
    m.forward = frame.dir_to_world(m.forward);
    m.up = frame.dir_to_world(m.up);
    m.side = frame.dir_to_world(m.side);
    for (float *length : {&m.depth,
                          &m.corner,
                          &m.length_low,
                          &m.length_up,
                          &m.half_width,
                          &m.thick_low,
                          &m.thick_up})
    {
      *length *= s;
    }
    for (MouthStation &st : m.stations) {
      for (float *length : {&st.s, &st.lo, &st.lip_low, &st.middle, &st.lip_up, &st.hi}) {
        *length *= s;
      }
    }
  }
  /* BFA - cleanup: the record of the small shells that follow the body. */
  for (SetAsideShell &shell : result.set_aside) {
    /* The box of the frame turned into world axes: the box of its eight corners. */
    float3 lo(std::numeric_limits<float>::max()), hi(std::numeric_limits<float>::lowest());
    for (int corner = 0; corner < 8; corner++) {
      const float3 c((corner & 1) ? shell.box_max.x : shell.box_min.x,
                     (corner & 2) ? shell.box_max.y : shell.box_min.y,
                     (corner & 4) ? shell.box_max.z : shell.box_min.z);
      const float3 w = frame.point_to_world(c);
      lo = math::min(lo, w);
      hi = math::max(hi, w);
    }
    shell.centre = frame.point_to_world(shell.centre);
    shell.box_min = lo;
    shell.box_max = hi;
    shell.area *= float(frame.scale * frame.scale);
    shell.distance *= float(frame.scale);
    shell.reach *= float(frame.scale);
  }
  const float3 n = frame.dir_to_world(result.plane_normal);
  /* n . p_world = n . centre + scale * (n_frame . p_frame) */
  /* BFA - the frame can be turned in every direction now (the axes of the object), so the plane
   * normal has a Z part too. */
  result.plane_d = float(double(result.plane_d) * frame.scale + double(n.x) * frame.centre.x +
                         double(n.y) * frame.centre.y + double(n.z) * frame.centre.z);
  result.plane_normal = n;
}

bool has_boundary_edges(const TriMeshRef &mesh)
{
  Vector<uint64_t> keys;
  keys.reserve(mesh.tris.size() * 3);
  for (const int3 &t : mesh.tris) {
    for (int k = 0; k < 3; k++) {
      const uint32_t a = uint32_t(t[k]), b = uint32_t(t[(k + 1) % 3]);
      keys.append((uint64_t(std::min(a, b)) << 32) | std::max(a, b));
    }
  }
  std::sort(keys.begin(), keys.end());
  for (int64_t i = 0; i < keys.size();) {
    int64_t j = i;
    while (j < keys.size() && keys[j] == keys[i]) {
      j++;
    }
    if (j - i == 1) {
      return true;
    }
    i = j;
  }
  return false;
}

/**
 * BFA - side limbs of a symmetric rig (#7373, review 10 D4): the number of `.L` bones. A plane
 * that cuts through the limbs of a character (front to back) leaves few of them; the left-right
 * plane gives the arms and the legs as side pairs.
 */
static int side_bone_count(const RigResult &R)
{
  if (!R.symmetric) {
    return 0;
  }
  int count = 0;
  for (const BoneSpec &b : R.bones) {
    const std::string &n = b.name;
    count += n.size() >= 3 && n.compare(n.size() - 2, 2, ".L") == 0;
  }
  return count;
}

/** A shape that qualifies for the plane of its Y class only, or for both, has the plane decided
 * by its rig (#analyse_choosing_plane). A rig with at least this many `.L` bones (two limbs of two
 * bones) is a body with arms or legs. Measured on metaball characters (review 10): the left-right
 * rig of a biped has 16 (hands included) and 7 to 8 without, the same body mirrored front to back
 * (a raised arm, or facing along X) has 2. */
constexpr int PLANE_SIDE_BONES_MIN = 4;

/**
 * BFA - which mirror plane (#7373, review 10 D4). A shape that qualifies for one plane only (X
 * class) is symmetric about it. When it qualifies for the Y class only (a character that faces
 * along X) or for both (a smooth body is front-to-back symmetric too: a metaball character, a
 * table), the rig tells: the left-right plane gives arms and legs as side pairs, the front-back
 * plane cuts through them and the limbs end up on the plane. The first plane (X) stays when its
 * rig has at least #PLANE_SIDE_BONES_MIN side bones; else the other one is tried and wins
 * only when it has that many itself (or any, when the first plane was refused): a straight tube,
 * a snake or a dumbbell that lies along Y is symmetric about both planes, its X rig is one middle
 * chain, and the Y plane cuts it into two halves of 3 side bones each that would be named as a
 * pair of legs (review 11). A Y plane with no limbs is dropped and the rig is plain (a posed
 * character that is front-to-back symmetric except for its raised arm: share 0.97 for Y, 0.82
 * for X).
 * Decided once per call (`plane_checked`) on the first analysis; the centre line is made again for
 * the other plane (its voxel grid is turned about the plane's normal).
 */
static RigResult analyse_choosing_plane(const AnalysisInput &in,
                                        const RigOptions &opts,
                                        const int centre_number,
                                        const StyleParams &style,
                                        SharedWork &shared,
                                        ProgressFn progress)
{
  RigResult R = analyse_once(in, opts, centre_number, style, shared, progress);
  if (shared.plane_checked || !shared.plane_done || !R.finished || R.method == "PIECES") {
    return R;
  }
  shared.plane_checked = true;
  const bool both = shared.planes.size() == 2;
  const bool y_only = shared.planes.size() == 1 &&
                      (shared.planes[0].normal_source == PlaneNormalSource::LocalY ||
                       shared.planes[0].normal_source == PlaneNormalSource::WorldY);
  if (!both && !y_only) {
    return R;
  }
  const int limbs = side_bone_count(R);
  if (limbs >= PLANE_SIDE_BONES_MIN) {
    return R;
  }
  /* What was made for the first plane (centre line, graph) does not hold for another. */
  auto forget = [&](const std::optional<MirrorPlane> &plane) {
    shared.plane = plane;
    shared.centre_number = -1;
    shared.centre = CentreChoice();
    shared.graph_number = -1;
    shared.graph = Graph();
  };
  const ScaledProgress quiet{progress, 0.0f, 0.0f};
  if (both) {
    forget(shared.planes[1]);
    RigResult other = analyse_once(in, opts, centre_number, style, shared, ProgressFn(quiet));
    /* When the first plane was refused (its rig is plain), any side bones of the other one win. */
    const int needed = R.symmetric ? PLANE_SIDE_BONES_MIN : 1;
    if (other.finished && side_bone_count(other) >= needed) {
      return other;
    }
    forget(shared.planes[0]);
    return R;
  }
  forget(std::nullopt);
  return analyse_once(in, opts, centre_number, style, shared, ProgressFn(quiet));
}

/**
 * The analysis of one selection as it is (no shell is left out). #analyse_rig calls it on the
 * whole selection or on the body without its skin shells.
 */
static RigResult analyse_rig_mesh(const AnalysisInput &in,
                                  const RigOptions &opts,
                                  ProgressFn progress)
{
  const TriMeshRef &mesh = in.mesh;
  float3 lo = mesh.positions[0], hi = mesh.positions[0];
  for (const float3 &p : mesh.positions) {
    lo = math::min(lo, p);
    hi = math::max(hi, p);
  }
  const float diag = math::distance(lo, hi);
  const uint64_t key = input_key(in, opts);
  Vector<CacheEntry> &cache = base_cache();
  auto store = [&](const RigResult &R) {
    if (R.finished && !R.bones.is_empty() && R.method != "PIECES") {
      for (const int i : cache.index_range()) {
        if (cache[i].key == key) {
          cache.remove(i);
          break;
        }
      }
      cache.append({key, summarize(R, diag)});
      while (cache.size() > VARIATION_CACHE_SIZE) {
        cache.remove(0);
      }
    }
  };
  SharedWork shared(in);
  auto with_thin_ratio = [&](RigResult R) {
    if (shared.voxel_viable >= 0) {
      R.info.append({"thin_ratio", double(shared.thin_ratio)});
    }
    /* BFA - puppet jaws (#7373): an open mouth is looked for on these planes too. */
    R.planes = shared.planes;
    R.planes_known = shared.plane_done;
    return R;
  };
  if (opts.variation <= 0) {
    RigOptions o = opts;
    o.variation = 0;
    RigResult R = analyse_choosing_plane(in, o, 0, StyleParams(), shared, progress);
    store(R);
    return with_thin_ratio(std::move(R));
  }
  const Summary *base = nullptr;
  for (const CacheEntry &e : cache) {
    if (e.key == key) {
      base = &e.summary;
    }
  }
  Summary base_copy;
  float lo0 = 0.0f;
  if (base == nullptr) {
    RigOptions o0 = opts;
    o0.variation = 0;
    const ScaledProgress p0{progress, 0.0f, 0.3f};
    RigResult R0 = analyse_choosing_plane(in, o0, 0, StyleParams(), shared, ProgressFn(p0));
    if (!R0.finished || R0.method == "PIECES" || R0.bones.is_empty()) {
      return R0;
    }
    store(R0);
    base_copy = summarize(R0, diag);
    lo0 = 0.3f;
  }
  else {
    base_copy = *base;
  }
  /* Share of the bar of every candidate: the two that make a centre line take most of it. */
  constexpr float CANDIDATE_SHARE[VARIATION_ATTEMPTS] = {
      0.60f, 0.05f, 0.05f, 0.05f, 0.20f, 0.05f / 3, 0.05f / 3, 0.05f / 3};
  RigResult best, nearest;
  bool have_best = false;
  float best_d = -1.0f;
  /* When no candidate is usable: the one whose bone count is nearest to the default's (|log|
   * of the ratio), not simply the last one (that gave rigs of 370 bones against 51). */
  float nearest_ratio = std::numeric_limits<float>::max();
  float done = 0.0f;
  const int second_centre = second_centre_number(opts.variation);
  for (int k = 0; k < VARIATION_ATTEMPTS; k++) {
    RigOptions o = opts;
    const int number = opts.variation + VARIATION_STEP * k;
    /* The first candidate of a centre line changes nothing else (as the prototype); the following
     * ones keep the centre line and change the chain rules. */
    const bool new_centre = k == 0 || k == VARIATION_NEW_CENTRE_AT;
    const int centre_number = k < VARIATION_NEW_CENTRE_AT ? opts.variation : second_centre;
    const StyleParams style = new_centre ? StyleParams() : style_params(number);
    const float a = lo0 + (1.0f - lo0) * done;
    done += CANDIDATE_SHARE[k];
    const float b = lo0 + (1.0f - lo0) * std::min(done, 1.0f);
    const ScaledProgress p{progress, a, b};
    RigResult R = analyse_choosing_plane(in, o, centre_number, style, shared, ProgressFn(p));
    if (!R.finished || R.bones.is_empty() || R.method == "PIECES") {
      return R;
    }
    const Summary s = summarize(R, diag);
    const float d = joint_diff(s.joints, base_copy.joints, base_copy.diag);
    const bool usable = VARIATION_BONES_LO * float(base_copy.bones) <= float(s.bones) &&
                        float(s.bones) <= VARIATION_BONES_HI * float(base_copy.bones) &&
                        s.chains >= base_copy.chains;
    R.info.append({"variation_attempt", double(k)});
    R.info.append({"variation_diff", double(d)});
    if (usable && d >= VARIATION_MIN_DIFF) {
      return with_thin_ratio(std::move(R));
    }
    if (usable && d > best_d) {
      best = R;
      have_best = true;
      best_d = d;
    }
    const float ratio = std::abs(
        std::log(float(std::max(s.bones, 1)) / float(std::max(base_copy.bones, 1))));
    if (ratio < nearest_ratio) {
      nearest_ratio = ratio;
      nearest = std::move(R);
    }
  }
  if (have_best) {
    best.info.append({"variation_note_best", 1.0});
    return with_thin_ratio(std::move(best));
  }
  nearest.info.append({"variation_note_nearest", 1.0});
  return with_thin_ratio(std::move(nearest));
}

/**
 * BFA - the last guard of Max Bones: while the rig has more bones than the limit, the shortest
 * bone that has no child is taken away (ties: the one made last), together with its mirror twin.
 * The vertices that followed it follow its parent. The limit is kept in every method, also when
 * the rules above produced more (Separate Pieces with hundreds of parts, a chain that cannot be
 * simplified further). Rigs within the limit are not touched.
 */
static void limit_bones(RigResult &R, const int max_bones)
{
  const int n = R.bones.size();
  if (n <= max_bones || max_bones < 1) {
    return;
  }
  Vector<int> children(n, 0);
  for (const BoneSpec &b : R.bones) {
    if (b.parent >= 0) {
      children[b.parent]++;
    }
  }
  /* Smallest (length, -index) first. */
  using Item = std::pair<float, int>;
  auto later = [](const Item &a, const Item &b) {
    return a.first != b.first ? a.first > b.first : a.second < b.second;
  };
  std::priority_queue<Item, std::vector<Item>, decltype(later)> leaves(later);
  auto length_of = [&](const int i) { return math::distance(R.bones[i].head, R.bones[i].tail); };
  /* BFA - a root bone does not deform, so it is not counted as a leaf of a rig that goes on below
   * it. A root that is alone (no parent, no child: the stub of a separate loose part, found by the
   * Max Bones fuzz run on a character with floating pieces) has no weights and may go: without
   * this the limit was exceeded by one bone per such part. */
  auto removable_leaf = [&](const int i) {
    return !R.bones[i].no_deform || R.bones[i].parent < 0;
  };
  for (int i = 0; i < n; i++) {
    if (children[i] == 0 && removable_leaf(i)) {
      leaves.push({length_of(i), i});
    }
  }
  Vector<bool> removed(n, false);
  /* Where the vertices of a removed bone go: its parent. */
  Vector<int> redirect(n);
  for (int i = 0; i < n; i++) {
    redirect[i] = i;
  }
  int count = n;
  auto remove = [&](const int i) {
    removed[i] = true;
    count--;
    const int p = R.bones[i].parent;
    redirect[i] = p;
    if (p >= 0 && --children[p] == 0 && removable_leaf(p)) {
      leaves.push({length_of(p), p});
    }
  };
  /* A mirror pair (`name.L` / `name.R`) goes together: taking one side only would leave a rig
   * that is not symmetric any more (a finger less on the right, found by the review's fuzz run).
   * The twin goes too when it has no child either; the rig can then end one bone below the limit.
   */
  Map<std::string, int> index_of_name;
  for (int i = 0; i < n; i++) {
    index_of_name.add_overwrite(R.bones[i].name, i);
  }
  auto twin_of = [&](const int i) {
    const std::string &name = R.bones[i].name;
    const int64_t size = name.size();
    if (size < 3 || name[size - 2] != '.' || (name.back() != 'L' && name.back() != 'R')) {
      return -1;
    }
    std::string twin = name;
    twin.back() = name.back() == 'L' ? 'R' : 'L';
    return index_of_name.lookup_default(twin, -1);
  };
  while (count > max_bones && !leaves.empty()) {
    const int i = leaves.top().second;
    leaves.pop();
    if (removed[i]) {
      continue; /* Already taken as the twin of another bone. */
    }
    remove(i);
    const int t = twin_of(i);
    if (t >= 0 && !removed[t] && children[t] == 0) {
      remove(t);
    }
  }
  Vector<int> new_index(n, -1);
  Vector<BoneSpec> kept;
  for (int i = 0; i < n; i++) {
    if (!removed[i]) {
      new_index[i] = kept.size();
      kept.append(std::move(R.bones[i]));
    }
  }
  for (BoneSpec &b : kept) {
    /* The parent of a kept bone is kept (only leaves are taken). */
    b.parent = b.parent >= 0 ? new_index[b.parent] : -1;
  }
  for (int &vb : R.vertex_bone) {
    int i = vb;
    while (i >= 0 && removed[i]) {
      i = redirect[i];
    }
    vb = i >= 0 ? new_index[i] : -1;
  }
  R.bones = std::move(kept);
}

/**
 * BFA - cleanup (#7373): a body that is an assembly of rigid parts by itself (#analyse_rig_mesh
 * gave "PIECES") has one bone per vertex of the body mesh; the small shells that were left out
 * follow the nearest bone, so the list is made for every vertex of the whole selection.
 */
static void expand_vertex_bones(RigResult &R, const BodyMesh &body, const TriMeshRef &whole)
{
  const int n = whole.positions.size();
  Vector<int> expanded(n, -1);
  for (const int i : body.source.index_range()) {
    if (i < R.vertex_bone.size()) {
      expanded[body.source[i]] = R.vertex_bone[i];
    }
  }
  Vector<int> left;
  for (const int v : IndexRange(n)) {
    if (expanded[v] < 0) {
      left.append(v);
    }
  }
  /* The root of an assembly does not deform (it has no vertex group): a shell nearest to it would
   * be left without weights, so only the parts are candidates. */
  Vector<WeightBone> capsules;
  Vector<int> capsule_bone;
  for (const int i : R.bones.index_range()) {
    const BoneSpec &b = R.bones[i];
    if (b.no_deform) {
      continue;
    }
    WeightBone w;
    w.head = b.head;
    w.tail = b.tail;
    w.radius_head = b.radius_head;
    w.radius_tail = b.radius_tail;
    capsules.append(w);
    capsule_bone.append(i);
  }
  if (!left.is_empty() && !capsules.is_empty()) {
    Array<float3> points(left.size());
    for (const int k : left.index_range()) {
      points[k] = whole.positions[left[k]];
    }
    const Array<int> nearest = nearest_bones(points, capsules);
    for (const int k : left.index_range()) {
      expanded[left[k]] = capsule_bone[nearest[k]];
    }
  }
  R.vertex_bone = std::move(expanded);
}

/** BFA - pieces and presets (#7373): the triangles of `whole` that are not in the used vertices.
 */
struct LeftOutMesh {
  Vector<float3> positions;
  Vector<int3> tris;

  LeftOutMesh(const TriMeshRef &whole, Span<int> used_vertices)
  {
    Vector<bool> used(whole.positions.size(), false);
    for (const int v : used_vertices) {
      used[v] = true;
    }
    for (const int3 &t : whole.tris) {
      if (used[t.x] && used[t.y] && used[t.z]) {
        continue;
      }
      const int first = int(positions.size());
      positions.extend({whole.positions[t.x], whole.positions[t.y], whole.positions[t.z]});
      tris.append(int3(first, first + 1, first + 2));
    }
  }
};

static RigResult analyse_rig_first(const AnalysisInput &in,
                                   const RigOptions &opts,
                                   ProgressFn progress)
{
  /* BFA - round 5: clothes lying on a body and thin membranes between other shells do not make a
   * centre line of their own; the rig comes from the body shells and the weights of every vertex
   * from its bones (`extract_body_mesh`). Not for Separate Pieces, where every shell is a part. */
  if (opts.shape != Shape::Pieces && !in.mesh.positions.is_empty()) {
    float3 lo = in.mesh.positions[0], hi = in.mesh.positions[0];
    for (const float3 &p : in.mesh.positions) {
      lo = math::min(lo, p);
      hi = math::max(hi, p);
    }
    const float diag = math::distance(lo, hi);
    /* BFA - "Group Small Parts" (#7373): a mesh that is an assembly once its tiny parts are
     * grouped is built from all of them; the rules below would take them out first. */
    Assembly grouped;
    if (opts.group_small_parts && opts.shape == Shape::Auto &&
        detect_assembly(in.mesh, diag, false, grouped, in.patches_merged, opts.rigid_parts, true))
    {
      RigResult R = analyse_rig_mesh(in, opts, progress);
      limit_bones(R, opts.max_bones);
      return R;
    }
    /* BFA - cleanup (#7373): small shells that sit on a large one (buttons, eyes, teeth, hair
     * tufts, armour plates) follow its bones and are left out of the analysis, before the garment
     * rule looks at what is left. Their record goes into the result. */
    BodyMesh small_left;
    Vector<SetAsideShell> set_aside;
    const bool small_out = extract_small_shells(in.mesh, diag, small_left, set_aside);
    const TriMeshRef main_mesh = small_out ? TriMeshRef{small_left.positions, small_left.tris} :
                                             in.mesh;
    /* An assembly of rigid parts keeps every part (review 5): there a thin plate that touches two
     * others is a part, not a membrane (a box of six plates became one plate with one bone, a thin
     * sword blade in a fist lost its bone, a paper plane of panels lost its pieces). Asked only
     * when shells would be left out, so the check costs nothing on all other selections. */
    Assembly whole;
    BodyMesh body;
    if (extract_body_mesh(main_mesh, diag, body) &&
        !detect_assembly(
            main_mesh, diag, false, whole, opts.shape == Shape::Auto ? in.patches_merged : 0))
    {
      AnalysisInput in_body = in;
      in_body.mesh = TriMeshRef{body.positions, body.tris};
      Vector<int> body_vertices = body.source;
      if (small_out) {
        for (int &v : body_vertices) {
          v = small_left.source[v];
        }
      }
      const LeftOutMesh left_out(in.mesh, body_vertices);
      in_body.left_out = TriMeshRef{left_out.positions, left_out.tris};
      RigResult R = analyse_rig_mesh(in_body, opts, progress);
      /* A body that is an assembly of rigid parts by itself keeps the whole selection: its
       * per-vertex bone list belongs to the vertices of the body mesh, not of the selection. */
      /* BFA - a body analysis that ended without bones falls back to the whole selection. */
      if (!R.finished || (!R.bones.is_empty() && R.method != "PIECES")) {
        R.info.append({"skin_shells", double(body.skin_shells)});
        R.set_aside = set_aside;
        /* BFA - puppet jaws (#7373): the whole mesh can have a plane when this part has none. */
        R.planes_known &= !R.planes.is_empty();
        limit_bones(R, opts.max_bones);
        return R;
      }
    }
    if (small_out) {
      AnalysisInput in_main = in;
      in_main.mesh = main_mesh;
      const LeftOutMesh left_out(in.mesh, small_left.source);
      in_main.left_out = TriMeshRef{left_out.positions, left_out.tris};
      RigResult R = analyse_rig_mesh(in_main, opts, progress);
      if (!R.finished || !R.bones.is_empty()) {
        if (R.method == "PIECES") {
          /* Parts of an assembly: one bone per vertex of the whole selection. */
          expand_vertex_bones(R, small_left, in.mesh);
        }
        R.set_aside = set_aside;
        /* BFA - puppet jaws (#7373): the whole mesh can have a plane when this part has none. */
        R.planes_known &= !R.planes.is_empty();
        limit_bones(R, opts.max_bones);
        return R;
      }
    }
  }
  RigResult R = analyse_rig_mesh(in, opts, progress);
  limit_bones(R, opts.max_bones);
  return R;
}

/**
 * BFA - what is done when the chosen method ends without a bone, in this order: the other centre
 * line method, one bone per separate piece, one bone along the longest direction. The result
 * says which one made the rig (`fallback`), the operator tells the user. Meshes with usable
 * faces always get at least one bone.
 */
static RigResult analyse_rig_fallback(const AnalysisInput &in,
                                      const RigOptions &opts,
                                      const std::string &tried,
                                      ProgressFn progress)
{
  for (const Shape shape : {Shape::Limbs, Shape::Blob}) {
    if (opts.shape == shape || (tried == (shape == Shape::Blob ? "BLOB" : "LIMBS"))) {
      continue;
    }
    RigOptions o = opts;
    o.shape = shape;
    o.variation = 0;
    RigResult R = analyse_rig_first(in, o, progress);
    if (!R.finished || !R.bones.is_empty()) {
      R.fallback = FallbackKind::OtherMethod;
      return R;
    }
  }
  if (opts.shape != Shape::Pieces) {
    RigOptions o = opts;
    o.shape = Shape::Pieces;
    RigResult R = analyse_rig_first(in, o, progress);
    if (!R.finished || (!R.bones.is_empty() && R.method == "PIECES")) {
      R.fallback = FallbackKind::Pieces;
      return R;
    }
  }
  RigResult R = single_bone_rig(in, std::nullopt);
  if (!R.bones.is_empty()) {
    R.fallback = FallbackKind::SingleBone;
  }
  return R;
}

/**
 * BFA - the root rule (review 7, #7373): "the green root bone must never be a deform bone". Every
 * rig has one bone named `root` that carries no part of the shape: it does not deform, sits in the
 * Root collection and is the parent of the first body bone(s). The chain rigs with a branching
 * base and the rigs of several loose pieces build it themselves (the stub, `no_deform` set);
 * every other rig (one chain, a hand, one bone, an assembly of one group) gets it here, so that no
 * real body segment is ever the green bone (a skull, a wrist or a boot followed its child bone).
 *
 * Placement: the same rule as the stub of a branching base. With Root = Lowest Point and the first
 * body bone well above the ground, a short bone stands on the ground under its head (the handle
 * of the rig, not touching the body); else, and always for a recognized lone hand, it ends at the
 * head of the first body bone and runs back along that bone, so it never overlaps it. Length: the
 * thickness of the first body bone,
 * between #ROOT_LENGTH_MIN and #ROOT_LENGTH_MAX of the size of the shape. It lies on the mirror
 * plane when the rig is symmetric, because the head of the first body bone does.
 *
 * Max Bones counts the root: the limit applies to the bones of the finished rig.
 */
static void ensure_root_bone(RigResult &R, const AnalysisInput &in, const RigOptions &opts)
{
  /* Of the size of the shape. A short handle: 1 % of a 1.8 m figure is 1.8 cm, 5 % is 9 cm. */
  constexpr float ROOT_LENGTH_MIN = 0.01f;
  constexpr float ROOT_LENGTH_MAX = 0.05f;
  if (R.bones.is_empty() || (R.bones[0].no_deform && R.bones[0].parent < 0)) {
    return;
  }
  float3 lo = in.mesh.positions[0], hi = in.mesh.positions[0];
  for (const float3 &p : in.mesh.positions) {
    lo = math::min(lo, p);
    hi = math::max(hi, p);
  }
  const float diag = math::distance(lo, hi);
  const BoneSpec &first = R.bones[0];
  const float3 direction = math::normalize(first.tail - first.head);
  const float length = std::clamp(
      first.radius_head, ROOT_LENGTH_MIN * diag, ROOT_LENGTH_MAX * diag);
  BoneSpec root;
  root.name = "root";
  root.radius_head = root.radius_tail = root.weight_radius_head = length;
  root.group = BoneGroup::Root;
  root.no_deform = true;
  root.parent = -1;
  root.connect = false;
  /* BFA - review 8: a hand that is the whole selection does not stand on anything. On the ground
   * under the head of its forearm the root stood beside or below the fingers, up to 0.84 of the
   * size away from the hand (hands that hang or lie on their side); at the cut end of the forearm
   * it is where the arm would join. */
  bool lone_hand = false;
  for (const RecognizedHand &hand : R.hands) {
    lone_hand |= hand.separate;
  }
  /* BFA - Separate pieces have no center line to put a root on and the redo panel hides Root for
   * them, so a value left over from another run must not move the root bone. Blocks the same. */
  const bool standing = (opts.root == RootMode::Lowest || R.method == "PIECES" ||
                         R.method == "BLOCKS") &&
                        !lone_hand && !R.hangs && first.head.z - lo.z > 2.0f * length;
  if (standing) {
    root.head = float3(first.head.x, first.head.y, lo.z);
    root.tail = root.head + float3(0.0f, 0.0f, length);
  }
  else {
    root.head = first.head - direction * length;
    root.tail = first.head;
  }
  /* The joints of a handle are never read (it has no weights): -1 = found by position. */
  root.joint_head = root.joint_tail = -1;
  Vector<BoneSpec> bones;
  bones.append(std::move(root));
  for (BoneSpec &b : R.bones) {
    const bool was_root = b.parent < 0;
    b.parent = was_root ? 0 : b.parent + 1;
    b.connect = was_root ? math::distance(b.head, bones[0].tail) == 0.0f : b.connect;
    bones.append(std::move(b));
  }
  R.bones = std::move(bones);
  /* The per-vertex bone list of an assembly counts the bones. */
  for (int &vb : R.vertex_bone) {
    vb += vb >= 0 ? 1 : 0;
  }
}

/**
 * BFA - Auto Blocks (#7373): Blocks hands tiny blocks to the block that holds them. True when a
 * mirrored pair of small separate shells that are the highest points of a symmetric figure (ears,
 * horns) of the symmetric `figure` has no bone of `rig` inside: two bones Separate Pieces would
 * give it.
 */
static bool leaves_top_pair_bare(const TriMeshRef &mesh,
                                 const RigResult &figure,
                                 const RigResult &rig)
{
  if (figure.symmetry_status != SymmetryStatus::Symmetric) {
    return false;
  }
  const Vector<int> shell_of = vertex_shells(mesh);
  Map<int, Bounds<float3>> boxes;
  Vector<int> order;
  float bottom = mesh.positions[0].z, top = bottom;
  for (const int3 &t : mesh.tris) {
    for (const int k : IndexRange(3)) {
      const float3 p = mesh.positions[t[k]];
      bottom = std::min(bottom, p.z);
      top = std::max(top, p.z);
      boxes.add_or_modify(
          shell_of[t.x],
          [&](Bounds<float3> *box) {
            *box = {p, p};
            order.append(shell_of[t.x]);
          },
          [&](Bounds<float3> *box) { math::min_max(p, box->min, box->max); });
    }
  }
  const float height = top - bottom;
  const float3 normal = math::normalize(figure.plane_normal);
  Vector<Bounds<float3>> tips;
  for (const int shell : order) {
    const Bounds<float3> box = boxes.lookup(shell);
    const float size = math::reduce_max(box.max - box.min);
    if (box.max.z >= top - 0.02f * height && size < 0.2f * height &&
        std::abs(math::dot(normal, (0.5f * (box.min + box.max))) - figure.plane_d) > 0.5f * size)
    {
      tips.append(box);
    }
  }
  auto has_bone = [&](const Bounds<float3> &box) {
    return std::any_of(rig.bones.begin(), rig.bones.end(), [&](const BoneSpec &b) {
      const float3 m = 0.5f * (b.head + b.tail);
      return math::reduce_min(m - box.min) >= 0.0f && math::reduce_min(box.max - m) >= 0.0f;
    });
  };
  for (const Bounds<float3> &left : tips) {
    for (const Bounds<float3> &right : tips) {
      const float3 c = 0.5f * (left.min + left.max);
      const float3 mirrored = c - normal * (2.0f * (math::dot(normal, c) - figure.plane_d));
      if (&left != &right &&
          math::distance(mirrored, 0.5f * (right.min + right.max)) < 0.25f * height * 0.2f &&
          !has_bone(left) && !has_bone(right))
      {
        return true;
      }
    }
  }
  return false;
}

static RigResult analyse_rig_bare(const AnalysisInput &in,
                                  const RigOptions &opts,
                                  ProgressFn progress);

static RigResult analyse_rig_shape(const AnalysisInput &in,
                                   const RigOptions &opts,
                                   const bool blocks_by_auto,
                                   ProgressFn progress,
                                   RigResult *blocks = nullptr)
{
  /* BFA - Blocks (#7373) makes its own bones from the box-like parts of the mesh. A mesh that is
   * not made of blocks gets exactly the rig Shape Auto makes, and the summary says why. */
  RigResult R;
  if (blocks_by_auto) {
    R = blocks ? std::move(*blocks) : build_blocks_rig(in, opts, progress);
    R.blocks_by_auto = true;
    limit_bones(R, opts.max_bones);
  }
  else if (opts.shape == Shape::Blocks && !in.mesh.positions.is_empty()) {
    R = build_blocks_rig(in, opts, progress);
    if (R.finished && R.bones.is_empty()) {
      const BlocksRefusal refusal = R.blocks_refusal;
      RigOptions automatic = opts;
      automatic.shape = Shape::Auto;
      /* BFA - Blocks was just refused, Auto need not try it again. */
      automatic.auto_blocks = false;
      R = analyse_rig_bare(in, automatic, progress);
      R.fallback = FallbackKind::NoBlocks;
      R.blocks_refusal = refusal;
      return R;
    }
    limit_bones(R, opts.max_bones);
  }
  else {
    R = analyse_rig_first(in, opts, progress);
  }
  if (R.finished && R.bones.is_empty() && !in.mesh.positions.is_empty()) {
    R = analyse_rig_fallback(in, opts, R.method, progress);
    limit_bones(R, opts.max_bones);
  }
  else if (R.finished && opts.shape == Shape::Pieces && R.method != "PIECES" &&
           R.fallback == FallbackKind::None)
  {
    /* BFA - the choice was Separate Pieces and the selection has no parts that touch: the rig came
     * from the centre line instead, and the summary says so (a silent replacement looked like an
     * option that does nothing). */
    R.fallback = FallbackKind::NoPieces;
  }
  if (R.finished && !R.bones.is_empty() && !in.mesh.positions.is_empty()) {
    ensure_root_bone(R, in, opts);
    /* The root is one bone more than the rig the limit was applied to. */
    limit_bones(R, opts.max_bones);
  }
  /* BFA - a symmetric rig is only output when it keeps every rule of a mirrored rig (#7373, review
   * 10: no two bones on top of each other, every side bone has its exact twin on twin parents,
   * middle bones on the plane). The repairs of #enforce_chain_symmetry make this true; this is the
   * last guard, after Max Bones too: a rig that still breaks a rule is replaced by the plain rig
   * (a simpler clean rig beats a richer broken one) and the summary says the shape did not fit. */
  if (R.finished && R.symmetry_status == SymmetryStatus::Symmetric && !R.bones.is_empty() &&
      !in.mesh.positions.is_empty())
  {
    float3 lo = in.mesh.positions[0], hi = in.mesh.positions[0];
    for (const float3 &p : in.mesh.positions) {
      lo = math::min(lo, p);
      hi = math::max(hi, p);
    }
    const SymmetryViolations v = symmetry_violations(R, math::distance(lo, hi));
    if (v.total() > 0 && R.blocks_by_auto) {
      /* BFA - Auto picks Blocks (#7373): a Blocks rig that breaks a mirror rule does not fit,
       * Auto builds what it built before. */
      RigOptions without = opts;
      without.auto_blocks = false;
      return analyse_rig_bare(in, without, progress);
    }
    if (v.total() > 0) {
      RigOptions plain = opts;
      plain.symmetry = false;
      /* The same shape again. Not #analyse_rig_bare: the rules of Auto, which may have asked for
       * this rig, would start over inside themselves. */
      RigResult P = analyse_rig_shape(in, plain, false, progress);
      P.symmetry_status = SymmetryStatus::NotEnough;
      P.symmetry_refusal = SymmetryRefusal::HalfOutside;
      return P;
    }
  }
  return R;
}

/* -------------------------------------------------------------------- */
/** \name Shape Auto
 *
 * BFA - Auto picks the shape (#7373) with a few measured rules, the first that fits decides. The
 * measures (from_mesh_auto.cc) and the rigs of the other shapes are made only when a rule asks.
 * The thresholds were fitted on 195 test meshes; next to each one stands the nearest mesh on the
 * other side of it. Where no rule fits the pick is what the center lines give (#analyse_rig_auto).
 * The measures do not depend on where the object is, how it is turned or its size. Stretching it
 * changes the center lines, and so may move a pick between Limbs and Blob.
 * \{ */

/** Things have square edges: a robot at 0.110 is one, a palm tree at 0.099 is not. */
constexpr float THING_SQUARE_EDGES = 0.11f;
/** Things are thin: a light stand is at 0.040, a small dragon (square edges 0.192) at 0.062. */
constexpr float THING_THICKNESS = 0.055f;
/** A thing of three or more large shells may be this thick: a round pet starts above it. */
constexpr float THING_PARTS_THICKNESS = 0.14f;
/** ... when its edges leave no doubt: a truck is at 0.34, a low-poly child with a boxy head at
 * 0.18. */
constexpr float THING_PARTS_SQUARE_EDGES = 0.22f;
/** ... and its parts hold together: the largest group of touching parts has this share of the
 * surface (the same share #detect_assembly asks for). Head, arms and legs that float apart are a
 * body with hidden joints: one stiff bone ran from hand to hand. A sword is at 0.75. */
constexpr float THING_GROUP_SHARE = 0.6f;
/** A box-like mesh needs this many parts to be taken apart without being a figure. Large ones: the
 * eyes and the mouth on one box are its decoration (a bee has 2 large parts of 9). */
constexpr int BOX_PARTS_MIN = 8;
/** ... or the center lines are frayed, with more than this many times the bones: a spaceman of 20
 * boxes whose big helmet makes the others small has 235 bones against 30. */
constexpr int BOX_PARTS_FRAYED = 4;
/** One thick lump: a human head without eyes is at 0.185, a dragon head at 0.150. It is one
 * body with at most a few small shells: a bird and heads with eyeballs have 3 shells, a round pet
 * with legs and ears of their own has 9 or more. */
constexpr float LUMP_THICKNESS = 0.165f;
constexpr int LUMP_SHELLS_MAX = 5;
/** A character of several shells: Blob has at most this share of the chain ends of Limbs (a
 * cartoon man 0.55, a spider with real legs 0.67) and still this many (a ladybird has 1). */
constexpr int SHELLS_MIN = 3;
constexpr float SHELLS_END_SHARE = 0.6f;
constexpr int SHELLS_MIN_ENDS = 4;
/** ... and no more large shells than this, else they are leaves or links (a tree of 960); a
 * knight with sword and shield has 14. */
constexpr int SHELLS_MAX = 64;
/** A shell of at least this size (box diagonals) at the outside of the shape is a part of the
 * character: the ears of a box-like dog are at 0.30, of a giraffe at 0.18, the tufts on the head
 * of an orc at 0.07. */
constexpr float OUTER_SHELL_SIZE = 0.15f;
/** Separate Pieces stays the pick of the center line step when this share of the length of its
 * bones lies inside the mesh: 1.0 on a figure of rounded boxes, 0.5 on low-poly people, whose
 * bent sleeves and trousers are one shell each. */
constexpr float STRAIGHT_PARTS_SHARE = 0.8f;

/** Chain ends of a rig: deform bones without a deform child. */
static int chain_ends(const RigResult &R)
{
  Vector<bool> has_child(R.bones.size(), false);
  for (const BoneSpec &b : R.bones) {
    if (!b.no_deform && b.parent >= 0) {
      has_child[b.parent] = true;
    }
  }
  int ends = 0;
  for (const int i : R.bones.index_range()) {
    ends += !R.bones[i].no_deform && !has_child[i];
  }
  return ends;
}

/** Is \a bone named \a name ("leg")? Pieces of a rig are told apart by a letter in front:
 * `A.leg.001.L`. \a r_from: where the name starts. */
static bool is_named(const BoneSpec &bone, const char *name, size_t &r_from)
{
  r_from = bone.name.size() > 2 && bone.name[1] == '.' && std::isupper(uchar(bone.name[0])) ? 2 :
                                                                                              0;
  return !bone.no_deform && bone.name.compare(r_from, std::strlen(name), name) == 0;
}

/** Limbs of one name ("hand", "leg") that the rig has, one per side of every piece. */
static int named_sides(const RigResult &R, const char *name)
{
  Set<std::string> found;
  for (const BoneSpec &bone : R.bones) {
    size_t from;
    if (!is_named(bone, name, from)) {
      continue;
    }
    const std::string end = bone.name.size() > 2 ? bone.name.substr(bone.name.size() - 2) : "";
    found.add(bone.name.substr(0, from) + (end == ".L" || end == ".R" ? end : ""));
  }
  return int(found.size());
}

static int deform_bones(const RigResult &R)
{
  return int(std::count_if(
      R.bones.begin(), R.bones.end(), [](const BoneSpec &b) { return !b.no_deform; }));
}

/**
 * BFA - Auto rules (#7373): do two or more shells at the outside of the shape (they reach the
 * bounding box) have a bone of `limbs` but none of `blob`? The ears, horns or wings of a character
 * made of parts: Blob then gives up more than strays.
 */
static bool loses_outer_shells(const TriMeshRef &mesh,
                               const RigResult &limbs,
                               const RigResult &blob)
{
  const Vector<int> shell_of = vertex_shells(mesh);
  Map<int, Bounds<float3>> boxes;
  Bounds<float3> whole(mesh.positions[mesh.tris[0].x]);
  for (const int3 &t : mesh.tris) {
    for (const int k : IndexRange(3)) {
      const float3 &p = mesh.positions[t[k]];
      Bounds<float3> &box = boxes.lookup_or_add(shell_of[t[k]], Bounds<float3>(p));
      box.min = math::min(box.min, p);
      box.max = math::max(box.max, p);
      whole.min = math::min(whole.min, p);
      whole.max = math::max(whole.max, p);
    }
  }
  const float diagonal = math::distance(whole.min, whole.max);
  /* Length of the deform bones inside the box, as a share of its diagonal. */
  auto bone_share = [&](const RigResult &rig, const Bounds<float3> &box) {
    constexpr int samples = 9;
    float length = 0.0f;
    for (const BoneSpec &b : rig.bones) {
      if (b.no_deform) {
        continue;
      }
      int inside = 0;
      for (const int i : IndexRange(samples)) {
        const float3 p = math::interpolate(b.head, b.tail, float(i) / float(samples - 1));
        inside += p.x >= box.min.x && p.y >= box.min.y && p.z >= box.min.z && p.x <= box.max.x &&
                  p.y <= box.max.y && p.z <= box.max.z;
      }
      length += math::distance(b.head, b.tail) * float(inside) / float(samples);
    }
    return length / math::distance(box.min, box.max);
  };
  int lost = 0;
  for (const Bounds<float3> &box : boxes.values()) {
    if (math::distance(box.min, box.max) < OUTER_SHELL_SIZE * diagonal) {
      continue;
    }
    const float3 off = math::min(box.min - whole.min, whole.max - box.max);
    if (math::reduce_min(off) <= 0.01f * diagonal && bone_share(blob, box) <= 0.0f &&
        bone_share(limbs, box) >= 0.25f)
    {
      lost++;
    }
  }
  return lost >= 2;
}

/** BFA - Auto rules (#7373): share of the surface in the largest group of touching parts. */
static float touching_share(const TriMeshRef &mesh)
{
  float3 lo = mesh.positions[0], hi = mesh.positions[0];
  for (const float3 &p : mesh.positions) {
    lo = math::min(lo, p);
    hi = math::max(hi, p);
  }
  Assembly as;
  if (!detect_assembly(mesh, math::distance(lo, hi), true, as)) {
    return 0.0f;
  }
  Map<int, double> area;
  double total = 0.0;
  for (const int f : mesh.tris.index_range()) {
    const int3 &t = mesh.tris[f];
    const double a = double(math::length(math::cross(mesh.positions[t.y] - mesh.positions[t.x],
                                                     mesh.positions[t.z] - mesh.positions[t.x])));
    area.lookup_or_add(as.face_label[f], 0.0) += a;
    total += a;
  }
  double largest = 0.0;
  for (const Vector<int> &group : as.groups) {
    double sum = 0.0;
    for (const int label : group) {
      sum += area.lookup_default(label, 0.0);
    }
    largest = std::max(largest, sum);
  }
  return total > 0.0 ? float(largest / total) : 0.0f;
}

/** BFA - Auto rules (#7373): parts without contact, a body with hidden joints. */
static bool floats_apart(const TriMeshRef &mesh)
{
  const float share = touching_share(mesh);
  return share > 0.0f && share < THING_GROUP_SHARE;
}

/** BFA - Auto rules (#7373): share of the length of the deform bones that lies inside the mesh. */
static float inside_share(const TriMeshRef &mesh, const RigResult &rig)
{
  const SurfaceBVH bvh(mesh.positions, mesh.tris);
  double inside = 0.0, total = 0.0;
  for (const BoneSpec &b : rig.bones) {
    if (!b.no_deform) {
      const double length = double(math::distance(b.head, b.tail));
      inside += length * double(segment_inside_share(mesh, bvh, b.head, b.tail));
      total += length;
    }
  }
  return total > 0.0 ? float(inside / total) : 0.0f;
}

/** The rigs the rules look at, made at the default options so that the pick does not change with
 * Detail, Max Bones or Variation. */
class AutoProbes {
 public:
  AutoProbes(const AnalysisInput &in, const RigOptions &opts, ProgressFn progress)
      : in_(in), progress_(progress)
  {
    options_.symmetry = opts.symmetry;
    options_.symmetry_tolerance = opts.symmetry_tolerance;
    options_.recognize_parts = opts.recognize_parts;
    options_.rigid_parts = opts.rigid_parts;
    options_.auto_blocks = false;
  }

  /** The rig of one choice of the Shape option (#Shape::Auto: the center line pick, no Blocks). */
  const RigResult &shape(const Shape shape)
  {
    std::optional<RigResult> &slot = rigs_[int(shape)];
    if (!slot.has_value()) {
      RigOptions o = options_;
      o.shape = shape;
      /* How many rigs will be asked for is not known: each takes half of what is left of the bar,
       * so it always moves on. */
      const float from = done_;
      done_ += 0.5f * (1.0f - done_);
      auto part_of_bar = [&](const float f) {
        const bool go_on = !progress_ || progress_(from + (done_ - from) * f);
        stopped_ |= !go_on;
        return go_on;
      };
      slot = shape == Shape::Blocks ? build_blocks_rig(in_, o, part_of_bar) :
                                      analyse_rig_shape(in_, o, false, part_of_bar);
      stopped_ |= !slot->finished;
    }
    return *slot;
  }

  /** Separate Pieces finds parts of its own (else it falls back to a center line). */
  bool real_pieces()
  {
    return this->shape(Shape::Pieces).method == "PIECES";
  }

  /** The rig of `shape` with the options of the user. At the default options that is a rig the
   * rules have looked at, and it is not made again. */
  RigResult finish(const Shape shape, const RigOptions &opts)
  {
    RigOptions wanted = opts;
    wanted.shape = shape;
    RigOptions made = options_;
    made.shape = shape;
    made.auto_blocks = opts.auto_blocks; /* Read by the Blocks shape only. */
    RigResult *ready = wanted == made && rigs_[int(shape)].has_value() ? &*rigs_[int(shape)] :
                                                                         nullptr;
    if (ready && shape != Shape::Blocks) {
      return std::move(*ready);
    }
    auto rest_of_bar = [&](const float f) {
      return !progress_ || progress_(done_ + (1.0f - done_) * f);
    };
    /* Blocks is still a choice of Auto: the guard of #analyse_rig_shape may leave it again. */
    return shape == Shape::Blocks ? analyse_rig_shape(in_, opts, true, rest_of_bar, ready) :
                                    analyse_rig_shape(in_, wanted, false, rest_of_bar);
  }

  bool stopped() const
  {
    return stopped_;
  }

 private:
  const AnalysisInput &in_;
  ProgressFn progress_;
  RigOptions options_;
  std::optional<RigResult> rigs_[5];
  /** Share of the progress bar the rigs so far have used. */
  float done_ = 0.0f;
  bool stopped_ = false;
};

struct AutoPick {
  Shape shape = Shape::Auto;
  AutoRule rule = AutoRule::None;
  /** The mesh is made of box-like parts (#looks_boxy). */
  bool boxy = false;
  /** The mesh has several large shells. */
  bool large_parts = false;
};

/** How high above \a ground the legs of a rig start, 0 with fewer than two legs. */
static float leg_height(const RigResult &R, const float ground)
{
  if (named_sides(R, "leg") < 2) {
    return 0.0f;
  }
  float top = ground;
  for (const BoneSpec &bone : R.bones) {
    size_t from;
    if (is_named(bone, "leg", from)) {
      top = std::max(top, bone.head.z);
    }
  }
  return top - ground;
}

/** Limbs starts the legs this much higher than Blob: Blob has lost the thighs. Measured over the
 * test set where the Shells rule asks: two figures of parts 1.64 (hip against knee) and 1.29. An
 * orc in one mesh has 1.20 and is better off with Blob, all other bodies at most 1.15. */
constexpr float LEGS_HIGHER = 1.25f;
/** Legs that start at a hip start at this share of the height or above: 0.51 and 0.53 on those two
 * figures. The "legs" of a microscope are stubs in its base (0.12), and Blob is right there. */
constexpr float HIP_HEIGHT = 0.3f;

/**
 * BFA - Auto rules (#7373): do the legs of `limbs` start at the hip and those of `blob` at the
 * knee? Blob then takes the shins for legs, and nothing bends the thighs. The legs are counted
 * alike, and how many ends Blob finds on such a figure hangs on a few voxels: moving the origin of
 * the object by a thousandth of its height switched the rig.
 */
static bool loses_thighs(const TriMeshRef &mesh, const RigResult &limbs, const RigResult &blob)
{
  float ground = mesh.positions.first().z, top = ground;
  for (const float3 &p : mesh.positions) {
    ground = std::min(ground, p.z);
    top = std::max(top, p.z);
  }
  const float hips = leg_height(limbs, ground);
  return hips > HIP_HEIGHT * (top - ground) && hips > LEGS_HIGHER * leg_height(blob, ground);
}

/** The rules that do not depend on what the center lines of Auto would do. `blocks_only`: only the
 * one for a figure of boxes, see #analyse_rig_bare. */
static AutoPick pick_by_rules(const AnalysisInput &in,
                              const RigOptions &opts,
                              const bool blocks_only,
                              AutoProbes &probes)
{
  const ShapeMeasures measures = measure_shape(in.mesh);
  const bool boxy = looks_boxy(in.mesh);

  AutoPick none;
  none.boxy = boxy;
  none.large_parts = measures.large_shells >= SHELLS_MIN;

  /* BFA - boxes (#7373): a body of boxes bends between the boxes. Blocks when it takes the mesh
   * and the boxes are a figure (a head, legs and arms), or when Separate Pieces finds fewer parts
   * (a coffee table: its legs are one block each, pieces cut them up). A house or a tank is made
   * of boxes too, is no figure and has more parts than blocks. */
  if (opts.auto_blocks && boxy) {
    const RigResult &blocks = probes.shape(Shape::Blocks);
    if (probes.stopped()) {
      return none;
    }
    if (!blocks.bones.is_empty()) {
      /* Ears that would get no bone count only when the center line pick is Separate Pieces and
       * that does give them one: else its rig is far worse than Blocks with the ears on the head
       * (a low-poly pig). */
      const bool ears = leaves_top_pair_bare(in.mesh, blocks, blocks) &&
                        probes.shape(Shape::Auto).method == "PIECES" &&
                        !leaves_top_pair_bare(in.mesh, blocks, probes.shape(Shape::Auto));
      if (!ears && (blocks.clear_figure ||
                    (!blocks_only && probes.real_pieces() &&
                     deform_bones(probes.shape(Shape::Pieces)) < deform_bones(blocks))))
      {
        return {Shape::Blocks, AutoRule::None};
      }
    }
  }
  if (blocks_only) {
    return none;
  }
  /* BFA - many box-like parts that are no figure (#7373): one bone each. A thin one is left to
   * the next rule. */
  if (boxy && measures.thickness > THING_THICKNESS && measures.shells >= BOX_PARTS_MIN &&
      probes.real_pieces())
  {
    const int parts = deform_bones(probes.shape(Shape::Pieces));
    if (parts >= BOX_PARTS_MIN &&
        (measures.large_shells >= BOX_PARTS_MIN ||
         deform_bones(probes.shape(Shape::Auto)) > BOX_PARTS_FRAYED * parts))
    {
      return {Shape::Pieces, AutoRule::BoxParts};
    }
  }
  /* BFA - a built thing (#7373): square edges and thin parts, bodies are rounded and thick.
   * Nearest counter-example: a palm tree, whose curved parts give square edges of 0.099. */
  if (measures.square_edges >= THING_SQUARE_EDGES &&
      (measures.thickness <= THING_THICKNESS ||
       (measures.large_shells >= SHELLS_MIN && measures.thickness < THING_PARTS_THICKNESS &&
        measures.square_edges >= THING_PARTS_SQUARE_EDGES)) &&
      probes.real_pieces() && touching_share(in.mesh) >= THING_GROUP_SHARE)
  {
    return {Shape::Pieces, AutoRule::Thing};
  }
  /* BFA - one thick lump (#7373): the limb line loops inside it. A dragon head with horns (0.150)
   * stays below. Not for a mesh of boxes or with parts of its own: a pet of shells is as thick,
   * but it has legs, and Blob left it with one bone. */
  if (measures.thickness >= LUMP_THICKNESS && !boxy && measures.large_shells < SHELLS_MIN &&
      measures.shells <= LUMP_SHELLS_MAX)
  {
    return {Shape::Blob, AutoRule::Lump};
  }
  /* BFA - a character of several large shells (#7373): the extra ends of the limb line are strays
   * into eyes, mouth and clothes. Not when Blob loses a hand or a leg (a skeleton of loose ribs
   * lost both its legs), the thighs, or a pair of ears or wings (box-like pets). A spider (0.67 of
   * the ends) keeps the limb line, all its ends are legs. */
  if (measures.large_shells >= SHELLS_MIN && measures.large_shells <= SHELLS_MAX) {
    const RigResult &limbs = probes.shape(Shape::Limbs);
    const RigResult &blob = probes.shape(Shape::Blob);
    const int ends_blob = chain_ends(blob);
    if (blob.method == "BLOB" && ends_blob >= SHELLS_MIN_ENDS &&
        float(ends_blob) <= SHELLS_END_SHARE * float(chain_ends(limbs)) &&
        named_sides(blob, "hand") >= named_sides(limbs, "hand") &&
        named_sides(blob, "leg") >= named_sides(limbs, "leg") &&
        !loses_thighs(in.mesh, limbs, blob) && !loses_outer_shells(in.mesh, limbs, blob))
    {
      return {Shape::Blob, AutoRule::Shells};
    }
  }
  return none;
}

/**
 * BFA - models made of many objects (#7373): \a chosen, or the other of Limbs and Blob when only
 * that one finds legs. Limbs finds none on a soldier of clothes and gear (his trousers and belt
 * are one mass), Blob does. Only for figures of several objects: single objects and made things
 * keep their rig. The second analysis is made only when legs are missing.
 */
static Shape legs_for_parts(const Shape chosen, AutoProbes &probes)
{
  const RigResult &picked = probes.shape(chosen);
  if (probes.stopped() || (picked.method != "LIMBS" && picked.method != "BLOB") ||
      named_sides(picked, "leg") >= 2)
  {
    return chosen;
  }
  const bool picked_limbs = picked.method == "LIMBS";
  const Shape other_shape = picked_limbs ? Shape::Blob : Shape::Limbs;
  const RigResult &other = probes.shape(other_shape);
  if (probes.stopped() || other.method != (picked_limbs ? "BLOB" : "LIMBS")) {
    return chosen;
  }
  /* Not for the price of an arm or a hand. */
  const bool keeps_arms = named_sides(other, "arm") >= named_sides(picked, "arm") &&
                          named_sides(other, "hand") >= named_sides(picked, "hand");
  return named_sides(other, "leg") >= 2 && keeps_arms ? other_shape : chosen;
}

/** Shape Auto: the rules, then the center line pick. */
static RigResult analyse_rig_auto(const AnalysisInput &in,
                                  const RigOptions &opts,
                                  const bool blocks_only,
                                  ProgressFn progress)
{
  AutoProbes probes(in, opts, progress);
  AutoPick pick = pick_by_rules(in, opts, blocks_only, probes);
  Shape chosen = pick.shape;
  if (!probes.stopped() && pick.shape == Shape::Auto && !blocks_only) {
    const RigResult &as_auto = probes.shape(Shape::Auto);
    if (as_auto.method == "PIECES" && as_auto.fallback == FallbackKind::None && !pick.boxy) {
      /* BFA - Separate Pieces of the center line step only for parts that are straight or boxes
       * (#7373): a low-poly character of touching shells is a body. */
      const float straight = inside_share(in.mesh, as_auto);
      if (straight < STRAIGHT_PARTS_SHARE) {
        chosen = Shape::Limbs;
      }
    }
    else if (as_auto.thinned_line && !(pick.large_parts && floats_apart(in.mesh))) {
      /* BFA - the thinned line is no choice of the Shape option and is often frayed (#7373): Blob
       * when it keeps every end, else Limbs and Sheets. The thinned line stays when Limbs has more
       * ends still (a box-like giraffe: 11 against 6), and when Limbs loses parts instead of
       * strays: more than half of the ends (a cow: ears and horns, 10 to 3), on a mesh of boxes
       * any end (the legs of a bee). It stays too on parts that float apart: Limbs and Blob join
       * them through the air. */
      const int ends_limbs = chain_ends(probes.shape(Shape::Limbs));
      const int ends_thinned = chain_ends(as_auto);
      const bool loses_parts = pick.boxy ? ends_limbs < ends_thinned :
                                           2 * ends_limbs < ends_thinned;
      if (chain_ends(probes.shape(Shape::Blob)) >= ends_limbs) {
        chosen = Shape::Blob;
      }
      else if (ends_limbs <= ends_thinned && !loses_parts) {
        chosen = Shape::Limbs;
      }
    }
  }
  if (!probes.stopped() && in.figure_of_parts && !blocks_only && chosen != Shape::Blocks &&
      chosen != Shape::Pieces)
  {
    const Shape with_legs = legs_for_parts(chosen, probes);
    if (with_legs != chosen) {
      /* The line of the rule that was overruled would not fit. */
      chosen = with_legs;
      pick.rule = AutoRule::None;
    }
  }
  if (probes.stopped()) {
    RigResult R;
    R.finished = false;
    return R;
  }
  RigResult R = probes.finish(chosen, opts);
  if (chosen == Shape::Blocks) {
    return R;
  }
  R.auto_rule = pick.rule;
  /* Blob was Auto's pick: the line about a plate answers a choice of the user. */
  if (opts.shape == Shape::Auto) {
    R.blob_thin = false;
  }
  return R;
}

/** \} */

static RigResult analyse_rig_bare(const AnalysisInput &in,
                                  const RigOptions &opts,
                                  ProgressFn progress)
{
  if (opts.shape == Shape::Auto && !opts.group_small_parts && !in.mesh.positions.is_empty()) {
    /* BFA - Weights Rigid and Group Small Parts ask for pieces themselves, and several objects are
     * separate parts by the user's own choice: Auto does with them what the center line pick does
     * (Separate Pieces included). A figure of boxes still gets Blocks, which fits Weights Rigid
     * best of all; not with Group Small Parts, which is about the pieces. */
    const bool blocks_only = opts.rigid_parts || in.object_offsets.size() > 2;
    return analyse_rig_auto(in, opts, blocks_only, progress);
  }
  return analyse_rig_shape(in, opts, false, progress);
}

/**
 * BFA - few bones for props (#7373): Shape Auto gives a made thing (see from_mesh_prop.cc) one
 * bone, or two when it hangs and Detail is above Low. Never with more bones than it had. A
 * recognized head or foot does not count against it: what comes back onto itself after a third of
 * a turn has no front, and a chandelier was seen as an animal at some angles and not at others.
 * Weights Rigid and Group Small Parts change nothing here: every vertex of the small rig follows
 * one bone already. One bone per part is what Shape Separate Pieces gives.
 */
static void use_few_prop_bones(RigResult &R, const AnalysisInput &in, const RigOptions &opts)
{
  if (deform_bones(R) < 2) {
    return;
  }
  const std::optional<PropShape> prop = find_prop(in.mesh);
  if (!prop) {
    return;
  }
  RigResult small = build_prop_rig(in, *prop, opts.detail >= HAND_DEPTH_MEDIUM_FROM);
  if (deform_bones(small) >= deform_bones(R)) {
    return;
  }
  ensure_root_bone(small, in, opts);
  limit_bones(small, opts.max_bones);
  small.prop = true;
  small.timing = std::move(R.timing);
  R = std::move(small);
}

/* -------------------------------------------------------------------- */
/** \name Shape Prop
 * \{ */

/** The most parts that get a bone each, at Detail Medium and High. More than that is not a small
 * rig to move a thing with. */
constexpr int PROP_PARTS_MEDIUM = 12;
constexpr int PROP_PARTS_HIGH = 32;

/** One bone for the whole thing, from the floor up: it is moved and tipped about where it stands.
 */
static RigResult one_bone_prop(const AnalysisInput &in)
{
  float3 lo = in.mesh.positions[0], hi = in.mesh.positions[0];
  for (const float3 &p : in.mesh.positions) {
    lo = math::min(lo, p);
    hi = math::max(hi, p);
  }
  const float3 middle = math::midpoint(lo, hi);
  BoneSpec b;
  b.name = in.object_names.is_empty() ? std::string("main") : in.object_names.first();
  b.head = float3(middle.x, middle.y, lo.z);
  /* A flat thing still shows its bone. */
  b.tail = b.head + float3(0.0f, 0.0f, std::max(hi.z - lo.z, 0.1f * math::distance(lo, hi)));
  b.radius_head = b.radius_tail = b.weight_radius_head = 0.25f * math::distance(lo, hi);
  b.roll_axis = float3(0.0f, -1.0f, 0.0f);
  b.parent = -1;
  b.connect = false;
  b.joint_head = 0;
  b.joint_tail = 1;
  b.group = BoneGroup::Main;
  RigResult R;
  R.method = "PIECES";
  R.symmetry_status = SymmetryStatus::Pieces;
  R.bones.append(std::move(b));
  R.vertex_bone.resize(in.mesh.positions.size(), 0);
  R.chains = 1;
  return R;
}

/** The bone most vertices of the range follow, else the first that deforms. */
static int main_bone(const RigResult &R, const IndexRange vertices)
{
  Vector<int> count(R.bones.size(), 0);
  for (const int v : vertices) {
    const int b = R.vertex_bone[v];
    if (b >= 0) {
      count[b]++;
    }
  }
  int best = -1;
  for (const int i : R.bones.index_range()) {
    if (!R.bones[i].no_deform && (best < 0 || count[i] > count[best])) {
      best = i;
    }
  }
  return std::max(best, 0);
}

/**
 * BFA - Prop (#7373): the user says that the selection is a made thing, so it gets a few bones to
 * move it and to swing its parts, never limbs, a spine, a head, jaws or hands. A thing that hangs
 * and a wheel get the rigs of from_mesh_prop.cc. Else, above Detail Low, one bone per part as
 * Shape Separate Pieces builds it, the clearly smaller ones grouped when there are too many.
 * Else (one piece, or many parts of like size) one bone. The other selected objects that belong to
 * it are parts too, one each.
 */
static RigResult analyse_rig_prop(const AnalysisInput &in,
                                  const RigOptions &opts,
                                  ProgressFn progress)
{
  if (progress && !progress(0.0f)) {
    RigResult R;
    R.finished = false;
    return R;
  }
  /* The active mesh and the other objects as one mesh, the active mesh first. */
  Vector<float3> positions(in.mesh.positions);
  Vector<int3> tris(in.mesh.tris);
  Vector<std::string> names(in.object_names);
  Vector<int> offsets = {0, int(in.mesh.positions.size())};
  Vector<int> others_offsets;
  const int first = int(in.mesh.positions.size());
  positions.extend(in.others.positions);
  for (const int3 &t : in.others.tris) {
    tris.append(t + int3(first));
  }
  names.extend(in.others_names);
  for (const int offset : in.others_offsets) {
    others_offsets.append(first + offset);
  }
  if (!others_offsets.is_empty()) {
    offsets.extend(others_offsets.as_span().drop_front(1));
  }
  AnalysisInput whole = in;
  whole.mesh = TriMeshRef{positions, tris};
  whole.object_offsets = offsets;
  whole.object_names = names;

  const bool medium = opts.detail >= HAND_DEPTH_MEDIUM_FROM;
  RigResult R;
  if (const std::optional<PropShape> prop = find_prop(whole.mesh, true)) {
    R = build_prop_rig(whole, *prop, medium);
  }
  else if (medium) {
    float3 lo = positions[0], hi = positions[0];
    for (const float3 &p : positions) {
      lo = math::min(lo, p);
      hi = math::max(hi, p);
    }
    const float diag = math::distance(lo, hi);
    const int most = opts.detail >= HAND_DEPTH_HIGH_FROM ? PROP_PARTS_HIGH : PROP_PARTS_MEDIUM;
    Assembly as;
    if (detect_assembly(whole.mesh, diag, true, as, 0, false, true, others_offsets, most)) {
      fill_assembly_rig(R, whole, as, diag);
    }
  }
  if (R.bones.is_empty()) {
    R = one_bone_prop(whole);
  }
  R.prop = true;
  ensure_root_bone(R, whole, opts);
  limit_bones(R, opts.max_bones);
  if (!others_offsets.is_empty()) {
    for (const int i : IndexRange(others_offsets.size() - 1)) {
      R.other_bones.append(
          main_bone(R, IndexRange::from_begin_end(others_offsets[i], others_offsets[i + 1])));
    }
    R.vertex_bone.resize(first);
  }
  return R;
}

/** \} */

RigResult analyse_rig(const AnalysisInput &input, const RigOptions &opts, ProgressFn progress)
{
  /* BFA - Prop (#7373): none of the body steps below, no jaws and no face bones. */
  if (opts.shape == Shape::Prop) {
    return analyse_rig_prop(input, opts, progress);
  }
  CentreMemo memo;
  AnalysisInput in = input;
  in.memo = &memo;
  RigResult R = analyse_rig_bare(in, opts, progress);
  if (R.finished && !R.bones.is_empty()) {
    /* BFA - puppet jaws (#7373): an open mouth gets two jaw bones, at every Detail. */
    const std::optional<MirrorPlane> face = add_puppet_mouth(R, in, opts);
    if (face) {
      /* BFA - puppet jaws (#7373): a round head is mirror symmetric from front to back too, and
       * the rig was built about the plane that cuts its two sides apart. The mouth tells which
       * plane is the right one: once more, with that plane as the first choice. */
      AnalysisInput turned = in;
      turned.local_x = turned.world_x = face->normal;
      const ScaledProgress quiet{progress, 1.0f, 1.0f};
      RigResult other = analyse_rig_bare(turned, opts, ProgressFn(quiet));
      if (other.finished && !other.bones.is_empty() && !add_puppet_mouth(other, turned, opts) &&
          !other.mouths.is_empty())
      {
        R = std::move(other);
      }
      else if (!other.finished) {
        return other;
      }
    }
    /* BFA - few bones for props (#7373): only Auto, a chosen shape is what the user asked for. */
    if (opts.shape == Shape::Auto) {
      use_few_prop_bones(R, in, opts);
    }
    /* BFA - face extras (#7373): last, the rest of the rig is the same with and without them. */
    if (!R.prop) {
      add_face_bones(R, in, opts);
    }
  }
  return R;
}

}  // namespace blender::ed::armature::from_mesh
