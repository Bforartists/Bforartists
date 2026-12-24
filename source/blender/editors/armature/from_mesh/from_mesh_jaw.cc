/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh, heads round 2 (#7373): opening the jaw moves the lower face only.
 *
 * The jaw bone lies in the middle of the lower face and no bone lies in the upper face, so both
 * Smooth weights (nearest bone) and bone heat (hottest bone) give the nose and the upper lip to
 * the jaw, and they open with it. A hold bone in the nose could stop that, but bone heat failed on
 * a whole body with one (study 10). Instead, after the normal weights, the weight a vertex has on
 * head, jaw and snout together stays the same and is only shared out again: the jaw gets what lies
 * in front of its hinge and below the line from the hinge to the mouth, the rest goes to head and
 * snout in the proportion they had. Neck and body weights are never touched.
 *
 * Measured on 19 heads (mean jaw weight above / below the mouth line): Smooth 15/67 before, 0/86
 * after; Automatic 40/91 before, 0/97 after.
 *
 * Limits: the lips of a closed mouth are one skin and stretch when the jaw opens (the tool never
 * changes the mesh).
 */

#include <algorithm>

#include "BKE_deform.hh"
#include "BKE_mesh.hh"
#include "BKE_object_deform.h"

#include "BLI_math_matrix.hh"
#include "BLI_math_vector.hh"

#include "DEG_depsgraph.hh"

#include "DNA_mesh_types.h"
#include "DNA_meshdata_types.h"
#include "DNA_object_types.h"

#include "from_mesh_jaw.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** The split (study 10), in lengths of the mouth line: the jaw share rises from #BACK behind the
 * hinge over #RISE, and falls over #BAND around the line. */
constexpr float BACK = 0.05f, RISE = 0.35f, BAND = 0.06f;
/** As many bones as Smooth weights give a vertex at most (#MAX_INFLUENCES). */
constexpr int BONES_PER_VERTEX = 4;

float ramp(const float x)
{
  const float t = std::clamp(x, 0.0f, 1.0f);
  return t * t * (3.0f - 2.0f * t);
}

}  // namespace

void split_jaw_weights(Object &body, const RigResult &rig, const bool automatic)
{
  Mesh &mesh = *id_cast<Mesh *>(body.data);
  const float4x4 object_to_world = body.object_to_world();
  bool changed = false;
  for (const RecognizedHead &head : rig.heads) {
    if (!head.has_mouth || (automatic && head.open_mouth)) {
      continue;
    }
    auto group_of = [&](const char *name) {
      return BKE_object_defgroup_name_index(&body, head.prefix + name);
    };
    const int jaw = group_of("jaw");
    /* The head, then the snout of an animal head. */
    const int rest[2] = {group_of("head"), group_of("snout")};
    if (jaw < 0 || rest[0] < 0) {
      continue; /* Max Bones took the jaw away. */
    }
    const float3 line = head.mouth_corner - head.mouth_hinge;
    const float length = math::length(line);
    if (length <= 0.0f) {
      continue;
    }
    const float3 ahead = line / length;
    float3 up = head.mouth_above - head.mouth_hinge;
    up = math::normalize(up - ahead * math::dot(up, ahead));

    const Span<float3> positions = mesh.vert_positions();
    MutableSpan<MDeformVert> dverts = mesh.deform_verts_for_write();
    for (const int i : dverts.index_range()) {
      MDeformVert &dvert = dverts[i];
      auto weight_of = [&](const int group) {
        const MDeformWeight *w = group < 0 ? nullptr : BKE_defvert_find_index(&dvert, group);
        return w ? w->weight : 0.0f;
      };
      const float held = weight_of(rest[0]) + weight_of(rest[1]);
      const float total = held + weight_of(jaw);
      if (total <= 0.0f) {
        continue;
      }
      const float3 p = math::transform_point(object_to_world, positions[i]) - head.mouth_hinge;
      const float share = ramp((math::dot(p, ahead) + BACK * length) / (RISE * length)) *
                          (1.0f - ramp((math::dot(p, up) + BAND * length) / (2 * BAND * length)));
      float wanted[3] = {total * share, 0.0f, 0.0f};
      const int groups[3] = {jaw, rest[0], rest[1]};
      for (const int k : IndexRange(2)) {
        const float part = held > 1e-6f ? weight_of(rest[k]) / held : (k == 0 ? 1.0f : 0.0f);
        wanted[k + 1] = total * (1.0f - share) * part;
      }
      /* No more bones on a vertex than before when that was four: the smallest of the three hands
       * its weight to the largest. */
      int others = 0;
      for (const int n : IndexRange(dvert.totweight)) {
        const int def_nr = dvert.dw[n].def_nr;
        others += def_nr != groups[0] && def_nr != groups[1] && def_nr != groups[2];
      }
      for (;;) {
        int used = 0, smallest = -1, largest = 0;
        for (const int k : IndexRange(3)) {
          if (wanted[k] > 1e-4f) {
            used++;
            smallest = smallest < 0 || wanted[k] < wanted[smallest] ? k : smallest;
          }
          largest = wanted[k] > wanted[largest] ? k : largest;
        }
        if (used <= 1 || others + used <= BONES_PER_VERTEX) {
          break;
        }
        wanted[largest] += wanted[smallest];
        wanted[smallest] = 0.0f;
      }
      for (const int k : IndexRange(3)) {
        if (groups[k] < 0) {
          continue;
        }
        if (wanted[k] > 1e-4f) {
          BKE_defvert_ensure_index(&dvert, groups[k])->weight = wanted[k];
        }
        else if (MDeformWeight *w = BKE_defvert_find_index(&dvert, groups[k])) {
          BKE_defvert_remove_group(&dvert, w);
        }
      }
      changed = true;
    }
  }
  if (changed) {
    DEG_id_tag_update(&mesh.id, ID_RECALC_GEOMETRY);
  }
}

}  // namespace blender::ed::armature::from_mesh
