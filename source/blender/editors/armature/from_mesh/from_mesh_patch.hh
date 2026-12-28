/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh, smart parts (#7373): a part of the mesh as a graph, the geodesic
 * distance on it and the merge tree of that landscape. Shared by the hand recognition
 * (`from_mesh_parts.cc`) and the foot recognition (`from_mesh_feet.cc`); moved out of the hand
 * file unchanged when the feet needed it.
 */

#pragma once

#include "BLI_math_vector_types.hh"
#include "BLI_span.hh"
#include "BLI_vector.hh"

namespace blender::ed::armature::from_mesh {

/** Surface patch: vertex positions (own numbering) and the id in the whole mesh. */
struct Patch {
  Vector<float3> P;
  Vector<int> global;
  /** Neighbours of vertex i: nbr[start[i] .. start[i + 1]) sorted, no duplicates. */
  Vector<int> start;
  Vector<int> nbr;
  float mean_edge = 0.0f;
};

/** The patch of the vertices with `keep[v]`, and the triangles whose three corners are kept. */
Patch make_patch(Span<float3> V, Span<int3> tris, Span<char> keep);

/** Geodesic distance (along edges) from the sources; unreached vertices get a negative value. */
Vector<float> geodesic(const Patch &p, Span<int> sources);

struct Branch {
  /** Summit vertex and its height. */
  int peak = -1;
  float birth = 0.0f;
  /** Height at which it merged into an older (higher) branch; the oldest has `death` = lowest. */
  float death = 0.0f;
  /** The branch it merged into, -1 for the oldest. */
  int parent = -1;
};

struct MergeTree {
  Vector<Branch> branches;
  /** Branch of every vertex at the moment the sweep reached it, -1 when unreached. */
  Vector<int> owner;
  /** Reached vertices by increasing height. */
  Vector<int> by_height;
};

/** Merge tree of the landscape `d` (a sweep from the top, with union-find). */
MergeTree merge_tree(const Patch &p, Span<float> d);

}  // namespace blender::ed::armature::from_mesh
