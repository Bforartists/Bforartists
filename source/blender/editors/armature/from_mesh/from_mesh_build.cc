/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): the last step, from a list of bones to an armature object.
 * The result is plain data (bones, bone collections, bone colors) that opens the same in Blender.
 */

#include <algorithm>
#include <array>
#include <cmath>

#include "BLI_array.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_vector.hh"
#include "BLI_math_vector_c.hh"

#include "DNA_armature_types.h"
#include "DNA_object_types.h"

#include "BKE_armature.hh"
#include "BKE_object.hh"

#include "ANIM_bone_collections.hh"

#include "ED_armature.hh"

#include "from_mesh.hh"

namespace blender::ed::armature::from_mesh {

/** Shorter bones are removed when leaving Edit Mode, which would lose their children's parent. The
 * shortest bone is a share of the size of the rig, so that the same shape at another size gets the
 * same rig: a fixed millimeter turned the short bones of a small model upright at one size and not
 * at twice the size (a ladybird, a wasp, a wrench). Blender itself keeps bones above 1e-6. */
constexpr float MIN_BONE_SHARE = 5e-4f, MIN_BONE_LENGTH_FLOOR = 2e-6f;

struct GroupInfo {
  const char *name;
  /** One of the theme's bone color sets (1 based), 0 for no color. */
  int8_t palette;
};

static GroupInfo group_info(const BoneGroup group)
{
  switch (group) {
    case BoneGroup::Root:
      return {"Root", 3};
    case BoneGroup::Center:
      return {"Center", 2};
    case BoneGroup::Left:
      return {"Left", 4};
    case BoneGroup::Right:
      return {"Right", 1};
    /* BFA - smart parts (#7373): the bones of a recognized hand have a collection of their own. */
    case BoneGroup::LeftHand:
      return {"Left Hand", 4};
    case BoneGroup::RightHand:
      return {"Right Hand", 1};
    case BoneGroup::Main:
      return {"Main", 2};
    case BoneGroup::Limbs:
      return {"Limbs", 0};
  }
  BLI_assert_unreachable();
  return {"Main", 0};
}

/** Bones face the front (-Y). Bones that run along Y would have no stable roll there, use Z. */
static float3 roll_axis(const float3 &direction)
{
  return std::abs(math::normalize(direction).y) < 0.85f ? float3(0.0f, -1.0f, 0.0f) :
                                                          float3(0.0f, 0.0f, 1.0f);
}

Object *build_armature_object(Main &bmain,
                              Scene &scene,
                              ViewLayer &view_layer,
                              const char *name,
                              const float4x4 &object_to_world,
                              const Span<BoneSpec> bones,
                              const BuildParams &params)
{
  Object *ob = BKE_object_add(&bmain, &scene, &view_layer, OB_ARMATURE, name);
  BKE_object_apply_mat4(ob, object_to_world.ptr(), false, false);
  if (params.show_in_front) {
    /* The bones are inside the mesh and would not be visible otherwise. */
    ob->dtx |= OB_DRAW_IN_FRONT;
  }

  bArmature *arm = id_cast<bArmature *>(ob->data);
  /* The look in the viewport only: bones, radii and weights are the same in every mode. Envelope
   * draws the bone radii set below (the inside radii measured on the mesh), no other values are
   * needed for it. */
  arm->drawtype = eArmature_Drawtype(params.display_type);
  const float4x4 world_to_object = math::invert(object_to_world);

  /* Only the collections that get a bone, always in the order of #BoneGroup. */
  std::array<BoneCollection *, 8> collections = {};
  for (const int i : IndexRange(collections.size())) {
    const BoneGroup group = BoneGroup(i);
    if (std::any_of(
            bones.begin(), bones.end(), [&](const BoneSpec &bone) { return bone.group == group; }))
    {
      collections[i] = ANIM_armature_bonecoll_new(arm, group_info(group).name);
    }
  }

  ED_armature_to_edit(arm);

  float3 lo(1e30f), hi(-1e30f);
  for (const BoneSpec &bone : bones) {
    for (const float3 &p : {bone.head, bone.tail}) {
      const float3 q = math::transform_point(world_to_object, p);
      lo = math::min(lo, q);
      hi = math::max(hi, q);
    }
  }
  const float min_bone_length = bones.is_empty() ?
                                    MIN_BONE_LENGTH_FLOOR :
                                    std::max(MIN_BONE_SHARE * math::distance(lo, hi),
                                             MIN_BONE_LENGTH_FLOOR);

  Array<EditBone *> edit_bones(bones.size());
  for (const int i : bones.index_range()) {
    const BoneSpec &bone = bones[i];
    BLI_assert(bone.parent < i);

    EditBone *ebone = ED_armature_ebone_add(arm, bone.name.c_str());
    edit_bones[i] = ebone;

    float3 head = math::transform_point(world_to_object, bone.head);
    float3 tail = math::transform_point(world_to_object, bone.tail);
    if (bone.parent >= 0) {
      ebone->parent = edit_bones[bone.parent];
      if (bone.connect) {
        head = float3(ebone->parent->tail);
        ebone->flag |= BONE_CONNECTED;
      }
    }
    if (math::distance(head, tail) < min_bone_length) {
      tail = head + float3(0.0f, 0.0f, min_bone_length);
    }
    copy_v3_v3(ebone->head, head);
    copy_v3_v3(ebone->tail, tail);
    /* BFA - smart parts (#7373): a hand bone points its roll to the palm's normal, so that the
     * fingers bend about one axis (the hint is in world space, the bone in object space). */
    const float3 roll_to = math::length_squared(bone.roll_axis) > 0.0f ?
                               math::transform_direction(world_to_object, bone.roll_axis) :
                               roll_axis(tail - head);
    ebone->roll = ED_armature_ebone_roll_to_vector(ebone, roll_to, false);

    ebone->rad_head = std::max(bone.radius_head, 1e-6f);
    ebone->rad_tail = std::max(bone.radius_tail, 1e-6f);
    /* Half of the mean thickness, so that the B-Bone display fits inside the shape. */
    ebone->xwidth = ebone->zwidth = std::max(0.25f * (bone.radius_head + bone.radius_tail), 1e-4f);

    if (bone.no_deform) {
      /* BFA - the root bone is a handle, not a part of the shape (see BoneSpec::no_deform). */
      ebone->flag |= BONE_NO_DEFORM;
    }
    ANIM_armature_bonecoll_assign_editbone(collections[int(bone.group)], ebone);
    if (params.use_bone_colors) {
      ebone->color.palette_index = group_info(bone.group).palette;
    }
  }

  ED_armature_from_edit(&bmain, arm);
  ED_armature_edit_free(arm);
  return ob;
}

}  // namespace blender::ed::armature::from_mesh
