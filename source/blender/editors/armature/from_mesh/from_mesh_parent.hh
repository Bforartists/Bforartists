/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373): making a mesh the child of one bone. Declared here because
 * more than the operator of `armature_from_mesh.cc` is meant to use it.
 */

#pragma once

#include "BLI_math_matrix.hh"
#include "BLI_math_matrix_c.hh"

#include "DNA_object_types.h"

namespace blender {

struct Depsgraph;
struct Main;
struct Scene;

namespace ed::armature::from_mesh {

/** The parent of a mesh object before the run: everything Remove needs to give it back. */
struct ParentRecord {
  Object *parent = nullptr;
  int partype = PAROBJECT;
  int par[3] = {0, 0, 0};
  char bone[64] = "";
  float parentinv[4][4];
  float tail_factor = 1.0f;
  /** What the old parent contributes to the mesh's matrix (identity without a parent). */
  float4x4 parent_matrix = float4x4::identity();

  ParentRecord()
  {
    unit_m4(parentinv);
  }

  /** The inverse as it counts in the matrix of the mesh (ignored without a parent). */
  float4x4 inverse_matrix() const
  {
    return parent ? float4x4(parentinv) : float4x4::identity();
  }
};

/**
 * BFA - pieces and presets (#7373): Weights Parented. The object becomes the child of one bone of
 * the rig (bone parent, no Armature modifier, no vertex groups) and keeps its place in the world:
 * the parent inverse is computed from the matrices like in #set_mesh_parent, with the matrix of
 * the bone (as the evaluated rig has it) in place of the rig's. The old parent is remembered by
 * the caller (#write_parent_props), so Remove gives it back exactly.
 */
void parent_to_bone(Main *bmain,
                    Depsgraph *depsgraph,
                    Scene *scene,
                    Object &mesh_ob,
                    Object &armature,
                    const char *bone_name,
                    const ParentRecord &old);

}  // namespace ed::armature::from_mesh
}  // namespace blender
