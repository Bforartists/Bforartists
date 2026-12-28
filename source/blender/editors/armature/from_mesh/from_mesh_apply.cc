/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh, "Apply Transforms" (#7373). Importers leave objects turned by a
 * quarter and scaled by 0.01 or 100, and a mesh with such values under an armature causes trouble
 * later.
 *
 * Invariants:
 * - It runs after the rig is built, bound and weighted. The analysis never reads applied
 *   coordinates (that changes rounding and flips rigs), so the rig is the same with the option on
 *   or off.
 * - Nothing moves in world space. An object's own matrix is `location * rotation * scale`, after
 *   the parent. So `rotation * scale` moves into the data, and nothing else of the object matrix
 *   changes: parent, parent inverse, location. Children and stored old parents (Remove gives them
 *   back) get the same matrix put in front of their parent inverse. No matrix is decomposed.
 * - A mesh is skipped with a notice, never an error, when that promise can not be kept. A mesh
 *   with modifiers is measured before and after and put back bit for bit when they differ.
 */

#include <algorithm>
#include <cfloat>
#include <cmath>
#include <optional>

#include "BLI_array.hh"
#include "BLI_bounds.hh"
#include "BLI_generic_array.hh"
#include "BLI_index_mask.hh"
#include "BLI_kdtree_new.hh"
#include "BLI_listbase.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_matrix_c.hh"
#include "BLI_math_rotation_c.hh"
#include "BLI_math_vector.hh"
#include "BLI_math_vector_c.hh"

#include "BLT_translation.hh"

#include "BKE_anim_data.hh"
#include "BKE_armature.hh"
#include "BKE_attribute.hh"
#include "BKE_constraint.h"
#include "BKE_context.hh"
#include "BKE_fcurve_driver.h"
#include "BKE_geometry_set.hh"
#include "BKE_lib_id.hh"
#include "BKE_library.hh"
#include "BKE_main.hh"
#include "BKE_mesh.hh"
#include "BKE_modifier.hh"
#include "BKE_object.hh"
#include "BKE_object_types.hh"

#include "DNA_anim_types.h"
#include "DNA_armature_types.h"
#include "DNA_constraint_types.h"
#include "DNA_key_types.h"
#include "DNA_mesh_types.h"
#include "DNA_modifier_types.h"
#include "DNA_object_types.h"

#include "DEG_depsgraph.hh"
#include "DEG_depsgraph_query.hh"

/* BFA - short object names in the notices, as in the other lines about objects. */
#include "../from_selection/from_selection.hh"
#include "from_mesh_apply.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** A matrix this near to identity has nothing to apply. */
constexpr float IDENTITY_EPSILON = 1e-6f;

bool is_identity_3x3(const float3x3 &m)
{
  for (int a = 0; a < 3; a++) {
    for (int b = 0; b < 3; b++) {
      if (std::abs(m[a][b] - (a == b ? 1.0f : 0.0f)) > IDENTITY_EPSILON) {
        return false;
      }
    }
  }
  return true;
}

/** Rotation and scale of the object's own values, deltas included (as Object > Apply). */
float3x3 rotation_scale(const Object &ob)
{
  float m[3][3];
  BKE_object_to_mat3(&ob, m);
  return float3x3(m);
}

void clear_scale(Object &ob)
{
  copy_v3_fl(ob.scale, 1.0f);
  copy_v3_fl(ob.dscale, 1.0f);
}

void clear_rotation(Object &ob)
{
  zero_v3(ob.rot);
  zero_v3(ob.drot);
  unit_qt(ob.quat);
  unit_qt(ob.dquat);
  unit_axis_angle(ob.rotAxis, &ob.rotAngle);
  unit_axis_angle(ob.drotAxis, &ob.drotAngle);
}

void multiply_parent_inverse(const float4x4 &left, float parentinv[4][4])
{
  const float4x4 result = left * float4x4(parentinv);
  copy_m4_m4(parentinv, result.ptr());
}

bool parented_as_object(const int partype)
{
  return ELEM(partype, PAROBJECT, PARSKEL);
}

bool is_rotation_or_scale_path(const char *path)
{
  if (path == nullptr) {
    return true;
  }
  const StringRef p = path;
  for (const char *part : {"rotation", "scale", "matrix", "dimensions", "bound_box"}) {
    if (p.find(part) != StringRef::not_found) {
      return true;
    }
  }
  return false;
}

/** Rotation or scale of \a ob change over time. */
bool has_animated_transform(Object &ob)
{
  bool found = false;
  BKE_fcurves_id_cb(&ob.id, [&](ID * /*id*/, FCurve *fcu) {
    const StringRef path = fcu->rna_path();
    for (const char *prefix : {"rotation", "scale", "delta_rotation", "delta_scale"}) {
      found |= path.startswith(prefix);
    }
  });
  return found;
}

bool has_enabled_constraint(const Object &ob)
{
  for (const bConstraint &con : ob.constraints) {
    if ((con.flag & (CONSTRAINT_DISABLE | CONSTRAINT_OFF)) == 0) {
      return true;
    }
  }
  return false;
}

struct IdSearch {
  const ID *wanted;
  bool found;
};

/**
 * Something outside the object reads its rotation or scale: a constraint, a driver or a modifier
 * of another object (a Mirror or an Array that uses it). Modifiers that only read the other
 * object's surface in world space are fine.
 */
bool transform_is_used(Main &bmain, Object &ob)
{
  IdSearch search = {&ob.id, false};
  auto constraint_cb = [](bConstraint * /*con*/, ID **idpoin, bool /*is_reference*/, void *data) {
    IdSearch &s = *static_cast<IdSearch *>(data);
    s.found |= *idpoin == s.wanted;
  };
  for (Object &other : bmain.objects) {
    if (&other == &ob) {
      continue;
    }
    BKE_constraints_id_loop(&other.constraints, constraint_cb, IDWALK_NOP, &search);
    if (other.pose != nullptr) {
      for (bPoseChannel &pchan : other.pose->chanbase) {
        BKE_constraints_id_loop(&pchan.constraints, constraint_cb, IDWALK_NOP, &search);
      }
    }
    for (ModifierData &md : other.modifiers) {
      if (ELEM(md.type,
               eModifierType_Boolean,
               eModifierType_Shrinkwrap,
               eModifierType_DataTransfer,
               eModifierType_SurfaceDeform))
      {
        continue;
      }
      const ModifierTypeInfo *info = BKE_modifier_get_info(ModifierType(md.type));
      if (info->foreach_ID_link != nullptr) {
        info->foreach_ID_link(
            &md,
            &other,
            [](void *data, Object * /*ob*/, ID **idpoin, const LibraryForeachIDCallbackFlag) {
              IdSearch &s = *static_cast<IdSearch *>(data);
              s.found |= *idpoin == s.wanted;
            },
            &search);
      }
    }
  }
  if (search.found) {
    return true;
  }
  bool driven = false;
  BKE_fcurves_main_cb(&bmain, [&](ID * /*id*/, FCurve *fcu) {
    if (fcu->driver == nullptr) {
      return;
    }
    for (DriverVar &dvar : fcu->driver->variables) {
      DRIVER_TARGETS_USED_LOOPER_BEGIN (&dvar) {
        if (dtar->id != &ob.id) {
          continue;
        }
        driven |= dvar.type == DVAR_TYPE_ROT_DIFF ||
                  (dvar.type == DVAR_TYPE_TRANSFORM_CHAN && !ELEM(dtar->transChan,
                                                                  DTAR_TRANSCHAN_LOCX,
                                                                  DTAR_TRANSCHAN_LOCY,
                                                                  DTAR_TRANSCHAN_LOCZ)) ||
                  (dvar.type == DVAR_TYPE_SINGLE_PROP &&
                   is_rotation_or_scale_path(dtar->rna_path));
      }
      DRIVER_TARGETS_LOOPER_END;
    }
  });
  return driven;
}

/** Why the values of \a ob stay, or null. Modifiers are measured later, see #apply_to_mesh. */
const char *reason_to_keep(Main &bmain, Object &ob)
{
  Mesh &mesh = *id_cast<Mesh *>(ob.data);
  int users = 0;
  for (const Object &other : bmain.objects) {
    users += other.data == ob.data;
  }
  if (users > 1) {
    return RPT_("Apply Transforms: skipped for %s - its mesh data is used by other objects");
  }
  if (!ID_IS_EDITABLE(&ob.id) || !ID_IS_EDITABLE(&mesh.id) || ID_IS_OVERRIDE_LIBRARY(&ob.id) ||
      ID_IS_OVERRIDE_LIBRARY(&mesh.id))
  {
    return RPT_("Apply Transforms: skipped for %s - it is linked or a library override");
  }
  if (has_animated_transform(ob)) {
    return RPT_("Apply Transforms: skipped for %s - its rotation or scale is animated or driven");
  }
  if (has_enabled_constraint(ob)) {
    return RPT_("Apply Transforms: skipped for %s - it has constraints");
  }
  if (from_selection::is_flat(float4x4(rotation_scale(ob)))) {
    return RPT_("Apply Transforms: skipped for %s - it is scaled flat");
  }
  if (!BLI_listbase_is_empty(&ob.particlesystem)) {
    return RPT_("Apply Transforms: skipped for %s - it has a particle system");
  }
  for (const ModifierData &md : ob.modifiers) {
    if (md.type == eModifierType_Multires) {
      return RPT_("Apply Transforms: skipped for %s - it has a Multiresolution modifier");
    }
  }
  if (ob.transflag & (OB_DUPLIVERTS | OB_DUPLIFACES)) {
    return RPT_("Apply Transforms: skipped for %s - it instances its children");
  }
  for (const Object &child : bmain.objects) {
    if (child.parent != &ob) {
      continue;
    }
    if (child.partype == PARVERT3) {
      return RPT_(
          "Apply Transforms: skipped for %s - an object is parented to three of its "
          "vertices");
    }
    if (parented_as_object(child.partype) && !ID_IS_EDITABLE(&child.id)) {
      return RPT_("Apply Transforms: skipped for %s - a linked object is parented to it");
    }
  }
  if (transform_is_used(bmain, ob)) {
    return RPT_("Apply Transforms: skipped for %s - another object uses its rotation or scale");
  }
  return nullptr;
}

/**
 * The modifiers must be measured. An Armature modifier is at rest or works in the space of its
 * armature, the result does not depend on where the coordinates are stored.
 */
bool needs_measure(const Object &ob)
{
  for (const ModifierData &md : ob.modifiers) {
    if (md.type != eModifierType_Armature && (md.mode & eModifierMode_Realtime)) {
      return true;
    }
  }
  return false;
}

/** A modifier that only renders can not be measured; these few give the same shape either way. */
bool has_unmeasurable_modifier(const Object &ob)
{
  for (const ModifierData &md : ob.modifiers) {
    if ((md.mode & eModifierMode_Realtime) || !(md.mode & eModifierMode_Render)) {
      continue;
    }
    if (!ELEM(md.type,
              eModifierType_Armature,
              eModifierType_Subsurf,
              eModifierType_Triangulate,
              eModifierType_EdgeSplit,
              eModifierType_WeightedNormal))
    {
      return true;
    }
  }
  return false;
}

/** The evaluated vertices in world space; nothing with instances, which are not measured. */
std::optional<Array<float3>> evaluated_world_vertices(bContext *C, Object &ob)
{
  const Depsgraph *depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
  const Object *ob_eval = DEG_get_evaluated(depsgraph, &ob);
  if (ob_eval->runtime->geometry_set_eval != nullptr &&
      ob_eval->runtime->geometry_set_eval->has_instances())
  {
    return std::nullopt;
  }
  const Mesh *mesh = BKE_object_get_evaluated_mesh(ob_eval);
  if (mesh == nullptr) {
    return std::nullopt;
  }
  const float4x4 matrix = ob_eval->object_to_world();
  Array<float3> out(mesh->verts_num);
  const Span<float3> positions = mesh->vert_positions();
  for (const int i : out.index_range()) {
    out[i] = math::transform_point(matrix, positions[i]);
  }
  return out;
}

/**
 * The same points, in any order (a flipped face can change the order of the points a modifier
 * makes). The tolerance is a share of the size, never below the float step at that distance.
 */
bool same_points(const Span<float3> before, const Span<float3> after)
{
  if (before.size() != after.size()) {
    return false;
  }
  if (before.is_empty()) {
    return true;
  }
  const Bounds<float3> box = *bounds::min_max(before);
  const float far = math::reduce_max(math::max(math::abs(box.min), math::abs(box.max)));
  const float limit = std::max(1e-4f * math::distance(box.min, box.max), 8.0f * FLT_EPSILON * far);
  auto covered = [&](const Span<float3> points, const Span<float3> by) {
    const KDTree<float3> tree(by);
    for (const float3 &p : points) {
      if (math::distance(by[tree.find_nearest(p)], p) > limit) {
        return false;
      }
    }
    return true;
  };
  return covered(before, after) && covered(after, before);
}

/** What #transform_mesh changes, to put it back bit for bit. */
struct MeshBackup {
  Array<float3> positions;
  Vector<Array<float3>> keys;
  std::optional<bke::AttributeMetaData> normal_meta;
  GArray<> normals;
  float loc_rot_scale[3][4];
  float quat[4], dquat[4], axis[3], daxis[3], angle, dangle;

  MeshBackup(const Object &ob, const Mesh &mesh) : positions(mesh.vert_positions())
  {
    if (mesh.key != nullptr) {
      for (const KeyBlock &kb : mesh.key->block) {
        keys.append(Array<float3>(Span(static_cast<const float3 *>(kb.data), kb.totelem)));
      }
    }
    normal_meta = mesh.attributes().lookup_meta_data("custom_normal");
    if (normal_meta) {
      const bke::GAttributeReader reader = mesh.attributes().lookup("custom_normal");
      normals = GArray<>(reader.varray.type(), reader.varray.size());
      reader.varray.materialize(normals.data());
    }
    copy_v3_v3(loc_rot_scale[0], ob.scale);
    copy_v3_v3(loc_rot_scale[1], ob.dscale);
    copy_v3_v3(loc_rot_scale[2], ob.rot);
    loc_rot_scale[0][3] = ob.drot[0];
    loc_rot_scale[1][3] = ob.drot[1];
    loc_rot_scale[2][3] = ob.drot[2];
    copy_qt_qt(quat, ob.quat);
    copy_qt_qt(dquat, ob.dquat);
    copy_v3_v3(axis, ob.rotAxis);
    copy_v3_v3(daxis, ob.drotAxis);
    angle = ob.rotAngle;
    dangle = ob.drotAngle;
  }

  void restore(Object &ob, Mesh &mesh, const bool flipped) const
  {
    if (flipped) {
      bke::mesh_flip_faces(mesh, IndexMask(mesh.faces_num));
    }
    mesh.vert_positions_for_write().copy_from(positions);
    if (mesh.key != nullptr) {
      int i = 0;
      for (KeyBlock &kb : mesh.key->block) {
        MutableSpan(static_cast<float3 *>(kb.data), kb.totelem).copy_from(keys[i++]);
      }
    }
    if (normal_meta) {
      bke::MutableAttributeAccessor attributes = mesh.attributes_for_write();
      attributes.remove("custom_normal");
      attributes.add("custom_normal",
                     normal_meta->domain,
                     normal_meta->data_type,
                     bke::AttributeInitVArray(GVArray::from_span(normals)));
    }
    mesh.tag_positions_changed();
    copy_v3_v3(ob.scale, loc_rot_scale[0]);
    copy_v3_v3(ob.dscale, loc_rot_scale[1]);
    copy_v3_v3(ob.rot, loc_rot_scale[2]);
    ob.drot[0] = loc_rot_scale[0][3];
    ob.drot[1] = loc_rot_scale[1][3];
    ob.drot[2] = loc_rot_scale[2][3];
    copy_qt_qt(ob.quat, quat);
    copy_qt_qt(ob.dquat, dquat);
    copy_v3_v3(ob.rotAxis, axis);
    copy_v3_v3(ob.drotAxis, daxis);
    ob.rotAngle = angle;
    ob.drotAngle = dangle;
  }
};

/** The same steps as Object > Apply takes for a mesh. True when the faces were flipped. */
bool transform_mesh(Object &ob, Mesh &mesh, const float3x3 &matrix)
{
  const float4x4 m = float4x4(matrix);
  bke::mesh_custom_normals_to_free(mesh);
  bke::mesh_transform(mesh, m, true);
  const bool flip = math::determinant(m) < 0.0f;
  if (flip) {
    bke::mesh_flip_faces(mesh, IndexMask(mesh.faces_num));
  }
  bke::mesh_custom_normals_to_tangent_space(mesh);
  clear_rotation(ob);
  clear_scale(ob);
  DEG_id_tag_update(&mesh.id, ID_RECALC_GEOMETRY);
  if (mesh.key != nullptr) {
    DEG_id_tag_update(&mesh.key->id, ID_RECALC_GEOMETRY);
  }
  DEG_id_tag_update(&ob.id, ID_RECALC_TRANSFORM | ID_RECALC_GEOMETRY);
  return flip;
}

/** \a matrix moved from the object into its data: what hangs on it stays where it is. */
void compensate(Main &bmain,
                const Object &ob,
                const float4x4 &matrix,
                const Span<ParentKeys> record_keys)
{
  for (Object &other : bmain.objects) {
    /* A parent of one vertex only gives its place, which did not change. */
    if (other.parent == &ob && parented_as_object(other.partype)) {
      multiply_parent_inverse(matrix, other.parentinv);
      DEG_id_tag_update(&other.id, ID_RECALC_TRANSFORM);
    }
    if (!ID_IS_EDITABLE(&other.id)) {
      continue;
    }
    for (const ParentKeys &keys : record_keys) {
      ParentRecord record;
      if (read_parent_record(other, record, keys) && record.parent == &ob &&
          parented_as_object(record.partype))
      {
        multiply_parent_inverse(matrix, record.parentinv);
        write_parent_record(other, record, keys);
      }
    }
  }
}

/** The reason when \a ob was left as it is, else null. \a r_applied: it had values to apply. */
const char *apply_to_mesh(bContext *C,
                          Object &ob,
                          const Span<ParentKeys> record_keys,
                          bool &r_applied)
{
  Main &bmain = *CTX_data_main(C);
  const float3x3 matrix = rotation_scale(ob);
  if (is_identity_3x3(matrix)) {
    return nullptr;
  }
  if (const char *reason = reason_to_keep(bmain, ob)) {
    return reason;
  }
  const char *modifier_reason = RPT_(
      "Apply Transforms: skipped for %s - a modifier would change its result");
  if (has_unmeasurable_modifier(ob)) {
    return modifier_reason;
  }
  Mesh &mesh = *id_cast<Mesh *>(ob.data);
  if (!needs_measure(ob)) {
    transform_mesh(ob, mesh, matrix);
  }
  else {
    const std::optional<Array<float3>> before = evaluated_world_vertices(C, ob);
    if (!before) {
      return modifier_reason;
    }
    const MeshBackup backup(ob, mesh);
    const bool flipped = transform_mesh(ob, mesh, matrix);
    const std::optional<Array<float3>> after = evaluated_world_vertices(C, ob);
    if (!after || !same_points(*before, *after)) {
      backup.restore(ob, mesh, flipped);
      DEG_id_tag_update(&mesh.id, ID_RECALC_GEOMETRY);
      DEG_id_tag_update(&ob.id, ID_RECALC_TRANSFORM | ID_RECALC_GEOMETRY);
      return modifier_reason;
    }
  }
  compensate(bmain, ob, float4x4(matrix), record_keys);
  r_applied = true;
  return nullptr;
}

/** What a bone parent contributes besides the armature: the bone at rest, at its head or tail. */
float4x4 bone_matrix(const Bone &bone, const float head_tail_factor)
{
  float4x4 m(bone.arm_mat);
  m.location() += float3(m.y_axis()) * bone.length * head_tail_factor;
  return m;
}

/**
 * The new armature: it has no animation and no constraints, only values when it took over the
 * parent of the mesh or the heading of a mesh turned in Object Mode. X-Mirror works about the
 * local X of an armature, so a symmetric rig whose plane is not the X it would get keeps its
 * rotation and applies only its scale.
 */
void apply_to_armature(Main &bmain,
                       const ApplyRig &rig,
                       const bool tell,
                       Vector<std::string> &r_lines)
{
  Object &ob = *rig.armature;
  bArmature &arm = *id_cast<bArmature *>(ob.data);
  const float3x3 full = rotation_scale(ob);
  if (is_identity_3x3(full) || from_selection::is_flat(float4x4(full)) ||
      math::determinant(full) < 0.0f)
  {
    /* Negative: under a mirrored parent. Bones can not be mirrored by their matrix. */
    return;
  }
  float3x3 matrix = full;
  bool keep_rotation = false;
  if (rig.symmetric) {
    float4x4 basis;
    BKE_object_to_mat4(&ob, basis.ptr());
    const float4x4 without = rig.armature_world * math::invert(basis) *
                             math::from_location<float4x4>(basis.location());
    keep_rotation = std::abs(math::dot(math::normalize(float3(without.x_axis())),
                                       math::normalize(rig.plane_normal))) < 0.9999f;
  }
  if (keep_rotation) {
    float scale[3][3];
    BKE_object_scale_to_mat3(&ob, scale);
    matrix = float3x3(scale);
    /* Without a mesh that had values, the rotation does not come from the user's: a shape that
     * faces along X is mirrored across Y. Nothing to tell then. */
    if (tell) {
      r_lines.append(from_selection::format_name(
          RPT_("Apply Transforms: rotation of %s kept - X-Mirror needs it"),
          from_selection::short_name(ob)));
    }
    if (is_identity_3x3(matrix)) {
      return;
    }
  }
  /* Bone matrices hold no scale: children of bones need the difference. */
  Vector<std::pair<Object *, float4x4>> on_bones;
  for (Object &child : bmain.objects) {
    if (child.parent == &ob && child.partype == PARBONE) {
      if (const Bone *bone = BKE_armature_find_bone_name(&arm, child.parsubstr)) {
        on_bones.append(
            {&child, float4x4(matrix) * bone_matrix(*bone, child.parent_bone_head_tail_factor)});
      }
    }
  }
  BKE_armature_transform(&arm, float4x4(matrix).ptr(), true);
  if (!keep_rotation) {
    clear_rotation(ob);
  }
  clear_scale(ob);
  for (const auto &[child, before] : on_bones) {
    const Bone *bone = BKE_armature_find_bone_name(&arm, child->parsubstr);
    multiply_parent_inverse(math::invert(bone_matrix(*bone, child->parent_bone_head_tail_factor)) *
                                before,
                            child->parentinv);
    DEG_id_tag_update(&child->id, ID_RECALC_TRANSFORM);
  }
  for (Object &child : bmain.objects) {
    if (child.parent == &ob && parented_as_object(child.partype)) {
      multiply_parent_inverse(float4x4(matrix), child.parentinv);
      DEG_id_tag_update(&child.id, ID_RECALC_TRANSFORM);
    }
  }
  DEG_id_tag_update(&arm.id, ID_RECALC_GEOMETRY | ID_RECALC_SYNC_TO_EVAL);
  DEG_id_tag_update(&ob.id, ID_RECALC_TRANSFORM | ID_RECALC_GEOMETRY);
}

}  // namespace

Vector<std::string> apply_transforms(bContext *C,
                                     const ApplyRig &rig,
                                     const Span<Object *> meshes,
                                     const Span<ParentKeys> record_keys)
{
  Vector<std::string> lines;
  bool kept = false, applied = false;
  for (const int i : meshes.index_range()) {
    Object &ob = *meshes[i];
    if (const char *reason = apply_to_mesh(C, ob, record_keys, applied)) {
      lines.append(from_selection::format_name(reason, from_selection::short_name(ob)));
      /* The first is the rigged mesh. When it keeps its values, the armature keeps its too. */
      kept |= i == 0;
    }
  }
  if (!kept) {
    apply_to_armature(*CTX_data_main(C), rig, applied, lines);
  }
  return lines;
}

}  // namespace blender::ed::armature::from_mesh
