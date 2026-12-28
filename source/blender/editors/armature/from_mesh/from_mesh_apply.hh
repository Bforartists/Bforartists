/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh, "Apply Transforms" (#7373): the last step of a run.
 */

#pragma once

#include <string>

#include "BLI_math_matrix_types.hh"
#include "BLI_math_vector_types.hh"
#include "BLI_span.hh"
#include "BLI_vector.hh"

#include "from_mesh_parent.hh"

namespace blender {

struct bContext;
struct Object;

namespace ed::armature::from_mesh {

struct ApplyRig {
  /** The new armature and the world matrix it has after the run. */
  Object *armature = nullptr;
  float4x4 armature_world = float4x4::identity();
  /** A symmetric rig: X-Mirror needs the armature's local X along this world normal. */
  bool symmetric = false;
  float3 plane_normal = float3(1.0f, 0.0f, 0.0f);
};

/**
 * Apply rotation and scale of the meshes the run bound with an Armature modifier, and of the new
 * armature. Nothing moves in world space. A mesh for which that can not be promised is left as it
 * is. \a record_keys: where the tools store old parents on objects.
 *
 * \return the notices for the user (translated).
 */
Vector<std::string> apply_transforms(bContext *C,
                                     const ApplyRig &rig,
                                     Span<Object *> meshes,
                                     Span<ParentKeys> record_keys);

}  // namespace ed::armature::from_mesh
}  // namespace blender
