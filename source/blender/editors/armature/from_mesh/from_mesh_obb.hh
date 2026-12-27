/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373): the oriented box of one separate part, so that the bone of a
 * part lies on the part's own centre line and not on a diagonal of its axis-aligned box.
 */

#pragma once

#include "BLI_math_vector_types.hh"
#include "BLI_span.hh"

#include "from_mesh.hh"

namespace blender::ed::armature::from_mesh {

/** The smallest box around a part that is not tied to the world axes. */
struct OrientedBox {
  float3 centre = float3(0.0f);
  /** Unit axes, longest side first. */
  float3 axis[3] = {float3(1, 0, 0), float3(0, 1, 0), float3(0, 0, 1)};
  /** Full side lengths along the axes, longest first. */
  float3 extent = float3(0.0f);
  /**
   * A round flat part (wheel, disc, gear, knob, round table top): the shortest side is the axle,
   * the outline around it is a circle.
   */
  bool disc = false;
  /**
   * BFA - review 14: a round part whose three sides are alike (a ball, the parts of a snowman): no
   * side is its own axis, so the box axes turn with float noise.
   */
  bool ball = false;
  /** BFA - diagonal bones (#7381): the principal axes of the surface, filled by #fit_oriented_box.
   * The normal of a mirror plane is always one of them, whichever way the shape was turned. */
  float3 principal[3] = {float3(0.0f), float3(0.0f), float3(0.0f)};

  float volume() const
  {
    return extent.x * extent.y * extent.z;
  }
};

/**
 * Fit the box of the part made of the triangles \a tri_ids of \a mesh. The axes come from the
 * geometry: the box with the smallest volume among the frames built on the principal axes of the
 * surface and on the face direction that covers most area, so a box (also a turned one) gets the
 * directions of its own edges, a cylinder its axis, never a diagonal.
 */
OrientedBox fit_oriented_box(const TriMeshRef &mesh, Span<int> tri_ids);

/**
 * BFA - Blocks shape (#7373): the smallest box around \a points with one side along the unit
 * vector \a spin (the axes are not sorted by length).
 */
OrientedBox box_around_points(Span<float3> points, const float3 &spin);

/** Longest side first (a stable sort: equal sides keep their order). */
void sort_by_extent(OrientedBox &box);

/* BFA - shared with Armature from Selection (#7381). */

struct BoneFit {
  float3 head;
  float3 tail;
  float3 roll;
};

/**
 * Where the bone of a part lies in its box (see from_mesh_pieces.cc for the rules). \a away points
 * from the parent to the part, \a has_parent is false for a part nothing carries.
 */
BoneFit fit_piece_bone(const OrientedBox &box, const float3 &away, bool has_parent);

}  // namespace blender::ed::armature::from_mesh
