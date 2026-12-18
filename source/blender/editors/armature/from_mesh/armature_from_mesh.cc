/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): the operator, FIRST PLAIN FORM. It proves that the parts of
 * this folder fit together inside the program:
 *   selected meshes -> gather -> centre line (contraction) -> graph clean-up -> chain split
 *   (PLACEHOLDER, see from_mesh_plain.cc) -> armature object -> weights -> mesh parented.
 *
 * Not here yet (part 2 and the UX round): menu entries, symmetry, palm, spacing, hubs, junction
 * placing, method choice, names, colors by side, variation, the Remove operator, the `bfa_rig_*`
 * custom properties, progress display.
 *
 * Weights: `AUTO` goes through the existing parenting code with automatic weights (bone heat);
 * `OWN` parents with empty groups and fills them with #smooth_weights of this folder, which also
 * works on loose shells and open meshes where bone heat fails.
 */

#include "BLI_math_matrix.hh"
#include "BLI_math_vector.hh"

#include "BKE_context.hh"
#include "BKE_deform.hh"
#include "BKE_layer.hh"
#include "BKE_main.hh"
#include "BKE_mesh.hh"
#include "BKE_object.hh"
#include "BKE_report.hh"

#include "DNA_mesh_types.h"
#include "DNA_meshdata_types.h"
#include "DNA_object_types.h"
#include "DNA_scene_types.h"

#include "DEG_depsgraph.hh"
#include "DEG_depsgraph_build.hh"

#include "RNA_access.hh"
#include "RNA_builder.hh"
#include "RNA_define.hh"

#include "WM_api.hh"
#include "WM_types.hh"

#include "ED_object.hh"
#include "ED_screen.hh"

#include "from_mesh.hh"
#include "from_mesh_intern.hh"

namespace blender {

using namespace ed::armature::from_mesh;

namespace {

enum class WeightMode {
  Auto = 0,
  Own = 1,
  None = 2,
};

/** Bones as capsules for the own weights. Bones that start at the same place share a joint. */
static Vector<WeightBone> weight_bones(Span<BoneSpec> bones)
{
  Vector<float3> joints;
  auto joint_id = [&](const float3 &p) {
    for (const int i : joints.index_range()) {
      if (joints[i] == p) {
        return i;
      }
    }
    joints.append(p);
    return int(joints.size()) - 1;
  };
  Vector<WeightBone> out;
  for (const BoneSpec &b : bones) {
    WeightBone w;
    w.head = b.head;
    w.tail = b.tail;
    w.radius_head = b.radius_head;
    w.radius_tail = b.radius_tail;
    w.joint_head = joint_id(b.head);
    w.joint_tail = joint_id(b.tail);
    out.append(w);
  }
  return out;
}

/** Fill the vertex groups of `ob` (already made by parenting with empty groups). */
static void write_own_weights(Object &ob, Span<BoneSpec> bones, Span<WeightBone> capsules)
{
  Mesh &mesh = *id_cast<Mesh *>(ob.data);
  const float4x4 object_to_world = ob.object_to_world();
  Array<float3> world(mesh.verts_num);
  const Span<float3> local = mesh.vert_positions();
  for (const int i : local.index_range()) {
    world[i] = math::transform_point(object_to_world, local[i]);
  }
  const VertexWeights weights = smooth_weights(world, capsules);
  Array<int> group_of_bone(bones.size());
  for (const int b : bones.index_range()) {
    group_of_bone[b] = BKE_id_defgroup_name_index(&mesh.id, bones[b].name);
  }
  MutableSpan<MDeformVert> dverts = mesh.deform_verts_for_write();
  for (const int i : IndexRange(mesh.verts_num)) {
    BKE_defvert_clear(&dverts[i]);
    for (int k = 0; k < MAX_INFLUENCES; k++) {
      const int b = weights.bone[i][k];
      if (b >= 0 && group_of_bone[b] >= 0) {
        BKE_defvert_add_index_notest(&dverts[i], group_of_bone[b], weights.weight[i][k]);
      }
    }
  }
  DEG_id_tag_update(&mesh.id, ID_RECALC_GEOMETRY);
}

static wmOperatorStatus armature_from_mesh_exec(bContext *C, wmOperator *op)
{
  Main *bmain = CTX_data_main(C);
  Scene *scene = CTX_data_scene(C);
  ViewLayer *view_layer = CTX_data_view_layer(C);

  Vector<Object *> meshes;
  CTX_DATA_BEGIN (C, Object *, ob, selected_editable_objects) {
    if (ob->type == OB_MESH) {
      meshes.append(ob);
    }
  }
  CTX_DATA_END;
  if (meshes.is_empty()) {
    BKE_report(op->reports, RPT_ERROR, "Select at least one mesh object");
    return OPERATOR_CANCELLED;
  }

  const double t_start = now_seconds();
  Depsgraph *depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
  const GatheredMesh gathered = gather_meshes(*depsgraph, meshes);
  if (gathered.tris.is_empty()) {
    BKE_report(op->reports, RPT_ERROR, "The selected meshes have no faces");
    return OPERATOR_CANCELLED;
  }
  const PlainRig rig = make_plain_rig({gathered.positions, gathered.tris},
                                      RNA_float_get(op->ptr, "detail"));
  if (!rig.finished || rig.bones.is_empty()) {
    BKE_report(op->reports, RPT_ERROR, "No centre line found in the selected meshes");
    return OPERATOR_CANCELLED;
  }

  BuildParams params;
  Object *armature = build_armature_object(
      *bmain, *scene, *view_layer, "Armature", float4x4::identity(), rig.bones, params);

  const WeightMode mode = WeightMode(RNA_enum_get(op->ptr, "weights"));
  if (mode != WeightMode::None) {
    const Vector<WeightBone> capsules = weight_bones(rig.bones);
    for (Object *mesh_ob : meshes) {
      const ed::object::eParentType type = mode == WeightMode::Auto ?
                                               ed::object::PAR_ARMATURE_AUTO :
                                               ed::object::PAR_ARMATURE_NAME;
      ed::object::parent_set(op->reports, C, scene, mesh_ob, armature, type, false, false, nullptr);
      if (mode == WeightMode::Own) {
        write_own_weights(*mesh_ob, rig.bones, capsules);
      }
    }
  }

  DEG_relations_tag_update(bmain);
  DEG_id_tag_update(&scene->id, ID_RECALC_SELECT);
  WM_event_add_notifier(C, NC_OBJECT | ND_DRAW, nullptr);
  WM_event_add_notifier(C, NC_SCENE | ND_OB_ACTIVE, scene);
  BKE_reportf(op->reports,
              RPT_INFO,
              "Armature from Mesh: %d bones in %.2f s",
              int(rig.bones.size()),
              now_seconds() - t_start);
  return OPERATOR_FINISHED;
}

}  // namespace

void OBJECT_OT_armature_from_mesh(wmOperatorType *ot)
{
  ot->name = "Armature from Mesh";
  ot->idname = "OBJECT_OT_armature_from_mesh";
  ot->description = "Make an armature along the centre lines of the selected meshes";

  ot->exec = armature_from_mesh_exec;
  ot->poll = ED_operator_objectmode;
  ot->flag = OPTYPE_REGISTER | OPTYPE_UNDO;

  static const EnumPropertyItem weight_items[] = {
      {int(WeightMode::Auto),
       "AUTO",
       0,
       "Automatic Weights",
       "Bone heat weights of the existing parenting code"},
      {int(WeightMode::Own),
       "OWN",
       0,
       "Own Weights",
       "Smooth weights from the distance to the bones, also for loose or open meshes"},
      {int(WeightMode::None), "NONE", 0, "No Weights", "Make the armature only"},
  };

  rna::StructBuilder srna = ot->srna;
  srna.add_float("detail", PROP_FACTOR)
      .label("Detail")
      .description("0 = few branches (strong pruning), 1 = keep nearly everything")
      .default_value(0.6f)
      .range(0.0f, 1.0f);
  srna.add_enum("weights")
      .label("Weights")
      .description("How the mesh is weighted to the new bones")
      .items(weight_items)
      .default_value(int(WeightMode::Auto));
}

}  // namespace blender
