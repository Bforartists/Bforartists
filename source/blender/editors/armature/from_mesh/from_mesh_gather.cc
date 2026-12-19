/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): the first step, from the selected objects to plain arrays.
 */

#include <cmath>

#include "BLI_math_matrix.hh"
#include "BLI_math_vector.hh"

#include "DNA_mesh_types.h"
#include "DNA_object_types.h"

#include "BKE_mesh.hh"
#include "BKE_object.hh"

#include "DEG_depsgraph_query.hh"

#include "from_mesh.hh"

namespace blender::ed::armature::from_mesh {

/**
 * Smallest share of the horizontal spread (difference of the two principal values over their sum)
 * for which the shape has a long axis at all. Below it the shape is round seen from above, the
 * axis would follow noise, and the frame keeps the world axes instead.
 */
constexpr double FRAME_MIN_ANISOTROPY = 0.05;

float3 AnalysisFrame::point_to_frame(const float3 &world) const
{
  const double x = double(world.x) - centre.x, y = double(world.y) - centre.y;
  const double z = double(world.z) - centre.z;
  return float3(float((cos_a * x + sin_a * y) / scale),
                float((-sin_a * x + cos_a * y) / scale),
                float(z / scale));
}

float3 AnalysisFrame::point_to_world(const float3 &frame) const
{
  const double x = double(frame.x) * scale, y = double(frame.y) * scale;
  return float3(float(centre.x + cos_a * x - sin_a * y),
                float(centre.y + sin_a * x + cos_a * y),
                float(centre.z + double(frame.z) * scale));
}

float3 AnalysisFrame::dir_to_frame(const float3 &world) const
{
  return float3(float(cos_a * world.x + sin_a * world.y),
                float(-sin_a * world.x + cos_a * world.y),
                world.z);
}

float3 AnalysisFrame::dir_to_world(const float3 &frame) const
{
  return float3(
      float(cos_a * frame.x - sin_a * frame.y), float(sin_a * frame.x + cos_a * frame.y), frame.z);
}

/**
 * Angle of the long horizontal axis of the surface: area weighted second moments of the triangle
 * centroids (the surface, not the vertices, so the tessellation does not matter much). The axis
 * points to the side where the surface is skewed to (third moment along it). A shape that is
 * mirror symmetric about the plane across its long axis has no skew: the direction then stays as
 * the principal axis came out (a half turn the rig does not depend on).
 */
static void long_axis(const Span<double3> pos, const Span<int3> tris, double &cos_a, double &sin_a)
{
  cos_a = 1.0;
  sin_a = 0.0;
  double w = 0, sx = 0, sy = 0;
  auto centroid_area = [&](const int3 &t, double3 &c) {
    const double3 &a = pos[t[0]], &b = pos[t[1]], &d = pos[t[2]];
    c = (a + b + d) / 3.0;
    return 0.5 * math::length(math::cross(b - a, d - a));
  };
  for (const int3 &t : tris) {
    double3 c;
    const double area = centroid_area(t, c);
    w += area;
    sx += area * c.x;
    sy += area * c.y;
  }
  if (w <= 0.0) {
    return;
  }
  sx /= w;
  sy /= w;
  double xx = 0, xy = 0, yy = 0;
  for (const int3 &t : tris) {
    double3 c;
    const double area = centroid_area(t, c);
    const double dx = c.x - sx, dy = c.y - sy;
    xx += area * dx * dx;
    xy += area * dx * dy;
    yy += area * dy * dy;
  }
  if (xx + yy <= 0.0 || std::abs(xx - yy) + 2.0 * std::abs(xy) <= 0.0) {
    return;
  }
  const double spread = std::sqrt((xx - yy) * (xx - yy) + 4.0 * xy * xy);
  if (spread < FRAME_MIN_ANISOTROPY * (xx + yy)) {
    return;
  }
  const double angle = 0.5 * std::atan2(2.0 * xy, xx - yy);
  double ca = std::cos(angle), sa = std::sin(angle);
  double skew = 0;
  for (const int3 &t : tris) {
    double3 c;
    const double area = centroid_area(t, c);
    const double u = ca * (c.x - sx) + sa * (c.y - sy);
    skew += area * u * u * u;
  }
  if (skew < 0.0) {
    ca = -ca;
    sa = -sa;
  }
  cos_a = ca;
  sin_a = sa;
}

GatheredMesh gather_meshes(const Depsgraph &depsgraph,
                           const Span<Object *> objects,
                           const bool use_frame)
{
  GatheredMesh result;
  Vector<double3> world;
  for (const Object *ob : objects) {
    const int offset = world.size();
    result.object_offsets.append(offset);

    const Object *ob_eval = DEG_get_evaluated(&depsgraph, ob);
    const Mesh *mesh = BKE_object_get_evaluated_mesh(ob_eval);
    if (mesh == nullptr) {
      continue;
    }
    const float4x4 &object_to_world = ob_eval->object_to_world();
    /* In double: the matrix has float entries, the product and the sums keep full precision. */
    double m[4][3];
    for (int c = 0; c < 4; c++) {
      for (int r = 0; r < 3; r++) {
        m[c][r] = double(object_to_world[c][r]);
      }
    }
    for (const float3 &p : mesh->vert_positions()) {
      double3 q;
      for (int r = 0; r < 3; r++) {
        q[r] = m[0][r] * double(p.x) + m[1][r] * double(p.y) + m[2][r] * double(p.z) + m[3][r];
      }
      world.append(q);
    }
    /* A mirrored object (negative scale) would turn its triangles inside out. The centre line
     * search shoots rays to the inside, so the winding has to stay correct. */
    const bool flip = math::is_negative(object_to_world);
    const Span<int> corner_verts = mesh->corner_verts();
    for (const int3 &tri : mesh->corner_tris()) {
      int3 verts(corner_verts[tri[0]], corner_verts[tri[1]], corner_verts[tri[2]]);
      if (flip) {
        std::swap(verts[1], verts[2]);
      }
      result.tris.append(verts + int3(offset));
    }
  }
  result.object_offsets.append(world.size());

  AnalysisFrame &frame = result.frame;
  if (use_frame && !world.is_empty()) {
    double3 lo = world[0], hi = world[0];
    for (const double3 &p : world) {
      lo = math::min(lo, p);
      hi = math::max(hi, p);
    }
    frame.centre = 0.5 * (lo + hi);
    frame.scale = std::max(math::length(hi - lo), 1e-30);
    long_axis(world, result.tris, frame.cos_a, frame.sin_a);
  }
  result.positions.reserve(world.size());
  for (const double3 &p : world) {
    const double x = p.x - frame.centre.x, y = p.y - frame.centre.y;
    result.positions.append(float3(float((frame.cos_a * x + frame.sin_a * y) / frame.scale),
                                   float((-frame.sin_a * x + frame.cos_a * y) / frame.scale),
                                   float((p.z - frame.centre.z) / frame.scale)));
  }
  return result;
}

}  // namespace blender::ed::armature::from_mesh
