/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Selection (#7381): the markers on the objects and everything that takes a
 * rig of this tool away again. Used by the Remove operator (shared with Armature from Mesh, it
 * calls #remove_selected) and by the run, which first cleans what a deleted armature left.
 *
 * Restoring an object, the invariant: the part of its matrix that came from the parent
 * (parent matrix * parent inverse) is the same after Remove as before it, so no object moves.
 * When that is what the old parent gives with its old inverse, the old fields come back exactly.
 * When something was moved since, only the parent inverse is adjusted and the object's own
 * location, rotation and scale stay untouched. One exception: an old parent that moves by itself
 * (animation, constraints). The object left on it as it was before the run belongs where that
 * parent is at the current frame; adjusting the inverse to one frame would break the animation.
 */

#include <algorithm>
#include <cmath>

#include "BLI_listbase.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_matrix_c.hh"
#include "BLI_set.hh"
#include "BLI_string.hh"
#include "BLI_string_utf8.hh"

#include "BLT_translation.hh"

#include "BKE_anim_data.hh"
#include "BKE_collection.hh"
#include "BKE_constraint.h"
#include "BKE_context.hh"
#include "BKE_deform.hh"
#include "BKE_idprop.hh"
#include "BKE_layer.hh"
#include "BKE_lib_id.hh"
#include "BKE_library.hh"
#include "BKE_main.hh"
#include "BKE_mesh.hh"
#include "BKE_modifier.hh"
#include "BKE_object.hh"
#include "BKE_object_deform.h"
#include "BKE_report.hh"

#include "DNA_action_types.h"
#include "DNA_anim_types.h"
#include "DNA_constraint_types.h"
#include "DNA_mesh_types.h"
#include "DNA_modifier_types.h"
#include "DNA_object_types.h"
#include "DNA_scene_types.h"

#include "DEG_depsgraph.hh"
#include "DEG_depsgraph_build.hh"

#include "RNA_access.hh"
#include "RNA_prototypes.hh"

#include "WM_api.hh"
#include "WM_types.hh"

#include "ED_object.hh"

#include "from_selection.hh"

namespace blender::ed::armature::from_selection {

using from_mesh::ParentRecord;

/* BFA - the next helpers also serve the clothes and props of Armature from Mesh (#7373). */

/** Object names in report lines are cut to this many bytes. */
constexpr int REPORT_NAME_BYTES = 40;

std::string short_name(const Object &ob)
{
  char buffer[REPORT_NAME_BYTES + 1];
  BLI_strncpy_utf8(buffer, ob.id.name + 2, sizeof(buffer));
  return buffer;
}

std::string format_count(const char *format, const int count)
{
  char text[256];
  BLI_snprintf_utf8(text, sizeof(text), format, count);
  return text;
}

std::string format_name(const char *format, const std::string &name)
{
  char text[256];
  BLI_snprintf_utf8(text, sizeof(text), format, name.c_str());
  return text;
}

void warn_object(Lines &lines, const char *format, const Object &ob)
{
  if (lines.same.lookup_or_add(format, 0)++ < MAX_NAMED) {
    lines.warning(format_name(format, short_name(ob)).c_str());
  }
}

void warn_rest(Lines &lines)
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

bool is_flat(const float4x4 &matrix)
{
  const double3 x(matrix.x_axis()), y(matrix.y_axis()), z(matrix.z_axis());
  const double volume = std::abs(math::dot(math::cross(x, y), z));
  return !(volume > 1e-6 * math::length(x) * math::length(y) * math::length(z));
}

const char *parent_is_needed(const Object &ob)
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

void read_shape(const Object &ob_eval, Vector<float3> &r_points, Vector<int3> &r_tris)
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

static const IDProperty *property(const Object &ob, const char *name)
{
  return ob.id.properties ? IDP_GetPropertyFromGroup(ob.id.properties, name) : nullptr;
}

bool has_marker(const Object &ob)
{
  return property(ob, PROP_RIG) != nullptr;
}

/** The armature the marker points to; null when it was deleted. */
static Object *marker_rig(const Object &ob)
{
  const IDProperty *prop = property(ob, PROP_RIG);
  if (prop == nullptr || prop->type != IDP_ID) {
    return nullptr;
  }
  ID *id = IDP_ID_get(prop);
  return (id != nullptr && GS(id->name) == ID_OB) ? reinterpret_cast<Object *>(id) : nullptr;
}

/** A deleted object can stay alive because a property points at it: it is in no scene then. */
static bool in_a_scene(const Main &bmain, const Object *ob)
{
  for (const Scene &scene : bmain.scenes) {
    if (BKE_collection_has_object_recursive(scene.master_collection, const_cast<Object *>(ob))) {
      return true;
    }
  }
  return false;
}

Object *live_rig(const Main &bmain, const Object &ob)
{
  Object *rig = marker_rig(ob);
  return (rig != nullptr && in_a_scene(bmain, rig)) ? rig : nullptr;
}

/** What one object needs to be given back, read before anything changes. */
struct Restore {
  Object *ob = nullptr;
  /** The run changed the parent and the object still hangs on the rig. */
  bool bound = false;
  /** The armature was deleted and Blender dropped the parent link. */
  bool dropped = false;
  ParentRecord old;
  /** Parent matrix * parent inverse, now. */
  float4x4 current = float4x4::identity();
  /** The same with the old parent and its old inverse. */
  float4x4 before = float4x4::identity();
};

bool is_animated(const Object &ob)
{
  const AnimData *adt = ob.adt;
  return adt != nullptr && (adt->action != nullptr || !BLI_listbase_is_empty(&adt->drivers) ||
                            !BLI_listbase_is_empty(&adt->nla_tracks));
}

/** \a ob or something above it moves without the user. */
static bool moves_by_itself(const Object *ob)
{
  for (; ob != nullptr; ob = ob->parent) {
    if (is_animated(*ob) || !BLI_listbase_is_empty(&ob->constraints)) {
      return true;
    }
  }
  return false;
}

Set<const Object *> local_space_objects(Main &bmain)
{
  Set<const Object *> result;
  auto read_constraints = [&](const Object *owner, ListBaseT<bConstraint> &constraints) {
    for (bConstraint &con : constraints) {
      if (con.flag & CONSTRAINT_OFF) {
        continue;
      }
      if (owner != nullptr && con.ownspace == CONSTRAINT_SPACE_LOCAL) {
        result.add(owner);
      }
      ListBaseT<bConstraintTarget> targets = {nullptr, nullptr};
      if (BKE_constraint_targets_get(&con, &targets)) {
        for (const bConstraintTarget &target : targets) {
          if (target.tar != nullptr && target.subtarget[0] == '\0' &&
              target.space == CONSTRAINT_SPACE_LOCAL)
          {
            result.add(target.tar);
          }
        }
        BKE_constraint_targets_flush(&con, &targets, true);
      }
    }
  };
  for (Object &ob : bmain.objects) {
    read_constraints(&ob, ob.constraints);
    if (ob.pose != nullptr) {
      for (bPoseChannel &pchan : ob.pose->chanbase) {
        read_constraints(nullptr, pchan.constraints);
      }
    }
  }
  BKE_animdata_main_cb(&bmain, [&](ID * /*id*/, AnimData *adt) {
    for (const FCurve &fcurve : adt->drivers) {
      if (fcurve.driver == nullptr) {
        continue;
      }
      for (const DriverVar &var : fcurve.driver->variables) {
        if (var.type != DVAR_TYPE_TRANSFORM_CHAN) {
          continue;
        }
        const DriverTarget &target = var.targets[0];
        if (target.id != nullptr && GS(target.id->name) == ID_OB && target.pchan_name[0] == '\0' &&
            (target.flag & DTAR_FLAG_LOCALSPACE) && (target.flag & DTAR_FLAG_LOCAL_CONSTS))
        {
          result.add(reinterpret_cast<const Object *>(target.id));
        }
      }
    }
  });
  return result;
}

static float4x4 contribution(Depsgraph *depsgraph, Scene *scene, Object *ob)
{
  if (ob->parent == nullptr) {
    return float4x4::identity();
  }
  return BKE_object_calc_parent(depsgraph, scene, ob) * float4x4(ob->parentinv);
}

static bool nearly_equal(const float4x4 &a, const float4x4 &b)
{
  float scale = 1.0f, worst = 0.0f;
  for (int c = 0; c < 4; c++) {
    for (int r = 0; r < 4; r++) {
      scale = std::max(scale, std::abs(a[c][r]));
      worst = std::max(worst, std::abs(a[c][r] - b[c][r]));
    }
  }
  return worst <= 1e-5f * scale;
}

/** Is the object where the run left it: nobody posed the armature or moved it since? */
static bool still_placed(const Object &ob, const float4x4 &current)
{
  const IDProperty *prop = property(ob, PROP_PLACED);
  if (prop == nullptr || prop->type != IDP_ARRAY || prop->subtype != IDP_FLOAT || prop->len != 16)
  {
    return false;
  }
  return nearly_equal(float4x4(static_cast<const float *>(prop->data.pointer)), current);
}

static Restore read_restore(Depsgraph *depsgraph, Scene *scene, Object *ob, const Object *rig)
{
  Restore plan;
  plan.ob = ob;
  if (!from_mesh::read_parent_record(*ob, plan.old, PARENT_KEYS)) {
    return plan;
  }
  plan.bound = rig != nullptr && ob->parent == rig;
  plan.dropped = ob->parent == nullptr && !is_identity_m4(ob->parentinv);
  plan.old.parent = from_mesh::usable_parent(scene, ob, plan.old.parent);
  if (plan.old.parent == rig) {
    plan.old.parent = nullptr;
  }
  if (plan.bound) {
    plan.current = contribution(depsgraph, scene, ob);
    const ParentRecord now = from_mesh::record_parent(depsgraph, scene, ob);
    from_mesh::apply_parent_fields(*ob, plan.old);
    plan.before = contribution(depsgraph, scene, ob);
    from_mesh::apply_parent_fields(*ob, now);
    if (plan.old.parent != nullptr && still_placed(*ob, plan.current) &&
        moves_by_itself(plan.old.parent))
    {
      /* The old fields come back exactly, whatever the parent does at this frame. */
      plan.current = plan.before;
    }
  }
  return plan;
}

/** True when the object had been moved since the run and was kept where it is. */
static bool apply_restore(Depsgraph *depsgraph, Scene *scene, Restore &plan)
{
  Object *ob = plan.ob;
  if (!plan.bound) {
    return false;
  }
  float4x4 basis;
  BKE_object_to_mat4(ob, basis.ptr());
  from_mesh::apply_parent_fields(*ob, plan.old);
  if (nearly_equal(plan.before, plan.current)) {
    return false;
  }
  if (ob->parent != nullptr) {
    bool ok = false;
    const float4x4 inverse = math::invert(BKE_object_calc_parent(depsgraph, scene, ob), ok);
    if (ok) {
      const float4x4 parentinv = inverse * plan.current;
      copy_m4_m4(ob->parentinv, parentinv.ptr());
      return true;
    }
    ob->parent = nullptr;
    ob->partype = PAROBJECT;
  }
  /* No parent to carry the offset: the object's own values take it. */
  const float4x4 world = plan.current * basis;
  BKE_object_apply_mat4(ob, world.ptr(), false, false);
  return true;
}

/**
 * After the armature was deleted: give the old parent back to an object Blender cut loose. With
 * \a keep_world it stays where it is now (the parent inverse cancels the parent), else the stored
 * values come back, which puts it where it was before the run.
 */
static void restore_dropped(Depsgraph *depsgraph,
                            Scene *scene,
                            Restore &plan,
                            const bool keep_world)
{
  Object *ob = plan.ob;
  if (!plan.dropped) {
    return;
  }
  from_mesh::apply_parent_fields(*ob, plan.old);
  if (keep_world && ob->parent != nullptr) {
    bool ok = false;
    const float4x4 inverse = math::invert(BKE_object_calc_parent(depsgraph, scene, ob), ok);
    if (ok) {
      copy_m4_m4(ob->parentinv, inverse.ptr());
    }
    else {
      from_mesh::apply_parent_fields(*ob, ParentRecord());
    }
  }
}

/** Take the modifier, the vertex group and the properties of the run off one object. */
static void strip_object(
    Main *bmain, Scene *scene, ReportList *reports, Object *ob, const Object *rig)
{
  if (const IDProperty *prop = property(*ob, PROP_MODIFIER); prop && prop->type == IDP_STRING) {
    ModifierData *md = BKE_modifiers_findby_name(ob, IDP_string_get(prop));
    if (md != nullptr && md->type == eModifierType_Armature) {
      const Object *used = reinterpret_cast<const ArmatureModifierData *>(md)->object;
      /* A modifier the user has pointed elsewhere is theirs now. */
      if (used == nullptr || used == rig) {
        ed::object::modifier_remove(reports, bmain, scene, ob, md);
      }
    }
  }
  if (const IDProperty *prop = property(*ob, PROP_GROUP); prop && prop->type == IDP_STRING) {
    if (bDeformGroup *group = BKE_object_defgroup_find_name(ob, IDP_string_get(prop))) {
      BKE_object_defgroup_remove(ob, group);
    }
  }
  if (const IDProperty *prop = property(*ob, PROP_ACTIVE_GROUP); prop && prop->type == IDP_INT) {
    BKE_object_defgroup_active_index_set(ob, IDP_int_get(prop));
  }
  from_mesh::remove_parent_record(*ob, PARENT_KEYS);
  for (const char *name :
       {PROP_RIG, PROP_GROUP, PROP_MODIFIER, PROP_ACTIVE_GROUP, PROP_PLACED, PROP_ACTIVE})
  {
    if (IDProperty *prop = IDP_GetPropertyFromGroup(ob->id.properties, name)) {
      IDP_FreeFromGroup(ob->id.properties, prop);
    }
  }
  DEG_id_tag_update(&ob->id, ID_RECALC_TRANSFORM | ID_RECALC_GEOMETRY | ID_RECALC_SYNC_TO_EVAL);
  if (ob->type == OB_MESH) {
    DEG_id_tag_update(ob->data, ID_RECALC_GEOMETRY);
  }
}

/**
 * Restore and strip \a objects, all of the armature \a rig (null when it is gone). Every object
 * is read before the first one changes: a parent that is restored does not move, so its matrix
 * of now is the right one to compare with. Returns the number of objects kept in a new place.
 */
static int restore_objects(bContext *C,
                           ReportList *reports,
                           Span<Object *> objects,
                           const Object *rig,
                           const bool keep_world)
{
  Main *bmain = CTX_data_main(C);
  Scene *scene = CTX_data_scene(C);
  Depsgraph *depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
  const bool rig_is_gone = rig == nullptr || !in_a_scene(*bmain, rig);

  Vector<Restore> plans;
  for (Object *ob : objects) {
    plans.append(read_restore(depsgraph, scene, ob, rig));
  }
  int moved = 0;
  for (Restore &plan : plans) {
    moved += apply_restore(depsgraph, scene, plan);
    if (rig_is_gone) {
      restore_dropped(depsgraph, scene, plan, keep_world);
    }
    strip_object(bmain, scene, reports, plan.ob, rig);
  }
  DEG_relations_tag_update(bmain);
  return moved;
}

/** An armature the user deleted stays in the file while objects point at it: once nothing
 * does, it goes for good. */
static void delete_gone_rig(Main *bmain, Object *rig)
{
  if (rig == nullptr || in_a_scene(*bmain, rig) || rig->id.us > 0 || !ID_IS_EDITABLE(&rig->id)) {
    return;
  }
  ID *data = static_cast<ID *>(rig->data);
  BKE_id_delete(bmain, rig);
  if (data != nullptr && data->us == 0) {
    BKE_id_delete(bmain, data);
  }
}

int clean_leftovers(bContext *C, ReportList *reports, Span<Object *> objects)
{
  Main *bmain = CTX_data_main(C);
  int cleaned = 0;
  Set<Object *> gone;
  for (Object *ob : objects) {
    if (has_marker(*ob) && live_rig(*bmain, *ob) == nullptr) {
      Object *rig = marker_rig(*ob);
      restore_objects(C, reports, {ob}, rig, true);
      if (rig != nullptr) {
        gone.add(rig);
      }
      cleaned++;
    }
  }
  for (Object *rig : gone) {
    delete_gone_rig(bmain, rig);
  }
  return cleaned;
}

/** BFA - review 20 (#7381): the rig was made in the file this override comes from. Its parents and
 * modifiers come back with every load, only that file can remove it. */
static bool from_library(const Object &ob)
{
  if (!ID_IS_OVERRIDE_LIBRARY(&ob.id) || ob.id.override_library->reference == nullptr) {
    return false;
  }
  const Object &source = *id_cast<const Object *>(ob.id.override_library->reference);
  return has_marker(source) || property(source, PROP_MADE) != nullptr;
}

/** The armatures and left over objects the selection points to. */
static void find_targets(bContext *C, Vector<Object *> &r_rigs, Vector<Object *> &r_orphans)
{
  auto take = [&](Object *ob) {
    Object *rig = nullptr;
    if (!ID_IS_EDITABLE(&ob->id) || from_library(*ob)) {
      return;
    }
    if (ob->type == OB_ARMATURE && property(*ob, PROP_MADE) != nullptr) {
      rig = ob;
    }
    else if (has_marker(*ob)) {
      rig = marker_rig(*ob);
      if (rig == nullptr) {
        r_orphans.append(ob);
      }
    }
    if (rig != nullptr && !r_rigs.as_span().contains(rig)) {
      r_rigs.append(rig);
    }
  };
  /* The button in a modifier panel is about its own rig only, see #remove_context_object. */
  if (Object *ob = remove_context_object(C)) {
    take(ob);
    return;
  }
  CTX_DATA_BEGIN (C, Object *, ob, selected_objects) {
    take(ob);
  }
  CTX_DATA_END;
}

Object *remove_context_object(const bContext *C)
{
  return static_cast<Object *>(CTX_data_pointer_get_type(C, "bfa_remove_rig_of", RNA_Object).data);
}

bool can_remove(bContext *C)
{
  Vector<Object *> rigs, orphans;
  find_targets(C, rigs, orphans);
  return !rigs.is_empty() || !orphans.is_empty();
}

int remove_selected(bContext *C, ReportList *reports)
{
  Main *bmain = CTX_data_main(C);
  Scene *scene = CTX_data_scene(C);
  ViewLayer *view_layer = CTX_data_view_layer(C);

  Vector<Object *> rigs, orphans;
  find_targets(C, rigs, orphans);

  Vector<Object *> restored;
  Object *was_active = nullptr;
  int moved = 0;
  auto restore = [&](const Span<Object *> objects, Object *rig) {
    for (Object *ob : objects) {
      if (property(*ob, PROP_ACTIVE) != nullptr) {
        was_active = ob;
      }
    }
    moved += restore_objects(C, reports, objects, rig, false);
    restored.extend(objects);
  };

  for (Object *rig : rigs) {
    Vector<Object *> objects;
    for (Object &ob : bmain->objects) {
      if (has_marker(ob) && marker_rig(ob) == rig && ID_IS_EDITABLE(&ob.id)) {
        objects.append(&ob);
      }
    }
    if (objects.is_empty()) {
      /* A copy of a rig without objects of its own: not ours to delete. */
      continue;
    }
    restore(objects, rig);
    if (!in_a_scene(*bmain, rig)) {
      delete_gone_rig(bmain, rig);
      continue;
    }
    /* The evaluated matrices must follow the restored parents before the rig goes. */
    CTX_data_ensure_evaluated_depsgraph(C);
    /* The objects can be used in several scenes: the armature may not be in the current one. */
    auto exists = [&]() {
      return std::any_of(bmain->objects.begin(), bmain->objects.end(), [&](const Object &ob) {
        return &ob == rig;
      });
    };
    for (Scene &holder : bmain->scenes) {
      if (exists() && BKE_collection_has_object_recursive(holder.master_collection, rig)) {
        from_mesh::delete_rigs_if_unused(bmain, &holder, reports, {rig});
      }
    }
    if (exists() && in_a_scene(*bmain, rig)) {
      BKE_report(reports, RPT_WARNING, RPT_("Armature: kept - other objects still use it"));
    }
  }
  for (Object *ob : orphans) {
    restore({ob}, nullptr);
  }
  if (restored.is_empty()) {
    return 0;
  }

  /* The objects are selected again and the active one is the one that was. */
  BKE_view_layer_synced_ensure(*bmain, scene, view_layer);
  for (Object *ob : restored) {
    if (Base *base = BKE_view_layer_base_find(view_layer, ob)) {
      ed::object::base_select(base, ed::object::BA_SELECT);
    }
  }
  if (Base *base = BKE_view_layer_base_find(view_layer,
                                            was_active != nullptr ? was_active : restored[0]))
  {
    ed::object::base_activate(C, base);
  }
  if (moved > 0) {
    BKE_reportf(reports,
                RPT_INFO,
                RPT_("Remove Armature: kept in the new place - moved since the armature was made "
                     "(objects: %d)"),
                moved);
  }
  DEG_relations_tag_update(bmain);
  DEG_id_tag_update(&scene->id, ID_RECALC_SELECT);
  WM_event_add_notifier(C, NC_OBJECT | ND_DRAW, nullptr);
  WM_event_add_notifier(C, NC_SCENE | ND_OB_ACTIVE, scene);
  return int(restored.size());
}

}  // namespace blender::ed::armature::from_selection
