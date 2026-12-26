/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373): the centre line of blobby shapes, from large to small.
 *
 * Voxel thinning keeps every facet corner of a low-poly mesh as a branch and turns a small hollow
 * into a net (hundreds of bones on a fox head). This works like a person rigs a blob instead:
 *
 * - Solid: the voxels inside any shell, enclosed hollows filled, on a grid of a fixed number of
 *   cells along the longest side. `D` is the distance of a voxel to the outside.
 * - A level of a region (the whole solid first): the core is what balls of radius `alpha * max D`
 *   can reach. What is left over is a feature when it reaches far enough beyond the core and
 *   sticks out of it (an ear, a finger, a snout, a second ball). Box corners and edges reach only
 *   0.73 and 0.41 ball radii past the core, a ruff or the cut of a neck lies around it.
 * - A compact core is one point (a cube, a bean, a round skull), a long one gets a chain along its
 *   main axis. A compact feature is a level of its own, a long one gets a chain along its middle,
 *   and one more for every further slender tip (fingers that touch at their roots, legs).
 * - On a symmetric shape a thick further tip can be the mirror image of a tip that has a line. It
 *   gets no line of its own, the half with the line is noted for the symmetry step
 *   (#Builder::note_twin).
 * - Legs that stand on the ground and got no line are found from the ground up, whatever their
 *   size, on a symmetric shape in pairs (#Builder::ground_legs).
 * - The pieces are joined by the cheapest segments that stay inside.
 * - A body that has only limbs to its sides gets a short bone of its own (#Builder::body_bone).
 *
 * Where the joints go along a chain is decided in from_mesh_chains.cc (at the narrowings).
 *
 * Invariants:
 * - The grid is laid out on the box of the mesh in the frame of the mirror plane, so a moved,
 *   turned or scaled object gives the same line. On a symmetric shape the plane is a voxel face
 *   and the solid is made symmetric.
 * - Nothing depends on the number of threads: parallel loops write their own lines only.
 */

#include <algorithm>
#include <array>
#include <cmath>
#include <functional>
#include <limits>
#include <queue>

#include "BLI_disjoint_set.hh"
#include "BLI_math_vector.hh"

#include "from_mesh_grid.hh"
#include "from_mesh_intern.hh"
#include "from_mesh_rig.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** Radius of the core balls, a share of the largest radius of the region. The same for every
 * Detail: the cores and what is left over are then the same, and a higher Detail only accepts more
 * features (with a core that changed with Detail the bone count went up and down). */
constexpr float CORE_BALL = 0.5f;

/** The settings of a level at Detail Low, Medium and High. */
struct LevelRules {
  /** Radius of the core balls (#CORE_BALL, changed by a Variation). */
  float alpha;
  /** A feature reaches this many core ball radii beyond the core ... */
  float beta;
  /** ... this share of the largest radius of the whole shape ... */
  float gamma;
  /** ... and this share of the box diagonal (thin tubes: every bump of a balloon animal's paws
   * reaches far in radii). */
  float reach;
  /** A compact feature thinner than this share of the largest radius is not looked into. */
  float floor;
};
constexpr LevelRules RULES_LOW = {CORE_BALL, 1.4f, 0.5f, 0.08f, 0.15f};
constexpr LevelRules RULES_MEDIUM = {CORE_BALL, 1.0f, 0.3f, 0.05f, 0.08f};
constexpr LevelRules RULES_HIGH = {CORE_BALL, 0.7f, 0.18f, 0.03f, 0.05f};

/** Cells along the longest side of the box. One number for every Detail: with a grid that changed
 * with Detail the bone count did not fall with Detail. */
constexpr int CELLS = 64;
/** Empty cells around the solid. */
constexpr int PAD = 3;
/** A feature sticks out: its reach is at least this share of the width of its foot. Not changed by
 * Sensitivity: tried, and a smooth duck got 58 bones for 11. */
constexpr float STICK_OUT = 0.6f;
/** Distance of the nodes of a chain, in local radii: close enough to see the neck between two
 * balls, the joints are placed there (from_mesh_chains.cc). */
constexpr float NODE_SPACING = 0.5f;
/** A core not longer than this many of its largest diameters is one point. */
constexpr float BALL_EXTENT = 1.6f;
/** A core at least this many times as wide as it is long is a disc and is one point too. */
constexpr float DISC_WIDTH = 0.97f;
/** A feature shorter than this many of its largest radii is compact. */
constexpr float COMPACT_LENGTH = 2.5f;
constexpr int DEPTH_MAX = 3;
/** Most further tips of one long feature. */
constexpr int BRANCHES_MAX = 24;
/** A further tip reaches this many times its own thickness beyond the surface of the line. */
constexpr float BRANCH_SLENDER = 3.0f;
/** ... and is thinner than this share of the largest radius of the whole shape. */
constexpr float BRANCH_THIN = 0.5f;
/** BFA - review 20 (#7373): the mirror image of a tip is found within this many cells. The solid
 * is symmetric, the farthest cell of a flat sole is not always the same one on both sides. */
constexpr float TWIN_CELLS = 3.0f;
/** A shape whose largest radius is below this share of the box diagonal is a plate, not a blob.
 * A standing person is at 0.042 and more (the span of the arms makes the box large), plates like a
 * gingerbread figure or a manta at 0.033 and less. */
constexpr float THIN_SHAPE = 0.035f;
/** Share of a joining segment that must lie inside the solid. */
constexpr float JOIN_INSIDE = 0.9f;
/** A protrusion is straight when its middle line stays this close to its long axis, in its largest
 * radii. */
constexpr float STRAIGHT_OFF = 0.5f;
/** BFA - review 20 (#7373): the bone of a round body that has only side limbs, in radii of the
 * body. Below 1 the end stays inside the ball of the body. */
constexpr float BODY_BONE = 0.9f;
/* BFA - review 20 (#7373): hands-on test, the short legs of cartoon characters got no bone. The
 * rules above compare a feature with the body, a stub leg loses that on a big body. All are own
 * values, checked on 80 synthetic bodies and the public test sets. */
/** A leg starts within this share of the height above the lowest point (a raised foot). */
constexpr float LEG_GROUND = 0.06f;
/** ... stands on its own for at least this many of its own widths (the stubs of a round pet) ...
 */
constexpr float LEG_SLENDER = 0.3f;
/** ... or this many without a mirror plane: no twin proves that it is a leg ... */
constexpr float LEG_SLENDER_ALONE = 0.8f;
/** ... and ends where its outline grows by this factor (into the body). */
constexpr float LEG_JUMP = 2.2f;
/** ... and its outline is at most this share of the widest outline of the shape. */
constexpr float LEG_SHARE = 0.5f;
/** Legs come in numbers: one is a stem, more are a fringe. */
constexpr int LEGS_MIN = 2;
constexpr int LEGS_MAX = 8;
/** ... and without a mirror plane its body node is within this many of the radii of that node. */
constexpr float LEG_REACH = 4.5f;
/** The hips above a pair of legs are at least this many leg radii thick ... */
constexpr float HIPS_THICK = 0.75f;
/** ... and at least this share of the way from the body to them is inside (a belt or a loincloth
 * makes a fold). */
constexpr float HIPS_INSIDE = 0.8f;
/** ... and only a node at least this share of the largest radius of the shape is a body. */
constexpr float BODY_LARGEST = 0.7f;
/** Change of `alpha` by a Variation number. */
constexpr float ALPHA_VARIATION = 0.1f;

LevelRules level_rules(const float detail)
{
  const float t = std::clamp((detail - 0.3f) / 0.3f, 0.0f, 2.0f);
  const LevelRules &a = t < 1.0f ? RULES_LOW : RULES_MEDIUM;
  const LevelRules &b = t < 1.0f ? RULES_MEDIUM : RULES_HIGH;
  const float f = t < 1.0f ? t : t - 1.0f;
  return {CORE_BALL,
          math::interpolate(a.beta, b.beta, f),
          math::interpolate(a.gamma, b.gamma, f),
          math::interpolate(a.reach, b.reach, f),
          math::interpolate(a.floor, b.floor, f)};
}

using Mask = Vector<uint8_t>;

/**
 * Exact distance, in cells, of every cell to the nearest cell of `source`: the lower envelope of
 * parabolas, one pass per axis (Felzenszwalb and Huttenlocher).
 */
Vector<float> distance_to(const Grid &grid, const Mask &source)
{
  constexpr float FAR = 1e12f;
  Vector<float> d(grid.size());
  for (const int64_t i : d.index_range()) {
    d[i] = source[i] ? 0.0f : FAR;
  }
  const int64_t strides[3] = {int64_t(grid.dims.y) * grid.dims.z, grid.dims.z, 1};
  for (const int axis : {2, 1, 0}) {
    const int n = grid.dims[axis];
    const int u = axis == 0 ? 1 : 0;
    const int v = axis == 2 ? 1 : 2;
    const int64_t lines = int64_t(grid.dims[u]) * grid.dims[v];
    threading::parallel_for(IndexRange(lines), 64, [&](const IndexRange range) {
      Vector<float> f(n), z(n + 1);
      Vector<int> at(n);
      for (const int64_t line : range) {
        const int64_t first = (line / grid.dims[v]) * strides[u] +
                              (line % grid.dims[v]) * strides[v];
        for (int q = 0; q < n; q++) {
          f[q] = d[first + q * strides[axis]];
        }
        int k = 0;
        at[0] = 0;
        z[0] = -FAR;
        z[1] = FAR;
        for (int q = 1; q < n; q++) {
          auto meet = [&](const int p) {
            return ((f[q] + float(q * q)) - (f[p] + float(p * p))) / float(2 * (q - p));
          };
          float s = meet(at[k]);
          while (k > 0 && s <= z[k]) {
            k--;
            s = meet(at[k]);
          }
          k++;
          at[k] = q;
          z[k] = s;
          z[k + 1] = FAR;
        }
        k = 0;
        for (int q = 0; q < n; q++) {
          while (z[k + 1] < float(q)) {
            k++;
          }
          d[first + q * strides[axis]] = float((q - at[k]) * (q - at[k])) + f[at[k]];
        }
      }
    });
  }
  for (float &value : d) {
    value = std::sqrt(value);
  }
  return d;
}

/** The 26-connected parts of a mask, each a list of cells, in the order of their first cell. */
Vector<Vector<int64_t>> components(const Grid &grid, const Mask &mask)
{
  Vector<Vector<int64_t>> out;
  Mask seen(grid.size(), 0);
  for (const int64_t start : mask.index_range()) {
    if (!mask[start] || seen[start]) {
      continue;
    }
    seen[start] = 1;
    Vector<int64_t> part = {start};
    for (int64_t read = 0; read < part.size(); read++) {
      for_neighbours(grid, part[read], false, [&](const int64_t n, const float /*step*/) {
        if (mask[n] && !seen[n]) {
          seen[n] = 1;
          part.append(n);
        }
      });
    }
    std::sort(part.begin(), part.end());
    out.append(std::move(part));
  }
  return out;
}

/** Shortest paths inside a mask from the source cells. */
struct Paths {
  Vector<float> distance;
  Vector<int64_t> from;

  /** The cells from a source to `end`. */
  Vector<int64_t> to(int64_t end) const
  {
    Vector<int64_t> out = {end};
    while (from[end] >= 0) {
      end = from[end];
      out.append(end);
    }
    std::reverse(out.begin(), out.end());
    return out;
  }
  /** The cell of `cells` farthest from the sources. */
  int64_t farthest(Span<int64_t> cells) const
  {
    int64_t best = cells[0];
    float value = -1.0f;
    for (const int64_t i : cells) {
      if (distance[i] < std::numeric_limits<float>::max() && distance[i] > value) {
        best = i;
        value = distance[i];
      }
    }
    return best;
  }
};

/** Dijkstra over the 26 neighbours. `cost` (optional) multiplies the length of a step with the
 * mean of its two cells. */
Paths shortest_paths(const Grid &grid,
                     const Mask &mask,
                     Span<int64_t> sources,
                     FunctionRef<float(int64_t)> cost = nullptr)
{
  Paths out;
  out.distance = Vector<float>(grid.size(), std::numeric_limits<float>::max());
  out.from = Vector<int64_t>(grid.size(), -1);
  using Item = std::pair<float, int64_t>;
  std::priority_queue<Item, std::vector<Item>, std::greater<Item>> queue;
  for (const int64_t s : sources) {
    out.distance[s] = 0.0f;
    queue.push({0.0f, s});
  }
  while (!queue.empty()) {
    const auto [d, x] = queue.top();
    queue.pop();
    if (d > out.distance[x]) {
      continue;
    }
    const float here = cost ? cost(x) : 1.0f;
    for_neighbours(grid, x, false, [&](const int64_t y, const float step) {
      if (!mask[y]) {
        return;
      }
      const float next = d + (cost ? step * 0.5f * (here + cost(y)) : step);
      if (next < out.distance[y]) {
        out.distance[y] = next;
        out.from[y] = x;
        queue.push({next, y});
      }
    });
  }
  return out;
}

class Builder {
 public:
  const Grid &grid;
  const Mask &solid;
  /** Distance of every inside voxel to the outside of the solid. */
  const Vector<float> &D;
  float largest = 0.0f;
  float diagonal = 0.0f;
  LevelRules rules;

  Vector<float3> nodes;
  Vector<float> radii;
  Vector<int2> edges;
  /** A part of a core is a disc. */
  bool flat = false;
  /** The sides of the lines #note_twin found a twin for: bit 1 = above the plane, bit 2 = below.
   */
  int twin_sides = 0;
  /** The solid and the grid are symmetric to the middle of X, the plane at `plane`. */
  bool mirrored = false;
  float plane = 0.0f;
  /** Up of the shape in the grid. Variation turns the grid about X. */
  float3 up = float3(0.0f, 0.0f, 1.0f);
  /** #body_bone added its node. */
  bool has_body_bone = false;
  /** Ends of the centre line that #ground_legs added. */
  int leg_ends = 0;
  /** The nodes on the mirror plane that #ground_legs added above a pair of legs. */
  Vector<int> hips;
  /** The cell of every node. */
  Vector<int64_t> node_cell;

  Builder(const Grid &grid,
          const Mask &solid,
          const Vector<float> &D,
          const float diagonal,
          const LevelRules &rules)
      : grid(grid), solid(solid), D(D), diagonal(diagonal), rules(rules)
  {
    for (const float d : D) {
      largest = std::max(largest, d);
    }
  }

  float h() const
  {
    return float(grid.h);
  }

  int add(const float3 &p, const float r, const int64_t cell)
  {
    nodes.append(p);
    radii.append(r);
    node_cell.append(cell);
    return nodes.size() - 1;
  }

  /** Nodes along a path of voxels, about one per #NODE_SPACING local radii, linked after
   * `previous`. */
  void chain(Span<int64_t> path, int previous, Vector<int> *r_nodes = nullptr)
  {
    Vector<int64_t> keep = {path[0]};
    float walked = 0.0f;
    for (const int i : path.index_range().drop_front(1)) {
      walked += math::distance(grid.centre(path[i - 1]), grid.centre(path[i]));
      if (walked >= std::max(NODE_SPACING * D[keep.last()], 2.0f * this->h()) ||
          i == path.size() - 1)
      {
        keep.append(path[i]);
        walked = 0.0f;
      }
    }
    for (const int64_t cell : keep) {
      const int node = this->add(grid.centre(cell), D[cell], cell);
      if (previous >= 0) {
        edges.append(int2(previous, node));
      }
      previous = node;
      if (r_nodes) {
        r_nodes->append(node);
      }
    }
  }

  /** The long axis of a set of voxels around their `mean`; with `across` (a unit vector) the
   * longest one at a right angle to it. */
  double3 main_axis(Span<int64_t> cells,
                    const double3 &mean,
                    const double3 &across = double3(0.0)) const
  {
    /* Power iteration from a start that is no axis of symmetry. */
    double3 axis(0.577, 0.5771, 0.5769);
    for (int it = 0; it < 48; it++) {
      double3 next(0.0);
      for (const int64_t i : cells) {
        const double3 d = double3(grid.centre(i)) - mean;
        next += d * math::dot(d, axis);
      }
      next -= across * math::dot(next, across);
      if (math::length(next) < 1e-30) {
        break;
      }
      axis = math::normalize(next);
    }
    return axis;
  }

  /**
   * BFA - large to small Blob (#7373): a straight protrusion gets its line on the long axis of its
   * own voxels, as the bone of a piece lies on the axis of its box. The middle path through the
   * voxels wobbles. A bent protrusion keeps the path.
   */
  void onto_axis(Span<int64_t> cells, const float radius, Span<int> line)
  {
    double3 mean(0.0);
    for (const int64_t i : cells) {
      mean += double3(grid.centre(i));
    }
    mean /= double(cells.size());
    const float3 axis = float3(this->main_axis(cells, mean));
    const float3 centre = float3(mean);
    Vector<float3> moved;
    for (const int n : line) {
      const float3 p = centre + axis * math::dot(nodes[n] - centre, axis);
      if (math::distance(p, nodes[n]) > STRAIGHT_OFF * radius ||
          !solid[grid.index(grid.cell_at(p))])
      {
        return;
      }
      moved.append(p);
    }
    for (const int i : line.index_range()) {
      nodes[line[i]] = moved[i];
      node_cell[line[i]] = grid.index(grid.cell_at(moved[i]));
    }
  }

  /** The nodes of one connected part of a core: one point, or a chain along its main axis. */
  void core_part(Span<int64_t> cells, const Mask &core, Vector<int> &r_nodes)
  {
    int64_t deepest = cells[0];
    double3 mean(0.0);
    for (const int64_t i : cells) {
      if (D[i] > D[deepest]) {
        deepest = i;
      }
      mean += double3(grid.centre(i));
    }
    mean /= double(cells.size());
    const double3 axis = this->main_axis(cells, mean);
    auto extent = [&](const double3 &direction) {
      double2 range(0.0);
      for (const int64_t i : cells) {
        const double t = math::dot(double3(grid.centre(i)) - mean, direction);
        range.x = std::min(range.x, t);
        range.y = std::max(range.y, t);
      }
      return range;
    };
    const double2 range = extent(axis);
    const double lo = range.x, hi = range.y;
    bool point = float(hi - lo) + this->h() <= BALL_EXTENT * 2.0f * D[deepest];
    if (!point) {
      /* About as wide as long: a disc, a line through it would point anywhere. */
      const double2 wide = extent(this->main_axis(cells, mean, axis));
      if (wide.y - wide.x >= DISC_WIDTH * (hi - lo)) {
        point = true;
        flat = true;
      }
    }
    if (point) {
      r_nodes.append(this->add(grid.centre(deepest), D[deepest], deepest));
      return;
    }
    /* A long core: the centres of slices across the axis, one per #NODE_SPACING typical radii. */
    Vector<float> depth;
    for (const int64_t i : cells) {
      depth.append(D[i]);
    }
    std::sort(depth.begin(), depth.end());
    const double step = std::max(NODE_SPACING * depth[depth.size() / 2], 2.0f * this->h());
    const int slices = int((hi - lo) / step) + 1;
    Vector<double3> sum(slices, double3(0.0));
    Vector<int> count(slices, 0);
    Vector<float> radius(slices, 0.0f);
    for (const int64_t i : cells) {
      const double t = math::dot(double3(grid.centre(i)) - mean, axis);
      const int s = std::clamp(int((t - lo) / step), 0, slices - 1);
      sum[s] += double3(grid.centre(i));
      count[s]++;
      radius[s] = std::max(radius[s], D[i]);
    }
    bool bent = false;
    Vector<std::pair<float3, float>> centres;
    for (int s = 0; s < slices; s++) {
      if (count[s] == 0) {
        continue;
      }
      const float3 p = float3(sum[s] / double(count[s]));
      bent |= !core[grid.index(grid.cell_at(p))];
      centres.append({p, radius[s]});
    }
    if (bent || centres.size() < 2) {
      /* A bent core: the middle path between the two cells farthest apart. */
      Mask part(grid.size(), 0);
      for (const int64_t i : cells) {
        part[i] = 1;
      }
      const int64_t a = shortest_paths(grid, part, {deepest}).farthest(cells);
      const int64_t b = shortest_paths(grid, part, {a}).farthest(cells);
      const float middle = D[deepest];
      const Paths paths = shortest_paths(grid, part, {a}, [&](const int64_t i) {
        const float q = middle / std::max(D[i], 0.5f * this->h());
        return q * q;
      });
      this->chain(paths.to(b), -1, &r_nodes);
      return;
    }
    int previous = -1;
    for (const auto &[p, r] : centres) {
      const int node = this->add(p, r, grid.index(grid.cell_at(p)));
      if (previous >= 0) {
        edges.append(int2(previous, node));
      }
      previous = node;
      r_nodes.append(node);
    }
  }

  /** One level: the core of the region, then what sticks out of it. */
  void level(const Mask &region, const int depth)
  {
    float region_radius = 0.0f;
    for (const int64_t i : region.index_range()) {
      if (region[i]) {
        region_radius = std::max(region_radius, D[i]);
      }
    }
    const float ball = rules.alpha * region_radius;

    Mask centres(grid.size(), 0);
    for (const int64_t i : region.index_range()) {
      centres[i] = region[i] && D[i] >= ball;
    }
    const Vector<float> to_centres = distance_to(grid, centres);
    Mask core(grid.size(), 0), rest(grid.size(), 0);
    for (const int64_t i : region.index_range()) {
      if (region[i]) {
        core[i] = to_centres[i] * this->h() <= ball + 0.5f * this->h();
        rest[i] = !core[i];
      }
    }

    /* The features: what is left far enough from the core, and reaches far enough. */
    const Vector<float> beyond = distance_to(grid, core);
    Mask seeds(grid.size(), 0);
    for (const int64_t i : rest.index_range()) {
      seeds[i] = rest[i] && beyond[i] * this->h() >= 0.5f * ball;
    }
    struct Feature {
      Vector<int64_t> cells;
      float reach = 0.0f;
    };
    Vector<Feature> features;
    const float need = std::max(
        {rules.beta * ball, rules.gamma * largest, rules.reach * diagonal});
    for (Vector<int64_t> &part : components(grid, seeds)) {
      float reach = 0.0f;
      for (const int64_t i : part) {
        reach = std::max(reach, beyond[i] * this->h());
      }
      if (part.size() >= 2 && reach >= need) {
        features.append({std::move(part), reach});
      }
    }
    std::stable_sort(features.begin(), features.end(), [](const Feature &a, const Feature &b) {
      return a.reach > b.reach;
    });
    /* Every voxel that is left goes to the nearest feature. */
    Vector<int> label(grid.size(), -1);
    Vector<int64_t> queue;
    for (const int f : features.index_range()) {
      for (const int64_t i : features[f].cells) {
        label[i] = f;
        queue.append(i);
      }
    }
    for (int64_t read = 0; read < queue.size(); read++) {
      const int64_t x = queue[read];
      for_neighbours(grid, x, true, [&](const int64_t n, const float /*step*/) {
        if (rest[n] && label[n] < 0) {
          label[n] = label[x];
          queue.append(n);
        }
      });
    }

    Vector<int> core_nodes;
    for (const Vector<int64_t> &part : components(grid, core)) {
      this->core_part(part, core, core_nodes);
    }

    for (const int f : features.index_range()) {
      Mask feature(grid.size(), 0);
      Vector<int64_t> cells, foot;
      float radius = 0.0f;
      for (const int64_t i : label.index_range()) {
        if (label[i] != f) {
          continue;
        }
        feature[i] = 1;
        cells.append(i);
        radius = std::max(radius, D[i]);
        bool at_core = false;
        for_neighbours(grid, i, false, [&](const int64_t n, const float /*step*/) {
          at_core |= bool(core[n]);
        });
        if (at_core) {
          foot.append(i);
        }
      }
      if (foot.is_empty()) {
        continue;
      }
      float3 middle(0.0f);
      for (const int64_t i : foot) {
        middle += grid.centre(i);
      }
      middle /= float(foot.size());
      Vector<float> spread;
      for (const int64_t i : foot) {
        spread.append(math::distance(grid.centre(i), middle));
      }
      std::sort(spread.begin(), spread.end());
      const float width = spread[(spread.size() - 1) * 9 / 10];
      if (features[f].reach < STICK_OUT * std::max(width, this->h())) {
        continue; /* A rim, a ruff, a cut: it lies around the core. */
      }
      const Paths along = shortest_paths(grid, feature, foot);
      const int64_t tip = along.farthest(cells);
      const float length = along.distance[tip] * this->h();
      if (length < COMPACT_LENGTH * radius && depth < DEPTH_MAX && radius >= rules.floor * largest)
      {
        this->level(feature, depth + 1);
        continue;
      }
      /* A long feature: its middle line, from the core node nearest to its foot to its tip. */
      int start_node = -1;
      for (const int n : core_nodes) {
        if (start_node < 0 ||
            math::distance(nodes[n], middle) < math::distance(nodes[start_node], middle))
        {
          start_node = n;
        }
      }
      Mask both(grid.size(), 0);
      for (const int64_t i : both.index_range()) {
        both[i] = core[i] || feature[i];
      }
      const int64_t start = start_node >= 0 && both[node_cell[start_node]] ?
                                node_cell[start_node] :
                                foot[0];
      auto middle_cost = [&](const int64_t i) {
        const float q = radius / std::max(D[i], 0.5f * this->h());
        return q * q;
      };
      Paths paths = shortest_paths(grid, both, {start}, middle_cost);
      if (paths.distance[tip] == std::numeric_limits<float>::max()) {
        /* The nearest core node is in another part of the core: from the foot, #join does the
         * rest. */
        paths = shortest_paths(grid, both, {foot[0]}, middle_cost);
        start_node = -1;
      }
      const Vector<int64_t> path = paths.to(tip);
      int leaves = 0;
      for (const int i : path.index_range()) {
        if (core[path[i]]) {
          leaves = i;
        }
      }
      Vector<int> made;
      this->chain(path.as_span().drop_front(leaves), start_node, &made);
      const int line = made.size();
      this->branches(cells, feature, paths, path, need, made);
      if (made.size() == line) {
        this->onto_axis(cells, radius, made);
      }
    }
  }

  /**
   * BFA - review 20 (#7373): hands-on test, standing people had no arm bones. Both arms are one
   * feature here: the first tip always has a line, the second is too thick for one, and the
   * symmetry step then could keep the half without the line. Invariant: when the mirror image of
   * `tip` is one of the tips that have a line, the side of that line is added to #twin_sides.
   * Never for a tip on or near the mirror plane, that one is its own image. No node is added: the
   * symmetry step mirrors the half that has the line.
   */
  void note_twin(const int64_t tip, Span<int64_t> tips)
  {
    if (!mirrored) {
      return;
    }
    int3 image = grid.cell(tip);
    image.x = grid.dims.x - 1 - image.x;
    if (std::abs(image.x - grid.cell(tip).x) <= 2.0f * TWIN_CELLS) {
      return;
    }
    for (const int64_t other : tips) {
      if (math::distance(float3(grid.cell(other)), float3(image)) <= TWIN_CELLS) {
        twin_sides |= grid.centre(other).x > plane ? 1 : 2;
        return;
      }
    }
  }

  /**
   * More tips of a long feature: fingers that touch at their roots, or two legs, are one feature.
   * As long as a cell lies far enough beyond the lines there are, it gets a line of its own, from
   * the place where its way from the core leaves them.
   */
  void branches(Span<int64_t> cells,
                const Mask &feature,
                const Paths &from_core,
                Span<int64_t> first,
                const float need,
                Vector<int> &made)
  {
    Vector<int64_t> used = first;
    Mask on_line(grid.size(), 0);
    for (const int64_t i : used) {
      on_line[i] = 1;
    }
    /* BFA - review 20 (#7373): the tips that have a line, for #note_twin. */
    Vector<int64_t> tips;
    if (!made.is_empty()) {
      tips.append(first.last());
    }
    for (int round = 0; round < BRANCHES_MAX && !made.is_empty(); round++) {
      const Paths away = shortest_paths(grid, feature, used);
      const int64_t tip = away.farthest(cells);
      if (away.distance[tip] == std::numeric_limits<float>::max()) {
        return;
      }
      /* Beyond the surface of the part that already has a line, not only beyond its middle. */
      const float radius_there = D[away.to(tip).first()];
      const float beyond = away.distance[tip] * this->h() - radius_there;
      if (beyond < need || from_core.distance[tip] == std::numeric_limits<float>::max()) {
        return;
      }
      const Vector<int64_t> path = from_core.to(tip);
      int leaves = 0;
      for (const int i : path.index_range()) {
        if (on_line[path[i]]) {
          leaves = i;
        }
      }
      if (leaves + 1 >= path.size()) {
        return;
      }
      /* A finger or a leg is long and thin where it is on its own. A corner or a tuft of a head
       * is as thick as the head where it leaves the line, it gets nothing. */
      float thickness = 0.0f;
      for (const int i : path.index_range().drop_front(leaves + 1)) {
        if (away.distance[path[i]] * this->h() > radius_there) {
          thickness = std::max(thickness, D[path[i]]);
        }
      }
      /* BFA - review 20 (#7373): note on which half the line of a thick limb is, when this tip is
       * its twin. */
      const bool thick = thickness > BRANCH_THIN * largest;
      if (thick && beyond >= BRANCH_SLENDER * thickness) {
        this->note_twin(tip, tips);
      }
      if (beyond < BRANCH_SLENDER * thickness || thick) {
        on_line[tip] = 1;
        used.append(tip);
        continue;
      }
      int start = made[0];
      for (const int n : made) {
        if (math::distance(nodes[n], grid.centre(path[leaves])) <
            math::distance(nodes[start], grid.centre(path[leaves])))
        {
          start = n;
        }
      }
      this->chain(path.as_span().drop_front(leaves + 1), start, &made);
      tips.append(tip);
      for (const int64_t i : path.as_span().drop_front(leaves + 1)) {
        on_line[i] = 1;
        used.append(i);
      }
    }
  }

  /** Share of the segment inside the solid. */
  float inside_share(const float3 &a, const float3 &b) const
  {
    const int samples = std::max(10, int(math::distance(a, b) / this->h()));
    int inside = 0;
    for (int i = 0; i <= samples; i++) {
      const float3 p = math::interpolate(a, b, float(i) / float(samples));
      inside += solid[grid.index(grid.cell_at(p))];
    }
    return float(inside) / float(samples + 1);
  }

  /** The cells of a leg, one list per layer of the grid from the ground up. */
  struct Leg {
    Vector<Vector<int64_t>> layers;

    /** The middle size of its outlines, in cells. */
    int area() const
    {
      Vector<int> count;
      for (const Vector<int64_t> &layer : layers) {
        count.append(layer.size());
      }
      std::sort(count.begin(), count.end());
      return count[count.size() / 2];
    }
    /** It stands on its own long enough. */
    bool slender(const float least) const
    {
      const float width = 2.0f * std::sqrt(float(this->area()) / float(M_PI));
      return layers.size() >= 3 && float(layers.size()) >= least * width;
    }
  };

  /** The connected outlines of one layer (Z is up in the grid, see #Frame), their cells and a
   * label per cell of the layer (0 = empty). */
  Vector<Vector<int64_t>> outlines(const int z, Vector<int> &r_label) const
  {
    const int2 size(grid.dims.x, grid.dims.y);
    r_label = Vector<int>(int64_t(size.x) * size.y, 0);
    Vector<Vector<int64_t>> out;
    for (const int64_t start : r_label.index_range()) {
      const int3 first(int(start / size.y), int(start % size.y), z);
      if (r_label[start] || !solid[grid.index(first)]) {
        continue;
      }
      out.append({grid.index(first)});
      r_label[start] = out.size();
      for (int64_t read = 0; read < out.last().size(); read++) {
        const int3 c = grid.cell(out.last()[read]);
        for (const int2 step : {int2(-1, 0), int2(1, 0), int2(0, -1), int2(0, 1)}) {
          const int3 n(c.x + step.x, c.y + step.y, z);
          if (grid.has(n) && solid[grid.index(n)] && !r_label[int64_t(n.x) * size.y + n.y]) {
            r_label[int64_t(n.x) * size.y + n.y] = out.size();
            out.last().append(grid.index(n));
          }
        }
      }
    }
    return out;
  }

  /**
   * Outlines that stand apart on the ground and grow upward until they meet the body or each
   * other. Invariant: #LEGS_MIN to #LEGS_MAX slender ones, small against the widest outline, or
   * none (the corners of a box are no legs, its lowest outline is one piece).
   */
  Vector<Leg> find_legs() const
  {
    int2 height(grid.dims.z, -1);
    for (const int64_t i : solid.index_range()) {
      if (solid[i]) {
        const int z = grid.cell(i).z;
        height = int2(std::min(height.x, z), std::max(height.y, z));
      }
    }
    const int ground = height.x + int(LEG_GROUND * float(height.y - height.x));
    Vector<Leg> growing, legs;
    int widest = 0;
    for (int z = height.x; z <= height.y; z++) {
      Vector<int> label;
      Vector<Vector<int64_t>> layer = this->outlines(z, label);
      for (const Vector<int64_t> &outline : layer) {
        widest = std::max<int>(widest, outline.size());
      }
      /* The outline above every leg: the one that covers most of it. Without one it was a loose
       * shoe, no leg. */
      Vector<Vector<int>> below(layer.size());
      for (const int l : growing.index_range()) {
        Vector<int> cover(layer.size(), 0);
        for (const int64_t i : growing[l].layers.last()) {
          const int3 c = grid.cell(i);
          if (const int id = label[int64_t(c.x) * grid.dims.y + c.y]) {
            cover[id - 1]++;
          }
        }
        const auto most = std::max_element(cover.begin(), cover.end());
        if (most != cover.end() && *most > 0) {
          below[most - cover.begin()].append(l);
        }
      }
      Vector<Leg> next;
      for (const int k : layer.index_range()) {
        if (below[k].is_empty()) {
          bool on_ground = z <= ground;
          for (const int64_t i : layer[k]) {
            on_ground &= z == 0 || !solid[i - 1];
          }
          if (on_ground) {
            next.append({{std::move(layer[k])}});
          }
          continue;
        }
        /* Short ones that meet are the heel and the toes of one foot: they go on as one. */
        bool stands = false;
        for (const int l : below[k]) {
          if (growing[l].slender(mirrored ? LEG_SLENDER : LEG_SLENDER_ALONE) &&
              (below[k].size() > 1 || layer[k].size() > LEG_JUMP * growing[l].area()))
          {
            legs.append(growing[l]);
            stands = true;
          }
        }
        if (!stands) {
          Leg &tallest = growing[*std::max_element(
              below[k].begin(), below[k].end(), [&](const int a, const int b) {
                return growing[a].layers.size() < growing[b].layers.size();
              })];
          if (below[k].size() > 1) {
            tallest.layers = {};
          }
          tallest.layers.append(std::move(layer[k]));
          next.append(std::move(tallest));
        }
      }
      growing = std::move(next);
    }
    legs.remove_if([&](const Leg &leg) { return leg.area() > LEG_SHARE * widest; });
    if (legs.size() < LEGS_MIN || legs.size() > LEGS_MAX) {
      return {};
    }
    return legs;
  }

  /**
   * BFA - review 20 (#7373): a short leg under a big round body is smaller than every feature the
   * balls find. Invariant: a line is added only for legs without a node with a bone in their lower
   * half, on a symmetric shape only for a mirrored pair where neither has one, and the leg below
   * the plane is the mirror image of the one above. A leg hangs on the end of its own line when
   * that one stops in its upper half, else on a node of the body, never on another limb. On a
   * symmetric shape that is a node whose ball reaches the mirror plane, with a node for the hips
   * (#hips) in between when the body ends well above the legs. Without a plane it is a thick node
   * close to the leg.
   */
  void ground_legs()
  {
    const Vector<Leg> legs = this->find_legs();
    auto centre = [&](const Span<int64_t> cells) {
      double3 sum(0.0);
      for (const int64_t i : cells) {
        sum += double3(grid.centre(i));
      }
      return float3(sum / double(cells.size()));
    };
    auto image = [&](float3 p) {
      p.x = 2.0f * plane - p.x;
      return p;
    };
    auto image_cell = [&](const int64_t i) {
      int3 c = grid.cell(i);
      c.x = grid.dims.x - 1 - c.x;
      return grid.index(c);
    };
    Vector<bool> linked(nodes.size(), false);
    for (const int2 &e : edges) {
      linked[e.x] = linked[e.y] = true;
    }
    const int old = nodes.size();
    Mask covered(grid.size(), 0);
    Mask in_legs(grid.size(), 0);
    for (const Leg &leg : legs) {
      for (const Vector<int64_t> &layer : leg.layers) {
        for (const int64_t i : layer) {
          in_legs[i] = 1;
        }
      }
    }
    for (const Leg &leg : legs) {
      const float3 foot = centre(leg.layers[0]);
      if (!mirrored) {
        /* One leg at a time: a walking pose has no pairs. */
      }
      else if (foot.x - plane <= this->h() ||
               std::none_of(legs.begin(),
                            legs.end(),
                            [&](const Leg &other) {
                              return math::distance(centre(other.layers[0]), image(foot)) <=
                                     TWIN_CELLS * this->h();
                            }))
      {
        continue;
      }
      Mask inside(grid.size(), 0);
      for (const Vector<int64_t> &layer : leg.layers) {
        for (const int64_t i : layer) {
          inside[i] = 1;
        }
      }
      const int middle = grid.cell(leg.layers[leg.layers.size() / 2][0]).z;
      bool above_line = false, below_line = false;
      for (const int n : IndexRange(old)) {
        const int64_t c = node_cell[n];
        if (linked[n] && grid.cell(c).z <= middle) {
          above_line |= bool(inside[c]);
          below_line |= mirrored && inside[image_cell(c)];
        }
      }
      if (mirrored && above_line != below_line) {
        /* Only one leg of the pair has a line: the symmetry step should keep that half. */
        twin_sides |= above_line ? 1 : 2;
      }
      if (above_line || below_line) {
        continue;
      }
      /* From the top: the middle of every layer, about one point per #NODE_SPACING radii. */
      Vector<float3> points;
      Vector<int64_t> cells;
      for (int k = leg.layers.size() - 1; k >= 0; k--) {
        int64_t cell = leg.layers[k][0];
        for (const int64_t i : leg.layers[k]) {
          cell = D[i] > D[cell] ? i : cell;
        }
        float3 p = centre(leg.layers[k]);
        const int64_t at = grid.index(grid.cell_at(p));
        if (inside[at]) {
          cell = at;
        }
        else {
          p = grid.centre(cell);
        }
        if (points.is_empty() || k == 0 ||
            math::distance(p, points.last()) >=
                std::max(NODE_SPACING * D[cells.last()], 2.0f * this->h()))
        {
          points.append(p);
          cells.append(cell);
        }
      }
      const float radius = D[cells[0]];
      /* Its own line that stops at the top of the leg, else the body. */
      int target = -1;
      float best = std::numeric_limits<float>::max();
      for (const int n : IndexRange(old)) {
        if (linked[n] && inside[node_cell[n]] && math::distance(nodes[n], points[0]) < best) {
          target = n;
          best = math::distance(nodes[n], points[0]);
        }
      }
      const bool own = target >= 0;
      for (const int n : IndexRange(own ? 0 : old)) {
        const float way = math::distance(nodes[n], points[0]);
        const float cost = way / (radii[n] + radius);
        /* Without a plane the body is a thick node close by: a farther one gave a bone from the
         * foot to the head. */
        const bool body = mirrored ?
                              std::abs(nodes[n].x - plane) <= std::max(this->h(), radii[n]) :
                              radii[n] >= BRANCH_THIN * largest && way <= LEG_REACH * radii[n];
        if (body && !in_legs[node_cell[n]] && radii[n] >= radius && cost < best &&
            this->inside_share(nodes[n], points[0]) >= (mirrored ? JOIN_INSIDE : HIPS_INSIDE))
        {
          target = n;
          best = cost;
        }
      }
      if (target < 0) {
        continue;
      }
      /* The other leg hangs at the mirror place; a body node without one serves both. */
      int other = own && mirrored ? -1 : target;
      float near = TWIN_CELLS * this->h();
      for (const int n : IndexRange(mirrored ? old : 0)) {
        const float d = math::distance(nodes[n], image(nodes[target]));
        if ((linked[n] || !own) && d <= near) {
          other = n;
          near = d;
        }
      }
      if (other < 0) {
        continue;
      }
      const float3 from(plane, points[0].y, points[0].z + radius);
      bool reached = own || !mirrored;
      for (const int n : IndexRange(old)) {
        reached |= !in_legs[node_cell[n]] && math::distance(nodes[n], from) <= radii[n] + radius;
      }
      if (!reached) {
        /* The body can end well above the legs (a chest), the thighs would start in it. The hips
         * then get a node: the lowest place above the legs, on the way to the body, that is about
         * as thick as a leg. */
        const float way = math::distance(from, nodes[target]) - radii[target];
        for (float d = 0.0f; d < way; d += this->h()) {
          const float3 p = from + math::normalize(nodes[target] - from) * d;
          const int3 at = grid.cell_at(p);
          if (grid.has(at) && D[grid.index(at)] >= HIPS_THICK * radius) {
            if (this->inside_share(nodes[target], p) >= HIPS_INSIDE &&
                this->inside_share(p, points[0]) >= JOIN_INSIDE)
            {
              const int node = this->add(p, D[grid.index(at)], grid.index(at));
              edges.append(int2(target, node));
              target = other = node;
              hips.append(node);
            }
            break;
          }
        }
      }
      int above = target, below = other;
      for (const int k : points.index_range()) {
        const float r = D[cells[k]];
        const int a = this->add(points[k], r, cells[k]);
        edges.append(int2(above, a));
        above = a;
        if (mirrored) {
          const int b = this->add(image(points[k]), r, image_cell(cells[k]));
          edges.append(int2(below, b));
          below = b;
        }
      }
      leg_ends += mirrored ? 2 : 1;
      for (const int64_t i : inside.index_range()) {
        if (inside[i]) {
          covered[i] = 1;
          if (mirrored) {
            covered[image_cell(i)] = 1;
          }
        }
      }
    }
    this->remove_points(covered, old);
  }

  /** Remove the nodes without an edge inside `region` that are older than `end`: the point of a
   * compact feature that got a line now. */
  void remove_points(const Mask &region, const int end)
  {
    Vector<bool> linked(nodes.size(), false);
    for (const int2 &e : edges) {
      linked[e.x] = linked[e.y] = true;
    }
    Vector<int> new_of(nodes.size(), -1);
    int count = 0;
    for (const int n : nodes.index_range()) {
      if (n >= end || linked[n] || !region[node_cell[n]]) {
        nodes[count] = nodes[n];
        radii[count] = radii[n];
        node_cell[count] = node_cell[n];
        new_of[n] = count++;
      }
    }
    nodes.resize(count);
    radii.resize(count);
    node_cell.resize(count);
    for (int2 &e : edges) {
      e = int2(new_of[e.x], new_of[e.y]);
    }
    for (int &n : hips) {
      n = new_of[n];
    }
  }

  /**
   * BFA - review 20 (#7373): a round body is one point. When only limbs to the sides hang on it,
   * the tree took one limb as the main line and the symmetry step put that one on the middle: two
   * legs became one bone between them. Invariant: when a line has one node on the mirror plane,
   * limbs on both sides of it and no limb along the middle (a jaw, a tail), it gets one more node
   * on the plane, above that one and inside the body, so the main line is never one limb of a
   * mirrored pair.
   */
  void body_bone(const float plane)
  {
    auto on_plane = [&](const int n) { return std::abs(nodes[n].x - plane) <= this->h(); };
    int body = -1;
    for (const int n : nodes.index_range()) {
      if (on_plane(n) && !hips.contains(n)) {
        if (body >= 0) {
          return;
        }
        body = n;
      }
    }
    /* A thin node is no body (the hips of a pair of trousers would get a bone of a few mm, the
     * chest under a bigger head a stub). */
    if (body < 0 || radii[body] < BODY_LARGEST * largest) {
      return;
    }
    /* Every limb at the body must leave the plane by more than its own radius somewhere, else the
     * symmetry step takes it for a middle limb and the main line can follow it. */
    bool left = false, right = false;
    Vector<bool> seen(nodes.size(), false);
    seen[body] = true;
    for (const int2 &e : edges) {
      if (e.x != body && e.y != body) {
        continue;
      }
      Vector<int> limb = {e.x == body ? e.y : e.x};
      if (seen[limb[0]] || hips.contains(limb[0])) {
        /* The hips carry a mirrored pair of legs. */
        continue;
      }
      seen[limb[0]] = true;
      bool aside = false;
      for (int read = 0; read < limb.size(); read++) {
        const int n = limb[read];
        const float x = nodes[n].x - plane;
        if (std::abs(x) > radii[n]) {
          aside = true;
          left |= x > 0.0f;
          right |= x < 0.0f;
        }
        for (const int2 &f : edges) {
          const int other = f.x == n ? f.y : (f.y == n ? f.x : -1);
          if (other >= 0 && !seen[other]) {
            seen[other] = true;
            limb.append(other);
          }
        }
      }
      /* ... and the shape must be the same on both sides there: the mirror place of its farthest
       * node holds a node too (else the symmetry step is refused and the bone is only a stub). */
      int tip = limb[0];
      for (const int n : limb) {
        if (math::distance(nodes[n], nodes[body]) > math::distance(nodes[tip], nodes[body])) {
          tip = n;
        }
      }
      float3 image = nodes[tip];
      image.x = 2.0f * plane - image.x;
      const bool paired = std::any_of(nodes.begin(), nodes.end(), [&](const float3 &p) {
        return math::distance(p, image) <= TWIN_CELLS * this->h();
      });
      if (!aside || !paired) {
        return;
      }
    }
    if (!left || !right) {
      return;
    }
    const float3 top = nodes[body] + up * (BODY_BONE * radii[body]);
    const int node = this->add(top, 0.5f * radii[body], grid.index(grid.cell_at(top)));
    edges.append(int2(body, node));
    has_body_bone = true;
  }

  /** Join the pieces: the cheapest inside segments first (short against their thickness), then the
   * nearest pairs for what is still apart. */
  void join()
  {
    const int n = nodes.size();
    if (n < 2) {
      return;
    }
    DisjointSet<int> set(n);
    for (const int2 &e : edges) {
      set.join(e.x, e.y);
    }
    struct Link {
      float cost;
      int a, b;
    };
    auto joined = [&](const bool inside_only) {
      Vector<Link> links;
      for (int a = 0; a < n; a++) {
        for (int b = a + 1; b < n; b++) {
          if (!set.in_same_set(a, b)) {
            const float d = math::distance(nodes[a], nodes[b]);
            links.append({inside_only ? d / (radii[a] + radii[b] + 1e-12f) : d, a, b});
          }
        }
      }
      std::stable_sort(links.begin(), links.end(), [](const Link &x, const Link &y) {
        return x.cost < y.cost;
      });
      for (const Link &l : links) {
        if (!set.in_same_set(l.a, l.b) &&
            (!inside_only || this->inside_share(nodes[l.a], nodes[l.b]) >= JOIN_INSIDE))
        {
          set.join(l.a, l.b);
          edges.append(int2(l.a, l.b));
        }
      }
    };
    joined(true);
    joined(false);
  }
};

}  // namespace

CentreLine blob_centre_line(const TriMeshRef &mesh,
                            const BlobSettings &settings,
                            bool &r_thin,
                            ProgressFn progress)
{
  CentreLine out;
  r_thin = false;
  if (mesh.positions.is_empty() || mesh.tris.is_empty()) {
    return out;
  }
  const double t_start = now_seconds();

  /* The mesh in the frame of the mirror plane, turned about its normal by a Variation. */
  const Frame frame(settings.mirrored ? settings.mirror_normal : float3(1.0f, 0.0f, 0.0f));
  Vector<float3> V(mesh.positions.size());
  for (const int i : V.index_range()) {
    V[i] = frame.to_frame(mesh.positions[i]);
  }
  float3 lo = V[0], hi = V[0];
  for (const float3 &p : V) {
    lo = math::min(lo, p);
    hi = math::max(hi, p);
  }
  const float3 turn_axis = settings.mirrored ? float3(1.0f, 0.0f, 0.0f) : settings.turn_axis;
  const float3 pivot = settings.mirrored ?
                           float3(settings.mirror_d, 0.5f * (lo.y + hi.y), 0.5f * (lo.z + hi.z)) :
                           0.5f * (lo + hi);
  auto turn = [&](const float3 &p, const float angle) {
    const float3 a = math::normalize(turn_axis);
    const float3 r = p - pivot;
    return pivot + r * std::cos(angle) + math::cross(a, r) * std::sin(angle) +
           a * (math::dot(a, r) * (1.0f - std::cos(angle)));
  };
  if (settings.turn_angle != 0.0f) {
    for (float3 &p : V) {
      p = turn(p, settings.turn_angle);
    }
    lo = hi = V[0];
    for (const float3 &p : V) {
      lo = math::min(lo, p);
      hi = math::max(hi, p);
    }
  }
  const float diagonal = math::distance(lo, hi);
  const float3 size = hi - lo;
  Grid grid;
  grid.h = std::max({size.x, size.y, size.z}) / double(CELLS);
  if (!(grid.h > 0.0)) {
    return out;
  }
  for (int c = 0; c < 3; c++) {
    grid.dims[c] = int(std::ceil(size[c] / grid.h)) + 2 * PAD;
    grid.origin[c] = lo[c] - PAD * grid.h;
  }
  if (settings.mirrored) {
    /* As many cells on both sides, the plane is the face between the two halves. */
    const float half = std::max(settings.mirror_d - lo.x, hi.x - settings.mirror_d);
    const int cells = int(std::ceil(half / grid.h)) + PAD;
    grid.dims.x = 2 * cells;
    grid.origin.x = settings.mirror_d - cells * grid.h;
  }

  Mask solid(grid.size(), 0);
  for (const int64_t key : inside_voxel_keys({V, mesh.tris}, grid.origin, grid.h, grid.dims)) {
    solid[key] = 1;
  }
  if (settings.mirrored) {
    for (const int64_t i : solid.index_range()) {
      const int3 c = grid.cell(i);
      const int64_t other = grid.index(int3(grid.dims.x - 1 - c.x, c.y, c.z));
      solid[i] = solid[other] = solid[i] || solid[other];
    }
  }
  if (progress && !progress(0.3f)) {
    out.finished = false;
    return out;
  }
  /* Enclosed hollows (eye sockets behind eye balls, overlapping shells) are part of the solid:
   * only what the outside reaches stays empty. */
  {
    Mask outside(grid.size(), 0);
    Vector<int64_t> queue = {0};
    outside[0] = 1;
    for (int64_t read = 0; read < queue.size(); read++) {
      for_neighbours(grid, queue[read], true, [&](const int64_t n, const float /*step*/) {
        if (!solid[n] && !outside[n]) {
          outside[n] = 1;
          queue.append(n);
        }
      });
    }
    for (const int64_t i : solid.index_range()) {
      solid[i] = !outside[i];
    }
  }
  Mask empty(grid.size(), 0);
  bool any = false;
  for (const int64_t i : solid.index_range()) {
    empty[i] = !solid[i];
    any |= bool(solid[i]);
  }
  if (!any) {
    return out;
  }
  Vector<float> D = distance_to(grid, empty);
  for (const int64_t i : D.index_range()) {
    D[i] = solid[i] ? (D[i] - 0.5f) * float(grid.h) : 0.0f;
  }

  LevelRules rules = level_rules(settings.detail);
  if (settings.variation > 0) {
    rules.alpha += ALPHA_VARIATION * float(settings.variation % 3 - 1);
  }
  /* BFA - polish round 13 (#7373): hands-on test, the finger stubs of a cartoon hand were too
   * small for every Detail. Sensitivity lowers the sizes a feature needs; at 1 nothing changes. */
  rules.beta /= settings.sensitivity;
  rules.gamma /= settings.sensitivity;
  rules.reach /= settings.sensitivity;
  rules.floor /= settings.sensitivity;
  Builder builder(grid, solid, D, diagonal, rules);
  builder.mirrored = settings.mirrored;
  builder.plane = settings.mirrored ? settings.mirror_d : 0.0f;
  if (settings.turn_angle != 0.0f) {
    builder.up = turn(pivot + float3(0.0f, 0.0f, 1.0f), settings.turn_angle) - pivot;
  }
  if (builder.largest < THIN_SHAPE * diagonal) {
    r_thin = true;
    return out;
  }
  if (progress && !progress(0.5f)) {
    out.finished = false;
    return out;
  }
  builder.level(solid, 0);
  if (progress && !progress(0.9f)) {
    out.finished = false;
    return out;
  }
  builder.ground_legs();
  builder.join();
  if (builder.mirrored) {
    builder.body_bone(settings.mirror_d);
  }

  for (const float3 &p : builder.nodes) {
    const float3 q = settings.turn_angle != 0.0f ? turn(p, -settings.turn_angle) : p;
    out.positions.append(frame.to_world(q));
  }
  out.radii = builder.radii;
  out.edges = builder.edges;
  out.info.append({"voxel_size", grid.h});
  if (builder.flat) {
    out.info.append({"flat_core", 1.0});
  }
  /* BFA - review 20 (#7373): the half the twins were copied from, for #symmetrize_graph. */
  if (ELEM(builder.twin_sides, 1, 2)) {
    out.info.append({"twin_side", builder.twin_sides == 1 ? 1.0 : -1.0});
  }
  if (builder.has_body_bone) {
    out.info.append({"body_bone", 1.0});
  }
  if (builder.leg_ends > 0 || builder.has_body_bone) {
    out.info.append({"added_ends", double(builder.leg_ends + int(builder.has_body_bone))});
  }
  out.timing.append({"total", now_seconds() - t_start});
  return out;
}

}  // namespace blender::ed::armature::from_mesh
