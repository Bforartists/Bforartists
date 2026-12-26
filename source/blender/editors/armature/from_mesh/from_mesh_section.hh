/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh, shoulders (#7373): the closed outlines where a plane cuts a mesh.
 * Plain data in and out, like every other file of this folder.
 */

#pragma once

#include <optional>

#include "BLI_math_vector_types.hh"
#include "BLI_span.hh"
#include "BLI_vector.hh"

namespace blender::ed::armature::from_mesh {

/** One outline of a cross section. */
struct SectionLoop {
  float area = 0.0f;
  float3 centroid = float3(0.0f);
  /** The corners in the two axes of the cutting plane, relative to the plane point. */
  Vector<float2> corners;
};

/** A cross section of a mesh: the plane and its outlines. */
struct Section {
  float3 point = float3(0.0f);
  float3 axis_u = float3(1.0f, 0.0f, 0.0f);
  float3 axis_v = float3(0.0f, 1.0f, 0.0f);
  Vector<SectionLoop> loops;

  /** Whether `p` (on the plane) lies inside the outline `loop` (ray parity in the plane). */
  bool contains(const SectionLoop &loop, const float3 &p) const;
  /**
   * The outline that holds `p`: the largest when outlines are nested (a sleeve around an arm),
   * else the one whose centroid is nearest to `prefer`. Empty when the plane cuts nothing.
   */
  std::optional<int> loop_at(const float3 &p, const float3 &prefer) const;
};

/** Cut the triangles with the plane through `point` with the unit normal `normal`. */
Section section_mesh(Span<float3> positions,
                     Span<int3> tris,
                     const float3 &point,
                     const float3 &normal);

}  // namespace blender::ed::armature::from_mesh
