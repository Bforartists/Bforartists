/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373), models made of many objects: which of the selected meshes are
 * parts of one model, and the bone heat over all of them as one surface. See `from_mesh_join.cc`.
 * No scene access.
 */

#pragma once

#include <optional>
#include <string>

#include "BLI_span.hh"
#include "BLI_vector.hh"

#include "from_mesh.hh"
#include "from_mesh_follow.hh"
#include "from_mesh_rig.hh"

namespace blender::ed::armature::from_mesh {

/** One selected mesh that could be a part: its object name and its surface in world space. */
struct PartCandidate {
  std::string name;
  const FollowShape *shape = nullptr;
};

/**
 * The "Parts" order of \a candidates (indices): the main part first (the largest surface,
 * then the name), the others by name. It does not depend on which object is active.
 */
Vector<int> part_order(Span<PartCandidate> candidates, Span<int> members);

/**
 * Selected Objects Automatic: the candidates that are clearly parts of one model, in #part_order.
 * Empty when the evidence is not clear: then every object but the active one follows it as before.
 * \a active is the index of the active mesh in \a candidates, or -1.
 */
Vector<int> find_body_parts(Span<PartCandidate> candidates, int active);

/**
 * Bone heat over the merged surface of all parts, one result per analysis vertex, so that two
 * parts that meet get the same weights where they meet. Nothing when the solver failed
 * or did not reach a vertex.
 * \a left_out has a flag per object: the surface is solved without those, and what belongs to them
 * alone gets no weights.
 */
std::optional<VertexWeights> heat_weights_of_parts(const GatheredMesh &gathered,
                                                   const RigResult &rig,
                                                   Span<bool> left_out = {});

}  // namespace blender::ed::armature::from_mesh
