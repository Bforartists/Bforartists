/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373): the oriented box of a separate part.
 *
 * A bone of a part must follow the part's own centre line. The old rule took the line from the
 * contact point to the centre of the part, which runs along a diagonal of a box. Here the box is
 * fitted first: for a few candidate directions (the principal axes of the surface, weighted by
 * area, and the face direction that covers the most area) the points are projected on the plane
 * across the direction and the smallest rectangle around their convex hull is found (rotating
 * calipers: one side of the best rectangle lies along a hull edge). The frame with the smallest
 * volume wins. The principal axes alone fail for a cube (every direction is principal); the face
 * direction alone fails for a round part; together they give the edges of a turned box, the axis
 * of a cylinder and the axle of a disc.
 *
 * Invariants and limits:
 * - Deterministic: no threads, fixed order, no random sampling.
 * - A part with fewer than 4 distinct points gets the world axes.
 * - Hulls with more than #MAX_HULL points are thinned evenly; the box is then a hair larger.
 */

#include <algorithm>
#include <cmath>

#include "BLI_math_vector.hh"
#include "BLI_vector.hh"

#include "from_mesh_obb.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** Evenly thinned convex hulls bigger than this (a round part with many sides). */
constexpr int MAX_HULL = 3000;
/** Candidate frames: three principal axes and the main face direction. */
constexpr int CANDIDATES = 4;
/** A face belongs to the main face direction within about 8 degrees. */
constexpr float FACE_COS = 0.99f;
/** The most faces tried as the main direction (the biggest ones). */
constexpr int FACE_TRIES = 64;
/**
 * A disc: its shortest side is at most #DISC_FLAT of the next side, or its two longer sides are
 * alike (#DISC_EVEN: a short cylinder, whose box can turn freely around the axle), and the outline
 * around the axle is round: the farthest surface point in every angle bin reaches at least
 * #DISC_ROUND of the farthest of all (an octagon 0.92, a square 0.71, which is not round).
 */
constexpr float DISC_FLAT = 0.8f;
constexpr float DISC_EVEN = 0.9f;
constexpr float DISC_ROUND = 0.85f;
constexpr int DISC_BINS = 32;
/** Bins without a surface point at all allowed (a very low-poly outline). */
constexpr int DISC_EMPTY_MAX = 8;
/** Points along every triangle edge that are measured for the outline (the corners too). */
constexpr int EDGE_STEPS = 4;
constexpr int MAX_DISC_EDGES = 30000;

struct Eigen3 {
  double value[3];
  double3 vector[3];
};

/** Eigen decomposition of a symmetric 3x3 matrix (cyclic Jacobi), values descending. */
static Eigen3 eigen_symmetric(double m[3][3])
{
  double v[3][3] = {{1, 0, 0}, {0, 1, 0}, {0, 0, 1}};
  for (int sweep = 0; sweep < 32; sweep++) {
    const double off = std::abs(m[0][1]) + std::abs(m[0][2]) + std::abs(m[1][2]);
    if (off < 1e-300) {
      break;
    }
    for (int p = 0; p < 2; p++) {
      for (int q = p + 1; q < 3; q++) {
        if (std::abs(m[p][q]) < 1e-300) {
          continue;
        }
        const double theta = (m[q][q] - m[p][p]) / (2.0 * m[p][q]);
        const double t = (theta >= 0 ? 1.0 : -1.0) /
                         (std::abs(theta) + std::sqrt(theta * theta + 1));
        const double c = 1.0 / std::sqrt(t * t + 1), s = t * c;
        for (int k = 0; k < 3; k++) {
          const double kp = m[k][p], kq = m[k][q];
          m[k][p] = c * kp - s * kq;
          m[k][q] = s * kp + c * kq;
        }
        for (int k = 0; k < 3; k++) {
          const double pk = m[p][k], qk = m[q][k];
          m[p][k] = c * pk - s * qk;
          m[q][k] = s * pk + c * qk;
        }
        for (int k = 0; k < 3; k++) {
          const double kp = v[k][p], kq = v[k][q];
          v[k][p] = c * kp - s * kq;
          v[k][q] = s * kp + c * kq;
        }
      }
    }
  }
  int order[3] = {0, 1, 2};
  std::stable_sort(order, order + 3, [&](const int a, const int b) { return m[a][a] > m[b][b]; });
  Eigen3 out;
  for (int i = 0; i < 3; i++) {
    out.value[i] = m[order[i]][order[i]];
    out.vector[i] = double3(v[0][order[i]], v[1][order[i]], v[2][order[i]]);
  }
  return out;
}

/** A unit vector perpendicular to \a n. */
static float3 any_perpendicular(const float3 &n)
{
  const float3 helper = std::abs(n.x) < 0.7f ? float3(1, 0, 0) : float3(0, 1, 0);
  return math::normalize(math::cross(n, helper));
}

/** Convex hull of 2D points (monotone chain), counter-clockwise, without the closing point. */
static Vector<float2> convex_hull(Vector<float2> pts)
{
  std::sort(pts.begin(), pts.end(), [](const float2 &a, const float2 &b) {
    return a.x < b.x || (a.x == b.x && a.y < b.y);
  });
  pts.resize(std::unique(pts.begin(), pts.end()) - pts.begin());
  if (pts.size() < 3) {
    return pts;
  }
  auto cross = [](const float2 &o, const float2 &a, const float2 &b) {
    return (a.x - o.x) * (b.y - o.y) - (a.y - o.y) * (b.x - o.x);
  };
  Vector<float2> hull;
  for (int pass = 0; pass < 2; pass++) {
    const int start = hull.size();
    for (int i = 0; i < pts.size(); i++) {
      const float2 &p = pts[pass == 0 ? i : pts.size() - 1 - i];
      while (hull.size() >= start + 2 && cross(hull[hull.size() - 2], hull.last(), p) <= 0.0f) {
        hull.remove_last();
      }
      hull.append(p);
    }
    hull.remove_last();
  }
  return hull;
}

struct Rectangle {
  float area = 0.0f;
  /** Unit direction of one side and the extents along it and across it. */
  float2 dir = float2(1, 0);
  float2 lo = float2(0), hi = float2(0);
};

/** The smallest rectangle around a convex hull: one of its sides lies along a hull edge. */
static Rectangle smallest_rectangle(const Vector<float2> &hull_in)
{
  Vector<float2> hull = hull_in;
  if (hull.size() > MAX_HULL) {
    Vector<float2> thin;
    for (int i = 0; i < MAX_HULL; i++) {
      thin.append(hull[int64_t(i) * hull.size() / MAX_HULL]);
    }
    hull = std::move(thin);
  }
  Rectangle best;
  best.area = std::numeric_limits<float>::max();
  const int n = hull.size();
  for (int i = 0; i < n; i++) {
    float2 d = hull[(i + 1) % n] - hull[i];
    const float len = math::length(d);
    if (len < 1e-12f) {
      continue;
    }
    d /= len;
    const float2 perp(-d.y, d.x);
    float2 lo(std::numeric_limits<float>::max()), hi(std::numeric_limits<float>::lowest());
    for (const float2 &p : hull) {
      const float a = math::dot(p, d), b = math::dot(p, perp);
      lo = float2(std::min(lo.x, a), std::min(lo.y, b));
      hi = float2(std::max(hi.x, a), std::max(hi.y, b));
    }
    const float area = (hi.x - lo.x) * (hi.y - lo.y);
    if (area < best.area) {
      best.area = area;
      best.dir = d;
      best.lo = lo;
      best.hi = hi;
    }
  }
  if (best.area == std::numeric_limits<float>::max()) {
    best = Rectangle();
    for (const float2 &p : hull) {
      best.lo = math::min(best.lo, p);
      best.hi = math::max(best.hi, p);
    }
    best.area = (best.hi.x - best.lo.x) * (best.hi.y - best.lo.y);
  }
  return best;
}

/** The box with its side along \a spin: the smallest rectangle across it. */
static OrientedBox box_around(Span<float3> points, const float3 &spin)
{
  const float3 u = any_perpendicular(spin);
  const float3 w = math::cross(spin, u);
  Vector<float2> flat;
  flat.reserve(points.size());
  float s_lo = std::numeric_limits<float>::max(), s_hi = std::numeric_limits<float>::lowest();
  for (const float3 &p : points) {
    flat.append(float2(math::dot(p, u), math::dot(p, w)));
    const float s = math::dot(p, spin);
    s_lo = std::min(s_lo, s);
    s_hi = std::max(s_hi, s);
  }
  const Rectangle rect = smallest_rectangle(convex_hull(std::move(flat)));
  const float3 a = u * rect.dir.x + w * rect.dir.y;
  const float3 b = u * -rect.dir.y + w * rect.dir.x;
  OrientedBox box;
  box.axis[0] = a;
  box.axis[1] = b;
  box.axis[2] = spin;
  box.extent = float3(rect.hi.x - rect.lo.x, rect.hi.y - rect.lo.y, s_hi - s_lo);
  box.centre = a * (0.5f * (rect.lo.x + rect.hi.x)) + b * (0.5f * (rect.lo.y + rect.hi.y)) +
               spin * (0.5f * (s_lo + s_hi));
  return box;
}

/** Longest side first (a stable sort: equal sides keep their order). */
static void sort_by_extent(OrientedBox &box)
{
  int order[3] = {0, 1, 2};
  std::stable_sort(
      order, order + 3, [&](const int a, const int b) { return box.extent[a] > box.extent[b]; });
  float3 axes[3] = {box.axis[order[0]], box.axis[order[1]], box.axis[order[2]]};
  const float3 extents(box.extent[order[0]], box.extent[order[1]], box.extent[order[2]]);
  for (int i = 0; i < 3; i++) {
    box.axis[i] = axes[i];
  }
  box.extent = extents;
}

/** The face direction that covers the most area (a cluster of about 8 degrees). */
static float3 main_face_direction(const TriMeshRef &mesh, Span<int> tri_ids)
{
  struct Face {
    float3 normal;
    float area;
  };
  Vector<Face> faces;
  for (const int f : tri_ids) {
    const int3 &t = mesh.tris[f];
    const float3 c = math::cross(mesh.positions[t[1]] - mesh.positions[t[0]],
                                 mesh.positions[t[2]] - mesh.positions[t[0]]);
    const float len = math::length(c);
    if (len > 0.0f) {
      faces.append({c / len, 0.5f * len});
    }
  }
  if (faces.is_empty()) {
    return float3(0, 0, 1);
  }
  Vector<int> big(faces.size());
  for (const int i : big.index_range()) {
    big[i] = i;
  }
  std::stable_sort(big.begin(), big.end(), [&](const int a, const int b) {
    return faces[a].area > faces[b].area;
  });
  big.resize(std::min<int64_t>(big.size(), FACE_TRIES));
  float best_area = -1.0f;
  float3 best = faces[big[0]].normal;
  for (const int i : big) {
    float3 sum(0.0f);
    float area = 0.0f;
    for (const Face &f : faces) {
      const float d = math::dot(f.normal, faces[i].normal);
      if (std::abs(d) >= FACE_COS) {
        sum += f.normal * (d < 0.0f ? -f.area : f.area);
        area += f.area;
      }
    }
    if (area > best_area) {
      best_area = area;
      best = math::length_squared(sum) > 0.0f ? math::normalize(sum) : faces[i].normal;
    }
  }
  return best;
}

/** Is the outline around the shortest axis a circle (see #DISC_ROUND)? */
static bool round_around_axle(const TriMeshRef &mesh, Span<int> tri_ids, const OrientedBox &box)
{
  const float3 &u = box.axis[0];
  const float3 &w = box.axis[1];
  float reach[DISC_BINS];
  std::fill_n(reach, DISC_BINS, 0.0f);
  const int stride = std::max<int>(1, tri_ids.size() * 3 / MAX_DISC_EDGES);
  auto measure = [&](const float3 &p) {
    const float3 q = p - box.centre;
    const float x = math::dot(q, u), y = math::dot(q, w);
    const float r = std::sqrt(x * x + y * y);
    const float angle = std::atan2(y, x) + float(M_PI);
    const int bin = std::min(DISC_BINS - 1, int(angle / (2.0f * float(M_PI)) * DISC_BINS));
    reach[bin] = std::max(reach[bin], r);
  };
  int counter = 0;
  for (const int f : tri_ids) {
    const int3 &t = mesh.tris[f];
    for (int k = 0; k < 3; k++, counter++) {
      if (counter % stride != 0) {
        continue;
      }
      const float3 &a = mesh.positions[t[k]];
      const float3 &b = mesh.positions[t[(k + 1) % 3]];
      for (int s = 0; s < EDGE_STEPS; s++) {
        measure(math::interpolate(a, b, float(s) / float(EDGE_STEPS)));
      }
    }
  }
  float biggest = 0.0f, smallest = std::numeric_limits<float>::max();
  int empty = 0;
  for (const float r : reach) {
    if (r <= 0.0f) {
      empty++;
      continue;
    }
    biggest = std::max(biggest, r);
    smallest = std::min(smallest, r);
  }
  return biggest > 0.0f && empty <= DISC_EMPTY_MAX && smallest >= DISC_ROUND * biggest;
}

}  // namespace

OrientedBox box_around_points(Span<float3> points, const float3 &spin)
{
  return box_around(points, spin);
}

OrientedBox fit_oriented_box(const TriMeshRef &mesh, Span<int> tri_ids)
{
  /* The points of the part (each vertex once) and the surface moments, weighted by area. */
  Vector<int> verts;
  for (const int f : tri_ids) {
    for (int k = 0; k < 3; k++) {
      verts.append(mesh.tris[f][k]);
    }
  }
  std::sort(verts.begin(), verts.end());
  verts.resize(std::unique(verts.begin(), verts.end()) - verts.begin());
  OrientedBox world_box;
  if (verts.size() < 4) {
    return world_box;
  }
  Vector<float3> points;
  for (const int v : verts) {
    points.append(mesh.positions[v]);
  }
  /* Centre the points first: the moments of a small part far from the origin lose precision. */
  double3 mean(0.0);
  for (const float3 &p : points) {
    mean += double3(p);
  }
  mean /= double(points.size());
  const float3 shift(mean);
  for (float3 &p : points) {
    p -= shift;
  }
  double m[3][3] = {};
  double area_sum = 0.0;
  double3 area_centre(0.0);
  for (const int f : tri_ids) {
    const int3 &t = mesh.tris[f];
    const double3 a = double3(mesh.positions[t[0]] - shift);
    const double3 b = double3(mesh.positions[t[1]] - shift);
    const double3 c = double3(mesh.positions[t[2]] - shift);
    const double area = 0.5 * math::length(math::cross(b - a, c - a));
    if (area <= 0.0) {
      continue;
    }
    area_sum += area;
    area_centre += area * (a + b + c) / 3.0;
    const double3 s = a + b + c;
    for (int i = 0; i < 3; i++) {
      for (int j = 0; j < 3; j++) {
        m[i][j] += area / 12.0 * (a[i] * a[j] + b[i] * b[j] + c[i] * c[j] + s[i] * s[j]);
      }
    }
  }
  if (!(area_sum > 0.0)) {
    return world_box;
  }
  area_centre /= area_sum;
  for (int i = 0; i < 3; i++) {
    for (int j = 0; j < 3; j++) {
      m[i][j] = m[i][j] / area_sum - area_centre[i] * area_centre[j];
    }
  }
  const Eigen3 eigen = eigen_symmetric(m);
  float3 spins[CANDIDATES];
  for (int i = 0; i < 3; i++) {
    spins[i] = math::normalize(float3(eigen.vector[i]));
  }
  /* Directions do not depend on the shift, so the face direction reads the original positions. */
  spins[3] = main_face_direction(mesh, tri_ids);

  OrientedBox best;
  float best_volume = std::numeric_limits<float>::max();
  for (const float3 &spin : spins) {
    OrientedBox box = box_around(points, spin);
    const float volume = box.volume();
    if (volume < best_volume * (1.0f - 1e-4f)) {
      best_volume = volume;
      best = box;
    }
  }
  best.centre += shift;
  sort_by_extent(best);
  /* BFA - review 14: a short cylinder (a lamp shade) is a disc too; without it its bone lay on a
   * diameter, which turned with the object. */
  const bool round = (best.extent.z <= DISC_FLAT * best.extent.y ||
                      best.extent.y >= DISC_EVEN * best.extent.x) &&
                     round_around_axle(mesh, tri_ids, best);
  best.ball = round && best.extent.z >= DISC_EVEN * best.extent.x;
  best.disc = round && !best.ball;
  return best;
}

}  // namespace blender::ed::armature::from_mesh
