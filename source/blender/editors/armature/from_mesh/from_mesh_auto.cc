/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373): the measures the Shape option Auto decides with (the rules are
 * in from_mesh_pipeline.cc). They were fitted on 195 test meshes, the thresholds there belong to
 * exactly these definitions: a change here needs the thresholds checked again.
 *
 * All three are ratios, so moving, turning or scaling the object does not change them.
 */

#include <algorithm>
#include <cmath>
#include <limits>

#include "BLI_disjoint_set.hh"
#include "BLI_map.hh"
#include "BLI_math_vector.hh"

#include "from_mesh_rig.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** Vertices closer than this (share of the box diagonal) are one. */
constexpr float WELD = 2e-4f;
/** Faces that meet at less than this are one flat surface, not an edge of the shape (degrees). */
constexpr float BEND_MIN_DEG = 2.0f;
/** An edge is square when its faces meet at 90 degrees, give or take this. */
constexpr float SQUARE_FROM_DEG = 75.0f, SQUARE_TO_DEG = 105.0f;
/** A large shell has more than this share of the area of the largest one. */
constexpr float LARGE_SHELL_SHARE = 0.05f;
/** Cells along the longest side of the grid the thickness is measured on. */
constexpr int THICKNESS_CELLS = 72;

/**
 * Squared distance transform of one line (Felzenszwalb and Huttenlocher): `d[i]` becomes the
 * smallest `(i - j)^2 + d[j]`.
 */
static void distance_line(Vector<double> &f,
                          Vector<double> &out,
                          Vector<int> &v,
                          Vector<double> &z)
{
  const int n = f.size();
  int k = 0;
  v[0] = 0;
  z[0] = -std::numeric_limits<double>::infinity();
  z[1] = std::numeric_limits<double>::infinity();
  for (int q = 1; q < n; q++) {
    double s;
    while (true) {
      const int p = v[k];
      s = ((f[q] + double(q) * q) - (f[p] + double(p) * p)) / (2.0 * (q - p));
      if (s > z[k]) {
        break;
      }
      k--;
    }
    k++;
    v[k] = q;
    z[k] = s;
    z[k + 1] = std::numeric_limits<double>::infinity();
  }
  k = 0;
  for (int q = 0; q < n; q++) {
    while (z[k + 1] < q) {
      k++;
    }
    const int p = v[k];
    out[q] = double(q - p) * (q - p) + f[p];
  }
}

/**
 * Radius of the largest ball inside the shape, as a share of the box diagonal. Inside is found by
 * counting the surfaces above and below a cell (overlapping shells add up); a column that does not
 * come out again (an open mesh) counts as empty.
 */
static float thickness_of(const Span<float3> positions,
                          const Span<int3> tris,
                          const float3 &lo,
                          const float3 &hi)
{
  const double h = double(math::reduce_max(hi - lo)) / THICKNESS_CELLS;
  const double diagonal = double(math::distance(lo, hi));
  if (!(h > 0.0) || !(diagonal > 0.0)) {
    return 0.0f;
  }
  /* One empty layer on every side on top of the two of the mesh box. */
  int3 dims;
  for (const int a : IndexRange(3)) {
    dims[a] = int(std::ceil(double(hi[a] - lo[a]) / h - 1e-6)) + 4;
  }
  /* Cell `i` has its middle at `lo + (i - 1.5) * h`. The columns are moved a little so that no ray
   * runs along an edge of a mesh that sits on round numbers. */
  const double x0 = lo.x - 1.5 * h + 1e-3 * h, y0 = lo.y - 1.5 * h + 1.7e-3 * h,
               z0 = lo.z - 1.5 * h;
  Vector<Vector<std::pair<double, int>>> columns(dims.x * dims.y);
  for (const int3 &t : tris) {
    const double3 a(positions[t.x]), b(positions[t.y]), c(positions[t.z]);
    const double area = (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
    if (area == 0.0) {
      continue;
    }
    /* Going up: in through a face that looks down, out through one that looks up. */
    const int sign = area < 0.0 ? 1 : -1;
    const int i_from = std::max(0, int(std::ceil((std::min({a.x, b.x, c.x}) - x0) / h)));
    const int i_to = std::min(dims.x - 1, int(std::floor((std::max({a.x, b.x, c.x}) - x0) / h)));
    const int j_from = std::max(0, int(std::ceil((std::min({a.y, b.y, c.y}) - y0) / h)));
    const int j_to = std::min(dims.y - 1, int(std::floor((std::max({a.y, b.y, c.y}) - y0) / h)));
    for (int i = i_from; i <= i_to; i++) {
      for (int j = j_from; j <= j_to; j++) {
        const double x = x0 + i * h, y = y0 + j * h;
        const double wb = ((x - a.x) * (c.y - a.y) - (y - a.y) * (c.x - a.x)) / area;
        const double wc = ((b.x - a.x) * (y - a.y) - (b.y - a.y) * (x - a.x)) / area;
        if (wb < 0.0 || wc < 0.0 || wb + wc > 1.0) {
          continue;
        }
        columns[i * dims.y + j].append({a.z + wb * (b.z - a.z) + wc * (c.z - a.z), sign});
      }
    }
  }
  const double far_away = 1e12;
  Vector<double> field(int64_t(dims.x) * dims.y * dims.z, 0.0);
  bool any = false;
  for (const int column : columns.index_range()) {
    Vector<std::pair<double, int>> &hits = columns[column];
    int sum = 0;
    for (const std::pair<double, int> &hit : hits) {
      sum += hit.second;
    }
    if (hits.is_empty() || sum != 0) {
      continue;
    }
    std::sort(hits.begin(), hits.end());
    int winding = 0, next = 0;
    for (int k = 0; k < dims.z; k++) {
      const double z = z0 + k * h;
      while (next < hits.size() && hits[next].first < z) {
        winding += hits[next++].second;
      }
      if (winding != 0) {
        field[int64_t(column) * dims.z + k] = far_away;
        any = true;
      }
    }
  }
  if (!any) {
    return 0.0f;
  }
  const int64_t stride[3] = {int64_t(dims.y) * dims.z, dims.z, 1};
  for (const int axis : {2, 1, 0}) {
    const int n = dims[axis], u = (axis + 1) % 3, w = (axis + 2) % 3;
    Vector<double> f(n), out(n), z(n + 1);
    Vector<int> v(n);
    for (int i = 0; i < dims[u]; i++) {
      for (int j = 0; j < dims[w]; j++) {
        const int64_t start = i * stride[u] + j * stride[w];
        for (int k = 0; k < n; k++) {
          f[k] = field[start + k * stride[axis]];
        }
        distance_line(f, out, v, z);
        for (int k = 0; k < n; k++) {
          field[start + k * stride[axis]] = out[k];
        }
      }
    }
  }
  return float(std::sqrt(*std::max_element(field.begin(), field.end())) * h / diagonal);
}

}  // namespace

ShapeMeasures measure_shape(const TriMeshRef &mesh)
{
  ShapeMeasures out;
  if (mesh.positions.is_empty() || mesh.tris.is_empty()) {
    return out;
  }
  float3 lo = mesh.positions[0], hi = mesh.positions[0];
  for (const float3 &p : mesh.positions) {
    lo = math::min(lo, p);
    hi = math::max(hi, p);
  }
  const float diagonal = math::distance(lo, hi);
  if (!(diagonal > 0.0f)) {
    return out;
  }
  /* Weld once more: the measures are those of the surface, not of how it is split. */
  Map<int3, int> places;
  Vector<int> welded(mesh.positions.size());
  Vector<float3> positions;
  for (const int i : mesh.positions.index_range()) {
    const float3 q = (mesh.positions[i] - lo) / (diagonal * WELD);
    const int3 key(int(std::lround(q.x)), int(std::lround(q.y)), int(std::lround(q.z)));
    welded[i] = places.lookup_or_add(key, int(positions.size()));
    if (welded[i] == positions.size()) {
      positions.append(mesh.positions[i]);
    }
    else {
      positions[welded[i]] = mesh.positions[i];
    }
  }
  Vector<int3> tris;
  for (const int3 &t : mesh.tris) {
    const int3 w(welded[t.x], welded[t.y], welded[t.z]);
    if (w.x != w.y && w.y != w.z && w.x != w.z) {
      tris.append(w);
    }
  }
  if (tris.is_empty()) {
    return out;
  }
  out.thickness = thickness_of(positions, tris, lo, hi);

  /* Shells and their areas. */
  DisjointSet<int> sets(positions.size());
  for (const int3 &t : tris) {
    sets.join(t.x, t.y);
    sets.join(t.x, t.z);
  }
  Map<int, double> areas;
  Vector<float3> normals(tris.size());
  struct Side {
    int a, b, face;
  };
  Vector<Side> sides;
  sides.reserve(tris.size() * 3);
  for (const int f : tris.index_range()) {
    const int3 &t = tris[f];
    const float3 n = math::cross(positions[t.y] - positions[t.x], positions[t.z] - positions[t.x]);
    const float length = math::length(n);
    normals[f] = length > 0.0f ? n / length : float3(0.0f);
    areas.lookup_or_add(sets.find_root(t.x), 0.0) += 0.5 * double(length);
    for (const int k : IndexRange(3)) {
      const int a = t[k], b = t[(k + 1) % 3];
      sides.append({std::min(a, b), std::max(a, b), f});
    }
  }
  double largest = 0.0;
  for (const double area : areas.values()) {
    largest = std::max(largest, area);
  }
  out.shells = int(areas.size());
  for (const double area : areas.values()) {
    out.large_shells += area > LARGE_SHELL_SHARE * largest;
  }

  /* Square edges: a share of the length of all edges that bend. */
  std::stable_sort(sides.begin(), sides.end(), [](const Side &x, const Side &y) {
    return x.a != y.a ? x.a < y.a : x.b < y.b;
  });
  double bent = 0.0, square = 0.0;
  for (const int i : IndexRange(sides.size() - 1)) {
    if (sides[i].a != sides[i + 1].a || sides[i].b != sides[i + 1].b) {
      continue;
    }
    const float cosine = math::clamp(
        math::dot(normals[sides[i].face], normals[sides[i + 1].face]), -1.0f, 1.0f);
    const float angle = std::acos(cosine) * float(180.0 / M_PI);
    if (angle <= BEND_MIN_DEG) {
      continue;
    }
    const double length = math::distance(positions[sides[i].a], positions[sides[i].b]);
    bent += length;
    if (angle > SQUARE_FROM_DEG && angle < SQUARE_TO_DEG) {
      square += length;
    }
  }
  out.square_edges = bent > 0.0 ? float(square / bent) : 0.0f;
  int edges = 0, open = 0;
  for (int64_t i = 0; i < sides.size();) {
    int64_t j = i + 1;
    while (j < sides.size() && sides[j].a == sides[i].a && sides[j].b == sides[i].b) {
      j++;
    }
    edges++;
    open += j - i == 1;
    i = j;
  }
  out.open_edges = edges > 0 ? float(open) / float(edges) : 0.0f;
  return out;
}

}  // namespace blender::ed::armature::from_mesh
