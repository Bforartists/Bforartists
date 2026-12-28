/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373): what "empty space" is. A link that runs from a hand to the hip
 * or from one loose part to another crosses the air beside the object, such a link is avoided when
 * there is another way (see #join_pieces).
 */

#pragma once

#include "BLI_math_vector_types.hh"
#include "BLI_span.hh"

#include "from_mesh.hh"

namespace blender::ed::armature::from_mesh {

/** A stretch of air longer than this share of the box diagonal counts: shorter ones are the gaps
 * between parts that touch and the hollows of a coarse surface. */
constexpr float AIR_MIN_SHARE = 0.018f;

/**
 * A point is in empty space when it is away from the surface, the surface does not wind around it
 * and it is not in a hollow of the object (a boot, a glove: surface on five of the six axis rays).
 */
class AirTest {
 public:
  AirTest(Span<float3> positions, Span<int3> tris, const SurfaceBVH &bvh, float diagonal);

  bool in_air(const float3 &p) const;
  /** Length of the longest stretch of the segment that is in empty space, 0 when it is not longer
   * than #AIR_MIN_SHARE. */
  float length(const float3 &a, const float3 &b) const;

 private:
  Span<float3> positions_;
  Span<int3> tris_;
  const SurfaceBVH &bvh_;
  float diagonal_;
};

}  // namespace blender::ed::armature::from_mesh
