/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): #SurfaceBVH, the replacement of Python's `mathutils.bvhtree`
 * (`BVHTree.FromPolygons`, `find_nearest`, `ray_cast`, `overlap`) on plain triangle arrays.
 *
 * Why not #BVHTreeFromMesh: the steps of this tool run on plain arrays (world space, several
 * objects joined, optionally a subset of triangles per shell), not on a #Mesh.
 *
 * Limits: single precision like the rest of Blender's BVH code; the callbacks are the same
 * closest-point and ray-triangle tests that `BKE_bvhutils` uses for meshes.
 */

#include <algorithm>

#include "BLI_kdopbvh.hh"
#include "BLI_math_geom_c.hh"
#include "BLI_math_vector.hh"

#include "MEM_guardedalloc.h"

#include "from_mesh.hh"

namespace blender::ed::armature::from_mesh {

struct SurfaceBVH::Data {
  Span<float3> positions;
  Span<int3> tris;
};

static void nearest_callback(void *userdata,
                             const int index,
                             const float co[3],
                             BVHTreeNearest *nearest)
{
  const SurfaceBVH::Data &data = *static_cast<const SurfaceBVH::Data *>(userdata);
  const int3 &t = data.tris[index];
  const float3 &v0 = data.positions[t[0]];
  const float3 &v1 = data.positions[t[1]];
  const float3 &v2 = data.positions[t[2]];
  float3 closest;
  closest_on_tri_to_point_v3(closest, co, v0, v1, v2);
  const float dist_sq = math::distance_squared(float3(co), closest);
  if (dist_sq < nearest->dist_sq) {
    nearest->index = index;
    nearest->dist_sq = dist_sq;
    copy_v3_v3(nearest->co, closest);
  }
}

static void ray_callback(void *userdata,
                         const int index,
                         const BVHTreeRay *ray,
                         BVHTreeRayHit *hit)
{
  const SurfaceBVH::Data &data = *static_cast<const SurfaceBVH::Data *>(userdata);
  const int3 &t = data.tris[index];
  const float3 &v0 = data.positions[t[0]];
  const float3 &v1 = data.positions[t[1]];
  const float3 &v2 = data.positions[t[2]];
  float lambda;
  if (isect_ray_tri_v3(ray->origin, ray->direction, v0, v1, v2, &lambda, nullptr)) {
    if (lambda >= 0.0f && lambda < hit->dist) {
      hit->index = index;
      hit->dist = lambda;
      madd_v3_v3v3fl(hit->co, ray->origin, ray->direction, lambda);
      float3 n = math::cross(v1 - v0, v2 - v0);
      n = math::normalize(n);
      copy_v3_v3(hit->no, n);
    }
  }
}

SurfaceBVH::SurfaceBVH(const Span<float3> positions,
                       const Span<int3> tris,
                       const Span<int> tri_subset,
                       const float epsilon)
{
  data_ = new Data{positions, tris};
  const int count = tri_subset.is_empty() ? int(tris.size()) : int(tri_subset.size());
  tree_ = BLI_bvhtree_new(std::max(count, 1), epsilon, 4, 6);
  for (const int i : IndexRange(count)) {
    const int tri_index = tri_subset.is_empty() ? i : tri_subset[i];
    const int3 &t = tris[tri_index];
    const float3 co[3] = {positions[t[0]], positions[t[1]], positions[t[2]]};
    BLI_bvhtree_insert(tree_, tri_index, co[0], 3);
  }
  BLI_bvhtree_balance(tree_);
}

SurfaceBVH::~SurfaceBVH()
{
  BLI_bvhtree_free(tree_);
  delete data_;
}

SurfaceBVH::Nearest SurfaceBVH::nearest(const float3 &co, const float max_distance) const
{
  BVHTreeNearest nearest;
  nearest.index = -1;
  nearest.dist_sq = max_distance * max_distance;
  BLI_bvhtree_find_nearest(tree_, co, &nearest, nearest_callback, data_);
  Nearest result;
  if (nearest.index >= 0) {
    result.tri = nearest.index;
    result.distance = std::sqrt(nearest.dist_sq);
    result.point = float3(nearest.co);
  }
  return result;
}

SurfaceBVH::Hit SurfaceBVH::ray_cast(const float3 &origin,
                                     const float3 &direction,
                                     const float max_distance) const
{
  BVHTreeRayHit hit;
  hit.index = -1;
  hit.dist = max_distance;
  BLI_bvhtree_ray_cast(tree_, origin, direction, 0.0f, &hit, ray_callback, data_);
  Hit result;
  if (hit.index >= 0) {
    result.tri = hit.index;
    result.distance = hit.dist;
    result.point = float3(hit.co);
    result.normal = float3(hit.no);
  }
  return result;
}

bool SurfaceBVH::overlaps(const SurfaceBVH &other) const
{
  uint count = 0;
  BVHTreeOverlap *overlap = BLI_bvhtree_overlap(tree_, other.tree_, &count, nullptr, nullptr);
  if (overlap != nullptr) {
    MEM_delete(overlap);
  }
  return count > 0;
}

}  // namespace blender::ed::armature::from_mesh
