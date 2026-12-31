/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373), models made of many objects: the bones of a figure are fitted
 * to its parts. See `from_mesh_part_bones.cc`. No scene access.
 */

#pragma once

#include "BLI_array.hh"
#include "BLI_span.hh"
#include "BLI_vector.hh"

#include "from_mesh.hh"

namespace blender::ed::armature::from_mesh {

/** One object of the model. */
struct ModelPart {
  /** Its vertices, in the space of the bones. */
  Array<float3> points;
  /** It follows one bone as a whole and cannot bend. */
  bool stiff = false;
};

/** Take away the joints and the bones that no part of the model can use. Returns how many bones
 * are gone. */
int fit_bones_to_parts(Vector<BoneSpec> &bones, Span<ModelPart> parts);

}  // namespace blender::ed::armature::from_mesh
