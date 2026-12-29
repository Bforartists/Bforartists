/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373), few bones for props: the evidence that a mesh is a made thing
 * and not a body, and the small rig it gets with Shape Auto and Shape Prop. See
 * `from_mesh_prop.cc`.
 */

#pragma once

#include <optional>

#include "BLI_array.hh"

#include "from_mesh_rig.hh"

namespace blender::ed::armature::from_mesh {

/** A made thing and where its bones go (analysis frame, Z up). */
struct PropShape {
  /** The axis the thing turns about, unit. Of a thing that hangs it points to where it hangs. */
  float3 axis = float3(0.0f, 0.0f, 1.0f);
  /** A point of that axis: the middle of the surface. */
  float3 centre = float3(0.0f);
  /** Lowest and highest place along the axis, measured from `centre`. */
  float low = 0.0f, high = 0.0f;
  /** Largest distance of the surface from the axis. */
  float radius = 0.0f;
  /** A wheel, else a thing that hangs from something thin (a chandelier on its chain or rod). */
  bool wheel = false;
  /** Where that thin part ends and the body is hinged, along the axis. Not for a wheel. */
  float neck = 0.0f;
  /** Vertices below that joint: the shells that belong to the body, whole. All when it is one
   * bone. */
  Array<bool> body;
};

/**
 * The thing, or nothing when the mesh may be a body, a plant or a bendy shape. Does not depend on
 * where the mesh is, on its size or on how it is turned.
 *
 * `chosen` (Shape Prop): the user says it is a thing, so no open loops are asked for. Then only
 * the shape decides between a thing that hangs, a wheel and neither, and a thing without loops is
 * looked at in its upright position only.
 */
std::optional<PropShape> find_prop(const TriMeshRef &mesh, bool chosen = false);

/**
 * One bone, or two for a thing that hangs (the hanging part and what hangs on it) when `split`.
 * Every vertex follows one bone (RigResult::vertex_bone). No root bone yet.
 */
RigResult build_prop_rig(const AnalysisInput &input, const PropShape &prop, bool split);

}  // namespace blender::ed::armature::from_mesh
