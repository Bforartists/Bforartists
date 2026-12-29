/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh, puppet jaws (#7373): the bones, weights and followers of an open
 * mouth, see from_mesh_mouth.cc.
 */

#pragma once

#include <optional>

#include "BLI_set.hh"
#include "BLI_string_ref.hh"

#include "from_mesh_rig.hh"

namespace blender {
struct Object;
}  // namespace blender

namespace blender::ed::armature::from_mesh {

/**
 * Look for an open mouth on the mirror plane of a finished rig. When there is one, the rig gets a
 * lower jaw `jaw` and an upper jaw `jaw.upper` with one hinge at the corner of the mouth, the
 * bones that lay inside the two jaws are taken away and RigResult::mouths has one entry. Nothing
 * changes otherwise: not for a closed mouth, not for a rig without symmetry and not for rigs of
 * separate pieces or blocks.
 * Returns a plane when the rig is mirrored about another one and the mouth lies on this one: the
 * rig is not changed then, it has to be made again.
 */
std::optional<MirrorPlane> add_puppet_mouth(RigResult &rig,
                                            const AnalysisInput &input,
                                            const RigOptions &options);

/** The bones (indices in `rig.bones`) of the mouths: Smooth weights leave them out. */
Set<int> mouth_bones(const RigResult &rig);

/**
 * Cut the weights of `body` at the mouth plane: in front of the hinge a vertex belongs to the jaw
 * on its side of the mouth alone, behind it the weight fades out. A loose shell inside the mouth
 * (teeth, tongue, gums) and a small one on a jaw (an eyeball) follow one bone as a whole. `rigid`:
 * every vertex keeps one bone.
 */
void apply_mouth_weights(Object &body, const RigResult &rig, bool rigid);

/**
 * The follow rule for another object of the selection that sits inside the mouth (teeth, tongue,
 * gums) or, when it is a small `prop`, on the outside of a jaw (an eyeball, a hat). Returns the
 * jaw bone it follows as a whole, or -1: not a part of a mouth. `r_weights` is filled, and
 * #MOUTH_BOTH returned, when its loose pieces belong to both jaws.
 */
constexpr int MOUTH_BOTH = -2;
int mouth_bone_holding(const RigResult &rig,
                       StringRef name,
                       Span<float3> world_points,
                       Span<int2> edges,
                       bool prop,
                       VertexWeights &r_weights);

}  // namespace blender::ed::armature::from_mesh
