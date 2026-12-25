/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh, heads round 2 (#7373): the weight split at the mouth line, see
 * from_mesh_jaw.cc.
 */

#pragma once

#include "BLI_set.hh"

#include "from_mesh_rig.hh"

namespace blender {
struct MDeformVert;
struct Mesh;
struct Object;
}  // namespace blender

namespace blender::ed::armature::from_mesh {

/** The groups of `bone_groups` that have a weight on the vertex. */
int count_influences(const MDeformVert &dvert, const Set<int> &bone_groups);

/** Take the smallest weights of `bone_groups` away until `most` are left, the others keep the sum.
 * (BFA - face extras, #7373: shared with from_mesh_face.cc.) */
void limit_influences(MDeformVert &dvert, const Set<int> &bone_groups, int most);

/**
 * The jaw bones (indices in `rig.bones`) that #split_jaw_weights gives their weights to. Smooth
 * weights leave them out, the head and the neck share the whole head smoothly before the split.
 */
Set<int> jaws_to_split(const RigResult &rig);

/**
 * Split the weights of the head, jaw and snout groups of `body` at the mouth line of every head in
 * `rig` that has one. `automatic`: the weights are bone heat, which needs no split on an open
 * mouth. Other groups and vertices without head weight stay as they are.
 */
void split_jaw_weights(Object &body, const RigResult &rig, bool automatic);

}  // namespace blender::ed::armature::from_mesh
