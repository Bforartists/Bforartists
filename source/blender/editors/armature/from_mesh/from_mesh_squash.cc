/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373), "Squash and Stretch" for props. A lattice wraps everything the
 * rig moves, and two bones pose it: `squash.top` and `squash.bottom`. Pulling them apart makes the
 * thing long and thin, pushing them together short and fat, moving one sideways bends it, turning
 * one tilts or twists that end, scaling one fattens it. All of it is standard data (bones,
 * constraints, hooks, lattice).
 *
 * The parts:
 * - `squash.base` and `squash.tip`, one at each end of the thing. They move, turn and scale as
 *   their control does. The controls point away from the thing and begin beyond the root bone,
 *   which would lie under them; the thing still turns around its own end.
 * - `squash`, a B-Bone from base to tip with Stretch To (it keeps the volume).
 * - `squash.level1` to `squash.level5`, one for every level of lattice points. They copy the shape
 *   of the B-Bone at their height, a Hook modifier on the lattice moves their level.
 * - The lattice, a child of the bone that carries the whole thing, so it goes where the thing
 *   goes. Every mesh of the rig has a Lattice modifier at the end of its stack: the parts move
 *   first, the squash is on top.
 *
 * Invariants:
 * - At rest nothing is deformed.
 * - Dragging one control past the other never turns the thing inside out: `squash.tip` stays a
 *   share of the height above `squash.base` (Floor), see #FLATTEST. That also limits how wide the
 *   volume keeping makes it. The control itself goes on, so its keys are kept as made and nothing
 *   jumps on the way back. Not covered: a control moved far sideways while the thing is flat, the
 *   levels tilt with the B-Bone then and can cut through each other.
 * - Hooks, not an Armature modifier on the lattice: the lattice already follows the bone it hangs
 *   on, an Armature modifier would add the movement of that bone to the points a second time. A
 *   hook works relative to the lattice object, so only the pose of the squash bones is left.
 * - The levels of a tall thing tilt along the B-Bone when it leans. The edges of a wide, flat one
 *   would swing far up and down, so its levels keep more of the direction of the two controls.
 * - All new bones have no deform flag: no vertex group of the mesh belongs to them.
 */

#include <algorithm>
#include <cfloat>
#include <optional>
#include <utility>

#include "BLI_listbase.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_matrix_c.hh"
#include "BLI_math_vector.hh"
#include "BLI_math_vector_c.hh"
#include "BLI_string.hh"
#include "BLI_string_utf8.hh"

#include "BLT_translation.hh"

#include "BKE_action.hh"
#include "BKE_armature.hh"
#include "BKE_collection.hh"
#include "BKE_constraint.h"
#include "BKE_context.hh"
#include "BKE_idprop.hh"
#include "BKE_lattice.hh"
#include "BKE_lib_id.hh"
#include "BKE_library.hh"
#include "BKE_main.hh"
#include "BKE_mesh.hh"
#include "BKE_modifier.hh"
#include "BKE_object.hh"
#include "BKE_report.hh"

#include "DNA_armature_types.h"
#include "DNA_constraint_types.h"
#include "DNA_key_types.h"
#include "DNA_lattice_types.h"
#include "DNA_mesh_types.h"
#include "DNA_modifier_types.h"
#include "DNA_object_types.h"
#include "DNA_scene_types.h"

#include "DEG_depsgraph.hh"
#include "DEG_depsgraph_build.hh"
#include "DEG_depsgraph_query.hh"

#include "MEM_guardedalloc.h"

#include "ANIM_bone_collections.hh"

#include "ED_armature.hh"
#include "ED_object.hh"

/* BFA - short object names in the notices, as in the other lines about objects. */
#include "../from_selection/from_selection.hh"
#include "from_mesh_squash.hh"

namespace blender::ed::armature::from_mesh {

const char *const PROP_SQUASH_MODIFIER = "bfa_rig_squash_modifier";

namespace {

/** Custom property on the lattice object and its data. */
constexpr const char *PROP_SQUASH_LATTICE = "bfa_rig_squash";
/** Lattice points across (both directions) and along the up axis. */
constexpr int ACROSS = 2, LEVELS = 5;
/** Segments of the B-Bone: every level sits where two segments meet. */
constexpr int SEGMENTS = 2 * (LEVELS - 1);
/** Room around the thing as a share of each side. */
constexpr float MARGIN = 0.02f;
/** The smallest side of the box as a share of its longest side. */
constexpr float THINNEST = 0.05f;
/** Length of the controls against the height of the box. */
constexpr float CONTROL_LENGTH = 0.15f;
/**
 * The flattest the thing gets, as a share of its rest height (at this share it is 2.2 times as
 * wide). Below 0.143 the mesh folds back on itself: between the last two levels at each end the
 * slope of #LATTICE_CURVE reaches 7 / 6 of the average one, and 1 - 6 / 7 is 0.143.
 */
constexpr float FLATTEST = 0.2f;
/**
 * How the lattice goes from level to level: smoothly and through its points. Not #KEY_CARDINAL:
 * its slope at a level is 1.42 times the average one, it would fold below a height of 0.3.
 * #KEY_BSPLINE misses its points, the thing would lean and turn less than asked.
 */
constexpr KeyInterpolationType LATTICE_CURVE = KEY_CATMULL_ROM;
/** A thing smaller than this has bones that Blender removes. */
constexpr float SMALLEST = 1e-4f;
/** The theme color of the root bone: handles that deform nothing. */
constexpr int HANDLE_COLOR = 3;

/** The box around the thing: its middle in world space and its sides along `axes`. */
struct Box {
  float3 centre;
  float3 size;
};

std::optional<Box> box_around(const Depsgraph *depsgraph,
                              const Span<Object *> meshes,
                              const float3x3 &axes)
{
  const float3x3 to_box = math::transpose(axes);
  float3 lo(FLT_MAX), hi(-FLT_MAX);
  for (Object *ob : meshes) {
    const Object *ob_eval = DEG_get_evaluated(depsgraph, ob);
    const Mesh *mesh = BKE_object_get_evaluated_mesh(ob_eval);
    if (mesh == nullptr) {
      continue;
    }
    const float4x4 matrix = ob_eval->object_to_world();
    for (const float3 &p : mesh->vert_positions()) {
      const float3 q = to_box * math::transform_point(matrix, p);
      lo = math::min(lo, q);
      hi = math::max(hi, q);
    }
  }
  if (!(lo.x <= hi.x) || !(math::distance(lo, hi) >= SMALLEST)) {
    return std::nullopt;
  }
  const float3 sides = hi - lo;
  Box box;
  box.centre = axes * math::midpoint(lo, hi);
  box.size = math::max(sides * (1.0f + 2.0f * MARGIN), float3(THINNEST * math::reduce_max(sides)));
  return box;
}

/** The names the new bones got (a part of the thing may be called "squash" too). */
struct SquashBones {
  std::string top, bottom, tip, base, stretch;
  std::string level[LEVELS];
};

/**
 * How far a bone that deforms nothing (the root) reaches out of the box at the end \a from, in the
 * direction \a out, close to the middle.
 */
float reach_of_root(const bArmature &arm,
                    const float4x4 &armature_to_world,
                    const float3 &from,
                    const float3 &out,
                    const float radius)
{
  float reach = 0.0f;
  for (const Bone &bone : arm.bonebase) {
    if ((bone.flag & BONE_NO_DEFORM) == 0) {
      continue;
    }
    for (const float3 &point : {float3(bone.arm_head), float3(bone.arm_tail)}) {
      const float3 offset = math::transform_point(armature_to_world, point) - from;
      const float along = math::dot(offset, out);
      if (math::distance(offset, out * along) < radius) {
        reach = std::max(reach, along);
      }
    }
  }
  return reach;
}

SquashBones add_bones(Main &bmain,
                      const SquashRig &rig,
                      const float4x4 &armature_to_world,
                      const Box &box)
{
  const float4x4 world_to_armature = math::invert(armature_to_world);
  Object &ob = *rig.armature;
  bArmature &arm = *id_cast<bArmature *>(ob.data);
  BoneCollection *controls = ANIM_armature_bonecoll_new(&arm, "Squash");
  BoneCollection *mechanism = ANIM_armature_bonecoll_new(&arm, "Squash Mechanism");

  const float3 up = rig.axes.z_axis();
  const float3 bottom = box.centre - up * (0.5f * box.size.z);
  const float3 top = box.centre + up * (0.5f * box.size.z);
  const float length = CONTROL_LENGTH * std::max(box.size.z, 0.5f * math::reduce_max(box.size));
  /* Every bone has the same roll, to the front of the thing: a level at rest then has exactly the
   * axes of the B-Bone. */
  const float3 front = math::normalize(
      math::transform_direction(world_to_armature, -rig.axes.y_axis()));

  /* The controls begin beyond the root bone, else it is hidden under one of them. */
  const auto start = [&](const float3 &end, const float3 &out) {
    const float reach = reach_of_root(arm, armature_to_world, end, out, length);
    return reach > 0.0f ? end + out * (reach + 0.2f * length) : end;
  };
  const float3 start_bottom = start(bottom, -up), start_top = start(top, up);

  ED_armature_to_edit(&arm);
  EditBone *anchor = rig.anchor.empty() ?
                         nullptr :
                         ED_armature_ebone_find_name(arm.edbo, rig.anchor.c_str());
  auto add = [&](const char *name,
                 const float3 &head,
                 const float3 &tail,
                 EditBone *parent,
                 BoneCollection *collection) {
    EditBone *bone = ED_armature_ebone_add(&arm, name);
    bone->parent = parent;
    const float3 h = math::transform_point(world_to_armature, head);
    const float3 t = math::transform_point(world_to_armature, tail);
    copy_v3_v3(bone->head, h);
    copy_v3_v3(bone->tail, t);
    bone->roll = ED_armature_ebone_roll_to_vector(bone, front, false);
    bone->flag |= BONE_NO_DEFORM;
    bone->rad_head = bone->rad_tail = std::max(0.1f * math::distance(h, t), 1e-6f);
    bone->xwidth = bone->zwidth = std::max(0.1f * math::distance(h, t), 1e-5f);
    ANIM_armature_bonecoll_assign_editbone(collection, bone);
    if (rig.bone_colors && collection == controls) {
      bone->color.palette_index = HANDLE_COLOR;
    }
    return bone;
  };
  EditBone *control_bottom = add(
      "squash.bottom", start_bottom, start_bottom - up * length, anchor, controls);
  EditBone *control_top = add("squash.top", start_top, start_top + up * length, anchor, controls);
  /* Not children of the controls: the B-Bone reads the scale of a handle relative to the parent of
   * the handle. */
  EditBone *base = add("squash.base", bottom, bottom + up * length, anchor, mechanism);
  EditBone *tip = add("squash.tip", top, top + up * length, anchor, mechanism);
  EditBone *stretch = add("squash", bottom, top, anchor, mechanism);
  /* Base and tip bend it (their rotation is the tangent at that end) and their width scale is the
   * width there. */
  stretch->segments = SEGMENTS;
  stretch->bbone_prev = base;
  stretch->bbone_next = tip;
  stretch->bbone_prev_type = stretch->bbone_next_type = BBONE_HANDLE_TANGENT;
  stretch->bbone_prev_flag = stretch->bbone_next_flag = eBone_BBoneHandleFlag(
      BBONE_HANDLE_SCALE_X | BBONE_HANDLE_SCALE_Z);
  EditBone *levels[LEVELS];
  for (const int i : IndexRange(LEVELS)) {
    const float3 at = math::interpolate(bottom, top, float(i) / (LEVELS - 1));
    char name[32];
    BLI_snprintf(name, sizeof(name), "squash.level%d", i + 1);
    levels[i] = add(name, at, at + up * (0.5f * length), anchor, mechanism);
  }

  SquashBones names;
  names.bottom = control_bottom->name;
  names.top = control_top->name;
  names.base = base->name;
  names.tip = tip->name;
  names.stretch = stretch->name;
  for (const int i : IndexRange(LEVELS)) {
    names.level[i] = levels[i]->name;
  }
  ED_armature_from_edit(&bmain, &arm);
  ED_armature_edit_free(&arm);
  ANIM_bonecoll_hide(&arm, mechanism);
  BKE_pose_rebuild(&bmain, &ob, &arm, true);
  return names;
}

/**
 * The constraint works in the space of the bone that carries the thing (or of the armature
 * object). In world space an uneven scale of the root would bend a thing at rest that stands at an
 * angle.
 */
bConstraint &add_constraint(const SquashRig &rig,
                            const std::string &bone,
                            const eBConstraint_Types type)
{
  Object &armature = *rig.armature;
  bPoseChannel *pchan = BKE_pose_channel_find_name(armature.pose, bone.c_str());
  bConstraint &con = *BKE_constraint_add_for_pose(&armature, pchan, nullptr, type);
  con.ownspace = con.tarspace = CONSTRAINT_SPACE_CUSTOM;
  con.space_object = &armature;
  STRNCPY_UTF8(con.space_subtarget, rig.anchor.c_str());
  return con;
}

/** Turn a level towards the direction of a control, by a share. */
void add_copy_rotation(const SquashRig &rig,
                       const std::string &bone,
                       const std::string &target,
                       const float influence)
{
  bConstraint &con = add_constraint(rig, bone, CONSTRAINT_TYPE_ROTLIKE);
  bRotateLikeConstraint &copy = *static_cast<bRotateLikeConstraint *>(con.data);
  copy.tar = rig.armature;
  STRNCPY_UTF8(copy.subtarget, target.c_str());
  /* This constraint works with Euler angles. In the space of the bone that carries the thing they
   * can be at the pole (a long, lying thing), in local space they are zero at rest. */
  con.ownspace = CONSTRAINT_SPACE_LOCAL;
  con.tarspace = CONSTRAINT_SPACE_OWNLOCAL;
  con.enforce = influence;
}

/**
 * Keep the upper end above the lower one along the up axis of the rest pose, sideways it is free.
 * In the local space of the two ends (they have the same parent and rest direction), so it holds
 * however the whole thing is moved, turned or scaled. Dragging the lower end up pushes the upper
 * one along.
 */
void add_floor(const SquashRig &rig, const SquashBones &bones, const float height)
{
  bConstraint &con = add_constraint(rig, bones.tip, CONSTRAINT_TYPE_MINMAX);
  bMinMaxConstraint &floor = *static_cast<bMinMaxConstraint *>(con.data);
  floor.tar = rig.armature;
  STRNCPY_UTF8(floor.subtarget, bones.base.c_str());
  floor.minmaxflag = TRACK_Y;
  /* Both locations are zero at rest, where the ends are \a height apart. */
  floor.offset = -(1.0f - FLATTEST) * height;
  con.ownspace = CONSTRAINT_SPACE_LOCAL;
  con.tarspace = CONSTRAINT_SPACE_OWNLOCAL;
}

void add_constraints(const SquashRig &rig, const SquashBones &bones, const Box &box)
{
  Object &armature = *rig.armature;
  /* The two ends move as their control does, each from its own rest direction. */
  for (const auto &[end, control] :
       {std::pair(&bones.base, &bones.bottom), std::pair(&bones.tip, &bones.top)})
  {
    bConstraint &con = add_constraint(rig, *end, CONSTRAINT_TYPE_TRANSLIKE);
    bTransLikeConstraint &copy = *static_cast<bTransLikeConstraint *>(con.data);
    copy.tar = &armature;
    STRNCPY_UTF8(copy.subtarget, control->c_str());
    con.ownspace = CONSTRAINT_SPACE_LOCAL;
    con.tarspace = CONSTRAINT_SPACE_OWNLOCAL;
  }

  /* The length of the B-Bone at rest, in the units of the pose. */
  const float height = BKE_armature_find_bone_name(id_cast<bArmature *>(armature.data),
                                                   bones.stretch.c_str())
                           ->length;
  /* After the Copy Transforms of the tip: it limits what the control asks for. */
  add_floor(rig, bones, height);

  bLocateLikeConstraint &place = *static_cast<bLocateLikeConstraint *>(
      add_constraint(rig, bones.stretch, CONSTRAINT_TYPE_LOCLIKE).data);
  place.tar = &armature;
  STRNCPY_UTF8(place.subtarget, bones.base.c_str());

  bStretchToConstraint &stretch = *static_cast<bStretchToConstraint *>(
      add_constraint(rig, bones.stretch, CONSTRAINT_TYPE_STRETCHTO).data);
  stretch.tar = &armature;
  STRNCPY_UTF8(stretch.subtarget, bones.tip.c_str());
  stretch.volmode = VOLUME_XZ;
  stretch.plane = SWING_Y;
  stretch.bulge = 1.0f;
  stretch.orglength = height;

  /* How much of the tilt of the B-Bone a level takes: all of it up to a cube, less the wider the
   * thing is, so that its edges never swing further than those of a cube of the same height. */
  const float tilt = std::min(1.0f, box.size.z / std::max(box.size.x, box.size.y));
  for (const int i : IndexRange(LEVELS)) {
    bConstraint &con = add_constraint(rig, bones.level[i], CONSTRAINT_TYPE_TRANSLIKE);
    bTransLikeConstraint &copy = *static_cast<bTransLikeConstraint *>(con.data);
    copy.tar = &armature;
    STRNCPY_UTF8(copy.subtarget, bones.stretch.c_str());
    const float share = float(i) / (LEVELS - 1);
    con.headtail = share;
    con.flag |= CONSTRAINT_BBONE_SHAPE;
    /* The first and the last level have the direction of their control already. */
    if (tilt < 1.0f && !ELEM(i, 0, LEVELS - 1)) {
      /* The shares of the result: `tilt` for the B-Bone, the rest goes from the bottom control to
       * the top one with the height. The second constraint also takes from the first. */
      const float share_top = (1.0f - tilt) * share;
      const float share_base = (1.0f - tilt) * (1.0f - share);
      add_copy_rotation(rig, bones.level[i], bones.base, share_base / (1.0f - share_top));
      add_copy_rotation(rig, bones.level[i], bones.tip, share_top);
    }
  }

  /* The length of a control does nothing, only its width fattens an end. */
  for (const std::string &control : {bones.top, bones.bottom}) {
    BKE_pose_channel_find_name(armature.pose, control.c_str())->protectflag |= OB_LOCK_SCALEY;
  }
}

/** The lattice object, as large as the box, a child of the anchor bone. */
Object &add_lattice(bContext *C, const SquashRig &rig, const Box &box)
{
  Main *bmain = CTX_data_main(C);
  Scene *scene = CTX_data_scene(C);
  ViewLayer *view_layer = CTX_data_view_layer(C);
  char name[MAX_ID_NAME];
  BLI_snprintf_utf8(name, sizeof(name), "%s.lattice", rig.armature->id.name + 2);
  Object &ob = *BKE_object_add(bmain, scene, view_layer, OB_LATTICE, name);
  Lattice &lattice = *id_cast<Lattice *>(ob.data);
  BKE_id_rename(*bmain, lattice.id, ob.id.name + 2);
  BKE_lattice_resize(&lattice, ACROSS, ACROSS, LEVELS, nullptr);
  lattice.typew = LATTICE_CURVE;
  lattice.typeu = lattice.typev = KEY_LINEAR;

  Collection *collection = nullptr;
  FOREACH_SCENE_COLLECTION_BEGIN (scene, coll) {
    if (collection == nullptr && BKE_collection_has_object(coll, rig.armature)) {
      collection = coll;
    }
  }
  FOREACH_SCENE_COLLECTION_END;
  if (collection != nullptr) {
    BKE_collection_object_move(bmain, scene, collection, nullptr, &ob);
  }

  /* On the data too: it stays behind without users when the object is deleted by hand. The object
   * can be selected, else Select All and Duplicate leave it out and the copy of the thing would
   * hang on this lattice. */
  for (ID *id : {&ob.id, &lattice.id}) {
    IDP_ReplaceInGroup(IDP_EnsureProperties(id),
                       bke::idprop::create(PROP_SQUASH_LATTICE, 1).release());
  }

  const float3 sides = box.size / float3(ACROSS - 1, ACROSS - 1, LEVELS - 1);
  float4x4 world(rig.axes);
  world.x_axis() *= sides.x;
  world.y_axis() *= sides.y;
  world.z_axis() *= sides.z;
  world.location() = box.centre;

  ob.parent = rig.armature;
  ob.partype = rig.anchor.empty() ? PAROBJECT : PARBONE;
  STRNCPY_UTF8(ob.parsubstr, rig.anchor.c_str());
  ob.parent_bone_head_tail_factor = 1.0f;
  zero_v3(ob.loc);
  unit_m4(ob.parentinv);
  Depsgraph *depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
  const float4x4 parent = BKE_object_calc_parent(depsgraph, scene, &ob);
  const float4x4 inverse = math::invert(parent) * world;
  copy_m4_m4(ob.parentinv, inverse.ptr());
  /* The hooks below are bound against this matrix. */
  copy_m4_m4(ob.runtime->object_to_world.ptr(), world.ptr());
  BKE_collection_object_parented_sort_index_reset(*bmain, ob);
  return ob;
}

/** One Hook modifier per level: the level bone moves its four points. */
void add_hooks(Main &bmain,
               Scene &scene,
               ReportList *reports,
               Object &lattice_ob,
               Object &armature,
               const float4x4 &armature_world,
               const float4x4 &lattice_world,
               const SquashBones &bones)
{
  const Lattice &lattice = *id_cast<const Lattice *>(lattice_ob.data);
  for (const int w : IndexRange(LEVELS)) {
    ModifierData *md = ed::object::modifier_add(
        reports, &bmain, &scene, &lattice_ob, bones.level[w].c_str(), eModifierType_Hook);
    if (md == nullptr) {
      continue;
    }
    HookModifierData &hook = *reinterpret_cast<HookModifierData *>(md);
    hook.object = &armature;
    STRNCPY_UTF8(hook.subtarget, bones.level[w].c_str());
    hook.falloff_type = eHook_Falloff_None;
    hook.indexar_num = ACROSS * ACROSS;
    hook.indexar = MEM_new_array_uninitialized<int>(hook.indexar_num, "hook indexar");
    int i = 0;
    for (const int v : IndexRange(ACROSS)) {
      for (const int u : IndexRange(ACROSS)) {
        hook.indexar[i++] = BKE_lattice_index_from_uvw(&lattice, u, v, w);
      }
    }
    copy_v3_fl3(hook.cent, 0.0f, 0.0f, lattice.fw + w * lattice.dw);
    const Bone &bone = *BKE_armature_find_bone_name(id_cast<bArmature *>(armature.data),
                                                    bones.level[w].c_str());
    const float4x4 bone_world = armature_world * float4x4(bone.arm_mat);
    const float4x4 inverse = math::invert(bone_world) * lattice_world;
    copy_m4_m4(hook.parentinv, inverse.ptr());
  }
}

}  // namespace

int add_squash_stretch(bContext *C,
                       ReportList *reports,
                       const SquashRig &rig,
                       Vector<std::string> &r_lines)
{
  Main *bmain = CTX_data_main(C);
  Scene *scene = CTX_data_scene(C);

  Vector<Object *> meshes;
  for (Object *ob : rig.objects) {
    if (ob->type == OB_MESH) {
      meshes.append(ob);
    }
    else if (ELEM(ob->type, OB_CURVES_LEGACY, OB_SURF, OB_FONT, OB_CURVES, OB_GREASE_PENCIL)) {
      r_lines.append(from_selection::format_name(
          RPT_("Squash and Stretch: skipped for %s - it is not a mesh"),
          from_selection::short_name(*ob)));
    }
  }

  DEG_relations_tag_update(bmain);
  Depsgraph *depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
  const std::optional<Box> box = box_around(depsgraph, meshes, rig.axes);
  if (!box) {
    r_lines.append(RPT_("Squash and Stretch: skipped - the prop is too small"));
    return 0;
  }
  const float4x4 armature_world = DEG_get_evaluated(depsgraph, rig.armature)->object_to_world();
  const int bones_before = BKE_armature_bonelist_count(
      &id_cast<bArmature *>(rig.armature->data)->bonebase);

  const SquashBones bones = add_bones(*bmain, rig, armature_world, *box);
  add_constraints(rig, bones, *box);
  DEG_id_tag_update(&rig.armature->id, ID_RECALC_GEOMETRY | ID_RECALC_TRANSFORM);
  DEG_relations_tag_update(bmain);
  depsgraph = CTX_data_ensure_evaluated_depsgraph(C);

  Object &lattice = add_lattice(C, rig, *box);
  const float4x4 lattice_world = lattice.object_to_world();
  add_hooks(*bmain, *scene, reports, lattice, *rig.armature, armature_world, lattice_world, bones);

  for (Object *ob : meshes) {
    ModifierData *md = ed::object::modifier_add(
        reports, bmain, scene, ob, nullptr, eModifierType_Lattice);
    if (md == nullptr) {
      r_lines.append(from_selection::format_name(
          RPT_("Squash and Stretch: skipped for %s - the modifier cannot be added"),
          from_selection::short_name(*ob)));
      continue;
    }
    reinterpret_cast<LatticeModifierData *>(md)->object = &lattice;
    IDP_ReplaceInGroup(IDP_EnsureProperties(&ob->id),
                       bke::idprop::create(PROP_SQUASH_MODIFIER, md->name).release());
    DEG_id_tag_update(&ob->id, ID_RECALC_GEOMETRY);
  }
  DEG_id_tag_update(&lattice.id, ID_RECALC_TRANSFORM | ID_RECALC_GEOMETRY);
  DEG_relations_tag_update(bmain);

  return BKE_armature_bonelist_count(&id_cast<bArmature *>(rig.armature->data)->bonebase) -
         bones_before;
}

bool is_squash_lattice(const Object &ob)
{
  return ob.type == OB_LATTICE && ob.id.properties != nullptr &&
         IDP_GetPropertyFromGroup(ob.id.properties, PROP_SQUASH_LATTICE) != nullptr;
}

void remove_squash_modifiers(Main *bmain,
                             Scene *scene,
                             ReportList *reports,
                             Object &ob,
                             const Object *armature,
                             const StringRef remembered,
                             Vector<Object *> &r_lattices)
{
  Vector<ModifierData *> mods;
  for (ModifierData &md : ob.modifiers) {
    if (md.type != eModifierType_Lattice) {
      continue;
    }
    Object *lattice = reinterpret_cast<LatticeModifierData *>(&md)->object;
    /* By name also with the lattice of another rig: a copy of the thing made without a copy of its
     * lattice. */
    const bool by_name = !remembered.is_empty() && remembered == StringRef(md.name);
    if (lattice == nullptr) {
      if (by_name) {
        mods.append(&md);
      }
    }
    else if (is_squash_lattice(*lattice) &&
             (by_name || lattice->parent == nullptr || lattice->parent == armature))
    {
      mods.append(&md);
      r_lattices.append_non_duplicates(lattice);
    }
  }
  for (ModifierData *md : mods) {
    ed::object::modifier_remove(reports, bmain, scene, &ob, md);
  }
}

static void delete_lattice(Main *bmain, Scene *scene, Object *ob)
{
  Lattice *lattice = id_cast<Lattice *>(ob->data);
  ed::object::base_free_and_unlink(bmain, scene, ob);
  if (lattice != nullptr && lattice->id.us == 0) {
    BKE_id_delete(bmain, lattice);
  }
}

void delete_squash_lattices(Main *bmain, Scene *scene, const Object *armature)
{
  Vector<Object *> lattices;
  for (Object &ob : bmain->objects) {
    if (ob.parent == armature && is_squash_lattice(ob) && ID_IS_EDITABLE(&ob.id)) {
      lattices.append(&ob);
    }
  }
  for (Object *ob : lattices) {
    delete_lattice(bmain, scene, ob);
  }
}

void delete_unused_squash_lattices(Main *bmain, Scene *scene, const Span<Object *> lattices)
{
  /* Only pointers are compared first: the rig may have taken its lattice with it already. */
  Vector<Object *> unused;
  for (Object &ob : bmain->objects) {
    if (lattices.contains(&ob) && ob.parent == nullptr && ID_IS_EDITABLE(&ob.id)) {
      unused.append(&ob);
    }
  }
  for (const Object &ob : bmain->objects) {
    for (const ModifierData &md : ob.modifiers) {
      if (md.type == eModifierType_Lattice) {
        unused.remove_if([&](const Object *lattice) {
          return reinterpret_cast<const LatticeModifierData *>(&md)->object == lattice;
        });
      }
    }
  }
  for (Object *lattice : unused) {
    delete_lattice(bmain, scene, lattice);
  }
  /* The data of a lattice object the user deleted. */
  Vector<Lattice *> left_data;
  for (Lattice &lattice : bmain->lattices) {
    if (lattice.id.us == 0 && ID_IS_EDITABLE(&lattice.id) && lattice.id.properties != nullptr &&
        IDP_GetPropertyFromGroup(lattice.id.properties, PROP_SQUASH_LATTICE) != nullptr)
    {
      left_data.append(&lattice);
    }
  }
  for (Lattice *lattice : left_data) {
    BKE_id_delete(bmain, lattice);
  }
}

}  // namespace blender::ed::armature::from_mesh
