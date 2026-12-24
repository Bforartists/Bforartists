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

#include "from_mesh_rig.hh"

namespace blender {
struct Mesh;
struct Object;
}  // namespace blender

namespace blender::ed::armature::from_mesh {

/**
 * Split the weights of the head, jaw and snout groups of `body` at the mouth line of every head in
 * `rig` that has one. `automatic`: the weights are bone heat, which needs no split on an open
 * mouth. Other groups and vertices without head weight stay as they are.
 */
void split_jaw_weights(Object &body, const RigResult &rig, bool automatic);

}  // namespace blender::ed::armature::from_mesh
