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
 * snout in the proportion they had. Below the jaw bone the share fades out toward the throat, so
 * that the skin under the chin turns with the jaw little by little instead of tearing off the
 * neck.
 *
 * Smooth weights are made without the jaw bone (#jaws_to_split): it shares no joint with the head
 * and the neck, its region had a hard edge around it, that tore when the jaw opened or the head
 * turned. They also give the cheeks to the neck in part. So the neck and spine weights in front of
 * the hinge go to the face first, fading out toward the throat like the jaw. Bone heat has no such
 * step. All other weights stay, but for the smallest one when a vertex would get more than
 * #MAX_INFLUENCES bones.
 *
 * Measured on 10 heads (mean jaw weight above / below the mouth line, in percent): Smooth 15/67
 * before, 0/75 after; Automatic 40/91 before, 0/76 after. Below the line it is less than all on
 * purpose, the cheeks and the throat are where the skin stretches.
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
#include "BLI_set.hh"

#include "DEG_depsgraph.hh"

#include "DNA_mesh_types.h"
#include "DNA_meshdata_types.h"
#include "DNA_object_types.h"

#include "from_mesh.hh"
#include "from_mesh_jaw.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** The split (study 10), in lengths of the mouth line: the jaw share rises from #BACK behind the
 * hinge over #RISE, and falls over #BAND around the line. */
constexpr float BACK = 0.05f, RISE = 0.35f, BAND = 0.06f;
/** Only the lips need a narrow band. From #CHEEK_FROM beside the middle on it gets wider, over
 * #CHEEK_RISE, up to #CHEEK_BAND: a cheek stretches over several faces, not over one. */
constexpr float CHEEK_FROM = 0.3f, CHEEK_RISE = 0.35f, CHEEK_BAND = 0.25f;
/** Seen from the hinge the jaw share stays full down to a little below the jaw bone (this share of
 * its slope against the mouth line) and is gone this much steeper (a slope, about 35 degrees). */
constexpr float THROAT_FROM = 1.1f, THROAT_FADE = 0.9f;

float ramp(const float x)
{
  const float t = std::clamp(x, 0.0f, 1.0f);
  return t * t * (3.0f - 2.0f * t);
}

}  // namespace

int count_influences(const MDeformVert &dvert, const Set<int> &bone_groups)
{
  int count = 0;
  for (const MDeformWeight &w : Span(dvert.dw, dvert.totweight)) {
    count += w.weight > 0.0f && bone_groups.contains(w.def_nr);
  }
  return count;
}

/** Take the smallest bone weights away until `most` are left, the others keep the sum.
 * Taking them from head and jaw only would leave one of the two on some vertices: a torn cheek. */
void limit_influences(MDeformVert &dvert, const Set<int> &bone_groups, const int most)
{
  while (count_influences(dvert, bone_groups) > most) {
    float sum = 0.0f;
    MDeformWeight *smallest = nullptr;
    for (MDeformWeight &w : MutableSpan(dvert.dw, dvert.totweight)) {
      if (w.weight > 0.0f && bone_groups.contains(w.def_nr)) {
        sum += w.weight;
        smallest = smallest == nullptr || w.weight < smallest->weight ? &w : smallest;
      }
    }
    const float scale = sum / (sum - smallest->weight);
    BKE_defvert_remove_group(&dvert, smallest);
    for (MDeformWeight &w : MutableSpan(dvert.dw, dvert.totweight)) {
      if (bone_groups.contains(w.def_nr)) {
        w.weight *= scale;
      }
    }
  }
}

Set<int> jaws_to_split(const RigResult &rig)
{
  Set<int> jaws;
  for (const RecognizedHead &head : rig.heads) {
    int jaw = -1, skull = -1;
    for (const int k : rig.bones.index_range()) {
      jaw = rig.bones[k].name == head.prefix + "jaw" ? k : jaw;
      skull = rig.bones[k].name == head.prefix + "head" ? k : skull;
    }
    if (head.has_mouth && jaw >= 0 && skull >= 0 &&
        math::distance(head.mouth_corner, head.mouth_hinge) > 0.0f)
    {
      jaws.add(jaw);
    }
  }
  return jaws;
}

void split_jaw_weights(Object &body, const RigResult &rig, const bool automatic)
{
  Mesh &mesh = *id_cast<Mesh *>(body.data);
  const float4x4 object_to_world = body.object_to_world();
  bool changed = false;
  for (const RecognizedHead &head : rig.heads) {
    if (!head.has_mouth || (automatic && head.open_mouth)) {
      continue;
    }
    auto group_of_name = [&](const std::string &name) {
      return BKE_object_defgroup_name_index(&body, name);
    };
    auto group_of = [&](const char *name) { return group_of_name(head.prefix + name); };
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
    /* How steep the jaw bone lies below the mouth line. */
    float bone_slope = 0.0f;
    for (const BoneSpec &b : rig.bones) {
      if (b.name == head.prefix + "jaw") {
        const float3 along = b.tail - head.mouth_hinge;
        bone_slope = std::max(
            -math::dot(along, up) / std::max(math::dot(along, ahead), 0.1f * length), 0.0f);
      }
    }

    const float3 beside = math::cross(ahead, up);
    /* The groups that are bones: the user's own groups do not count as influences. */
    Set<int> bone_groups;
    for (const BoneSpec &b : rig.bones) {
      if (!b.no_deform) {
        bone_groups.add(BKE_object_defgroup_name_index(&body, b.name));
      }
    }
    /* What the head hangs on: the neck and the spine. */
    Vector<int> trunk_groups;
    if (!automatic) {
      const auto *skull = std::find_if(rig.bones.begin(), rig.bones.end(), [&](const BoneSpec &b) {
        return b.name == head.prefix + "head";
      });
      for (int k = skull == rig.bones.end() ? -1 : skull->parent; k >= 0; k = rig.bones[k].parent)
      {
        const int group = rig.bones[k].no_deform ? -1 : group_of_name(rig.bones[k].name);
        if (group >= 0) {
          trunk_groups.append(group);
        }
      }
    }

    const Span<float3> positions = mesh.vert_positions();
    MutableSpan<MDeformVert> dverts = mesh.deform_verts_for_write();
    for (const int i : dverts.index_range()) {
      MDeformVert &dvert = dverts[i];
      auto weight_of = [&](const int group) {
        const MDeformWeight *w = group < 0 ? nullptr : BKE_defvert_find_index(&dvert, group);
        return w ? w->weight : 0.0f;
      };
      /* Bone heat can give more than #MAX_INFLUENCES, they stay. */
      const int most = std::max(MAX_INFLUENCES, count_influences(dvert, bone_groups));
      const float3 p = math::transform_point(object_to_world, positions[i]) - head.mouth_hinge;
      const float forward = math::dot(p, ahead), above = math::dot(p, up);
      const float slope = -above / std::max(forward, 0.05f * length);
      const float aside = std::abs(math::dot(p, beside));
      const float band = length * math::interpolate(
                                      BAND,
                                      CHEEK_BAND,
                                      ramp((aside - CHEEK_FROM * length) / (CHEEK_RISE * length)));
      /* 1 in front of the hinge, 0 behind it and down the throat. */
      const float face = ramp((forward + BACK * length) / (RISE * length)) *
                         (1.0f - ramp((slope - THROAT_FROM * bone_slope) / THROAT_FADE));
      const float share = face * (1.0f - ramp((above + band) / (2 * band)));
      const float held = weight_of(rest[0]) + weight_of(rest[1]);
      float total = held + weight_of(jaw);
      for (const int group : trunk_groups) {
        if (MDeformWeight *w = face > 0.0f ? BKE_defvert_find_index(&dvert, group) : nullptr) {
          total += face * w->weight;
          w->weight *= 1.0f - face;
          if (w->weight <= 1e-4f) {
            BKE_defvert_remove_group(&dvert, w);
          }
        }
      }
      if (total <= 0.0f) {
        continue;
      }
      float wanted[3] = {total * share, 0.0f, 0.0f};
      const int groups[3] = {jaw, rest[0], rest[1]};
      for (const int k : IndexRange(2)) {
        const float part = held > 1e-6f ? weight_of(rest[k]) / held : (k == 0 ? 1.0f : 0.0f);
        wanted[k + 1] = total * (1.0f - share) * part;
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
      limit_influences(dvert, bone_groups, most);
      changed = true;
    }
  }
  if (changed) {
    DEG_id_tag_update(&mesh.id, ID_RECALC_GEOMETRY);
  }
}

}  // namespace blender::ed::armature::from_mesh
