/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): TEMPORARY TEST HOOK. Remove this file, its line in
 * `CMakeLists.txt`, its declaration in `armature_intern.hh` and its registration in
 * `armature_ops.cc` before the pull request.
 *
 * `bpy.ops.object.armature_from_mesh_port_test(step=..., filepath=...)` runs ONE step of the
 * port on the selected meshes (world space, evaluated, like the Python prototype sees them) and
 * writes the result as JSON, so `port/compare.py` can compare it with the Python reference.
 * Steps: CONTRACT, VOXEL (raw centre line), GRAPH (centre line + graph clean-up), PIECES
 * (assembly rig), WEIGHTS (plain rig + smooth weights).
 */

#include <algorithm>
#include <cstdio>

#include "BLI_math_vector.hh"

#include "BKE_context.hh"
#include "BKE_report.hh"

#include "DNA_object_types.h"

#include "DEG_depsgraph_query.hh"

#include "RNA_access.hh"
#include "RNA_builder.hh"
#include "RNA_define.hh"

#include "WM_api.hh"
#include "WM_types.hh"

#include "ED_screen.hh"

#include "from_mesh.hh"
#include "from_mesh_intern.hh"
#include "from_mesh_rig.hh"

namespace blender {

using namespace ed::armature::from_mesh;

namespace {

enum class TestStep {
  Contract = 0,
  Voxel = 1,
  Graph = 2,
  Pieces = 3,
  Weights = 4,
  Rig = 5,
  Plan = 6,
};

static void write_named(std::FILE *f, const char *key, Span<NamedValue> values)
{
  std::fprintf(f, "\"%s\": {", key);
  for (const int i : values.index_range()) {
    std::fprintf(f, "%s\"%s\": %.9g", i ? ", " : "", values[i].name, values[i].value);
  }
  std::fprintf(f, "}");
}

static void write_skeleton(std::FILE *f,
                           Span<float3> positions,
                           Span<float> radii,
                           Span<int2> edges,
                           Span<NamedValue> timing,
                           Span<NamedValue> info)
{
  std::fprintf(f, "{\"nodes\": [");
  for (const int i : positions.index_range()) {
    std::fprintf(f,
                 "%s[%.7g, %.7g, %.7g, %.7g]",
                 i ? ", " : "",
                 positions[i].x,
                 positions[i].y,
                 positions[i].z,
                 radii[i]);
  }
  std::fprintf(f, "], \"edges\": [");
  for (const int i : edges.index_range()) {
    std::fprintf(f, "%s[%d, %d]", i ? ", " : "", edges[i].x, edges[i].y);
  }
  std::fprintf(f, "], ");
  write_named(f, "timing", timing);
  std::fprintf(f, ", ");
  write_named(f, "info", info);
  std::fprintf(f, "}\n");
}

static wmOperatorStatus port_test_exec(bContext *C, wmOperator *op)
{
  Vector<Object *> meshes;
  CTX_DATA_BEGIN (C, Object *, ob, selected_objects) {
    if (ob->type == OB_MESH) {
      meshes.append(ob);
    }
  }
  CTX_DATA_END;
  if (meshes.is_empty()) {
    BKE_report(op->reports, RPT_ERROR, "Select a mesh");
    return OPERATOR_CANCELLED;
  }
  char path[1024];
  RNA_string_get(op->ptr, "filepath", path);
  std::FILE *f = std::fopen(path, "wb");
  if (f == nullptr) {
    BKE_reportf(op->reports, RPT_ERROR, "Cannot write %s", path);
    return OPERATOR_CANCELLED;
  }
  const TestStep step = TestStep(RNA_enum_get(op->ptr, "step"));
  const float detail = RNA_float_get(op->ptr, "detail");
  const bool graph_from_voxel = RNA_boolean_get(op->ptr, "use_voxel");
  const Depsgraph *depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
  const GatheredMesh gm = gather_meshes(*depsgraph, meshes, step == TestStep::Rig);
  const TriMeshRef mesh{gm.positions, gm.tris};
  const double t_start = now_seconds();

  auto raw_line = [&](const bool voxel) {
    if (voxel) {
      VoxelSettings vs;
      /* Same mapping as `graph.centre_line`: Detail 0.6 maps to 0.75. */
      vs.detail = std::clamp(0.75f + 0.625f * (detail - 0.6f), 0.0f, 1.0f);
      vs.turn_angle = RNA_float_get(op->ptr, "turn_degrees") * float(M_PI) / 180.0f;
      return voxel_centre_line(mesh, vs);
    }
    ContractSettings cs;
    cs.detail = detail;
    cs.growth_factor = RNA_float_get(op->ptr, "growth_factor");
    cs.cg_tolerance = RNA_float_get(op->ptr, "cg_tolerance");
    cs.cg_iterations = RNA_int_get(op->ptr, "cg_iterations");
    return contract_centre_line(mesh, cs);
  };

  switch (step) {
    case TestStep::Contract:
    case TestStep::Voxel: {
      const CentreLine line = raw_line(step == TestStep::Voxel);
      write_skeleton(f, line.positions, line.radii, line.edges, line.timing, line.info);
      break;
    }
    case TestStep::Graph: {
      const CentreLine line = raw_line(graph_from_voxel);
      Vector<NamedValue> timing = line.timing;
      double t0 = now_seconds();
      Graph g = graph_from_centre_line(line);
      const SurfaceBVH bvh(mesh.positions, mesh.tris);
      inside_radii(g, bvh);
      timing.append({"inside_radii", now_seconds() - t0});
      t0 = now_seconds();
      const int joins = join_graph_pieces(g, mesh);
      finish_radii(g);
      timing.append({"join", now_seconds() - t0});
      t0 = now_seconds();
      if (!graph_from_voxel) {
        refine_centre(g, bvh);
        finish_radii(g);
      }
      timing.append({"refine", now_seconds() - t0});
      timing.append({"graph_total", now_seconds() - t_start});
      /* Live nodes only, like `pipeline.graph_to_skel`. */
      Vector<int> live, new_id(g.size(), -1);
      for (const int i : g.P.index_range()) {
        if (!g.adj[i].is_empty()) {
          new_id[i] = live.size();
          live.append(i);
        }
      }
      Vector<float3> pos;
      Vector<float> rad;
      Vector<int2> edges;
      for (const int i : live) {
        pos.append(g.P[i]);
        rad.append(g.Rin[i]);
        for (const int j : g.adj[i]) {
          if (i < j) {
            edges.append(int2(new_id[i], new_id[j]));
          }
        }
      }
      Vector<NamedValue> info = line.info;
      info.append({"joins", double(joins)});
      write_skeleton(f, pos, rad, edges, timing, info);
      break;
    }
    case TestStep::Pieces: {
      float3 lo = gm.positions[0], hi = gm.positions[0];
      for (const float3 &p : gm.positions) {
        lo = math::min(lo, p);
        hi = math::max(hi, p);
      }
      const float diag = math::distance(lo, hi);
      Assembly assembly;
      const double t0 = now_seconds();
      const bool detected = detect_assembly(mesh, diag, RNA_boolean_get(op->ptr, "forced"), assembly);
      std::fprintf(f, "{\"detected\": %s", detected ? "true" : "false");
      if (detected) {
        const AssemblyRig rig = build_assembly_rig(mesh, assembly, diag);
        std::fprintf(f, ", \"groups\": %d, \"contacts\": %d, \"bones\": [", rig.groups, rig.contacts);
        for (const int i : rig.bones.index_range()) {
          const PieceBone &b = rig.bones[i];
          std::fprintf(f,
                       "%s[%.7g, %.7g, %.7g, %.7g, %.7g, %.7g, %.7g, %d, %d]",
                       i ? ", " : "",
                       b.head.x,
                       b.head.y,
                       b.head.z,
                       b.tail.x,
                       b.tail.y,
                       b.tail.z,
                       b.radius,
                       b.parent,
                       b.shell);
        }
        std::fprintf(f, "], \"vertex_bone\": [");
        for (const int i : rig.vertex_bone.index_range()) {
          std::fprintf(f, "%s%d", i ? ", " : "", rig.vertex_bone[i]);
        }
        std::fprintf(f, "]");
      }
      std::fprintf(f, ", \"seconds\": %.6f}\n", now_seconds() - t0);
      break;
    }
    case TestStep::Weights: {
      RigOptions ro;
      ro.detail = detail;
      AnalysisInput ai;
      ai.mesh = mesh;
      ai.object_offsets = gm.object_offsets;
      RigResult rig = analyse_rig(ai, ro, {});
      frame_result_to_world(rig, gm.frame);
      /* Joints: bones that start or end at the same place share a joint (as the operator does). */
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
      Vector<WeightBone> bones;
      for (const BoneSpec &b : rig.bones) {
        WeightBone w;
        w.head = b.head;
        w.tail = b.tail;
        w.radius_head = b.radius_head;
        w.radius_tail = b.radius_tail;
        w.joint_head = joint_id(b.head);
        w.joint_tail = joint_id(b.tail);
        bones.append(w);
      }
      const double t0 = now_seconds();
      const VertexWeights smooth = smooth_weights(gm.positions, bones);
      const double t_smooth = now_seconds() - t0;
      const Vector<int> labels = vertex_shells(mesh);
      const double t1 = now_seconds();
      const VertexWeights rigid = rigid_weights(gm.positions, bones, labels);
      const double t_rigid = now_seconds() - t1;
      std::fprintf(f, "{\"bones\": [");
      for (const int i : bones.index_range()) {
        const WeightBone &b = bones[i];
        std::fprintf(f,
                     "%s[%.9g, %.9g, %.9g, %.9g, %.9g, %.9g, %.9g, %.9g, %d, %d]",
                     i ? ", " : "",
                     b.head.x,
                     b.head.y,
                     b.head.z,
                     b.tail.x,
                     b.tail.y,
                     b.tail.z,
                     b.radius_head,
                     b.radius_tail,
                     b.joint_head,
                     b.joint_tail);
      }
      auto dump = [&](const char *name, const VertexWeights &w) {
        std::fprintf(f, "], \"%s_idx\": [", name);
        for (const int i : w.bone.index_range()) {
          std::fprintf(f, "%s%d, %d, %d, %d", i ? ", " : "", w.bone[i][0], w.bone[i][1], w.bone[i][2], w.bone[i][3]);
        }
        std::fprintf(f, "], \"%s_w\": [", name);
        for (const int i : w.weight.index_range()) {
          std::fprintf(f,
                       "%s%.6g, %.6g, %.6g, %.6g",
                       i ? ", " : "",
                       w.weight[i][0],
                       w.weight[i][1],
                       w.weight[i][2],
                       w.weight[i][3]);
        }
      };
      dump("smooth", smooth);
      dump("rigid", rigid);
      std::fprintf(f,
                   "], \"labels\": [");
      for (const int i : labels.index_range()) {
        std::fprintf(f, "%s%d", i ? ", " : "", labels[i]);
      }
      std::fprintf(f, "], \"seconds_smooth\": %.6f, \"seconds_rigid\": %.6f}\n", t_smooth, t_rigid);
      break;
    }
    case TestStep::Plan: {
      VoxelSettings vs;
      vs.plan_samples = RNA_int_get(op->ptr, "thin_samples");
      vs.seed = RNA_int_get(op->ptr, "thin_seed");
      const double t0 = now_seconds();
      const VoxelPlan plan = plan_voxel_grid(mesh, vs);
      std::fprintf(f,
                   "{\"thin\": %.9g, \"voxel_size\": %.9g, \"ratio\": %.9g, \"diagonal\": %.9g, "
                   "\"seconds\": %.6f}\n",
                   plan.thin,
                   plan.voxel_size,
                   plan.ratio,
                   plan.diagonal,
                   now_seconds() - t0);
      break;
    }
    case TestStep::Rig: {
      RigOptions ro;
      ro.shape = Shape(RNA_int_get(op->ptr, "shape"));
      ro.detail = detail;
      ro.spacing = Spacing(RNA_int_get(op->ptr, "spacing"));
      ro.variation = RNA_int_get(op->ptr, "variation");
      ro.symmetry = RNA_boolean_get(op->ptr, "symmetry");
      ro.branch_snap = RNA_float_get(op->ptr, "branch_snap");
      Vector<std::string> names;
      for (const Object *ob : meshes) {
        names.append(ob->id.name + 2);
      }
      AnalysisInput ai;
      ai.mesh = mesh;
      ai.object_offsets = gm.object_offsets;
      ai.object_names = names;
      ai.single_object = meshes.size() == 1;
      if (ai.single_object) {
        const float4x4 m = meshes[0]->object_to_world();
        ai.local_x = math::normalize(gm.frame.dir_to_frame(float3(m.x_axis())));
        ai.object_origin = gm.frame.point_to_frame(m.location());
      }
      ai.world_x = gm.frame.dir_to_frame(float3(1.0f, 0.0f, 0.0f));
      ai.world_origin = gm.frame.point_to_frame(float3(0.0f));
      CentreLine raw;
      char raw_path[1024];
      RNA_string_get(op->ptr, "raw_path", raw_path);
      if (raw_path[0] != '\0') {
        std::FILE *rf = std::fopen(raw_path, "rb");
        if (rf != nullptr) {
          char method[16] = {};
          float voxel = 0.0f;
          int nn = 0, ne = 0;
          if (std::fscanf(rf, "%15s %f %d %d", method, &voxel, &nn, &ne) == 4) {
            for (int i = 0; i < nn; i++) {
              float x, y, z, r;
              if (std::fscanf(rf, "%f %f %f %f", &x, &y, &z, &r) == 4) {
                raw.positions.append(gm.frame.point_to_frame(float3(x, y, z)));
                raw.radii.append(float(r / gm.frame.scale));
              }
            }
            for (int i = 0; i < ne; i++) {
              int a, b;
              if (std::fscanf(rf, "%d %d", &a, &b) == 2) {
                raw.edges.append(int2(a, b));
              }
            }
            ai.raw_line = &raw;
            ai.raw_method = method;
            ai.raw_voxel_size = voxel;
          }
          std::fclose(rf);
        }
      }
      RigResult rig = analyse_rig(ai, ro, {});
      frame_result_to_world(rig, gm.frame);
      std::fprintf(f,
                   "{\"method\": \"%s\", \"symmetric\": %s, \"message\": \"%s\", \"chains\": %d, "
                   "\"seconds\": %.6f, ",
                   rig.method.c_str(),
                   rig.symmetric ? "true" : "false",
                   rig.symmetry_message.c_str(),
                   rig.chains,
                   now_seconds() - t_start);
      write_named(f, "timing", rig.timing);
      std::fprintf(f, ", ");
      write_named(f, "info", rig.info);
      std::fprintf(f, ", \"bones\": [");
      for (const int i : rig.bones.index_range()) {
        const BoneSpec &b = rig.bones[i];
        std::fprintf(f,
                     "%s[\"%s\", %.7g, %.7g, %.7g, %.7g, %.7g, %.7g, %.7g, %.7g, %d, %d, %d]",
                     i ? ", " : "",
                     b.name.c_str(),
                     b.head.x,
                     b.head.y,
                     b.head.z,
                     b.tail.x,
                     b.tail.y,
                     b.tail.z,
                     b.radius_head,
                     b.radius_tail,
                     b.parent,
                     int(b.connect),
                     int(b.group));
      }
      std::fprintf(f, "]}\n");
      break;
    }
  }
  std::fclose(f);
  return OPERATOR_FINISHED;
}

}  // namespace

void OBJECT_OT_armature_from_mesh_port_test(wmOperatorType *ot)
{
  ot->name = "Armature from Mesh Port Test (TEMPORARY)";
  ot->idname = "OBJECT_OT_armature_from_mesh_port_test";
  ot->description = "TEMPORARY: run one step of the C++ port and write its result as JSON";
  ot->exec = port_test_exec;
  ot->poll = ED_operator_objectmode;
  ot->flag = OPTYPE_REGISTER;

  static const EnumPropertyItem step_items[] = {
      {int(TestStep::Contract), "CONTRACT", 0, "Contraction", ""},
      {int(TestStep::Voxel), "VOXEL", 0, "Voxel thinning", ""},
      {int(TestStep::Graph), "GRAPH", 0, "Graph clean-up", ""},
      {int(TestStep::Pieces), "PIECES", 0, "Assembly of pieces", ""},
      {int(TestStep::Weights), "WEIGHTS", 0, "Weights", ""},
      {int(TestStep::Rig), "RIG", 0, "Whole rig analysis", ""},
      {int(TestStep::Plan), "PLAN", 0, "Voxel grid plan (thin-shape estimate)", ""},
  };
  rna::StructBuilder srna = ot->srna;
  srna.add_enum("step").label("Step").description("Step to run").items(step_items).default_value(
      int(TestStep::Contract));
  srna.add_string("filepath", PROP_FILEPATH)
      .label("File Path")
      .description("JSON file to write")
      .maxlength(1024);
  srna.add_float("detail", PROP_FACTOR)
      .label("Detail")
      .description("Detail of the centre line")
      .default_value(0.6f)
      .range(0.0f, 1.0f);
  srna.add_bool("use_voxel").label("Voxel").description("GRAPH step: use voxel thinning").default_value(false);
  srna.add_bool("forced").label("Forced").description("PIECES step: accept any shell count").default_value(false);
  srna.add_float("turn_degrees")
      .label("Turn")
      .description("VOXEL: turn the grid by this angle about Z")
      .default_value(0.0f)
      .range(-180.0f, 180.0f);
  srna.add_float("cg_tolerance").label("CG Tolerance").description("CONTRACT: conjugate gradient stop value").default_value(1e-5f).range(0.0f, 1.0f);
  srna.add_int("cg_iterations").label("CG Iterations").description("CONTRACT: conjugate gradient iterations per step").default_value(60).range(1, 100000);
  srna.add_int("shape").label("Shape").description("RIG: 0 auto 1 limbs 2 blob 3 pieces").default_value(0).range(0, 3);
  srna.add_int("spacing").label("Spacing").description("RIG: 0 auto 1 even 2 follow").default_value(0).range(0, 2);
  srna.add_int("thin_samples").label("Thin Samples").description("PLAN: thickness samples").default_value(6000).range(10, 10000000);
  srna.add_int("thin_seed").label("Thin Seed").description("PLAN: seed of the thickness samples").default_value(1).range(0, 100000);
  srna.add_int("variation").label("Variation").description("RIG: variation number").default_value(0).range(0, 100000);
  srna.add_bool("symmetry").label("Symmetry").description("RIG: mirror plane").default_value(true);
  srna.add_float("branch_snap").label("Branch Snap").description("RIG: spacing compromise").default_value(EVEN_BRANCH_SNAP).range(0.0f, 1.0f);
  srna.add_string("raw_path", PROP_FILEPATH).label("Raw").description("RIG: centre line of the Python reference to use").maxlength(1024);
  srna.add_float("growth_factor")
      .label("Growth Factor")
      .description("CONTRACT: multiplies the contraction growth")
      .default_value(1.0f)
      .range(0.1f, 4.0f);
}

}  // namespace blender
