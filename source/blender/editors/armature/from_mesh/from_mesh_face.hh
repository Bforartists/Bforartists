/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh, face extras (#7373): the weights of the nose, brow and eye bones, see
 * from_mesh_face.cc. The bones themselves come from #add_face_bones (from_mesh_rig.hh).
 */

#pragma once

#include "BLI_span.hh"

#include "from_mesh_rig.hh"

namespace blender {
struct Object;
}  // namespace blender

namespace blender::ed::armature::from_mesh {

/**
 * Give the face bones of `rig` their weights on the mesh of `ob`, after all other weights.
 * `vertex_shell` is the shell of every vertex. A shell that lies wholly inside an eyeball follows
 * that eye bone alone. With `falloff` (Smooth and Automatic weights) the nose, the brows and the
 * eyes without an eyeball also take a share of the head weight near them. Groups of other bones
 * keep their weights, the user's own groups are not read or written.
 */
void apply_face_weights(Object &ob, const RigResult &rig, Span<int> vertex_shell, bool falloff);

/**
 * For eyes that are an object of their own: how many eyeballs of `rig` hold the `points` (world
 * space). 0 when any point lies outside all of them; the name of the bone in `r_bone` when 1.
 */
int eyes_holding(const RigResult &rig, Span<float3> points, std::string &r_bone);

}  // namespace blender::ed::armature::from_mesh
