/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373), models made of many objects: do separate meshes form one
 * figure (a trunk with limbs), told from their shapes alone. See `from_mesh_figure.cc`. No scene
 * access, no names.
 */

#pragma once

#include <memory>

#include "BLI_bounds_types.hh"
#include "BLI_span.hh"
#include "BLI_vector.hh"

#include "from_mesh.hh"
#include "from_mesh_follow.hh"
#include "from_mesh_rig.hh"

namespace blender::ed::armature::from_mesh {

/** One mesh with what is measured of it. Lengths are shares of the size of all of them. */
struct PartSurface {
  /** No inline buffer: `bvh` points into them, also after a move. */
  Vector<float3, 0> points;
  Vector<int3, 0> tris;
  Bounds<float3> box = {float3(0.0f), float3(0.0f)};
  /** The largest distance between two of its points, about. */
  float size = 0.0f;
  float area = 0.0f;
  /** Middle and principal axes of the surface, the longest axis last. */
  float3 centre = float3(0.0f);
  float3 axes[3] = {float3(1, 0, 0), float3(0, 1, 0), float3(0, 0, 1)};
  /** Its smallest depth along one of the axes, as a share of its size. */
  float thinness = 0.0f;
  /** Points spread evenly over the surface, with the normals there. */
  Vector<float3> samples, normals;
  /** Null when there is no surface. */
  std::unique_ptr<SurfaceBVH> bvh;
};

/** Measure \a shapes. The order and the turn of the scene change nothing but rounding. */
Vector<PartSurface> measure_parts(Span<const FollowShape *> shapes);

/** Are the two surfaces at most \a gap apart? */
bool parts_touch(const PartSurface &a, const PartSurface &b, float gap);

/** The share of the surface of \a a that lies on \a b as a garment, a cap or a pad does. */
float worn_share(const PartSurface &a, const PartSurface &b);

/** The largest distance between two of the \a parts, about. */
float size_of_parts(Span<PartSurface> parts, Span<int> members);

struct Figure {
  /** Empty when there is none. */
  Vector<int> members;
  /** The members hang together as a figure does, but on wheels or on a flat plate: a vehicle, a
   * table, a chair. */
  bool made_thing = false;
};

/** The clearest figure among \a candidates (indices into \a parts). */
Figure find_figure(Span<PartSurface> parts, Span<int> candidates);

}  // namespace blender::ed::armature::from_mesh
