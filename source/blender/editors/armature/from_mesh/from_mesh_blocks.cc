/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373), the Blocks shape: cuts a blocky or voxel style mesh into
 * box-like parts. C++ port of `blocks.py` of the design study 11; the numbers are the study's,
 * measured on its seven blocky test characters and its scripted box figures.
 *
 * - Shells: triangles are joined only over edges that exactly two triangles use, so cubes that
 *   share a face or an edge after the merge of the gather step stay separate parts.
 * - Every shell becomes a voxel solid on one common grid (#CELLS on the longest side).
 * - Every inward edge (a crease: armpit, neck, crotch) gives the two planes of its faces. A cut is
 *   one connected patch of such a plane next to its edge. The smallest patches are tried first; a
 *   cut is kept when it takes a part apart and what comes off is a limb and not a sliver.
 * - Every part gets the smallest box around its voxels.
 *
 * Invariants: the mesh is only read; nothing depends on the number of threads (parallel loops
 * write their own slot, ties are broken by the lowest index).
 */

#include <algorithm>
#include <cmath>
#include <limits>
#include <map>

#include "BLI_array.hh"
#include "BLI_disjoint_set.hh"
#include "BLI_map.hh"
#include "BLI_math_matrix_types.hh"
#include "BLI_math_vector.hh"
#include "BLI_task.hh"

#include "from_mesh_blocks.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/* All thresholds are those of the design study 11 (`blocks.py`, `gate1.py`). */

/** Voxels on the longest side. 96 broke several welded figures, 160 changes some rigs. */
constexpr int CELLS = 128;
/** The voxel size is the size over `CELLS - this`, so flat faces do not lie on voxel centres. */
constexpr double CELL_SHIFT = 0.37;
/** Empty cells below the lowest vertex on Y and Z (not a whole number, see above). */
constexpr double GRID_MARGIN = 2.31;
/** An inward edge bends at least this much. */
constexpr float CONCAVE_DEGREES = 30.0f;
/** A part reaches at least this many cut widths (square root of the cut area) from its cut. */
constexpr float STEP = 0.45f;
/** The cut is at most this many mean cross sections of the smaller side. */
constexpr float WAIST = 1.25f;
/** A part that fills its box this much is not looked into. */
constexpr float BOX_FULL = 0.93f;
/** The smaller side of a cut has at least this share of the solid. */
constexpr float SMALL = 0.008f;
/* Own values, not the study's: a stub at least one width long (the ears of a dog, 0.3 %) may be
 * smaller, else its planes cut the head instead; a limb this many widths long may get thinner
 * toward its end (a T-pose arm with a slim forearm and a flat hand measures 1.32). */
constexpr float STUB_REACH = 1.0f;
constexpr float SMALL_STUB = 0.002f;
constexpr float TAPER_REACH = 2.5f;
constexpr float WAIST_TAPER = 2.0f;
/** A side with more than this share of a middle part is one of its halves. */
constexpr float HALF = 0.3f;
/** Cuts up to this many times as large as the smallest one compete with it. */
constexpr float SAME_AREA = 1.05f;
/** On a second part a cut has to bring the room of the boxes down to this share. */
constexpr float CLEANER = 0.85f;
constexpr float TRIMMED = 0.93f; /* The same for a stub cut off an arm that has a hand. */
/** A flat plate that is cut off is at least this many voxels thick. */
constexpr float PLATE_VOXELS = 0.6f;
/** A triangle flatter than this share of a voxel, or of its longest edge when that is shorter, is
 * a sliver (own value): its normal is noise. */
constexpr float SLIVER = 0.05f;
/** Planes with normals this alike (cosine, 10 degrees) and ... */
constexpr float SAME_PLANE_COS = 0.985f;
/** ... an offset below this many voxels are one plane. */
constexpr float SAME_PLANE_OFFSET = 0.6f;
/** A shell thinner than this share of the voxel size has no volume. */
constexpr float FLAT_SHELL = 0.5f;
/* Mirrored halves: share of voxels with a twin, and the share on the lesser side from which a part
 * counts as a middle part. Own values: the study cut both halves on their own. */
constexpr float MIRRORED_SOLID = 0.98f;
constexpr float MIDDLE_PART = 0.25f;
/* Two parts that fill one box this much and touch over this share of their cross sections are one
 * box (#join_split_boxes). Own values: whole blocks of the scripted figures measure 0.99. */
constexpr float ONE_BOX_FILL = 0.97f;
constexpr float ONE_BOX_CONTACT = 0.9f;
/**
 * Above these the mesh is not a blocky model: the study's slowest unit that passed the quick test
 * was a tree of 960 loose leaves (10 s). #MAX_BLOCK_SHELLS is the #MAX_SHELLS of the assembly
 * rule. The other two are safety limits far above what box models have (their creases give a
 * few dozen planes).
 */
constexpr int MAX_BLOCK_SHELLS = 40;
constexpr int MAX_PLANES = 600;
constexpr int MAX_EDGE_SAMPLES = 100000;
/** The face directions of the boxes: the biggest triangles, within about 5 degrees. */
constexpr int FRAME_TRIANGLES = 400;
constexpr float FRAME_SAME_COS = 0.996f;
constexpr int FRAME_DIRECTIONS = 10;
/** A later box must be this much smaller to win (equal boxes turn with float noise). */
constexpr float BOX_WIN = 0.985f;
/* The quick test (`gate1.py`): this share of the area has to stand on three square directions. */
constexpr float BOXY_SHARE_MIN = 0.5f;
constexpr int BOXY_TRIANGLES = 3000;
constexpr int BOXY_CLUSTERS = 60;
constexpr float BOXY_CLUSTER_COS = 0.985f;
constexpr int BOXY_DIRECTIONS = 10;
/** Directions this far from square do not make a frame. */
constexpr float BOXY_SQUARE = 0.15f;

struct Face {
  float3 normal = float3(0.0f);
  float area = 0.0f;
};

Face face_of(const TriMeshRef &mesh, const int3 &t)
{
  const float3 c = math::cross(mesh.positions[t[1]] - mesh.positions[t[0]],
                               mesh.positions[t[2]] - mesh.positions[t[0]]);
  const float len = math::length(c);
  return len > 1e-14f ? Face{c / len, 0.5f * len} : Face{};
}

/** Triangle indices sorted by area, biggest first (equal areas keep their order). */
Vector<int> by_area(Span<Face> faces)
{
  Vector<int> order;
  for (const int i : faces.index_range()) {
    if (faces[i].area > 0.0f) {
      order.append(i);
    }
  }
  std::stable_sort(order.begin(), order.end(), [&](const int a, const int b) {
    return faces[a].area > faces[b].area;
  });
  return order;
}

/** Edges used by exactly two triangles of `tris`, as (triangle, triangle, vertex, vertex). */
Vector<int4> manifold_edges(Span<int3> all, Span<int> tris)
{
  struct Edge {
    int a, b, tri;
  };
  Vector<Edge> edges;
  edges.reserve(tris.size() * 3);
  for (const int f : tris) {
    for (int k = 0; k < 3; k++) {
      const int a = all[f][k], b = all[f][(k + 1) % 3];
      edges.append({std::min(a, b), std::max(a, b), f});
    }
  }
  std::sort(edges.begin(), edges.end(), [](const Edge &x, const Edge &y) {
    return x.a != y.a ? x.a < y.a : (x.b != y.b ? x.b < y.b : x.tri < y.tri);
  });
  Vector<int4> out;
  for (int64_t i = 0; i < edges.size();) {
    int64_t j = i + 1;
    while (j < edges.size() && edges[j].a == edges[i].a && edges[j].b == edges[i].b) {
      j++;
    }
    if (j - i == 2) {
      out.append(int4(edges[i].tri, edges[i + 1].tri, edges[i].a, edges[i].b));
    }
    i = j;
  }
  return out;
}

/** Shell of every triangle, numbered in the order of their first triangle. */
Vector<int> shells_of(const TriMeshRef &mesh)
{
  Vector<int> all(mesh.tris.size());
  for (const int i : all.index_range()) {
    all[i] = i;
  }
  DisjointSet<int> set(mesh.tris.size());
  for (const int4 &e : manifold_edges(mesh.tris, all)) {
    set.join(e.x, e.y);
  }
  Vector<int> number(mesh.tris.size(), -1), out(mesh.tris.size());
  int count = 0;
  for (const int i : all.index_range()) {
    const int root = set.find_root(i);
    if (number[root] < 0) {
      number[root] = count++;
    }
    out[i] = number[root];
  }
  return out;
}

/** A plane of inward edges and one connected patch of it, a candidate cut. */
struct Cut {
  float3 normal;
  float offset = 0.0f;
  int plane = 0;
  float area = 0.0f;
  /** Voxel faces the patch crosses: `voxel * 3 + axis`, voxel = the lower of the two. */
  Vector<int> links;
};

struct EdgeSample {
  float3 point;
  float3 normal[2];
  /** Voxel a little inside each of the two faces (grid index). */
  int64_t inside[2];
};

/** The voxels of one shell and how they are cut. */
struct Solid {
  Vector<int64_t> cells;
  Vector<float3> centre;
  /** +X, +Y, +Z neighbor inside the solid, -1 outside. */
  Vector<int3> up, down;
};

Solid make_solid(const Grid &grid, Vector<int64_t> cells, Array<int> &number)
{
  Solid s;
  s.cells = std::move(cells);
  const int n = s.cells.size();
  s.centre.resize(n);
  s.up.resize(n, int3(-1));
  s.down.resize(n, int3(-1));
  for (const int i : IndexRange(n)) {
    number[s.cells[i]] = i;
  }
  const int64_t stride[3] = {int64_t(grid.dims.y) * grid.dims.z, grid.dims.z, 1};
  for (const int i : IndexRange(n)) {
    s.centre[i] = grid.centre(s.cells[i]);
    const int3 c = grid.cell(s.cells[i]);
    for (int d = 0; d < 3; d++) {
      if (c[d] + 1 < grid.dims[d]) {
        const int j = number[s.cells[i] + stride[d]];
        if (j >= 0) {
          s.up[i][d] = j;
          s.down[j][d] = i;
        }
      }
    }
  }
  return s;
}

/**
 * The connected pieces of the voxels in \a members (ascending), labels in \a label (-1 outside):
 * over shared faces, or with \a corners over all 26 neighbors. \a linked(voxel, axis) says
 * whether the face to the +axis neighbor still holds. Returns the number of pieces, numbered in
 * the order of their first voxel.
 */
template<typename Fn>
int label_pieces(const Grid &grid,
                 const Solid &solid,
                 Span<int> members,
                 Array<int> &label,
                 Array<int> &number,
                 const bool corners,
                 const Fn &linked)
{
  for (const int i : members) {
    label[i] = -2;
  }
  int count = 0;
  Vector<int> stack;
  for (const int start : members) {
    if (label[start] != -2) {
      continue;
    }
    label[start] = count;
    stack.append(start);
    while (!stack.is_empty()) {
      const int i = stack.pop_last();
      auto visit = [&](const int j) {
        if (j >= 0 && label[j] == -2) {
          label[j] = count;
          stack.append(j);
        }
      };
      if (corners) {
        for_neighbours(grid, solid.cells[i], false, [&](const int64_t c, const float /*step*/) {
          visit(number[c]);
        });
      }
      else {
        for (int d = 0; d < 3; d++) {
          if (solid.up[i][d] >= 0 && linked(i, d)) {
            visit(solid.up[i][d]);
          }
          if (solid.down[i][d] >= 0 && linked(solid.down[i][d], d)) {
            visit(solid.down[i][d]);
          }
        }
      }
    }
    count++;
  }
  return count;
}

/** Candidate boxes: the axes of the grid and the main face directions of the mesh. */
Vector<float3> box_directions(Span<Face> faces)
{
  const Vector<int> order = by_area(faces);
  const int count = std::min<int>(order.size(), FRAME_TRIANGLES);
  Vector<bool> free(count, true);
  struct Cluster {
    float area;
    float3 normal;
  };
  Vector<Cluster> clusters;
  for (const int i : IndexRange(count)) {
    if (!free[i]) {
      continue;
    }
    const float3 n = faces[order[i]].normal;
    float area = 0.0f;
    for (const int j : IndexRange(count)) {
      if (free[j] && std::abs(math::dot(faces[order[j]].normal, n)) > FRAME_SAME_COS) {
        area += faces[order[j]].area;
        free[j] = false;
      }
    }
    clusters.append({area, n});
  }
  std::stable_sort(clusters.begin(), clusters.end(), [](const Cluster &a, const Cluster &b) {
    return a.area > b.area;
  });
  Vector<float3> out = {float3(1, 0, 0), float3(0, 1, 0), float3(0, 0, 1)};
  for (const int i : IndexRange(std::min<int>(clusters.size(), FRAME_DIRECTIONS))) {
    out.append(clusters[i].normal);
  }
  return out;
}

/** The smallest box around the voxels `members` of the solid. */
OrientedBox box_of(const Solid &solid,
                   Span<int> members,
                   Span<float3> directions,
                   const float h,
                   const Span<int> label,
                   const int part)
{
  /* The box of the outer voxels is the box of all of them. */
  Vector<float3> points;
  for (const int i : members) {
    bool inner = true;
    for (int d = 0; d < 3 && inner; d++) {
      const int u = solid.up[i][d], v = solid.down[i][d];
      inner = u >= 0 && v >= 0 && label[u] == part && label[v] == part;
    }
    if (!inner) {
      points.append(solid.centre[i]);
    }
  }
  Array<OrientedBox> boxes(directions.size());
  threading::parallel_for(directions.index_range(), 1, [&](const IndexRange range) {
    for (const int k : range) {
      OrientedBox box = box_around_points(points, directions[k]);
      for (int a = 0; a < 3; a++) {
        const float3 &axis = box.axis[a];
        box.extent[a] += h * (std::abs(axis.x) + std::abs(axis.y) + std::abs(axis.z));
      }
      boxes[k] = box;
    }
  });
  int best = 0;
  for (const int k : boxes.index_range()) {
    if (boxes[k].volume() < boxes[best].volume() * BOX_WIN) {
      best = k;
    }
  }
  OrientedBox box = boxes[best];
  /* Longest side first. */
  int order[3] = {0, 1, 2};
  std::stable_sort(
      order, order + 3, [&](const int a, const int b) { return box.extent[a] > box.extent[b]; });
  OrientedBox out;
  out.centre = box.centre;
  for (int i = 0; i < 3; i++) {
    out.axis[i] = box.axis[order[i]];
    out.extent[i] = box.extent[order[i]];
  }
  return out;
}

/**
 * Slivers get the normal of the triangle across their longest edge. A Boolean leaves triangles
 * without a height between the corners of two blocks; their normals point anywhere and gave planes
 * across a block, others with every tiny move of a vertex. What has no such neighbor counts as no
 * face. Own rule.
 */
void repair_slivers(const TriMeshRef &mesh,
                    Span<int4> edges,
                    const float h,
                    MutableSpan<Face> faces)
{
  /* Per sliver: the triangle across its longest edge. */
  Map<int, int> across;
  auto longest_edge = [&](const int f) {
    const int3 &t = mesh.tris[f];
    return std::max({math::distance(mesh.positions[t[0]], mesh.positions[t[1]]),
                     math::distance(mesh.positions[t[1]], mesh.positions[t[2]]),
                     math::distance(mesh.positions[t[2]], mesh.positions[t[0]])});
  };
  for (const int4 &e : edges) {
    const float length = math::distance(mesh.positions[e.z], mesh.positions[e.w]);
    for (const auto &[f, other] : {std::pair(e.x, e.y), std::pair(e.y, e.x)}) {
      const float longest = longest_edge(f);
      if (2.0f * faces[f].area < SLIVER * std::min(h, longest) * longest &&
          length >= 0.999f * longest)
      {
        across.add(f, other);
      }
    }
  }
  Vector<int> slivers;
  for (const int f : across.keys()) {
    slivers.append(f);
  }
  std::sort(slivers.begin(), slivers.end());
  const Array<Face> old(faces.as_span());
  for (const int f : slivers) {
    /* A few slivers can lie side by side: walk to the first real triangle. */
    int to = f;
    for (int step = 0; step < 8 && across.contains(to); step++) {
      to = across.lookup(to);
    }
    faces[f] = across.contains(to) ? Face{} : Face{old[to].normal, old[f].area};
  }
}

/**
 * The inward edges of a shell as samples along them, one for every voxel of length. In a dense
 * mesh (a subdivided or remeshed figure) every edge is shorter than a voxel: such edges count when
 * they run on in one crease (own rule: the study skipped them, and dense blocks fell back to
 * Auto).
 */
Vector<EdgeSample> inward_edges(const TriMeshRef &mesh,
                                const Grid &grid,
                                Span<int> tris,
                                Array<Face> faces)
{
  const float h = float(grid.h);
  const Vector<int4> edges = manifold_edges(mesh.tris, tris);
  repair_slivers(mesh, edges, h, faces);
  /* A shell modeled inside out has its normals turned. */
  double volume = 0.0;
  for (const int f : tris) {
    const int3 &t = mesh.tris[f];
    volume += double(
        math::dot(mesh.positions[t[0]], math::cross(mesh.positions[t[1]], mesh.positions[t[2]])));
  }
  const float side = volume > 0.0 ? 1.0f : -1.0f;
  auto centroid = [&](const int f) {
    const int3 &t = mesh.tris[f];
    return (mesh.positions[t[0]] + mesh.positions[t[1]] + mesh.positions[t[2]]) / 3.0f;
  };
  const float limit = std::cos(CONCAVE_DEGREES * float(M_PI) / 180.0f);
  Vector<EdgeSample> out;
  /* \a at: positions along the edge, 0 to 1. */
  auto add_samples = [&](const int4 &e, Span<float> at) {
    const float3 a = mesh.positions[e.z], b = mesh.positions[e.w];
    const float3 d = math::normalize(b - a);
    const int f[2] = {e.x, e.y};
    const float3 first = a + (b - a) * at[0];
    float3 n[2], in[2];
    for (int k = 0; k < 2; k++) {
      n[k] = faces[f[k]].normal * side;
      float3 r = math::cross(n[k], d);
      r *= math::dot(r, centroid(f[k]) - first) < 0.0f ? -1.0f : 1.0f;
      in[k] = (r - n[k]) * (1.5f * h);
    }
    for (const float t : at) {
      const float3 p = a + (b - a) * t;
      out.append({p,
                  {n[0], n[1]},
                  {grid.index(grid.cell_at(p + in[0])), grid.index(grid.cell_at(p + in[1]))}});
    }
  };
  Vector<int> short_edges;
  for (const int i : edges.index_range()) {
    const int4 &e = edges[i];
    const float3 n = faces[e.x].normal * side;
    if (faces[e.x].area <= 0.0f || faces[e.y].area <= 0.0f ||
        math::dot(faces[e.x].normal, faces[e.y].normal) >= limit ||
        math::dot(centroid(e.y) - centroid(e.x), n) <= 0.0f)
    {
      continue;
    }
    const float length = math::distance(mesh.positions[e.z], mesh.positions[e.w]);
    if (length <= 0.5f * h) {
      if (length > 0.0f) {
        short_edges.append(i);
      }
      continue;
    }
    const int count = std::max(1, int(length / h));
    Vector<float> at;
    for (int k = 0; k < count; k++) {
      at.append((float(k) + 0.5f) / float(count));
    }
    add_samples(e, at);
    if (out.size() > MAX_EDGE_SAMPLES) {
      return out;
    }
  }
  /* Creases of short edges: joined where they share a vertex and bend between the same faces. */
  Map<int, Vector<int>> at_vertex;
  for (const int k : short_edges.index_range()) {
    const int4 &e = edges[short_edges[k]];
    at_vertex.lookup_or_add(e.z, {}).append(k);
    at_vertex.lookup_or_add(e.w, {}).append(k);
  }
  auto same_faces = [&](const int4 &p, const int4 &q) {
    auto alike = [&](const int x, const int y) {
      return math::dot(faces[x].normal, faces[y].normal) > SAME_PLANE_COS;
    };
    return (alike(p.x, q.x) && alike(p.y, q.y)) || (alike(p.x, q.y) && alike(p.y, q.x));
  };
  DisjointSet<int> crease(short_edges.size());
  for (const Vector<int> &around : at_vertex.values()) {
    for (const int i : around.index_range()) {
      for (const int j : around.index_range().drop_front(i + 1)) {
        if (same_faces(edges[short_edges[around[i]]], edges[short_edges[around[j]]])) {
          crease.join(around[i], around[j]);
        }
      }
    }
  }
  /* The length since the last sample of the crease; the first one comes after half a voxel. */
  Array<float> since(short_edges.size(), 0.5f * h);
  for (const int k : short_edges.index_range()) {
    const int4 &e = edges[short_edges[k]];
    float &run = since[crease.find_root(k)];
    run += math::distance(mesh.positions[e.z], mesh.positions[e.w]);
    if (run < h) {
      continue;
    }
    run -= h;
    add_samples(e, {0.5f});
    if (out.size() > MAX_EDGE_SAMPLES) {
      return out;
    }
  }
  return out;
}

struct Plane {
  float3 normal;
  float offset = 0.0f;
  Vector<int> samples;
};

/** Near-equal planes of the inward edges together (by distance, never by rounding to a raster: a
 * tiny nudge of a vertex would split them). False when there are too many. */
bool merge_planes(Span<EdgeSample> samples, const float h, Vector<Plane> &r_planes)
{
  struct Entry {
    float3 normal;
    int sample;
  };
  Vector<Entry> entries;
  entries.reserve(samples.size() * 2);
  for (const int i : samples.index_range()) {
    for (int k = 0; k < 2; k++) {
      entries.append({samples[i].normal[k], i});
    }
  }
  Vector<bool> free(entries.size(), true);
  for (const int i : entries.index_range()) {
    if (!free[i]) {
      continue;
    }
    if (r_planes.size() >= MAX_PLANES) {
      return false;
    }
    const float3 n = entries[i].normal;
    const float3 origin = samples[entries[i].sample].point;
    Plane plane;
    double3 sum(0.0);
    for (int j = i; j < entries.size(); j++) {
      if (free[j] && math::dot(entries[j].normal, n) > SAME_PLANE_COS &&
          std::abs(math::dot(samples[entries[j].sample].point - origin, n)) <
              SAME_PLANE_OFFSET * h)
      {
        free[j] = false;
        sum += double3(entries[j].normal);
        plane.samples.append(entries[j].sample);
      }
    }
    plane.normal = float3(math::normalize(sum));
    double offset = 0.0;
    for (const int s : plane.samples) {
      offset += double(math::dot(samples[s].point, plane.normal));
    }
    plane.offset = float(offset / double(plane.samples.size()));
    r_planes.append(std::move(plane));
  }
  return true;
}

/** The connected patches of one plane next to its inward edges. */
Vector<Cut> patches_of(const Grid &grid,
                       const Solid &solid,
                       Span<EdgeSample> samples,
                       const Plane &plane,
                       const int plane_index)
{
  const float h = float(grid.h);
  const int n = solid.cells.size();
  Vector<bool> above(n);
  for (const int i : IndexRange(n)) {
    above[i] = math::dot(solid.centre[i], plane.normal) - plane.offset - 0.02f * h > 0.0f;
  }
  /* The voxel faces the plane runs through, and the voxel above each of them. */
  Vector<std::pair<int, int>> crossing;
  for (int d = 0; d < 3; d++) {
    for (const int i : IndexRange(n)) {
      const int j = solid.up[i][d];
      if (j >= 0 && above[i] != above[j]) {
        crossing.append({above[i] ? i : j, i * 3 + d});
      }
    }
  }
  if (crossing.is_empty()) {
    return {};
  }
  /* Patches: the voxels above, joined over faces, edges and corners. */
  Vector<int> upper;
  for (const std::pair<int, int> &c : crossing) {
    upper.append(c.first);
  }
  std::sort(upper.begin(), upper.end());
  upper.resize(std::unique(upper.begin(), upper.end()) - upper.begin());
  DisjointSet<int> set(upper.size());
  auto local = [&](const int64_t cell) {
    const auto it = std::lower_bound(upper.begin(),
                                     upper.end(),
                                     cell,
                                     [&](const int a, int64_t b) { return solid.cells[a] < b; });
    return (it != upper.end() && solid.cells[*it] == cell) ? int(it - upper.begin()) : -1;
  };
  for (const int i : upper.index_range()) {
    for_neighbours(grid, solid.cells[upper[i]], false, [&](const int64_t c, const float /*step*/) {
      const int j = local(c);
      if (j >= 0) {
        set.join(i, j);
      }
    });
  }
  Vector<int> patch_of_root(upper.size(), -1), patch(upper.size());
  Vector<Vector<int>> voxels;
  for (const int i : upper.index_range()) {
    const int root = set.find_root(i);
    if (patch_of_root[root] < 0) {
      patch_of_root[root] = voxels.size();
      voxels.append({});
    }
    patch[i] = patch_of_root[root];
    voxels[patch[i]].append(upper[i]);
  }
  Vector<Cut> cuts(voxels.size());
  for (const std::pair<int, int> &c : crossing) {
    const int i = int(std::lower_bound(upper.begin(), upper.end(), c.first) - upper.begin());
    cuts[patch[i]].links.append(c.second);
  }
  /* A patch counts only next to the edge that made the plane. */
  const int stride = std::max<int>(1, plane.samples.size() / 40);
  Vector<Cut> out;
  for (const int p : cuts.index_range()) {
    bool near = false;
    for (int s = 0; s < plane.samples.size() && !near; s += stride) {
      const float3 &z = samples[plane.samples[s]].point;
      for (const int v : voxels[p]) {
        if (math::distance_squared(solid.centre[v], z) < 6.25f * h * h) {
          near = true;
          break;
        }
      }
    }
    if (!near) {
      continue;
    }
    Cut &cut = cuts[p];
    cut.normal = plane.normal;
    cut.offset = plane.offset;
    cut.plane = plane_index;
    std::sort(cut.links.begin(), cut.links.end(), [](const int a, const int b) {
      return a % 3 != b % 3 ? a % 3 < b % 3 : a < b;
    });
    for (const int link : cut.links) {
      cut.area += std::abs(cut.normal[link % 3]) * h * h;
    }
    out.append(std::move(cut));
  }
  return out;
}

/** The most common value, the lowest of equals. */
int most_common(Vector<int> values)
{
  std::sort(values.begin(), values.end());
  int best = values[0], best_count = 0;
  for (int64_t i = 0; i < values.size();) {
    int64_t j = i;
    while (j < values.size() && values[j] == values[i]) {
      j++;
    }
    if (j - i > best_count) {
      best_count = int(j - i);
      best = values[i];
    }
    i = j;
  }
  return best;
}

/**
 * Two parts that together are one box again are one part. The plane of a small block runs on
 * through its neighbor (the front of a shin through the shoe below it) and can cut that one first,
 * before the small block itself is cut off. Own rule. The contact has to cover the cross section
 * of both parts, so blocks held together by a thin piece stay apart.
 */
void join_split_boxes(const Solid &solid, Span<float3> directions, const float h, Array<int> &part)
{
  const int n = solid.cells.size();
  int labels = 0;
  for (const int p : part) {
    labels = std::max(labels, p + 1);
  }
  Vector<Vector<int>> members(labels);
  for (const int i : IndexRange(n)) {
    members[part[i]].append(i);
  }
  for (bool changed = true; changed;) {
    changed = false;
    /* Voxel faces between every two parts, per axis (ordered: the result must not vary). */
    std::map<std::pair<int, int>, int3> faces;
    for (const int i : IndexRange(n)) {
      for (int d = 0; d < 3; d++) {
        const int j = solid.up[i][d];
        if (j >= 0 && part[i] != part[j]) {
          const std::pair<int, int> key(std::min(part[i], part[j]), std::max(part[i], part[j]));
          faces.try_emplace(key, int3(0)).first->second[d]++;
        }
      }
    }
    for (const auto &[key, count] : faces) {
      const auto [a, b] = key;
      const int d = count.x >= count.y && count.x >= count.z ? 0 : (count.y >= count.z ? 1 : 2);
      bool covers = true;
      for (const int p : {a, b}) {
        float lo = std::numeric_limits<float>::max(), hi = -lo;
        for (const int i : members[p]) {
          lo = std::min(lo, solid.centre[i][d]);
          hi = std::max(hi, solid.centre[i][d]);
        }
        const float section = float(members[p].size()) / ((hi - lo) / h + 1.0f);
        covers = covers && float(count[d]) >= ONE_BOX_CONTACT * section;
      }
      if (!covers) {
        continue;
      }
      Vector<int> both = members[a];
      both.extend(members[b]);
      for (const int i : members[b]) {
        part[i] = a;
      }
      const OrientedBox box = box_of(solid, both, directions, h, part, a);
      if (float(both.size()) * h * h * h < ONE_BOX_FILL * box.volume()) {
        for (const int i : members[b]) {
          part[i] = b;
        }
        continue;
      }
      std::sort(both.begin(), both.end());
      members[a] = std::move(both);
      members[b].clear();
      changed = true;
      break;
    }
  }
}

/**
 * Split one solid into parts at its inward edges. Returns the part label of every voxel.
 */
bool split_solid(const Grid &grid,
                 const Solid &solid,
                 Span<EdgeSample> samples,
                 Span<float3> directions,
                 const float x0,
                 Array<int> &number,
                 Array<int> &r_part,
                 ProgressFn progress,
                 const float progress_from,
                 const float progress_to)
{
  const float h = float(grid.h);
  const int n = solid.cells.size();
  r_part = Array<int>(n, 0);
  if (samples.is_empty()) {
    return true;
  }
  Vector<Plane> planes;
  if (!merge_planes(samples, h, planes)) {
    return false;
  }
  Array<Vector<Cut>> patches(planes.size());
  threading::parallel_for(planes.index_range(), 1, [&](const IndexRange range) {
    for (const int p : range) {
      if (planes[p].samples.size() >= 2) {
        patches[p] = patches_of(grid, solid, samples, planes[p], p);
      }
    }
  });
  Vector<Cut> cuts;
  for (Vector<Cut> &list : patches) {
    for (Cut &cut : list) {
      cuts.append(std::move(cut));
    }
  }
  std::stable_sort(cuts.begin(), cuts.end(), [&](const Cut &a, const Cut &b) {
    const int64_t ka = llroundf(a.area / (h * h)), kb = llroundf(b.area / (h * h));
    /* Links are ordered by axis, then by voxel. */
    const int la = a.links[0], lb = b.links[0];
    return ka != kb ? ka < kb : (la % 3 != lb % 3 ? la % 3 < lb % 3 : la < lb);
  });

  /* Bit d of `open`: the face to the +d neighbor still holds. */
  Array<uint8_t> open(n, uint8_t(7));
  auto linked = [&](const int i, const int d) { return (open[i] & (1 << d)) != 0; };
  Array<int> label(n, -1);
  Vector<Vector<int>> members(1);
  members[0].resize(n);
  for (const int i : IndexRange(n)) {
    members[0][i] = i;
  }
  Map<int, OrientedBox> boxes;
  auto box_of_part = [&](const int part) -> const OrientedBox & {
    return boxes.lookup_or_add_cb(
        part, [&]() { return box_of(solid, members[part], directions, h, r_part, part); });
  };
  struct Split {
    int part = -1;
    Vector<int> links, off, rest;
  };
  /* The parts a cut runs through, the one with most of it first. */
  auto parts_of = [&](const Cut &cut) {
    Vector<int> on;
    for (const int link : cut.links) {
      const int i = link / 3, d = link % 3;
      if (linked(i, d) && r_part[i] == r_part[solid.up[i][d]]) {
        on.append(r_part[i]);
      }
    }
    Vector<int> out;
    if (!on.is_empty()) {
      out.append(most_common(on));
      for (const int p : on) {
        out.append_non_duplicates(p);
      }
    }
    return out;
  };
  /* The room the boxes of both sides take: small when the cut is where two boxes meet. */
  auto boxes_volume = [&](const Split &split) {
    Array<int> side(n, -1);
    for (const int i : split.off) {
      side[i] = 1;
    }
    for (const int i : split.rest) {
      side[i] = 0;
    }
    return std::pair(box_of(solid, split.off, directions, h, side, 1).volume(),
                     box_of(solid, split.rest, directions, h, side, 0).volume());
  };
  /* What a cut takes off a part. No part when the cut is not kept. */
  auto split_by = [&](const Cut &cut, const int part) {
    Split out;
    Vector<int> links;
    for (const int link : cut.links) {
      const int i = link / 3, d = link % 3;
      if (linked(i, d) && r_part[i] == part && r_part[solid.up[i][d]] == part) {
        links.append(link);
      }
    }
    if (links.is_empty()) {
      return out;
    }
    float area = 0.0f;
    for (const int link : links) {
      area += std::abs(cut.normal[link % 3]) * h * h;
    }
    /* The inward edges of the plane must still be inside one part. */
    bool inside = false;
    for (const int s : planes[cut.plane].samples) {
      const int a = number[samples[s].inside[0]], b = number[samples[s].inside[1]];
      if (a >= 0 && b >= 0 && r_part[a] == part && r_part[b] == part) {
        inside = true;
        break;
      }
    }
    if (!inside) {
      return out;
    }
    const Span<int> me = members[part];
    if (float(me.size()) * h * h * h / std::max(box_of_part(part).volume(), 1e-20f) >= BOX_FULL) {
      return out;
    }
    double mx = 0.0;
    for (const int link : links) {
      mx += 0.5 * (double(solid.centre[link / 3].x) +
                   double(solid.centre[solid.up[link / 3][link % 3]].x));
    }
    float lo = std::numeric_limits<float>::max(), hi = -lo;
    for (const int i : me) {
      lo = std::min(lo, solid.centre[i].x);
      hi = std::max(hi, solid.centre[i].x);
    }
    const bool in_middle = std::abs(cut.normal.x) > 0.5f &&
                           std::abs(float(mx / double(links.size())) - x0) < 0.1f * (hi - lo);
    for (const int link : links) {
      open[link / 3] &= uint8_t(~(1 << (link % 3)));
    }
    const int count = label_pieces(grid, solid, me, label, number, false, linked);
    for (const int link : links) {
      open[link / 3] |= uint8_t(1 << (link % 3));
    }
    Vector<int> pa, pb;
    int same = 0;
    for (const int link : links) {
      pa.append(label[link / 3]);
      pb.append(label[solid.up[link / 3][link % 3]]);
      same += pa.last() == pb.last();
    }
    const int side_a = most_common(pa), side_b = most_common(pb);
    if (float(same) > 0.02f * float(links.size()) || side_a == side_b) {
      return out;
    }
    Vector<int> size(count, 0);
    for (const int i : me) {
      size[label[i]]++;
    }
    const int small = size[side_b] < size[side_a] ? side_b : side_a;
    /* Never cut a middle part into a left and a right half. An arm that starts near the middle of
     * its long span (a slim body in T-pose) is no half. */
    if (in_middle && float(size[small]) > HALF * float(me.size())) {
      return out;
    }
    float reach = 0.0f;
    for (const int i : me) {
      if (label[i] == small) {
        out.off.append(i);
        reach = std::max(reach, std::abs(math::dot(solid.centre[i], cut.normal) - cut.offset));
      }
      else {
        out.rest.append(i);
      }
    }
    const float volume = float(size[small]) * h * h * h;
    const float width = std::sqrt(area);
    const bool plate = reach < STEP * width;
    const float least = plate ? 0.0f : (reach >= STUB_REACH * width ? SMALL_STUB : SMALL);
    const float waist = reach >= TAPER_REACH * width ? WAIST_TAPER : WAIST;
    if (float(size[small]) / float(n) < least || area > waist * volume / std::max(reach, 1e-20f)) {
      return out;
    }
    if (plate) {
      /* Too flat for a limb. A plate beside the middle that is a clean box and leaves a clean box,
       * or a much cleaner one (an arm with a hand), is cut off all the same (the stub between body
       * and arm): its planes would cut the arm in two. */
      const float from_middle = std::abs(float(mx / double(links.size())) - x0);
      if (reach < PLATE_VOXELS * h || from_middle < width) {
        return out;
      }
      const auto [off, rest] = boxes_volume(out);
      const bool clean = float(out.rest.size()) * h * h * h >= BOX_FULL * rest ||
                         off + rest <= TRIMMED * box_of_part(part).volume();
      if (volume < BOX_FULL * off || !clean) {
        return out;
      }
    }
    out.links = std::move(links);
    out.part = part;
    return out;
  };
  for (int ci = 0; ci < cuts.size(); ci++) {
    if (progress &&
        !progress(math::interpolate(progress_from, progress_to, float(ci) / float(cuts.size()))))
    {
      return true;
    }
    const Vector<int> through = parts_of(cuts[ci]);
    if (through.is_empty()) {
      continue;
    }
    Split split = split_by(cuts[ci], through[0]);
    /* The patch may run on through other parts (own rule: the study asked only the first one, and
     * a slab of the chest stayed on the head of an animal whose head block overlaps the corner of
     * the body). There it has to leave much cleaner boxes, else it only slices a block. */
    for (int k = 1; k < through.size() && split.part < 0; k++) {
      split = split_by(cuts[ci], through[k]);
      if (split.part >= 0) {
        const auto [off, rest] = boxes_volume(split);
        if (off + rest > CLEANER * box_of_part(through[k]).volume()) {
          split = {};
        }
      }
    }
    if (split.part < 0) {
      continue;
    }
    /* Cuts of the same size on the same part: the one that leaves the cleanest boxes goes first
     * (own rule). The plane under a small shoulder stub and the plane under the head are equally
     * large; the first one left the upper chest and the arms on the head. */
    float best = -1.0f;
    for (int k = ci + 1; k < cuts.size() && cuts[k].area <= SAME_AREA * cuts[ci].area; k++) {
      Split other = split_by(cuts[k], split.part);
      if (other.part < 0) {
        continue;
      }
      if (best < 0.0f) {
        const auto [off, rest] = boxes_volume(split);
        best = off + rest;
      }
      const auto [off, rest] = boxes_volume(other);
      if (off + rest < BOX_WIN * best) {
        best = off + rest;
        split = std::move(other);
      }
    }
    for (const int link : split.links) {
      open[link / 3] &= uint8_t(~(1 << (link % 3)));
    }
    for (const int i : split.off) {
      r_part[i] = members.size();
    }
    members[split.part] = std::move(split.rest);
    members.append(std::move(split.off));
    boxes.remove(split.part);
    ci--; /* asked again: another cut was taken in its place, or it runs through more parts */
  }
  return true;
}

/**
 * A symmetric solid gets one cut for both halves. The planes of the two halves are merged from
 * their edges in triangle order, so one side can find a small block (a shoulder stub two voxels
 * wide) that the other misses. The half with more parts of its own is mirrored onto the other.
 */
void mirror_parts(const Grid &grid, const Solid &solid, const Span<int> number, Array<int> &part)
{
  const int n = solid.cells.size();
  Array<int> twin(n, -1);
  int with_twin = 0, labels = 0;
  for (const int i : IndexRange(n)) {
    int3 c = grid.cell(solid.cells[i]);
    c.x = grid.dims.x - 1 - c.x;
    twin[i] = number[grid.index(c)];
    with_twin += twin[i] >= 0;
    labels = std::max(labels, part[i] + 1);
  }
  if (with_twin < int(MIRRORED_SOLID * n)) {
    return;
  }
  /* The grid is centred on the mirror plane: the upper half of the cells is the +X side. */
  Array<int2> count(labels, int2(0));
  for (const int i : IndexRange(n)) {
    count[part[i]][2 * grid.cell(solid.cells[i]).x >= grid.dims.x]++;
  }
  Array<bool> middle(labels, false);
  int own[2] = {0, 0};
  for (const int p : IndexRange(labels)) {
    const int total = count[p].x + count[p].y;
    middle[p] = std::min(count[p].x, count[p].y) > int(MIDDLE_PART * total);
    if (total > 0 && !middle[p]) {
      own[count[p].y >= count[p].x]++;
    }
  }
  const bool master = own[1] >= own[0];
  const Array<int> old = part;
  for (const int i : IndexRange(n)) {
    if ((2 * grid.cell(solid.cells[i]).x >= grid.dims.x) != master && twin[i] >= 0) {
      const int p = old[twin[i]];
      part[i] = middle[p] ? p : labels + p;
    }
  }
}

/**
 * Is the mesh made of boxes at all? Cheap, asked before the voxels are made: the share of the
 * area whose faces stand on three directions at right angles, every shell with its own
 * directions.
 */
float boxy_area_share(const TriMeshRef &mesh, const Span<int> shell_of_tri)
{
  Vector<Vector<Face>> shells;
  for (const int f : mesh.tris.index_range()) {
    const Face face = face_of(mesh, mesh.tris[f]);
    if (face.area <= 0.0f) {
      continue;
    }
    while (shells.size() <= shell_of_tri[f]) {
      shells.append({});
    }
    shells[shell_of_tri[f]].append(face);
  }
  const float ten_degrees = std::cos(10.0f * float(M_PI) / 180.0f);
  Array<double> aligned(shells.size(), 0.0), total(shells.size(), 0.0);
  threading::parallel_for(shells.index_range(), 1, [&](const IndexRange range) {
    for (const int s : range) {
      const Span<Face> faces = shells[s];
      for (const Face &f : faces) {
        total[s] += double(f.area);
      }
      Vector<int> order = by_area(faces);
      order.resize(std::min<int64_t>(order.size(), BOXY_TRIANGLES));
      Vector<bool> free(faces.size(), true);
      struct Cluster {
        double area;
        float3 normal;
      };
      Vector<Cluster> clusters;
      for (const int i : order) {
        if (!free[i]) {
          continue;
        }
        const float3 n = faces[i].normal;
        double area = 0.0;
        for (const int j : faces.index_range()) {
          if (std::abs(math::dot(faces[j].normal, n)) > BOXY_CLUSTER_COS) {
            area += free[j] ? double(faces[j].area) : 0.0;
            free[j] = false;
          }
        }
        clusters.append({area, n});
        if (clusters.size() >= BOXY_CLUSTERS) {
          break;
        }
      }
      std::stable_sort(clusters.begin(), clusters.end(), [](const Cluster &a, const Cluster &b) {
        return a.area > b.area;
      });
      clusters.resize(std::min<int64_t>(clusters.size(), BOXY_DIRECTIONS));
      Vector<float3x3> frames;
      for (const int i : clusters.index_range()) {
        const float3 x = clusters[i].normal;
        for (int k = i + 1; k <= clusters.size(); k++) {
          float3 y = k < clusters.size() ?
                         clusters[k].normal :
                         math::normalize(math::cross(
                             x, std::abs(x.x) < 0.7f ? float3(1, 0, 0) : float3(0, 1, 0)));
          if (std::abs(math::dot(x, y)) > BOXY_SQUARE) {
            continue;
          }
          y = math::normalize(y - x * math::dot(x, y));
          frames.append(float3x3(x, y, math::cross(x, y)));
        }
      }
      for (const float3x3 &frame : frames) {
        double area = 0.0;
        for (const Face &f : faces) {
          if (std::max({std::abs(math::dot(f.normal, frame[0])),
                        std::abs(math::dot(f.normal, frame[1])),
                        std::abs(math::dot(f.normal, frame[2]))}) > ten_degrees)
          {
            area += double(f.area);
          }
        }
        aligned[s] = std::max(aligned[s], area);
      }
    }
  });
  double a = 0.0, t = 0.0;
  for (const int s : shells.index_range()) {
    a += aligned[s];
    t += total[s];
  }
  return t > 0.0 ? float(a / t) : 0.0f;
}

}  // namespace

bool looks_boxy(const TriMeshRef &mesh)
{
  return boxy_area_share(mesh, shells_of(mesh)) >= BOXY_SHARE_MIN;
}

BlockCut cut_into_blocks(const TriMeshRef &mesh,
                         const float grid_x0,
                         const bool mirrored,
                         ProgressFn progress)
{
  BlockCut out;
  auto at = [&](const float f) {
    out.finished = out.finished && (!progress || progress(f));
    return out.finished;
  };
  out.shell_of_tri = shells_of(mesh);
  int shell_count = 0;
  for (const int s : out.shell_of_tri) {
    shell_count = std::max(shell_count, s + 1);
  }
  if (boxy_area_share(mesh, out.shell_of_tri) < BOXY_SHARE_MIN) {
    out.refusal = BlocksRefusal::NotBoxy;
    return out;
  }
  Vector<Vector<int>> tris_of(shell_count);
  for (const int f : mesh.tris.index_range()) {
    tris_of[out.shell_of_tri[f]].append(f);
  }
  float3 lo = mesh.positions[0], hi = mesh.positions[0];
  for (const float3 &p : mesh.positions) {
    lo = math::min(lo, p);
    hi = math::max(hi, p);
  }
  Grid &grid = out.grid;
  grid.h = double(math::reduce_max(hi - lo)) / (double(CELLS) - CELL_SHIFT);
  if (!(grid.h > 0.0)) {
    out.refusal = BlocksRefusal::NotBoxy;
    return out;
  }
  const double w = std::max(double(hi.x) - double(grid_x0), double(grid_x0) - double(lo.x));
  const int nx = int(std::ceil(w / grid.h - 1e-6)) + 2;
  grid.origin = double3(double(grid_x0) - nx * grid.h,
                        double(lo.y) - GRID_MARGIN * grid.h,
                        double(lo.z) - GRID_MARGIN * grid.h);
  grid.dims = int3(2 * nx,
                   int(std::ceil(double(hi.y - lo.y) / grid.h)) + 6,
                   int(std::ceil(double(hi.z - lo.z) / grid.h)) + 6);

  /* Shells with a volume (a face shared by two cubes is a flat shell of its own). */
  Vector<int> solid_shells;
  for (const int s : IndexRange(shell_count)) {
    Vector<float3> points;
    float3 normal(0.0f);
    float area = 0.0f;
    for (const int f : tris_of[s]) {
      const Face face = face_of(mesh, mesh.tris[f]);
      if (face.area > area) {
        area = face.area;
        normal = face.normal;
      }
    }
    float thickness = 0.0f;
    for (const int f : tris_of[s]) {
      for (int k = 0; k < 3; k++) {
        thickness = std::max(thickness,
                             std::abs(math::dot(mesh.positions[mesh.tris[f][k]] -
                                                    mesh.positions[mesh.tris[tris_of[s][0]][0]],
                                                normal)));
      }
    }
    if (thickness > FLAT_SHELL * float(grid.h)) {
      solid_shells.append(s);
    }
  }
  if (solid_shells.size() > MAX_BLOCK_SHELLS) {
    out.refusal = BlocksRefusal::TooManyShells;
    return out;
  }

  Array<Face> faces(mesh.tris.size());
  for (const int f : mesh.tris.index_range()) {
    faces[f] = face_of(mesh, mesh.tris[f]);
  }
  const Vector<float3> directions = box_directions(faces);
  Array<int> number(grid.size(), -1);
  const float h = float(grid.h);
  for (const int si : solid_shells.index_range()) {
    const float from = float(si) / float(solid_shells.size());
    const float to = float(si + 1) / float(solid_shells.size());
    if (!at(from)) {
      return out;
    }
    const int s = solid_shells[si];
    Vector<int3> tris;
    for (const int f : tris_of[s]) {
      tris.append(mesh.tris[f]);
    }
    Vector<int64_t> cells = inside_voxel_keys(
        {mesh.positions, tris}, grid.origin, grid.h, grid.dims);
    cells.remove_if([&](const int64_t c) { return c < 0 || c >= grid.size(); });
    if (cells.size() < 8) {
      continue;
    }
    const Solid solid = make_solid(grid, std::move(cells), number);
    const Vector<EdgeSample> samples = inward_edges(mesh, grid, tris_of[s], faces);
    Array<int> part;
    if (samples.size() > MAX_EDGE_SAMPLES ||
        !split_solid(grid, solid, samples, directions, grid_x0, number, part, progress, from, to))
    {
      out.refusal = BlocksRefusal::NotBoxy;
      return out;
    }
    if (!at(to)) {
      return out;
    }
    if (mirrored) {
      mirror_parts(grid, solid, number, part);
    }
    join_split_boxes(solid, directions, h, part);
    /* Every label keeps its largest face connected piece. */
    int labels = 0;
    for (const int p : part) {
      labels = std::max(labels, p + 1);
    }
    Vector<Vector<int>> members(labels);
    for (const int i : part.index_range()) {
      members[part[i]].append(i);
    }
    Array<int> piece(solid.cells.size(), -1);
    for (const int p : members.index_range()) {
      if (members[p].is_empty()) {
        continue;
      }
      const int count = label_pieces(
          grid, solid, members[p], piece, number, false, [&](const int i, const int d) {
            return part[solid.up[i][d]] == part[i];
          });
      Vector<int> size(count, 0);
      for (const int i : members[p]) {
        size[piece[i]]++;
      }
      const int largest = int(std::max_element(size.begin(), size.end()) - size.begin());
      members[p].remove_if([&](const int i) { return piece[i] != largest; });
    }
    Array<int> final_part(solid.cells.size(), -1);
    for (const int p : members.index_range()) {
      for (const int i : members[p]) {
        final_part[i] = p;
      }
    }
    for (const int p : members.index_range()) {
      if (members[p].size() < 8) {
        continue;
      }
      BlockPart block;
      for (const int i : members[p]) {
        block.cells.append(solid.cells[i]);
      }
      block.box = box_of(solid, members[p], directions, h, final_part, p);
      block.volume = float(members[p].size()) * h * h * h;
      block.shell = s;
      out.parts.append(std::move(block));
    }
    for (const int64_t c : solid.cells) {
      number[c] = -1;
    }
    out.shells++;
  }
  double volume = 0.0, filled = 0.0;
  for (const BlockPart &p : out.parts) {
    volume += double(p.volume);
    filled += double(p.volume) * double(p.volume) / std::max(double(p.box.volume()), 1e-30);
  }
  out.fill = volume > 0.0 ? float(filled / volume) : 0.0f;
  return out;
}

}  // namespace blender::ed::armature::from_mesh
