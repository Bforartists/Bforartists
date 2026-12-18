/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): the first step, from the selected objects to plain arrays.
 */

#include "BLI_math_matrix.hh"

#include "DNA_mesh_types.h"
#include "DNA_object_types.h"

#include "BKE_mesh.hh"
#include "BKE_object.hh"

#include "DEG_depsgraph_query.hh"

#include "from_mesh.hh"

namespace blender::ed::armature::from_mesh {

GatheredMesh gather_meshes(const Depsgraph &depsgraph, const Span<Object *> objects)
{
  GatheredMesh result;
  for (const Object *ob : objects) {
    const int offset = result.positions.size();
    result.object_offsets.append(offset);

    const Object *ob_eval = DEG_get_evaluated(&depsgraph, ob);
    const Mesh *mesh = BKE_object_get_evaluated_mesh(ob_eval);
    if (mesh == nullptr) {
      continue;
    }
    const float4x4 &object_to_world = ob_eval->object_to_world();
    for (const float3 &position : mesh->vert_positions()) {
      result.positions.append(math::transform_point(object_to_world, position));
    }
    /* A mirrored object (negative scale) would turn its triangles inside out. The centre line
     * search shoots rays to the inside, so the winding has to stay correct. */
    const bool flip = math::is_negative(object_to_world);
    const Span<int> corner_verts = mesh->corner_verts();
    for (const int3 &tri : mesh->corner_tris()) {
      int3 verts(corner_verts[tri[0]], corner_verts[tri[1]], corner_verts[tri[2]]);
      if (flip) {
        std::swap(verts[1], verts[2]);
      }
      result.tris.append(verts + int3(offset));
    }
  }
  result.object_offsets.append(result.positions.size());
  return result;
}

}  // namespace blender::ed::armature::from_mesh
