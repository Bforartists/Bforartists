/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Selection (#7381): `OBJECT_OT_armature_from_selection`.
 *
 * Selected objects -> shapes (the only scene reading) -> plan (`from_selection_plan.cc`, pure)
 * -> armature object -> binding. One undo step, every option in the redo panel. The operator
 * stays in Object Mode all the time: the bones are made through the armature's own edit data
 * (#from_mesh::build_armature_object), no mode is switched.
 *
 * Order that must stay: everything about the old parents is read BEFORE the first change; the
 * depsgraph is evaluated once after the armature exists, because a bone parent needs the matrix
 * of its bone.
 *
 * Reports follow "Property: result - why". As in Armature from Mesh they go to the window
 * manager, so that the redo panel shows them, and a redo only sends the lines that changed.
 */

#include <algorithm>
#include <cmath>
#include <string>
#include <utility>
#include <vector>

#include "BLI_listbase.hh"
#include "BLI_map.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_vector.hh"
#include "BLI_set.hh"
#include "BLI_string.hh"
#include "BLI_string_utf8.hh"

#include "BLT_translation.hh"

#include "BKE_attribute.hh"
#include "BKE_collection.hh"
#include "BKE_context.hh"
#include "BKE_deform.hh"
#include "BKE_idprop.hh"
#include "BKE_layer.hh"
#include "BKE_library.hh"
#include "BKE_main.hh"
#include "BKE_mesh.hh"
#include "BKE_modifier.hh"
#include "BKE_object.hh"
#include "BKE_object_deform.h"
#include "BKE_report.hh"

#include "DNA_anim_types.h"
#include "DNA_armature_types.h"
#include "DNA_constraint_types.h"
#include "DNA_mesh_types.h"
#include "DNA_meshdata_types.h"
#include "DNA_modifier_types.h"
#include "DNA_object_types.h"
#include "DNA_scene_types.h"

#include "DEG_depsgraph.hh"
#include "DEG_depsgraph_build.hh"
#include "DEG_depsgraph_query.hh"

#include "RNA_access.hh"
#include "RNA_builder.hh"
#include "RNA_define.hh"

#include "UI_interface.hh"
#include "UI_interface_layout.hh"
#include "UI_resources.hh"

#include "WM_api.hh"
#include "WM_types.hh"

#include "ED_object.hh"

#include "../armature_intern.hh"
#include "from_selection.hh"

namespace blender {

using namespace ed::armature::from_selection;
namespace from_mesh = ed::armature::from_mesh;
using from_mesh::ParentRecord;

namespace {

constexpr const char *ROOT_NAME = "root";
/** Length of the root bone, a share of the size of the selection. */
constexpr float ROOT_SHARE = 0.03f;
/** Object names in report lines are cut to this many bytes. */
constexpr int REPORT_NAME_BYTES = 40;

/* -------------------------------------------------------------------- */
/** \name Reports
 * \{ */

struct Lines {
  Vector<std::pair<eReportType, std::string>> lines;
  bool warned = false;
  /** Lines with the same format so far. */
  Map<std::string, int> same;

  void info(const char *text)
  {
    lines.append({RPT_INFO, text});
  }
  void warning(const char *text)
  {
    lines.append({RPT_WARNING, text});
    warned = true;
  }
};

static std::string short_name(const Object &ob)
{
  char buffer[REPORT_NAME_BYTES + 1];
  BLI_strncpy_utf8(buffer, ob.id.name + 2, sizeof(buffer));
  return buffer;
}

static std::string format_count(const char *format, const int count)
{
  char text[256];
  BLI_snprintf_utf8(text, sizeof(text), format, count);
  return text;
}

static std::string format_name(const char *format, const std::string &name)
{
  char text[256];
  BLI_snprintf_utf8(text, sizeof(text), format, name.c_str());
  return text;
}

/** Object names listed for one reason before the rest is only counted. */
constexpr int MAX_NAMED = 3;

/** A warning about one object. After #MAX_NAMED with the same reason they are only counted. */
static void warn_object(Lines &lines, const char *format, const Object &ob)
{
  if (lines.same.lookup_or_add(format, 0)++ < MAX_NAMED) {
    lines.warning(format_name(format, short_name(ob)).c_str());
  }
}

/** The counts of #warn_object. */
static void warn_rest(Lines &lines)
{
  int rest = 0;
  for (const int count : lines.same.values()) {
    rest += std::max(0, count - MAX_NAMED);
  }
  if (rest > 0) {
    lines.warning(
        format_count(RPT_("Skipped or not bound: more - same reasons (objects: %d)"), rest)
            .c_str());
  }
}

/** The lines of the last run, so that a change in the redo panel only reports what changed. */
static std::vector<std::string> &last_lines()
{
  static std::vector<std::string> lines;
  return lines;
}

static void send_reports(bContext *C, wmOperator *op, const Lines &lines, const int bones)
{
  ReportList *reports = CTX_wm_reports(C);
  const bool redo = (op->flag & OP_IS_REPEAT) != 0;
  std::vector<std::string> &last = last_lines();
  std::vector<std::string> sent;
  for (const auto &[type, line] : lines.lines) {
    sent.push_back(line);
    if (redo && std::find(last.begin(), last.end(), line) != last.end()) {
      continue;
    }
    BKE_report(reports, type, line.c_str());
  }
  last = std::move(sent);
  /* The last line is the one that stays in the status bar. */
  const std::string done = format_count(
      lines.warned ?
          RPT_("Armature from Selection done. Bones: %d. Warnings: see the Info editor") :
          RPT_("Armature from Selection done. Bones: %d. More in the Info editor"),
      bones);
  BKE_report(reports, lines.warned ? RPT_WARNING : RPT_INFO, done.c_str());
  WM_report_banner_show(CTX_wm_manager(C), CTX_wm_window(C));
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Reading the objects
 * \{ */

static bool finite_point(const float3 &p)
{
  return std::abs(p.x) <= from_mesh::INPUT_COORDINATE_LIMIT &&
         std::abs(p.y) <= from_mesh::INPUT_COORDINATE_LIMIT &&
         std::abs(p.z) <= from_mesh::INPUT_COORDINATE_LIMIT;
}

/** World space surface of one object: the evaluated mesh, else the box of its data. */
static void read_shape(const Object &ob_eval, Vector<float3> &r_points, Vector<int3> &r_tris)
{
  const float4x4 &matrix = ob_eval.object_to_world();
  if (const Mesh *mesh = BKE_object_get_evaluated_mesh(&ob_eval)) {
    for (const float3 &p : mesh->vert_positions()) {
      r_points.append(math::transform_point(matrix, p));
    }
    const Span<int> corner_verts = mesh->corner_verts();
    for (const int3 &tri : mesh->corner_tris()) {
      r_tris.append({corner_verts[tri.x], corner_verts[tri.y], corner_verts[tri.z]});
    }
    return;
  }
  /* A light probe has a made up box, lights, cameras and empties have none. */
  if (ELEM(ob_eval.type, OB_EMPTY, OB_LIGHTPROBE)) {
    return;
  }
  const std::optional<Bounds<float3>> bounds = BKE_object_boundbox_get(&ob_eval);
  if (!bounds) {
    return;
  }
  for (const int i : IndexRange(8)) {
    const float3 corner((i & 4) ? bounds->max.x : bounds->min.x,
                        (i & 2) ? bounds->max.y : bounds->min.y,
                        (i & 1) ? bounds->max.z : bounds->min.z);
    r_points.append(math::transform_point(matrix, corner));
  }
  for (const int3 &tri : {int3(0, 1, 3),
                          int3(0, 3, 2),
                          int3(4, 6, 7),
                          int3(4, 7, 5),
                          int3(0, 4, 5),
                          int3(0, 5, 1),
                          int3(2, 3, 7),
                          int3(2, 7, 6),
                          int3(0, 2, 6),
                          int3(0, 6, 4),
                          int3(1, 5, 7),
                          int3(1, 7, 3)})
  {
    r_tris.append(tri);
  }
}

/** The frame of the plan: centre and size of everything selected. */
struct Frame {
  double3 centre = double3(0.0);
  double size = 1.0;
  double lowest = 0.0;

  float3 to_frame(const float3 &world) const
  {
    return float3((double3(world) - centre) / size);
  }
  float3 to_world(const float3 &frame) const
  {
    return float3(centre + double3(frame) * size);
  }
};

/** Parts in the planning frame, in the order of \a objects. False for a value that is no
 * coordinate (\a r_bad names the object). */
static bool read_parts(const Depsgraph &depsgraph,
                       const Span<Object *> objects,
                       Vector<Part> &r_parts,
                       Frame &r_frame,
                       const Object *&r_bad)
{
  r_bad = from_mesh::find_invalid_input(depsgraph, objects);
  if (r_bad != nullptr) {
    return false;
  }
  Map<const Object *, int> index;
  for (const int i : objects.index_range()) {
    index.add(objects[i], i);
  }
  r_parts.reserve(objects.size());
  double3 lo(1e300), hi(-1e300);
  for (Object *ob : objects) {
    const Object *ob_eval = DEG_get_evaluated(&depsgraph, ob);
    const float4x4 &matrix = ob_eval->object_to_world();
    Part part;
    part.name = ob->id.name + 2;
    part.pivot = matrix.location();
    part.axes = float3x3(matrix);
    part.plain_empty = ob->type == OB_EMPTY && (ob->transflag & OB_DUPLICOLLECTION) == 0;
    for (const Object *p = ob->parent; p != nullptr; p = p->parent) {
      if (const int *at = index.lookup_ptr(p)) {
        part.ancestor = *at;
        break;
      }
    }
    read_shape(*ob_eval, part.points, part.tris);
    for (const float3 &p : part.points) {
      if (!finite_point(p)) {
        r_bad = ob;
        return false;
      }
      lo = math::min(lo, double3(p));
      hi = math::max(hi, double3(p));
    }
    if (part.points.is_empty()) {
      lo = math::min(lo, double3(part.pivot));
      hi = math::max(hi, double3(part.pivot));
    }
    r_parts.append(std::move(part));
  }
  r_frame.centre = (lo + hi) * 0.5;
  r_frame.size = math::distance(lo, hi);
  if (!(r_frame.size > 1e-6)) {
    r_frame.size = 1.0;
  }
  r_frame.lowest = lo.z;
  for (Part &part : r_parts) {
    part.pivot = r_frame.to_frame(part.pivot);
    for (float3 &p : part.points) {
      p = r_frame.to_frame(p);
    }
  }
  return true;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Binding
 * \{ */

static void set_property(Object &ob, std::unique_ptr<IDProperty, bke::idprop::IDPropertyDeleter> p)
{
  IDP_ReplaceInGroup(IDP_EnsureProperties(&ob.id), p.release());
}

/** A matrix scaled to zero along some direction, whatever the size of the object. */
static bool is_flat(const float4x4 &matrix)
{
  const double3 x(matrix.x_axis()), y(matrix.y_axis()), z(matrix.z_axis());
  const double volume = std::abs(math::dot(math::cross(x, y), z));
  return !(volume > 1e-6 * math::length(x) * math::length(y) * math::length(z));
}

/** Why \a ob must keep its old parent: something visible comes from that parent. Else null. */
static const char *parent_is_needed(const Object &ob)
{
  if (ob.parent == nullptr) {
    return nullptr;
  }
  if (ob.partype == PARSKEL && ELEM(ob.parent->type, OB_ARMATURE, OB_CURVES_LEGACY, OB_LATTICE)) {
    return RPT_("Not bound: %s - its parent deforms it");
  }
  /* Instancing on vertices or faces copies everything below the instancer. */
  for (const Object *p = ob.parent; p != nullptr; p = p->parent) {
    if (p->transflag & (OB_DUPLIVERTS | OB_DUPLIFACES)) {
      return RPT_("Not bound: %s - its parent makes instances of it");
    }
  }
  return nullptr;
}

/** One vertex group named after the bone, all vertices in it, and an Armature modifier. */
static void bind_rigid(
    bContext *C, wmOperator *op, Object &ob, Object &armature, const std::string &bone)
{
  Main *bmain = CTX_data_main(C);
  Scene *scene = CTX_data_scene(C);
  set_property(ob,
               bke::idprop::create(PROP_ACTIVE_GROUP, BKE_object_defgroup_active_index_get(&ob)));
  const bDeformGroup *group = BKE_object_defgroup_add_name(&ob, bone.c_str());
  const int group_index = BLI_findindex(BKE_object_defgroup_list(&ob), group);
  set_property(ob, bke::idprop::create(PROP_GROUP, group->name));
  Mesh &mesh = *id_cast<Mesh *>(ob.data);
  for (MDeformVert &dvert : mesh.deform_verts_for_write()) {
    BKE_defvert_ensure_index(&dvert, group_index)->weight = 1.0f;
  }
  if (ModifierData *md = ed::object::modifier_add(
          op->reports, bmain, scene, &ob, "Armature from Selection", eModifierType_Armature))
  {
    ArmatureModifierData &amd = *reinterpret_cast<ArmatureModifierData *>(md);
    amd.object = &armature;
    amd.deformflag = ARM_DEF_VGROUP;
    set_property(ob, bke::idprop::create(PROP_MODIFIER, md->name));
  }
  DEG_id_tag_update(&mesh.id, ID_RECALC_GEOMETRY);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Operator
 * \{ */

static wmOperatorStatus armature_from_selection_exec(bContext *C, wmOperator *op)
{
  Main *bmain = CTX_data_main(C);
  Scene *scene = CTX_data_scene(C);
  ViewLayer *view_layer = CTX_data_view_layer(C);

  const Hierarchy hierarchy = Hierarchy(RNA_enum_get(op->ptr, "hierarchy"));
  const Joints joints = Joints(RNA_enum_get(op->ptr, "joints"));
  const Bind bind = Bind(RNA_enum_get(op->ptr, "bind"));

  Vector<Object *> selected;
  CTX_DATA_BEGIN (C, Object *, ob, selected_objects) {
    selected.append(ob);
  }
  CTX_DATA_END;
  std::sort(selected.begin(), selected.end(), [](const Object *a, const Object *b) {
    return strcmp(a->id.name, b->id.name) < 0;
  });

  /* What can be a part. Skipped objects are warnings, the rest is rigged. */
  Lines lines;
  Vector<Object *> objects;
  Vector<Object *> leftovers;
  for (Object *ob : selected) {
    const char *reason = nullptr;
    if (ob->type == OB_ARMATURE) {
      reason = RPT_("Skipped: %s - an armature is not a part");
    }
    else if (!ID_IS_EDITABLE(&ob->id)) {
      reason = RPT_("Skipped: %s - linked from another file, it cannot be edited");
    }
    else if (live_rig(*bmain, *ob) != nullptr || from_mesh::has_mesh_rig(*ob)) {
      reason = RPT_("Skipped: %s - already has a generated armature, remove it first");
    }
    if (reason != nullptr) {
      warn_object(lines, reason, *ob);
      continue;
    }
    objects.append(ob);
    if (has_marker(*ob)) {
      leftovers.append(ob);
    }
  }
  if (objects.is_empty()) {
    warn_rest(lines);
    for (const auto &[type, line] : lines.lines) {
      BKE_report(op->reports, type, line.c_str());
    }
    if (selected.is_empty()) {
      BKE_report(op->reports, RPT_WARNING, RPT_("Select one or more objects to rig"));
    }
    return OPERATOR_CANCELLED;
  }

  Depsgraph *depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
  const Object *bad = from_mesh::find_invalid_input(*depsgraph, objects);
  if (bad == nullptr) {
    /* BFA - an armature of an earlier run (of either tool) was deleted by hand: take its leftovers
     * off first, so that the objects have their old parents for this run. Nothing moves. */
    const int cleaned = clean_leftovers(C, op->reports, leftovers) +
                        from_mesh::clean_mesh_leftovers(C, op->reports, objects);
    if (cleaned > 0) {
      lines.info(
          format_count(RPT_("Leftovers: removed - their armature was deleted (objects: %d)"),
                       cleaned)
              .c_str());
      depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
    }
  }
  Vector<Part> parts;
  Frame frame;
  if (bad != nullptr || !read_parts(*depsgraph, objects, parts, frame, bad)) {
    BKE_reportf(op->reports,
                RPT_ERROR,
                RPT_("%s has coordinates or a transform that are not valid numbers or are far too "
                     "large. Fix them first"),
                bad->id.name + 2);
    return OPERATOR_CANCELLED;
  }
  prepare_parts(parts);
  const Plan plan = plan_rig(parts, hierarchy, joints);

  /* Read all parents before anything changes. */
  Vector<ParentRecord> old_parents;
  for (Object *ob : objects) {
    old_parents.append(from_mesh::record_parent(depsgraph, scene, ob));
  }
  /* The armature takes over the parent that all top objects share (an old controller keeps
   * moving everything). */
  const ParentRecord *shared = nullptr;
  bool differ = false, any_parent = false;
  for (const int i : objects.index_range()) {
    if (parts[i].ancestor >= 0) {
      continue;
    }
    any_parent |= old_parents[i].parent != nullptr;
    if (shared == nullptr) {
      shared = &old_parents[i];
    }
    else {
      differ |= !from_mesh::same_parent_record(*shared, old_parents[i]);
    }
  }
  const bool take_parent = shared != nullptr && !differ && shared->parent != nullptr;
  const Object *active_at_start = CTX_data_active_object(C);

  /* The armature. */
  float3 root_head = float3(frame.centre);
  root_head.z = float(frame.lowest);
  Vector<from_mesh::BoneSpec> bones;
  {
    from_mesh::BoneSpec root;
    root.name = ROOT_NAME;
    root.head = root_head;
    root.tail = root_head + float3(0.0f, 0.0f, float(frame.size) * ROOT_SHARE);
    root.radius_head = root.radius_tail = float(frame.size) * 0.01f;
    root.group = from_mesh::BoneGroup::Root;
    root.no_deform = true;
    bones.append(root);
  }
  for (const PlanBone &planned : plan.bones) {
    from_mesh::BoneSpec bone;
    bone.name = planned.name;
    bone.head = frame.to_world(planned.head);
    bone.tail = frame.to_world(planned.tail);
    bone.radius_head = bone.radius_tail = planned.radius * float(frame.size);
    bone.parent = planned.parent < 0 ? 0 : planned.parent + 1;
    bone.roll_axis = planned.roll;
    bone.group = from_mesh::BoneGroup::Center;
    const size_t at = planned.name.find_last_of("._");
    if (at != std::string::npos && at + 1 < planned.name.size()) {
      /* The side of ".L" / "_r" names, also before a number (".L.001"). */
      std::string base = planned.name;
      if (base.size() > 4 && base[base.size() - 4] == '.' &&
          base.find_first_not_of("0123456789", base.size() - 3) == std::string::npos)
      {
        base.resize(base.size() - 4);
      }
      if (base.size() >= 2 && ELEM(base[base.size() - 2], '.', '_')) {
        const char side = base.back();
        if (ELEM(side, 'L', 'l')) {
          bone.group = from_mesh::BoneGroup::Left;
        }
        else if (ELEM(side, 'R', 'r')) {
          bone.group = from_mesh::BoneGroup::Right;
        }
      }
    }
    bones.append(bone);
  }
  Object *first_part = objects[std::max<int>(0, plan.bone_of_part.first_index_of_try(0))];
  char armature_name[MAX_ID_NAME - 2];
  BLI_snprintf_utf8(armature_name, sizeof(armature_name), "%s Rig", first_part->id.name + 2);
  float4x4 object_to_world = float4x4::identity();
  object_to_world.location() = root_head;
  from_mesh::BuildParams params;
  params.use_bone_colors = RNA_boolean_get(op->ptr, "bone_colors");
  params.show_in_front = RNA_boolean_get(op->ptr, "in_front");
  params.display_type = RNA_enum_get(op->ptr, "display_type");
  Object *armature = from_mesh::build_armature_object(
      *bmain, *scene, *view_layer, armature_name, object_to_world, bones, params);
  set_property(*armature, bke::idprop::create(PROP_MADE, 1));
  float4x4 armature_world = object_to_world;
  if (take_parent) {
    armature_world = from_mesh::adopt_rig_parent(*armature, object_to_world, *shared);
  }
  BKE_collection_object_move(bmain,
                             scene,
                             from_mesh::rig_collection(bmain, scene, view_layer, objects[0]),
                             nullptr,
                             armature);
  DEG_relations_tag_update(bmain);
  DEG_id_tag_update(&armature->id, ID_RECALC_TRANSFORM | ID_RECALC_SYNC_TO_EVAL);
  depsgraph = CTX_data_ensure_evaluated_depsgraph(C);

  /* Markers and binding. */
  Set<std::string> bone_names;
  for (const PlanBone &bone : plan.bones) {
    bone_names.add(bone.name);
  }
  const Set<const Object *> local_space = bind == Bind::None ? Set<const Object *>() :
                                                               local_space_objects(*bmain);
  int parented = 0, rigid = 0, no_groups = 0, shared_data = 0, flat = 0, constrained = 0;
  int animated = 0;
  for (const int i : objects.index_range()) {
    Object &ob = *objects[i];
    const std::string &bone = plan.bones[plan.bone_of_part[i]].name;
    set_property(ob, bke::idprop::create(PROP_RIG, &armature->id));
    if (&ob == active_at_start) {
      set_property(ob, bke::idprop::create(PROP_ACTIVE, 1));
    }
    DEG_id_tag_update(&ob.id, ID_RECALC_SYNC_TO_EVAL);
    for (const bConstraint &con : ob.constraints) {
      if ((con.flag & CONSTRAINT_OFF) == 0) {
        constrained++;
        break;
      }
    }
    animated += is_animated(ob) || (ob.parent != nullptr && is_animated(*ob.parent));
    if (bind == Bind::None) {
      continue;
    }
    bool has_armature = false;
    for (const ModifierData &md : ob.modifiers) {
      has_armature |= md.type == eModifierType_Armature;
    }
    if (has_armature) {
      warn_object(lines, RPT_("Not bound: %s - it already has an Armature modifier"), ob);
      continue;
    }
    if (const char *reason = parent_is_needed(ob)) {
      warn_object(lines, reason, ob);
      continue;
    }
    bool has_groups = false;
    if (BKE_object_supports_vertex_groups(&ob)) {
      for (const bDeformGroup &group : *BKE_object_defgroup_list(&ob)) {
        has_groups |= bone_names.contains(group.name);
      }
    }
    if (has_groups) {
      warn_object(lines, RPT_("Not bound: %s - it has vertex groups named like the bones"), ob);
      continue;
    }
    Bind mode = bind;
    if (mode == Bind::Rigid) {
      /* Groups and weights live in the mesh data: objects that share it cannot each have their
       * own bone, and only meshes can carry them at all. */
      const Mesh *mesh = ob.type == OB_MESH ? id_cast<const Mesh *>(ob.data) : nullptr;
      if (mesh == nullptr || mesh->verts_num == 0) {
        mode = Bind::Parented;
        no_groups++;
      }
      else if (ID_REAL_USERS(&mesh->id) > 1 || !ID_IS_EDITABLE(&mesh->id)) {
        mode = Bind::Parented;
        shared_data++;
      }
      else if (is_flat(DEG_get_evaluated(depsgraph, &ob)->object_to_world())) {
        /* The modifier works through the inverse of the object's matrix, which does not exist. */
        mode = Bind::Parented;
        flat++;
      }
    }
    const ParentRecord &old = old_parents[i];
    /* Local Space of an object is relative to its parent object. A bone parent changes that, an
     * object parent (Rigid) only when there was no parent before. */
    if ((mode == Bind::Parented || old.parent == nullptr) && local_space.contains(&ob)) {
      warn_object(lines, RPT_("Not bound: %s - a constraint or driver uses its Local Space"), ob);
      continue;
    }
    from_mesh::write_parent_record(ob, old, PARENT_KEYS);
    const float4x4 placed = old.parent_matrix * old.inverse_matrix();
    set_property(ob, bke::idprop::create(PROP_PLACED, Span<float>(placed.base_ptr(), 16)));
    if (mode == Bind::Parented) {
      from_mesh::parent_to_bone(bmain, depsgraph, scene, ob, *armature, bone.c_str(), old);
      parented++;
    }
    else {
      from_mesh::set_object_parent(ob, *armature, armature_world, old);
      BKE_collection_object_parented_sort_index_reset(*bmain, ob);
      bind_rigid(C, op, ob, *armature, bone);
      rigid++;
    }
    DEG_id_tag_update(&ob.id, ID_RECALC_TRANSFORM | ID_RECALC_GEOMETRY);
  }

  /* Selection: the armature alone, active. */
  BKE_view_layer_synced_ensure(*bmain, scene, view_layer);
  for (Object *ob : selected) {
    if (Base *base = BKE_view_layer_base_find(view_layer, ob)) {
      ed::object::base_select(base, ed::object::BA_DESELECT);
    }
  }
  if (Base *base = BKE_view_layer_base_find(view_layer, armature)) {
    ed::object::base_select(base, ed::object::BA_SELECT);
    ed::object::base_activate(C, base);
  }
  DEG_relations_tag_update(bmain);
  DEG_id_tag_update(&scene->id, ID_RECALC_SELECT);
  WM_event_add_notifier(C, NC_OBJECT | ND_DRAW, nullptr);
  WM_event_add_notifier(C, NC_SCENE | ND_OB_ACTIVE, scene);

  warn_rest(lines);
  /* What was done and why. Skipped objects came first. */
  if (plan.used == Hierarchy::Parts) {
    lines.info(
        hierarchy == Hierarchy::Parts ?
            RPT_("Hierarchy: From Parts - large parts carry the small parts that touch them") :
            RPT_("Hierarchy: From Parts - the selected objects have no parents"));
  }
  else if (!plan.has_hierarchy) {
    lines.info(
        RPT_("Hierarchy: From Objects - no parents among the objects, bones hang on the root"));
  }
  else {
    lines.info(hierarchy == Hierarchy::Objects ?
                   RPT_("Hierarchy: From Objects - the bones follow the object parents") :
                   RPT_("Hierarchy: From Objects - the selected objects have parents"));
  }
  if (plan.loose_attached > 0) {
    lines.info(format_count(RPT_("Hierarchy: nearest part - objects without a parent joined it "
                                 "(objects: %d)"),
                            plan.loose_attached)
                   .c_str());
  }
  if (joints == Joints::Centers) {
    lines.info(RPT_("Joints At: Part Centers - each bone lies on the center line of its part"));
  }
  else if (plan.bad_origins.is_empty()) {
    lines.info(RPT_("Joints At: Object Origins - the joints are at the object origins"));
  }
  else {
    lines.info(
        format_count(RPT_("Joints At: Part Centers - origin away from its part (objects: %d)"),
                     plan.bad_origins.size())
            .c_str());
    for (const int i : plan.bad_origins.index_range().take_front(MAX_NAMED)) {
      lines.info(format_name(RPT_("Joints At: Part Centers - used for %s"),
                             short_name(*objects[plan.bad_origins[i]]))
                     .c_str());
    }
  }
  if (plan.merged_empties > 0) {
    lines.info(format_count(RPT_("Empties: merged into the child bone - same point (empties: %d)"),
                            plan.merged_empties)
                   .c_str());
  }
  lines.info(
      format_count(RPT_("Bones: %d - the root is a handle and deforms nothing"), int(bones.size()))
          .c_str());
  if (take_parent) {
    lines.info(format_name(RPT_("Parent: taken by the armature - shared by the objects (%s)"),
                           short_name(*shared->parent))
                   .c_str());
  }
  else if (differ && any_parent) {
    lines.info(RPT_("Parent: none - the top objects have different parents"));
  }
  if (bind == Bind::None) {
    lines.info(RPT_("Bind: None - the objects do not follow the bones yet"));
  }
  else if (bind == Bind::Rigid) {
    lines.info(
        format_count(RPT_("Bind: Rigid - Armature modifier and vertex group (objects: %d)"), rigid)
            .c_str());
    if (no_groups > 0) {
      lines.info(format_count(RPT_("Bind: Parented instead of Rigid - no vertex groups to weight "
                                   "(objects: %d)"),
                              no_groups)
                     .c_str());
    }
    if (shared_data > 0) {
      lines.info(format_count(RPT_("Bind: Parented instead of Rigid - shared or linked mesh data "
                                   "(objects: %d)"),
                              shared_data)
                     .c_str());
    }
    if (flat > 0) {
      lines.info(format_count(RPT_("Bind: Parented instead of Rigid - scaled to zero "
                                   "(objects: %d)"),
                              flat)
                     .c_str());
    }
    /* A modifier moves the vertices, not the object: what hangs on it outside the selection
     * stays behind. */
    int left = 0;
    for (const Object &child : bmain->objects) {
      if (child.parent != nullptr && objects.as_span().contains(child.parent) &&
          !objects.as_span().contains(const_cast<Object *>(&child)) &&
          child.parent->id.properties != nullptr &&
          IDP_GetPropertyFromGroup(child.parent->id.properties, PROP_GROUP) != nullptr)
      {
        left++;
      }
    }
    if (left > 0) {
      lines.warning(format_count(RPT_("Bind: Rigid - unselected children of these objects do not "
                                      "follow the pose (objects: %d)"),
                                 left)
                        .c_str());
    }
  }
  else {
    lines.info(
        format_count(RPT_("Bind: Parented - each object follows its bone (objects: %d)"), parented)
            .c_str());
  }
  if (constrained > 0) {
    lines.warning(format_count(RPT_("Constraints: still apply on top of the bones (objects: %d)"),
                               constrained)
                      .c_str());
  }
  if (animated > 0) {
    lines.warning(format_count(RPT_("Animation: stays on the objects and can move them off the "
                                    "bones (objects: %d)"),
                               animated)
                      .c_str());
  }
  /* Blender's own notes (adding a modifier) join the lines, see #send_reports. */
  if (op->reports) {
    for (const Report &report : op->reports->list) {
      lines.warning(report.message);
    }
    BKE_reports_clear(op->reports);
  }
  send_reports(C, op, lines, int(bones.size()));
  return OPERATOR_FINISHED;
}

static bool armature_from_selection_poll(bContext *C)
{
  /* Not "something is selected": the redo panel checks the poll in the state after the operator
   * and would refuse to repeat. */
  return CTX_data_mode_enum(C) == CTX_MODE_OBJECT;
}

static void armature_from_selection_ui(bContext * /*C*/, wmOperator *op)
{
  ui::Layout &layout = *op->layout;
  PointerRNA *ptr = op->ptr;
  layout.use_property_decorate_set(false);
  layout.use_property_split_set(true);
  layout.prop(ptr, "hierarchy", UI_ITEM_NONE, std::nullopt, ICON_NONE);
  layout.prop(ptr, "joints", UI_ITEM_NONE, std::nullopt, ICON_NONE);
  layout.prop(ptr, "bind", UI_ITEM_NONE, std::nullopt, ICON_NONE);
  layout.prop(ptr, "display_type", UI_ITEM_NONE, std::nullopt, ICON_NONE);
  /* BFA - checkboxes before their labels. */
  layout.use_property_split_set(false);
  layout.prop(ptr, "bone_colors", UI_ITEM_NONE, std::nullopt, ICON_NONE);
  layout.prop(ptr, "in_front", UI_ITEM_NONE, std::nullopt, ICON_NONE);
}

/** \} */

}  // namespace

void OBJECT_OT_armature_from_selection(wmOperatorType *ot)
{
  ot->name = "Armature from Selection";
  ot->idname = "OBJECT_OT_armature_from_selection";
  ot->description =
      "Make one armature with one bone per selected object and bind the objects to the bones\n"
      "Note: These rigs are meant to be starter pose rigs. Please adjust to your needs";

  ot->exec = armature_from_selection_exec;
  ot->poll = armature_from_selection_poll;
  ot->ui = armature_from_selection_ui;
  ot->flag = OPTYPE_REGISTER | OPTYPE_UNDO;

  static const EnumPropertyItem hierarchy_items[] = {
      {int(Hierarchy::Auto),
       "AUTO",
       0,
       "Auto",
       "Use the object parents when there are any, else build the bones from the parts"},
      {int(Hierarchy::Objects),
       "OBJECTS",
       0,
       "From Objects",
       "The bones follow the parents of the objects"},
      {int(Hierarchy::Parts),
       "PARTS",
       0,
       "From Parts",
       "Large parts are parents, small parts that touch them are children"},
  };
  static const EnumPropertyItem joint_items[] = {
      {int(Joints::Origins),
       "ORIGINS",
       0,
       "Object Origins",
       "Each bone starts at the origin of its object. An origin that is far from its part is "
       "replaced by the part's center line"},
      {int(Joints::Centers),
       "CENTERS",
       0,
       "Part Centers",
       "Each bone lies on the long center line of its part"},
  };
  static const EnumPropertyItem bind_items[] = {
      {int(Bind::Parented),
       "PARENTED",
       0,
       "Parented",
       "Each object is a child of its bone. No modifier, no vertex groups"},
      {int(Bind::Rigid),
       "RIGID",
       0,
       "Rigid",
       "Each mesh gets an Armature modifier and one vertex group"},
      {int(Bind::None), "NONE", 0, "None", "Make the bones only"},
  };

  rna::StructBuilder srna = ot->srna;
  srna.add_enum("hierarchy")
      .label("Hierarchy")
      .description("Which bone is the parent of which")
      .items(hierarchy_items)
      .default_value(int(Hierarchy::Auto));
  srna.add_enum("joints")
      .label("Joints At")
      .description("Where the bones start")
      .items(joint_items)
      .default_value(int(Joints::Origins));
  srna.add_enum("bind")
      .label("Bind")
      .description("How the objects follow the bones")
      .items(bind_items)
      .default_value(int(Bind::Parented));
  srna.add_bool("bone_colors")
      .label("Bone Colors")
      .description(
          "Color the bones by their collection: root green, center orange, left blue, right red")
      .default_value(true);
  srna.add_enum("display_type")
      .label("Display As")
      .description(
          "How the bones of the new armature are drawn in the viewport, the same choice as the "
          "armature's Display As. The bones are the same in every mode. The choice is "
          "remembered for the next builds, so a set of pieces can be built in the same look")
      .items(from_mesh::rig_display_items)
      .default_value(int(ARM_DRAW_TYPE_OCTA));
  srna.add_bool("in_front")
      .label("In Front")
      .description("Draw the bones in front of the mesh")
      .default_value(true);
}

}  // namespace blender
