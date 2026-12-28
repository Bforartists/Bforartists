/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373): the empty space test, see from_mesh_air.hh.
 */

#include <algorithm>
#include <cmath>

#include "BLI_math_vector.hh"

#include "from_mesh_air.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** A point this near the surface is not in the air (thin sheets have no inside), of the size. */
constexpr float AIR_ON_SURFACE = 0.006f;
/** Hits of a ray that are counted. */
constexpr int AIR_MAX_HITS = 24;
/** Distance between the samples of a segment, of the size, and the most samples. */
constexpr float AIR_SAMPLE_SHARE = 0.005f;
constexpr int AIR_SAMPLES_MIN = 12, AIR_SAMPLES_MAX = 64;

}  // namespace

AirTest::AirTest(const Span<float3> positions,
                 const Span<int3> tris,
                 const SurfaceBVH &bvh,
                 const float diagonal)
    : positions_(positions), tris_(tris), bvh_(bvh), diagonal_(diagonal)
{
}

bool AirTest::in_air(const float3 &p) const
{
  const SurfaceBVH::Nearest near = bvh_.nearest(p);
  if (near.tri < 0 || near.distance <= AIR_ON_SURFACE * diagonal_) {
    return false;
  }
  /* Behind the face nearest to the point: inside, the cheap answer for almost every point of a
   * center line. */
  const int3 &face = tris_[near.tri];
  const float3 face_normal = math::cross(positions_[face[1]] - positions_[face[0]],
                                         positions_[face[2]] - positions_[face[0]]);
  if (math::dot(p - near.point, face_normal) < 0.0f) {
    return false;
  }
  /* In front of it: outside this part, but maybe inside another one that grows into it. The
   * crossings of a ray out of the surface and into it tell: they cancel for a point outside, and
   * counting with their sign (not the parity) keeps a point inside two overlapping parts inside.
   * Two of three skewed directions, a ray through a hole or an edge does not decide. */
  const float3 directions[3] = {float3(0.577f, 0.369f, 0.731f),
                                float3(-0.411f, 0.835f, -0.364f),
                                float3(0.152f, -0.489f, 0.859f)};
  int votes = 0;
  for (const float3 &d : directions) {
    const float3 direction = math::normalize(d);
    float3 origin = p;
    int sum = 0;
    for (int i = 0; i < AIR_MAX_HITS; i++) {
      const SurfaceBVH::Hit hit = bvh_.ray_cast(origin, direction);
      if (hit.tri < 0) {
        break;
      }
      const int3 &t = tris_[hit.tri];
      const float3 normal = math::cross(positions_[t[1]] - positions_[t[0]],
                                        positions_[t[2]] - positions_[t[0]]);
      sum += math::dot(normal, direction) > 0.0f ? 1 : -1;
      origin = hit.point + direction * (1e-5f * diagonal_);
    }
    votes += sum != 0;
  }
  if (votes >= 2) {
    return false;
  }
  int walls = 0;
  for (const int axis : IndexRange(6)) {
    float3 direction(0.0f);
    direction[axis / 2] = axis % 2 ? -1.0f : 1.0f;
    walls += bvh_.ray_cast(p, direction).tri >= 0;
  }
  return walls < 5;
}

float AirTest::length(const float3 &a, const float3 &b) const
{
  const float total = math::distance(a, b);
  if (!(total > AIR_MIN_SHARE * diagonal_)) {
    return 0.0f;
  }
  const int samples = int(std::min(
      float(AIR_SAMPLES_MAX),
      std::max(float(AIR_SAMPLES_MIN), std::ceil(total / (AIR_SAMPLE_SHARE * diagonal_)))));
  int run = 0, longest = 0;
  for (const int i : IndexRange(samples)) {
    run = this->in_air(math::interpolate(a, b, (float(i) + 0.5f) / float(samples))) ? run + 1 : 0;
    longest = std::max(longest, run);
  }
  const float air = total * float(longest) / float(samples);
  return air > AIR_MIN_SHARE * diagonal_ ? air : 0.0f;
}

}  // namespace blender::ed::armature::from_mesh
