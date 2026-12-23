/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): centre line by voxel thinning. C++ port of
 * `skeleton_voxel.py` (round 3 of the Python prototype), called with `bridge = 0` as the tool
 * does.
 *
 * BFA - large to small Blob (#7373): the thinned line no longer makes the bones of a Blob (that is
 * `from_mesh_blob.cc`), its ends only tell Auto how branched a shape is. The inside test below
 * (#inside_voxel_keys) is used by both.
 *
 * Steps (timed apart in the result):
 * - size: voxel size h from the measured thickness (inward rays from surface samples, 1st
 *   percentile / thin_div), raised if the mesh volume would need more than `budget` voxels.
 * - fill: inside voxels by ray parity in voxel columns, per shell; a closed shell uses one axis,
 * an open shell the majority of the three axes; holes are capped first so open shells still get an
 *   inside. The shells are united.
 * - tiles: inside voxels in 16^3 tiles (dense bytes inside a tile, a small index over tiles), so a
 *   tree of 4 m at 2 mm needs the memory of the tree, not of its bounding box.
 * - distance: layer by layer distance to the outside (6 neighbours), used only as removal ORDER.
 * - thin: topology preserving thinning. Voxels are removed layer by layer; inside a layer only
 *   "simple" voxels (Bertrand and Malandain test: 26-connected object, 6-connected background)
 * that are not curve end points are removed. The 8 parity classes of (x,y,z) are removed one after
 *   the other: two voxels of a class are never neighbours, so removing a class in parallel equals
 *   removing it one by one, and the result does not depend on the thread count.
 * - graph: skeleton voxels -> graph on 26 neighbours, triangles removed (longest edge each).
 * - prune ("Detail"): terminal branches with a protrusion below tau * junction radius are removed,
 *   short chains between junctions merged, specks dropped, chains smoothed and thinned.
 *
 * Published ideas followed (no code copied): Bertrand and Malandain 1994 (simple points),
 * distance ordered removal (Pudney 1998), spur pruning by branch length against local radius.
 *
 * Differences to the Python file (see PORT_NOTES.md):
 * - The simple point test is computed directly with bit masks for every voxel (about 100 ns), no
 *   pattern cache: the cache of Python only existed because its test is slow.
 * - The thickness samples use `RandomNumberGenerator` with `settings.seed`, not numpy's generator,
 *   so the voxel size can differ in the last digits from Python's.
 * - `_bridge` is not ported (the tool always passes bridge = 0).
 *
 * Limits: sheets (ribbon, palm) are thinned to curves that end about half a width before the end
 * of the sheet; very thin features need a small voxel (memory and time).
 */

#include <algorithm>
#include <array>
#include <atomic>
#include <bit>
#include <cmath>
#include <limits>
#include <memory>
#include <tuple>

#include "BLI_disjoint_set.hh"
#include "BLI_math_vector.hh"
#include "BLI_rand.hh"
#include "BLI_set.hh"

#include "from_mesh.hh"
#include "from_mesh_intern.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/* -------------------------------------------------------------------- */
/** \name 26 neighbours and the simple point test
 * \{ */

/** Most times the voxel size is made coarser for a big medial sheet (see #voxel_centre_line). */
constexpr int MAX_COARSEN_ATTEMPTS = 2;
constexpr int TS = 16;
constexpr int TSH = 4;

struct NeighbourTables {
  std::array<int3, 26> offs;
  /** Bit masks over the 26 cells: which cells are adjacent (26 or 6 connectivity) to cell k. */
  std::array<uint32_t, 26> adj26;
  std::array<uint32_t, 26> adj6;
  uint32_t is18 = 0;
  uint32_t is6 = 0;

  NeighbourTables()
  {
    int k = 0;
    for (int i = -1; i <= 1; i++) {
      for (int j = -1; j <= 1; j++) {
        for (int l = -1; l <= 1; l++) {
          if (i != 0 || j != 0 || l != 0) {
            offs[k++] = int3(i, j, l);
          }
        }
      }
    }
    for (int a = 0; a < 26; a++) {
      adj26[a] = adj6[a] = 0;
      for (int b = 0; b < 26; b++) {
        const int3 d = offs[a] - offs[b];
        const int cheb = std::max({std::abs(d.x), std::abs(d.y), std::abs(d.z)});
        const int l1 = std::abs(d.x) + std::abs(d.y) + std::abs(d.z);
        if (cheb == 1) {
          adj26[a] |= 1u << b;
        }
        if (l1 == 1) {
          adj6[a] |= 1u << b;
        }
      }
      const int manhattan = std::abs(offs[a].x) + std::abs(offs[a].y) + std::abs(offs[a].z);
      if (manhattan <= 2) {
        is18 |= 1u << a;
      }
      if (manhattan == 1) {
        is6 |= 1u << a;
      }
    }
  }
};

static const NeighbourTables &tables()
{
  static const NeighbourTables t;
  return t;
}

/** The connected part of `set` that holds `seed` (a single cell bit), by flood fill on bit masks.
 */
static uint32_t flood(const uint32_t set, const uint32_t seed, const std::array<uint32_t, 26> &adj)
{
  uint32_t comp = seed;
  uint32_t frontier = seed;
  while (frontier) {
    const int k = int(std::countr_zero(frontier));
    frontier &= frontier - 1;
    const uint32_t fresh = adj[k] & set & ~comp;
    comp |= fresh;
    frontier |= fresh;
  }
  return comp;
}

/**
 * Is the centre voxel deletable: a simple point (removal keeps the 26-connected object and the
 * 6-connected background in one piece each) with at least two object neighbours (curve ends stay)?
 * `code` has bit k set when the voxel at offset k is inside.
 */
static bool is_deletable(const uint32_t code)
{
  const NeighbourTables &t = tables();
  if (std::popcount(code) < 2) {
    return false;
  }
  const uint32_t first = code & (~code + 1);
  if (flood(code, first, t.adj26) != code) {
    return false;
  }
  const uint32_t background = ~code & t.is18 & ((1u << 26) - 1);
  uint32_t faces = background & t.is6;
  int components = 0;
  while (faces) {
    const uint32_t seed = faces & (~faces + 1);
    const uint32_t comp = flood(background, seed, t.adj6);
    faces &= ~comp;
    components++;
    if (components > 1) {
      return false;
    }
  }
  return components == 1;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Tiles
 * \{ */

/**
 * Sparse voxel storage: 16^3 byte tiles, a dense index over tiles. Coordinates are shifted to be
 * >= one tile. The last tile (index #ntiles) is an always empty dummy, so a lookup in a missing
 * tile needs no branch.
 */
struct Tiles {
  int3 shift;
  int3 dims;
  int ntiles = 0;
  Vector<int> tidx;
  Vector<uint8_t> occ;
  Vector<int16_t> dt;
  /** Shifted coordinates of all inside voxels, in key order. */
  Vector<int3> c;

  explicit Tiles(Span<int3> coords)
  {
    int3 lo = coords[0], hi = coords[0];
    for (const int3 &p : coords) {
      lo = math::min(lo, p);
      hi = math::max(hi, p);
    }
    shift = int3(TS) - lo;
    c.resize(coords.size());
    for (const int i : coords.index_range()) {
      c[i] = coords[i] + shift;
    }
    dims = int3((hi.x + shift.x) >> TSH, (hi.y + shift.y) >> TSH, (hi.z + shift.z) >> TSH) +
           int3(2);
    const int64_t total = int64_t(dims.x) * dims.y * dims.z;
    Vector<uint8_t> has(total, 0);
    for (const int3 &p : c) {
      has[tile_key(p)] = 1;
    }
    tidx.resize(total);
    for (int64_t i = 0; i < total; i++) {
      if (has[i]) {
        tidx[i] = ntiles++;
      }
    }
    for (int64_t i = 0; i < total; i++) {
      if (!has[i]) {
        tidx[i] = ntiles;
      }
    }
    occ.resize(int64_t(ntiles + 1) << (3 * TSH), 0);
    dt.resize(int64_t(ntiles + 1) << (3 * TSH), 0);
    for (const int3 &p : c) {
      occ[flat(p)] = 1;
    }
  }

  int64_t tile_key(const int3 &p) const
  {
    return (int64_t(p.x >> TSH) * dims.y + (p.y >> TSH)) * dims.z + (p.z >> TSH);
  }
  int64_t flat(const int3 &p) const
  {
    const int64_t t = tidx[tile_key(p)];
    return (t << (3 * TSH)) + ((p.x & (TS - 1)) << (2 * TSH)) + ((p.y & (TS - 1)) << TSH) +
           (p.z & (TS - 1));
  }
  /** 26 bit neighbour pattern of a voxel. */
  uint32_t pattern(const int3 &p) const
  {
    const NeighbourTables &t = tables();
    uint32_t code = 0;
    for (int k = 0; k < 26; k++) {
      code |= uint32_t(occ[flat(p + t.offs[k])]) << k;
    }
    return code;
  }
};

/** Layer index (6 neighbour distance to the outside, 1 = surface layer) in `tl.dt`; returns the
 * count. */
static int distance_layers(Tiles &tl)
{
  const NeighbourTables &t = tables();
  Vector<int3> front;
  for (const int3 &p : tl.c) {
    for (int k = 0; k < 26; k++) {
      if ((t.is6 >> k & 1u) && tl.occ[tl.flat(p + t.offs[k])] == 0) {
        front.append(p);
        break;
      }
    }
  }
  for (const int3 &p : front) {
    tl.dt[tl.flat(p)] = 1;
  }
  int layer = 1;
  while (!front.is_empty()) {
    Vector<int3> next;
    for (const int3 &p : front) {
      for (int k = 0; k < 26; k++) {
        if (!(t.is6 >> k & 1u)) {
          continue;
        }
        const int3 q = p + t.offs[k];
        const int64_t f = tl.flat(q);
        if (tl.occ[f] == 1 && tl.dt[f] == 0) {
          tl.dt[f] = int16_t(layer + 1);
          next.append(q);
        }
      }
    }
    if (next.is_empty()) {
      break;
    }
    layer++;
    front = std::move(next);
  }
  return layer;
}

/**
 * Distance ordered, parity class parallel thinning. Returns the shifted coordinates of the
 * remaining voxels. Python: `thin`. Returns false when stopped.
 */
static bool thin(Tiles &tl, Vector<int3> &r_skeleton, ProgressFn progress)
{
  /* BFA - the voxels in the order of their layer (stable). This was a stable sort whose compare
   * looked up the layer of both voxels in the tiles, about 22 million times for a grid of 4
   * million voxels, a third of the thinning time; a counting sort gives the same order. */
  const int64_t voxel_count = tl.c.size();
  Vector<int> layer_of(voxel_count);
  threading::parallel_for(IndexRange(voxel_count), 4096, [&](const IndexRange range) {
    for (const int64_t i : range) {
      layer_of[i] = tl.dt[tl.flat(tl.c[i])];
    }
  });
  int max_layer = 0;
  for (const int l : layer_of) {
    max_layer = std::max(max_layer, l);
  }
  Vector<int64_t> layer_start(max_layer + 2, 0);
  for (const int l : layer_of) {
    layer_start[l + 1]++;
  }
  for (const int l : IndexRange(max_layer + 1)) {
    layer_start[l + 1] += layer_start[l];
  }
  Vector<int> order(voxel_count);
  {
    Vector<int64_t> next = layer_start;
    for (const int64_t i : IndexRange(voxel_count)) {
      order[next[layer_of[i]]++] = int(i);
    }
  }
  Vector<int3> pc;
  Vector<int64_t> pf;
  /* BFA - a voxel is tested again only when one of its 26 neighbours was deleted since its last
   * test (`dirty`, indexed like `tl.occ`): whether it is deletable depends on those 26 cells and
   * nothing else, so the answer cannot have changed, and the result is the same skeleton, voxel
   * for voxel. Every pass tested every voxel that was left, which for a body whose skeleton stays
   * a surface (603000 voxels on a thinned quad wolf) was 13 s of the Blob run. Voxels of one
   * parity class are never neighbours, so the flags of a class can be set in any order. */
  Vector<uint8_t> dirty(tl.occ.size(), 0);
  const NeighbourTables &nt = tables();
  int cursor = 0;
  for (int lvl = 1; lvl <= max_layer; lvl++) {
    if (progress && !progress(float(lvl) / float(max_layer))) {
      return false;
    }
    while (cursor < order.size() && layer_of[order[cursor]] == lvl) {
      pc.append(tl.c[order[cursor]]);
      pf.append(tl.flat(tl.c[order[cursor]]));
      dirty[pf.last()] = 1;
      cursor++;
    }
    while (true) {
      std::array<Vector<int>, 8> classes;
      for (const int i : pc.index_range()) {
        const int3 &p = pc[i];
        classes[(p.x & 1) | ((p.y & 1) << 1) | ((p.z & 1) << 2)].append(i);
      }
      int removed = 0;
      for (const Vector<int> &members : classes) {
        /* Asked when the class is its turn: a deletion of an earlier class of this pass has made
         * its neighbours dirty, and they are tested in this pass as they always were. BFA - review
         * 8: the flag is read and cleared inside the parallel loop (the members of a class are
         * different cells, never neighbours) and the neighbours of the deleted voxels are marked
         * in parallel. With a serial filter and serial marking Shape Blob on the test pig took
         * 1.9 s instead of 1.1 s without the flags. */
        Vector<uint8_t> dele(members.size(), 0);
        threading::parallel_for(members.index_range(), 512, [&](const IndexRange range) {
          for (const int k : range) {
            const int64_t f = pf[members[k]];
            if (dirty[f]) {
              dirty[f] = 0;
              dele[k] = is_deletable(tl.pattern(pc[members[k]]));
            }
          }
        });
        Vector<int> deleted;
        for (const int k : members.index_range()) {
          if (dele[k]) {
            tl.occ[pf[members[k]]] = 0;
            deleted.append(members[k]);
          }
        }
        removed += int(deleted.size());
        /* Two deleted voxels can share a neighbour, hence the atomic store (of the same value). */
        threading::parallel_for(deleted.index_range(), 1024, [&](const IndexRange range) {
          for (const int k : range) {
            for (const int3 &offset : nt.offs) {
              std::atomic_ref(dirty[tl.flat(pc[deleted[k]] + offset)])
                  .store(1, std::memory_order_relaxed);
            }
          }
        });
      }
      int out = 0;
      for (const int i : pc.index_range()) {
        if (tl.occ[pf[i]]) {
          pc[out] = pc[i];
          pf[out] = pf[i];
          out++;
        }
      }
      pc.resize(out);
      pf.resize(out);
      if (removed == 0) {
        break;
      }
    }
  }
  r_skeleton = std::move(pc);
  return true;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Mesh preparation: shells, capping, thickness, fill
 * \{ */

/** Connected pieces of a triangle mesh: label per vertex = lowest vertex id, per triangle edge
 * check. */
struct ShellInfo {
  Vector<int> label;
  /** Labels of shells with an edge that is not shared by exactly two triangles. */
  Vector<int> open_labels;
};

static Vector<int> min_labels(const int n, Span<int2> pairs)
{
  DisjointSet<int> set(n);
  for (const int2 &e : pairs) {
    set.join(e.x, e.y);
  }
  Vector<int> lowest(n, std::numeric_limits<int>::max());
  for (int i = 0; i < n; i++) {
    const int r = set.find_root(i);
    lowest[r] = std::min(lowest[r], i);
  }
  Vector<int> label(n);
  for (int i = 0; i < n; i++) {
    label[i] = lowest[set.find_root(i)];
  }
  return label;
}

static Vector<int2> tri_edges(Span<int3> tris)
{
  Vector<int2> e;
  e.reserve(tris.size() * 3);
  for (const int3 &t : tris) {
    e.append(int2(t[0], t[1]));
    e.append(int2(t[1], t[2]));
    e.append(int2(t[2], t[0]));
  }
  return e;
}

/** Edges as sorted keys with the number of triangles using them. */
static Vector<std::pair<int64_t, int>> edge_counts(Span<int2> edges, const int64_t nv)
{
  Vector<int64_t> keys(edges.size());
  for (const int i : edges.index_range()) {
    keys[i] = int64_t(std::min(edges[i].x, edges[i].y)) * nv + std::max(edges[i].x, edges[i].y);
  }
  std::sort(keys.begin(), keys.end());
  Vector<std::pair<int64_t, int>> out;
  for (const int64_t k : keys) {
    if (!out.is_empty() && out.last().first == k) {
      out.last().second++;
    }
    else {
      out.append({k, 1});
    }
  }
  return out;
}

static ShellInfo shell_info(const int nv, Span<int3> tris)
{
  ShellInfo info;
  const Vector<int2> edges = tri_edges(tris);
  info.label = min_labels(nv, edges);
  for (const auto &[key, count] : edge_counts(edges, nv)) {
    if (count != 2) {
      info.open_labels.append(info.label[int(key / nv)]);
    }
  }
  std::sort(info.open_labels.begin(), info.open_labels.end());
  info.open_labels.resize(std::unique(info.open_labels.begin(), info.open_labels.end()) -
                          info.open_labels.begin());
  return info;
}

/**
 * Close every boundary loop (edges used by one triangle only) with a fan to the loop centre, so
 * that open shells get a valid inside by ray parity. Used for the voxel fill only: the radius is
 * measured against the ORIGINAL mesh, so the fake caps never shorten a radius.
 */
static int cap_holes(Vector<double3> &V, Vector<int3> &T)
{
  const int nv = V.size();
  const Vector<int2> edges = tri_edges(T);
  const Vector<std::pair<int64_t, int>> counts = edge_counts(edges, nv);
  Vector<int2> boundary;
  for (const int2 &e : edges) {
    const int64_t key = int64_t(std::min(e.x, e.y)) * nv + std::max(e.x, e.y);
    const auto it = std::lower_bound(
        counts.begin(), counts.end(), std::pair<int64_t, int>(key, 0));
    if (it->second == 1) {
      boundary.append(e);
    }
  }
  if (boundary.is_empty()) {
    return 0;
  }
  const Vector<int> label = min_labels(nv, boundary);
  Vector<int> loops;
  for (const int2 &e : boundary) {
    loops.append(label[e.x]);
  }
  std::sort(loops.begin(), loops.end());
  loops.resize(std::unique(loops.begin(), loops.end()) - loops.begin());
  Vector<double3> centre(loops.size(), double3(0.0));
  Vector<int> count(loops.size(), 0);
  Vector<uint8_t> seen(nv, 0);
  for (const int2 &e : boundary) {
    for (const int v : {e.x, e.y}) {
      if (!seen[v]) {
        seen[v] = 1;
        const int li = std::lower_bound(loops.begin(), loops.end(), label[v]) - loops.begin();
        centre[li] += V[v];
        count[li]++;
      }
    }
  }
  for (const int i : loops.index_range()) {
    V.append(centre[i] / double(count[i]));
  }
  for (const int2 &e : boundary) {
    const int li = std::lower_bound(loops.begin(), loops.end(), label[e.x]) - loops.begin();
    /* Opposite direction of the existing face: consistent winding. */
    T.append(int3(e.y, e.x, nv + li));
  }
  return loops.size();
}

/** Area weighted random surface points: position, normal, valid flag. */
struct SurfaceSample {
  double3 p;
  double3 n;
};

static Vector<SurfaceSample> surface_samples(Span<double3> V,
                                             Span<int3> T,
                                             const int count,
                                             const int seed)
{
  Vector<double> cumulative(T.size());
  double total = 0.0;
  for (const int i : T.index_range()) {
    const double3 cr = math::cross(V[T[i][1]] - V[T[i][0]], V[T[i][2]] - V[T[i][0]]);
    total += math::length(cr) * 0.5;
    cumulative[i] = total;
  }
  Vector<SurfaceSample> out;
  if (total <= 0.0) {
    return out;
  }
  RandomNumberGenerator rng(seed);
  for (int s = 0; s < count; s++) {
    const double r = double(rng.get_float()) * total;
    int ti = int(std::upper_bound(cumulative.begin(), cumulative.end(), r) - cumulative.begin());
    ti = std::min(ti, int(T.size()) - 1);
    const double r1 = rng.get_float(), r2 = rng.get_float();
    const double3 &A = V[T[ti][0]], &B = V[T[ti][1]], &C = V[T[ti][2]];
    const double sq = std::sqrt(r1);
    const double3 cr = math::cross(B - A, C - A);
    const double len = math::length(cr);
    if (len * 0.5 <= 1e-14) {
      continue;
    }
    out.append({A * (1 - sq) + B * (sq * (1 - r2)) + C * (sq * r2), cr / len});
  }
  return out;
}

/**
 * Local thickness: from random surface points a ray goes inward, the hit distance is the
 * thickness. Returns the 1st percentile.
 */
static double estimate_thin(const SurfaceBVH &bvh,
                            Span<double3> V,
                            Span<int3> T,
                            const double diag,
                            const int seed,
                            const int sample_count)
{
  const Vector<SurfaceSample> samples = surface_samples(V, T, sample_count, seed);
  const double eps = 1e-5 * diag;
  /* One slot per sample (negative = no hit): the result does not depend on the thread count. */
  Array<double> thickness(samples.size(), -1.0);
  threading::parallel_for(samples.index_range(), 256, [&](const IndexRange range) {
    for (const int64_t i : range) {
      const SurfaceSample &s = samples[i];
      float3 origin = float3(s.p - s.n * eps);
      const float3 dir = float3(-s.n);
      for (int k = 0; k < 4; k++) {
        const SurfaceBVH::Hit hit = bvh.ray_cast(origin, dir);
        if (hit.tri < 0) {
          break;
        }
        /* A hit on the far wall of the same solid has its outward normal along the ray; a hit with
         * the normal against the ray is another overlapping shell being entered: skip it. */
        if (math::dot(hit.normal, dir) > 0.3f) {
          thickness[i] = math::distance(double3(hit.point), s.p);
          break;
        }
        origin = hit.point + dir * float(eps);
      }
    }
  });
  Vector<double> th;
  for (const double t : thickness) {
    if (t >= 0.0) {
      th.append(t);
    }
  }
  if (th.is_empty()) {
    return diag / 50.0;
  }
  std::sort(th.begin(), th.end());
  const double pos = (th.size() - 1) * 0.01;
  const int lo = int(std::floor(pos));
  const int hi = std::min(lo + 1, int(th.size()) - 1);
  return th[lo] + (th[hi] - th[lo]) * (pos - lo);
}

struct Crossing {
  uint64_t pix;
  double w;
  bool operator<(const Crossing &o) const
  {
    return pix != o.pix ? pix < o.pix : w < o.w;
  }
};

/**
 * Ray parity along `axis` for the triangles `T` (voxel coordinates Q): keys of the inside voxels.
 * A voxel is inside if its centre lies between an odd and the next crossing of its column.
 * Python: `_columns`.
 */
static void columns(Span<double3> Q,
                    Span<int3> T,
                    Span<int> tri_ids,
                    const int axis,
                    const int64_t dims[3],
                    Vector<int64_t> &r_keys)
{
  const int ua = axis == 0 ? 1 : 0;
  const int va = axis == 2 ? 1 : 2;
  /* Jitter: a column never runs exactly along an edge. */
  const double ju = 0.00123, jv = 0.00079;
  constexpr int chunk = 2048;
  const int chunks = (tri_ids.size() + chunk - 1) / chunk;
  Vector<Vector<Crossing>> per_chunk(chunks);
  threading::parallel_for(IndexRange(chunks), 1, [&](const IndexRange range) {
    for (const int c : range) {
      Vector<Crossing> &out = per_chunk[c];
      const int end = std::min<int>(tri_ids.size(), (c + 1) * chunk);
      for (int ii = c * chunk; ii < end; ii++) {
        const int3 &t = T[tri_ids[ii]];
        double u[3], v[3], w[3];
        for (int k = 0; k < 3; k++) {
          u[k] = Q[t[k]][ua];
          v[k] = Q[t[k]][va];
          w[k] = Q[t[k]][axis];
        }
        const double d = (u[1] - u[0]) * (v[2] - v[0]) - (u[2] - u[0]) * (v[1] - v[0]);
        if (std::abs(d) <= 1e-14) {
          continue;
        }
        const int64_t iu0 = int64_t(std::ceil(std::min({u[0], u[1], u[2]}) - 0.5 - ju));
        const int64_t iu1 = int64_t(std::floor(std::max({u[0], u[1], u[2]}) - 0.5 - ju));
        const int64_t iv0 = int64_t(std::ceil(std::min({v[0], v[1], v[2]}) - 0.5 - jv));
        const int64_t iv1 = int64_t(std::floor(std::max({v[0], v[1], v[2]}) - 0.5 - jv));
        for (int64_t pu = iu0; pu <= iu1; pu++) {
          for (int64_t pv = iv0; pv <= iv1; pv++) {
            if (pu < 0 || pv < 0) {
              continue;
            }
            const double x = pu + 0.5 + ju, y = pv + 0.5 + jv;
            const double l1 = ((x - u[0]) * (v[2] - v[0]) - (u[2] - u[0]) * (y - v[0])) / d;
            const double l2 = ((u[1] - u[0]) * (y - v[0]) - (x - u[0]) * (v[1] - v[0])) / d;
            const double l0 = 1.0 - l1 - l2;
            if (l0 >= 0 && l1 >= 0 && l2 >= 0) {
              out.append(
                  {uint64_t(pu) * 65536u + uint64_t(pv), l0 * w[0] + l1 * w[1] + l2 * w[2]});
            }
          }
        }
      }
    }
  });
  Vector<Crossing> all;
  for (const Vector<Crossing> &part : per_chunk) {
    all.extend(part);
  }
  std::sort(all.begin(), all.end());
  /* Pair up crossings per pixel; an odd last crossing (open mesh) is dropped. */
  int64_t i = 0;
  const int64_t m = all.size();
  while (i < m) {
    int64_t j = i;
    while (j < m && all[j].pix == all[i].pix) {
      j++;
    }
    const int64_t pairs = (j - i) / 2;
    const int64_t iu = int64_t(all[i].pix >> 16), iv = int64_t(all[i].pix & 65535u);
    for (int64_t q = 0; q < pairs; q++) {
      const int64_t k0 = int64_t(std::ceil(all[i + 2 * q].w - 0.5));
      const int64_t k1 = int64_t(std::ceil(all[i + 2 * q + 1].w - 0.5));
      for (int64_t kk = k0; kk < k1; kk++) {
        int64_t cc[3];
        cc[ua] = iu;
        cc[va] = iv;
        cc[axis] = kk;
        r_keys.append((cc[0] * dims[1] + cc[1]) * dims[2] + cc[2]);
      }
    }
    i = j;
  }
}

/** Keys (sorted, unique) of the inside voxels of the union of all shells. */
static Vector<int64_t> fill_inside(Span<double3> V,
                                   Span<int3> T,
                                   const ShellInfo &shells,
                                   const double3 &origin,
                                   const double h,
                                   const int64_t dims[3])
{
  Vector<double3> Q(V.size());
  for (const int i : V.index_range()) {
    Q[i] = (V[i] - origin) / h;
  }
  /* Triangles per shell, in order of the shell label. */
  Vector<int> tri_label(T.size());
  for (const int i : T.index_range()) {
    tri_label[i] = shells.label[T[i][0]];
  }
  Vector<int> labels(tri_label.as_span());
  std::sort(labels.begin(), labels.end());
  labels.resize(std::unique(labels.begin(), labels.end()) - labels.begin());
  Vector<Vector<int>> members(labels.size());
  for (const int i : T.index_range()) {
    const int li = std::lower_bound(labels.begin(), labels.end(), tri_label[i]) - labels.begin();
    members[li].append(i);
  }
  Vector<int64_t> keys;
  for (const int li : labels.index_range()) {
    const bool open = std::binary_search(
        shells.open_labels.begin(), shells.open_labels.end(), labels[li]);
    if (open) {
      Vector<int64_t> all;
      for (int axis = 0; axis < 3; axis++) {
        columns(Q, T, members[li], axis, dims, all);
      }
      std::sort(all.begin(), all.end());
      for (int64_t a = 0; a < all.size();) {
        int64_t b = a;
        while (b < all.size() && all[b] == all[a]) {
          b++;
        }
        if (b - a >= 2) {
          keys.append(all[a]);
        }
        a = b;
      }
    }
    else {
      columns(Q, T, members[li], 2, dims, keys);
    }
  }
  std::sort(keys.begin(), keys.end());
  keys.resize(std::unique(keys.begin(), keys.end()) - keys.begin());
  return keys;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Skeleton graph, pruning
 * \{ */

using Adjacency = Vector<Vector<int>>;

/** 26 neighbour graph of the skeleton voxels, with the longest edge of every triangle removed. */
static Adjacency build_graph(Span<int3> sc)
{
  const NeighbourTables &t = tables();
  const int K = sc.size();
  auto key_of = [](const int3 &p) {
    return (int64_t(p.x) << 42) | (int64_t(p.y) << 21) | int64_t(p.z);
  };
  Vector<std::pair<int64_t, int>> sorted(K);
  for (int i = 0; i < K; i++) {
    sorted[i] = {key_of(sc[i]), i};
  }
  std::sort(sorted.begin(), sorted.end());
  Vector<int2> edges;
  for (int k = 0; k < 26; k++) {
    const int3 &off = t.offs[k];
    if (std::tuple(off.x, off.y, off.z) <= std::tuple(0, 0, 0)) {
      continue;
    }
    for (int i = 0; i < K; i++) {
      const int64_t nk = key_of(sc[i] + off);
      const auto it = std::lower_bound(
          sorted.begin(), sorted.end(), std::pair<int64_t, int>(nk, -1));
      if (it != sorted.end() && it->first == nk) {
        edges.append(int2(i, it->second));
      }
    }
  }
  Adjacency adj(K);
  for (const int2 &e : edges) {
    sorted_set::insert(adj[e.x], e.y);
    sorted_set::insert(adj[e.y], e.x);
  }
  auto d2 = [&](const int a, const int b) {
    const int3 d = sc[a] - sc[b];
    return d.x * d.x + d.y * d.y + d.z * d.z;
  };
  Vector<int> order(edges.size());
  for (const int i : order.index_range()) {
    order[i] = i;
  }
  std::stable_sort(order.begin(), order.end(), [&](const int a, const int b) {
    return d2(edges[a].x, edges[a].y) > d2(edges[b].x, edges[b].y);
  });
  for (const int ei : order) {
    const int a = edges[ei].x, b = edges[ei].y;
    if (!sorted_set::contains(adj[a], b)) {
      continue;
    }
    const int len = d2(a, b);
    for (const int cn : adj[a]) {
      if (sorted_set::contains(adj[b], cn) && d2(a, cn) <= len && d2(b, cn) <= len) {
        sorted_set::erase(adj[a], b);
        sorted_set::erase(adj[b], a);
        break;
      }
    }
  }
  return adj;
}

/**
 * Chains between key nodes (degree != 2). Each chain is a list of nodes from key node to key
 * node; closed loops without key node come as chains with first == last. Python: `extract_chains`.
 */
static Vector<Vector<int>> extract_chains(const Adjacency &adj, const Vector<bool> &alive)
{
  Vector<Vector<int>> chains;
  /* BFA - a hash set: the visited edges were a sorted vector that every new chain inserted into
   * (a memmove of the whole tail), which is quadratic in the number of chains. The thinned
   * centre line of a quad-modelled wolf, merged by the cleanup into closed shells, has 603000
   * skeleton voxels and took 82 s here (of 98 s for the whole Blob run); the answer is the same
   * set of visited edges, so the chains and the rig do not change. */
  Set<uint64_t> seen_edge;
  auto edge_key = [](const int a, const int b) {
    return (uint64_t(uint32_t(a)) << 32) | uint32_t(b);
  };
  auto seen = [&](const int a, const int b) { return seen_edge.contains(edge_key(a, b)); };
  auto add_seen = [&](const int a, const int b) { seen_edge.add(edge_key(a, b)); };
  const int n = adj.size();
  for (int k = 0; k < n; k++) {
    if (!alive[k] || adj[k].size() == 2) {
      continue;
    }
    for (const int nb : adj[k]) {
      if (seen(k, nb)) {
        continue;
      }
      Vector<int> path = {k, nb};
      int prev = k, cur = nb;
      while (adj[cur].size() == 2) {
        const int next = adj[cur][0] != prev ? adj[cur][0] : adj[cur][1];
        prev = cur;
        cur = next;
        path.append(cur);
        if (cur == k) {
          break;
        }
      }
      add_seen(path[0], path[1]);
      add_seen(path.last(), path[path.size() - 2]);
      chains.append(std::move(path));
    }
  }
  /* Pure cycles. */
  Vector<bool> used(n, false);
  for (const Vector<int> &ch : chains) {
    for (const int x : ch) {
      used[x] = true;
    }
  }
  for (int s = 0; s < n; s++) {
    if (alive[s] && !used[s] && adj[s].size() == 2) {
      Vector<int> path = {s};
      int prev = s, cur = adj[s][0];
      while (cur != s) {
        path.append(cur);
        used[cur] = true;
        const int next = adj[cur][0] != prev ? adj[cur][0] : adj[cur][1];
        prev = cur;
        cur = next;
      }
      used[s] = true;
      path.append(s);
      chains.append(std::move(path));
    }
  }
  return chains;
}

static double path_length(Span<double3> pos, Span<int> path)
{
  double len = 0.0;
  for (int i = 1; i < path.size(); i++) {
    len += math::distance(pos[path[i]], pos[path[i - 1]]);
  }
  return len;
}

/**
 * Remove terminal branches with protrusion < tau * radius at the junction + noise (metres).
 * Python: `prune_spurs` of skeleton_voxel.
 */
static void prune_spurs_voxel(Adjacency &adj,
                              Span<double3> pos,
                              Span<double> rad,
                              const double tau,
                              const double noise,
                              Vector<bool> &alive)
{
  while (true) {
    const Vector<Vector<int>> chains = extract_chains(adj, alive);
    Vector<Vector<int>> incident(adj.size());
    for (const int ci : chains.index_range()) {
      incident[chains[ci].first()].append(ci);
      incident[chains[ci].last()].append(ci);
    }
    /* Candidates as (chain index, path from the end to the junction). */
    Vector<std::pair<int, Vector<int>>> cand;
    Vector<double> length(chains.size(), 0.0);
    for (const int ci : chains.index_range()) {
      const Vector<int> &ch = chains[ci];
      Vector<int> path;
      if (adj[ch.first()].size() == 1 && adj[ch.last()].size() >= 3) {
        path = ch;
      }
      else if (adj[ch.last()].size() == 1 && adj[ch.first()].size() >= 3) {
        path = Vector<int>(ch.as_span());
        std::reverse(path.begin(), path.end());
      }
      else {
        continue;
      }
      const double L = path_length(pos, path);
      length[ci] = L;
      const double p = L + rad[path.first()] - rad[path.last()];
      if (p < tau * rad[path.last()] + noise) {
        cand.append({ci, std::move(path)});
      }
    }
    if (cand.is_empty()) {
      break;
    }
    /* At a junction where every incident chain is a candidate, the longest one stays. */
    Vector<bool> dropped(cand.size(), false);
    Vector<int> junctions;
    for (const auto &c : cand) {
      junctions.append(c.second.last());
    }
    std::sort(junctions.begin(), junctions.end());
    junctions.resize(std::unique(junctions.begin(), junctions.end()) - junctions.begin());
    for (const int j : junctions) {
      Vector<int> at_j;
      for (const int k : cand.index_range()) {
        if (cand[k].second.last() == j) {
          at_j.append(k);
        }
      }
      if (at_j.size() == incident[j].size() && at_j.size() >= 1) {
        int keep = at_j[0];
        for (const int k : at_j) {
          if (length[cand[k].first] > length[cand[keep].first]) {
            keep = k;
          }
        }
        dropped[keep] = true;
      }
    }
    bool any = false;
    for (const int k : cand.index_range()) {
      if (dropped[k]) {
        continue;
      }
      any = true;
      const Vector<int> &path = cand[k].second;
      for (int i = 0; i < path.size() - 1; i++) {
        const int x = path[i];
        for (const int y : Vector<int>(adj[x])) {
          sorted_set::erase(adj[y], x);
        }
        adj[x].clear();
        alive[x] = false;
      }
    }
    if (!any) {
      break;
    }
  }
}

/**
 * A 26 neighbour skeleton makes a junction out of several touching degree 3 voxels. Chains that
 * join two junction nodes and are shorter than `thr` (metres) are collapsed into one node at the
 * mean position. Python: `contract_junctions`.
 */
static void contract_junctions(Adjacency &adj,
                               Vector<bool> &alive,
                               MutableSpan<double3> pos,
                               const double thr)
{
  for (int round = 0; round < 50; round++) {
    const Vector<Vector<int>> chains = extract_chains(adj, alive);
    bool did = false;
    for (const Vector<int> &ch : chains) {
      const int a = ch.first(), b = ch.last();
      if (a == b || adj[a].size() < 3 || adj[b].size() < 3 || !alive[a] || !alive[b]) {
        continue;
      }
      if (!sorted_set::contains(adj[a], b) && ch.size() == 2) {
        continue;
      }
      if (path_length(pos, ch) >= thr) {
        continue;
      }
      bool dead_node = false;
      for (const int x : ch) {
        dead_node |= !alive[x];
      }
      if (dead_node) {
        continue;
      }
      double3 mean(0.0);
      for (const int x : ch) {
        mean += pos[x];
      }
      pos[a] = mean / double(ch.size());
      for (int i = 1; i < ch.size(); i++) {
        const int x = ch[i];
        for (const int y : Vector<int>(adj[x])) {
          sorted_set::erase(adj[y], x);
          const bool in_chain = std::find(ch.begin(), ch.end(), y) != ch.end();
          if (y != a && !in_chain) {
            sorted_set::insert(adj[a], y);
            sorted_set::insert(adj[y], a);
          }
        }
        adj[x].clear();
        alive[x] = false;
      }
      sorted_set::erase(adj[a], a);
      did = true;
    }
    if (!did) {
      break;
    }
  }
}

static Vector<Vector<int>> components_of(const Adjacency &adj, const Vector<bool> &alive)
{
  const int n = adj.size();
  Vector<bool> seen(n, false);
  Vector<Vector<int>> comps;
  for (int s = 0; s < n; s++) {
    if (seen[s] || !alive[s]) {
      continue;
    }
    Vector<int> stack = {s};
    seen[s] = true;
    Vector<int> comp;
    while (!stack.is_empty()) {
      const int x = stack.pop_last();
      comp.append(x);
      for (const int y : adj[x]) {
        if (!seen[y]) {
          seen[y] = true;
          stack.append(y);
        }
      }
    }
    comps.append(std::move(comp));
  }
  return comps;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Shared setup of plan and run
 * \{ */

struct Prepared {
  Vector<double3> V;
  Vector<int3> T;
  double3 lo, hi;
  double diag = 0.0;
};

static double3 turn_matrix_apply(const double R[3][3], const double3 &p)
{
  return double3(R[0][0] * p.x + R[0][1] * p.y + R[0][2] * p.z,
                 R[1][0] * p.x + R[1][1] * p.y + R[1][2] * p.z,
                 R[2][0] * p.x + R[2][1] * p.y + R[2][2] * p.z);
}

static void rotation_matrix(const float3 &axis_in, const double angle, double R[3][3])
{
  const double3 ax = math::normalize(double3(axis_in));
  const double s = std::sin(angle), c = std::cos(angle);
  const double K[3][3] = {{0, -ax.z, ax.y}, {ax.z, 0, -ax.x}, {-ax.y, ax.x, 0}};
  for (int i = 0; i < 3; i++) {
    for (int j = 0; j < 3; j++) {
      double kk = 0.0;
      for (int m = 0; m < 3; m++) {
        kk += K[i][m] * K[m][j];
      }
      R[i][j] = (i == j ? 1.0 : 0.0) + s * K[i][j] + (1.0 - c) * kk;
    }
  }
}

static Prepared prepare(const TriMeshRef &mesh)
{
  Prepared p;
  p.V.resize(mesh.positions.size());
  for (const int i : mesh.positions.index_range()) {
    p.V[i] = double3(mesh.positions[i]);
  }
  p.T = Vector<int3>(mesh.tris);
  p.lo = p.hi = p.V[0];
  for (const double3 &v : p.V) {
    p.lo = math::min(p.lo, v);
    p.hi = math::max(p.hi, v);
  }
  p.diag = math::distance(p.lo, p.hi);
  return p;
}

static Vector<float3> to_float(Span<double3> V)
{
  Vector<float3> out(V.size());
  for (const int i : V.index_range()) {
    out[i] = float3(V[i]);
  }
  return out;
}

static double signed_volume(Span<double3> V, Span<int3> T)
{
  double sum = 0.0;
  for (const int3 &t : T) {
    sum += math::dot(V[t[0]], math::cross(V[t[1]], V[t[2]]));
  }
  return std::abs(sum / 6.0);
}

static double voxel_size_for(const double thin,
                             const double volume,
                             const double diag,
                             const VoxelSettings &s)
{
  return std::max({thin / s.thin_div,
                   std::pow(std::max(volume, 1e-12) / double(s.budget), 1.0 / 3.0),
                   diag / 3000.0});
}

/** \} */

}  // namespace

Vector<int64_t> inside_voxel_keys(const TriMeshRef &mesh,
                                  const double3 &origin,
                                  const double h,
                                  const int3 &dims)
{
  Vector<double3> V(mesh.positions.size());
  for (const int i : mesh.positions.index_range()) {
    V[i] = double3(mesh.positions[i]);
  }
  Vector<int3> T(mesh.tris);
  cap_holes(V, T);
  const ShellInfo shells = shell_info(V.size(), T);
  const int64_t size[3] = {dims.x, dims.y, dims.z};
  return fill_inside(V, T, shells, origin, h, size);
}

VoxelPlan plan_voxel_grid(const TriMeshRef &mesh, const VoxelSettings &settings)
{
  VoxelPlan plan;
  if (mesh.positions.is_empty() || mesh.tris.is_empty()) {
    return plan;
  }
  const Prepared p = prepare(mesh);
  const Vector<float3> Vf = to_float(p.V);
  const SurfaceBVH bvh(Vf, p.T);
  const double thin_t = estimate_thin(bvh, p.V, p.T, p.diag, settings.seed, settings.plan_samples);
  const double h = voxel_size_for(thin_t, signed_volume(p.V, p.T), p.diag, settings);
  plan.thin = float(thin_t);
  plan.voxel_size = float(h);
  plan.ratio = float(thin_t / h);
  plan.diagonal = float(p.diag);
  return plan;
}

CentreLine voxel_centre_line(const TriMeshRef &mesh,
                             const VoxelSettings &settings,
                             ProgressFn progress)
{
  CentreLine out;
  if (mesh.positions.is_empty() || mesh.tris.is_empty()) {
    return out;
  }
  double t_start = now_seconds();
  Prepared p = prepare(mesh);
  /* Variation: the voxel grid is turned about an axis, thinned, and the centre line turned back.
   * Another grid = another set of voxel steps = another centre line. */
  double R[3][3] = {{1, 0, 0}, {0, 1, 0}, {0, 0, 1}};
  const bool turned = settings.turn_angle != 0.0f;
  double3 turn_centre(0.0);
  if (turned) {
    rotation_matrix(settings.turn_axis, settings.turn_angle, R);
    turn_centre = 0.5 * (p.lo + p.hi);
    for (double3 &v : p.V) {
      v = turn_matrix_apply(R, v - turn_centre) + turn_centre;
    }
    p.lo = p.hi = p.V[0];
    for (const double3 &v : p.V) {
      p.lo = math::min(p.lo, v);
      p.hi = math::max(p.hi, v);
    }
    p.diag = math::distance(p.lo, p.hi);
  }
  Vector<double3> Vc = p.V;
  Vector<int3> Tc = p.T;
  const int capped = cap_holes(Vc, Tc);
  const ShellInfo shells = shell_info(Vc.size(), Tc);
  const Vector<float3> Vf = to_float(p.V);
  const SurfaceBVH bvh(Vf, p.T);
  out.timing.append({"gather", now_seconds() - t_start});

  double t0 = now_seconds();
  const double thin_t = estimate_thin(bvh, p.V, p.T, p.diag, settings.seed, settings.thin_samples);
  const double volume = signed_volume(p.V, p.T);
  double h = voxel_size_for(thin_t, volume, p.diag, settings);
  const double h_natural = h;
  h = std::max(h, double(settings.min_voxel_size));
  out.timing.append({"size", now_seconds() - t0});

  /* BFA - a thin SHEET (a plate a few voxels thick, a lampshade) does not thin down to a curve:
   * the medial sheet stays, with about area / (2 h^2) voxels, and every later step pays for it (a
   * box of six plates of 4 mm: 1 million skeleton voxels, 12 s for 72 triangles, and 8 minutes
   * with Variation 11). The voxel size comes from the thinnest part and grows with nothing else,
   * so the grid is made coarser here when the sheet part is too big: `sheet` counts the voxels in
   * the deepest two layers of the distance field (the medial sheet, known before any thinning).
   * Normal shapes stay far below the limit (largest of the 86 test shapes and 28 real meshes:
   * 90000, a ribbon; the box of plates: 1030000), so their grids and rigs do not change. */
  double3 origin;
  std::unique_ptr<Tiles> tiles;
  int layers = 0;
  for (int attempt = 0;; attempt++) {
    t0 = now_seconds();
    origin = p.lo - 3.0 * h;
    int64_t dims[3];
    for (int c = 0; c < 3; c++) {
      dims[c] = int64_t(std::ceil((p.hi[c] - p.lo[c]) / h)) + 8;
    }
    const Vector<int64_t> keys = fill_inside(Vc, Tc, shells, origin, h, dims);
    if (keys.is_empty()) {
      return out;
    }
    Vector<int3> coords(keys.size());
    for (const int i : keys.index_range()) {
      const int64_t k = keys[i];
      coords[i] = int3(
          int(k / (dims[1] * dims[2])), int((k / dims[2]) % dims[1]), int(k % dims[2]));
    }
    out.timing.append({"fill", now_seconds() - t0});

    t0 = now_seconds();
    tiles = std::make_unique<Tiles>(coords);
    layers = distance_layers(*tiles);
    out.timing.append({"tiles_distance", now_seconds() - t0});

    const int deepest = std::max(layers - 1, 2);
    int64_t sheet = 0;
    for (const int3 &c : tiles->c) {
      sheet += tiles->dt[tiles->flat(c)] >= deepest;
    }
    if (sheet <= settings.max_sheet_voxels || attempt >= MAX_COARSEN_ATTEMPTS) {
      break;
    }
    /* The sheet shrinks with the square of the voxel size; aim below the limit. */
    h *= std::sqrt(double(sheet) / (0.4 * double(settings.max_sheet_voxels)));
  }
  Tiles &tl = *tiles;

  t0 = now_seconds();
  Vector<int3> sc;
  if (!thin(tl, sc, progress)) {
    out.finished = false;
    return out;
  }
  out.timing.append({"thin", now_seconds() - t0});

  t0 = now_seconds();
  Adjacency adj = build_graph(sc);
  Vector<double3> pos(sc.size());
  for (const int i : sc.index_range()) {
    const int3 q = sc[i] - tl.shift;
    pos[i] = (double3(q.x, q.y, q.z) + 0.5) * h + origin;
  }
  out.timing.append({"graph", now_seconds() - t0});

  t0 = now_seconds();
  Vector<double> rad(pos.size());
  threading::parallel_for(pos.index_range(), 256, [&](const IndexRange range) {
    for (const int i : range) {
      rad[i] = bvh.nearest(float3(pos[i])).distance;
    }
  });
  out.timing.append({"radius", now_seconds() - t0});

  t0 = now_seconds();
  const double tau = 2.0 * std::pow(0.05 / 2.0, double(settings.detail));
  const double noise_voxels = settings.noise_voxels >= 0.0f ?
                                  double(settings.noise_voxels) :
                                  12.0 * (1.0 - double(settings.detail));
  Vector<bool> alive(pos.size(), true);
  prune_spurs_voxel(adj, pos, rad, tau, noise_voxels * h, alive);
  contract_junctions(adj, alive, pos, double(settings.junction_voxels) * h);
  prune_spurs_voxel(adj, pos, rad, tau, noise_voxels * h, alive);
  contract_junctions(adj, alive, pos, double(settings.junction_voxels) * h);
  Vector<Vector<int>> comps = components_of(adj, alive);
  /* Drop specks: a component shorter than its own radius plus 4 voxels. */
  for (const Vector<int> &comp : comps) {
    double3 mn = pos[comp[0]], mx = pos[comp[0]];
    double rmax = 0.0;
    for (const int x : comp) {
      mn = math::min(mn, pos[x]);
      mx = math::max(mx, pos[x]);
      rmax = std::max(rmax, rad[x]);
    }
    const double ext = math::distance(mx, mn);
    if (!(ext + 2.0 * rmax >= 4.0 * h || comps.size() == 1)) {
      for (const int x : comp) {
        alive[x] = false;
        adj[x].clear();
      }
    }
  }
  /* Final polylines: smoothing along chains, node thinning, radius from the surface. */
  const Vector<Vector<int>> chains = extract_chains(adj, alive);
  Vector<double3> ps = pos;
  for (int round = 0; round < settings.smooth; round++) {
    Vector<double3> q = ps;
    for (const Vector<int> &ch : chains) {
      if (ch.size() < 3) {
        continue;
      }
      for (int i = 1; i < ch.size() - 1; i++) {
        q[ch[i]] = 0.25 * ps[ch[i - 1]] + 0.5 * ps[ch[i]] + 0.25 * ps[ch[i + 1]];
      }
    }
    ps = std::move(q);
  }
  const int every = std::max(settings.keep_every, 1);
  Vector<uint8_t> keep(pos.size(), 0);
  for (const Vector<int> &ch : chains) {
    keep[ch.first()] = keep[ch.last()] = 1;
    for (int i = 0; i < ch.size(); i += every) {
      keep[ch[i]] = 1;
    }
  }
  Vector<int> new_id(pos.size(), -1);
  for (const int i : pos.index_range()) {
    if (keep[i]) {
      new_id[i] = out.positions.size();
      out.positions.append(float3(ps[i]));
      out.radii.append(0.0f);
    }
  }
  threading::parallel_for(out.positions.index_range(), 256, [&](const IndexRange range) {
    for (const int i : range) {
      out.radii[i] = bvh.nearest(out.positions[i]).distance;
    }
  });
  Vector<int2> edges;
  for (const Vector<int> &ch : chains) {
    Vector<int> kept;
    for (const int i : ch.index_range()) {
      if (keep[ch[i]] && (i % every == 0 || i == ch.size() - 1 || i == 0)) {
        kept.append(ch[i]);
      }
    }
    for (int i = 0; i + 1 < kept.size(); i++) {
      if (kept[i] != kept[i + 1]) {
        edges.append(int2(std::min(new_id[kept[i]], new_id[kept[i + 1]]),
                          std::max(new_id[kept[i]], new_id[kept[i + 1]])));
      }
    }
  }
  std::sort(edges.begin(), edges.end(), [](const int2 &a, const int2 &b) {
    return std::tie(a.x, a.y) < std::tie(b.x, b.y);
  });
  edges.resize(std::unique(edges.begin(), edges.end()) - edges.begin());
  out.edges = std::move(edges);
  out.timing.append({"prune_finish", now_seconds() - t0});
  if (turned) {
    /* Back to the mesh's own orientation: the inverse of a rotation is its transpose. */
    double Rt[3][3];
    for (int i = 0; i < 3; i++) {
      for (int j = 0; j < 3; j++) {
        Rt[i][j] = R[j][i];
      }
    }
    for (float3 &q : out.positions) {
      q = float3(turn_matrix_apply(Rt, double3(q) - turn_centre) + turn_centre);
    }
  }
  out.timing.append({"total", now_seconds() - t_start});
  out.info.append({"voxel_size", h});
  out.info.append({"sheet_coarsened", h > h_natural ? 1.0 : 0.0});
  out.info.append({"thin_thickness", thin_t});
  out.info.append({"voxels", double(tl.c.size())});
  out.info.append({"layers", double(layers)});
  out.info.append({"skeleton_voxels", double(sc.size())});
  out.info.append({"capped_loops", double(capped)});
  out.info.append({"nodes_final", double(out.positions.size())});
  return out;
}

}  // namespace blender::ed::armature::from_mesh
