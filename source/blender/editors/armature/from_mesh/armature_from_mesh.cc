/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): the two operators.
 *
 * - `OBJECT_OT_armature_from_mesh`: the active mesh -> gather -> analysis (`analyse_rig`, no scene
 *   access) -> armature object -> weights -> mesh parented -> the other selected objects follow it
 *   as clothes or props (see the block "Selected Objects"). Last, "Apply Transforms"
 *   (`from_mesh_apply.cc`). One undo step, every option in the
 *   redo panel (custom `ui` callback with a row of Detail presets; options that do nothing in the
 *   last run are not shown). In Mesh Edit Mode it leaves Edit Mode first (the edits are written),
 *   works on the whole mesh, and ends in Object Mode with the armature selected; the undo step
 *   returns to Edit Mode.
 * - `OBJECT_OT_armature_from_mesh_remove`: takes the rig away again and gives the scene back as it
 *   was: modifier, the vertex groups the tool made (a list remembered on the mesh data, never the
 *   groups of the user), the parent of the mesh with its type, bone and inverse, the selection,
 * the armature object and data. What is written and restored is described at the blocks "Parents"
 *   and "Left-overs" and at #remove_tool_rigs. What the user attached to an armature
 *   (hand-made, imported or generated) is only unbound, see the block "Unbind any armature".
 *
 * Rules the operator keeps (as the Python prototype, and the hardening round of #7373):
 * - Nothing in the scene changes before the analysis has finished; a failure cancels with a
 *   message. Coordinates that are not numbers or absurdly large are refused first, naming the
 *   object (#find_invalid_input).
 * - The run never moves anything in world space: a mesh keeps its parent chain (the rig takes the
 *   old parent), constraints and animation are not touched (no matrix of a mesh is decomposed).
 *   Only "Apply Transforms" moves rotation and scale from a bound mesh into its data, after the
 *   rig is built; with it off the mesh data and the object values are never changed.
 * - Only the active mesh is rigged, or with it the other parts of one model ("Parts", see
 *   `from_mesh_join.cc`). With a live rig from this tool it is refused; the left-overs of a rig
 * the user deleted by hand are cleaned and the run goes on. Vertex groups of the user that are
 * named like a new bone refuse the run (all names listed), except with Weights None. A part of a
 * model with such groups hangs on one bone instead, its groups stay.
 * - The analysis uses the evaluated meshes (what you see), the weights go to the original
 *   vertices.
 * - For runs estimated at 1.5 s or more a progress panel in the 3D views and the busy cursor
 *   (`from_mesh_progress_panel.cc`); ended on every exit path.
 *
 * Weights: Smooth (own, from the distance to the bones), Automatic (bone heat through the
 * existing parenting code; every vertex must get a weight, else the mesh falls back to
 * Smooth), Rigid Pieces (every shell follows one bone), None. An assembly of rigid parts always
 * weights 1 to the bone of its part.
 *
 * Translation: every text the user reads (property labels and tooltips, enum items, reports, the
 * confirmation dialog) is a plain English literal wrapped for extraction (`RPT_`, `IFACE_`) or in
 * the RNA definition, and a composed text is built from translated parts (`%s` and `%d` only stand
 * for names and numbers). `port/NEW_STRINGS.md` lists them all.
 */

#include <algorithm>
#include <array>
#include <functional>
#include <memory>
#include <optional>
#include <string>
#include <vector>

#include "BLI_bounds.hh"
#include "BLI_kdtree_new.hh"
#include "BLI_listbase.hh"
#include "BLI_map.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_matrix_c.hh"
#include "BLI_math_rotation.hh"
#include "BLI_math_vector.hh"
#include "BLI_set.hh"
#include "BLI_string.hh"
#include "BLI_string_utf8.hh"
#include "BLI_string_utils.hh"

#include "BLT_translation.hh"

#include "BKE_armature.hh"
#include "BKE_collection.hh"
#include "BKE_context.hh"
#include "BKE_deform.hh"
#include "BKE_global.hh"
#include "BKE_idprop.hh"
#include "BKE_layer.hh"
#include "BKE_lib_id.hh"
#include "BKE_library.hh"
#include "BKE_main.hh"
#include "BKE_mesh.h"
#include "BKE_mesh.hh"
#include "BKE_modifier.hh"
#include "BKE_object.hh"
#include "BKE_object_deform.h"
#include "BKE_object_types.hh"
#include "BKE_report.hh"
#include "BKE_scene.hh"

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

#include "ED_armature.hh"
#include "ED_object.hh"
#include "ED_screen.hh"

#include "../meshlaplacian.h"

#include "from_mesh.hh"
#include "from_mesh_apply.hh"
#include "from_mesh_face.hh"
#include "from_mesh_follow.hh"
#include "from_mesh_intern.hh"
#include "from_mesh_jaw.hh"
#include "from_mesh_join.hh"
#include "from_mesh_mouth.hh"
#include "from_mesh_parent.hh"
#include "from_mesh_part_bones.hh"
#include "from_mesh_parts.hh"
#include "from_mesh_progress_panel.hh"
/* BFA - the shared Remove also takes away rigs of Armature from Selection (#7381). */
#include "../from_selection/from_selection.hh"
#include "from_mesh_rig.hh"
#include "from_mesh_squash.hh"

namespace blender {

using namespace ed::armature::from_mesh;

namespace {

/** Custom properties on the armature data: how the tool recognises its own rigs. */
constexpr const char *PROP_VERSION = "bfa_rig_version";
constexpr const char *PROP_PROV = "bfa_rig_prov";
constexpr const char *PROP_ORIGIN = "bfa_rig_origin";
/** Value kept from the prototype so that its rigs are recognised too. */
constexpr const char *ORIGIN_VALUE = "quick_rig";
constexpr int RIG_VERSION = 1;
/**
 * Custom properties on the MESH OBJECT: what it was before the run, so that Remove can give it
 * back exactly. Written at build time, read by Remove (also after save and reload, and when the
 * rig object is gone). Rigs made before this round have none of them and are removed as before.
 * - `bfa_rig_parented`: 1 when the run changed the parent of this object (the marker).
 * - `bfa_rig_parent`: the old parent object (an ID pointer, so a rename does not lose it); absent
 *   when the mesh had no parent.
 * - `bfa_rig_parent_ints`: parent type, then the three vertex indices of a vertex parent.
 * - `bfa_rig_parent_bone`: the parent bone name of a bone parent.
 * - `bfa_rig_parent_matrix`: the 16 floats of the parent inverse matrix and the head/tail factor.
 */
constexpr const char *PROP_PARENTED = "bfa_rig_parented";
constexpr const char *PROP_PARENT = "bfa_rig_parent";
constexpr const char *PROP_PARENT_INTS = "bfa_rig_parent_ints";
constexpr const char *PROP_PARENT_BONE = "bfa_rig_parent_bone";
constexpr const char *PROP_PARENT_MATRIX = "bfa_rig_parent_matrix";
/* BFA - the names above as one set: the helpers below also serve Armature from Selection
 * (#7381), which stores its old parents under its own names. */
constexpr ParentKeys MESH_PARENT_KEYS = {
    PROP_PARENTED, PROP_PARENT, PROP_PARENT_INTS, PROP_PARENT_BONE, PROP_PARENT_MATRIX};
/** Left-overs: see the block "Left-overs" below. */
constexpr const char *PROP_GROUPS = "bfa_rig_groups";
constexpr const char *PROP_MODIFIER = "bfa_rig_modifier";
constexpr const char *PROP_ACTIVE = "bfa_rig_active";
/** On every object that follows a rigged mesh as clothes or prop: that mesh (an ID pointer).
 * Remove takes the followers of a selected mesh with it. */
constexpr const char *PROP_FOLLOWS = "bfa_rig_follows";
/** Remove deletes only bone shape objects of this name (made by Quick Bendy Bone). */
constexpr const char *BENDY_SHAPE_PREFIX = "BendyShape";

/** Estimated seconds per 1000 faces for the whole run (fitted on the test shapes). */
constexpr float EST_SECONDS_PER_KFACE = 0.09f;
/** Shorter estimated runs show no progress (it would only flash). */
constexpr float PROGRESS_MIN_SECONDS = 1.5f;
/** Esc is looked for at most this often (seconds) from the progress callback. */
constexpr double ESC_POLL_SECONDS = 0.05;
/** Share of the bar used by the analysis; the armature 0.88..0.91, the weights of the body up to
 * 0.97, clothes and props the rest. */
constexpr float ANALYSE_SHARE = 0.88f;
constexpr float ARMATURE_SHARE = 0.91f;
constexpr float BODY_SHARE = 0.97f;

/**
 * More triangles than this in the selection (counted as the gather step reads them, see
 * #selected_triangle_count) and the operator asks before it runs from a menu or a key: a mesh of
 * this size takes a minute or more. The redo panel and Python calls never ask. 1 million:
 * anything that takes over 30 to 60 seconds. The same limit switches
 * Automatic weights to Smooth weights, in every call path: the bone heat solver cannot be stopped
 * with Esc and takes many minutes on a mesh this heavy.
 */
constexpr int HEAVY_MESH_TRIANGLES = 1000000;

/**
 * BFA - "Selected Objects" (#7373): the run asks first when another selected mesh is larger than
 * the active one by this factor (volume of the bounds). Near-ties do not ask.
 */
constexpr float LARGER_MESH_RATIO = 1.25f;

/** More loose parts than this and "Group Small Parts" is offered (the limit of an assembly). */
constexpr int MANY_LOOSE_PARTS = 40;

/**
 * BFA - cleanup (#7373): the summary line mentions the cleanup only when it mattered: this many
 * surface pieces became one by the merge of split seams, or this many small loose shells (eyes,
 * buttons, ...) follow the body. A single eye or one split vertex is not worth a sentence.
 */
constexpr int CLEANUP_NOTE_MIN_PATCHES = 2;
constexpr int CLEANUP_NOTE_MIN_PARTS = 3;

/** Detail values of the preset row (Low, Medium, High). */
constexpr float DETAIL_LOW = 0.3f, DETAIL_MEDIUM = 0.6f, DETAIL_HIGH = 0.9f;

/**
 * BFA - pieces and presets (#7373): #Auto is the preset that picks the weights from how the rig
 * was built (see #resolve_auto_weights); #Automatic is Blender's bone heat as before. The values
 * of the old items stay, new ones are added behind them.
 */
enum class WeightMode : int {
  Smooth = 0,
  Automatic = 1,
  Rigid = 2,
  None = 3,
  Auto = 4,
  /* 5 was "Parented" in test builds; a prop of "Selected Objects" does that now. */
};
enum class DetailPreset : int { Low = 0, Medium = 1, High = 2, Custom = 3 };

/* -------------------------------------------------------------------- */
/** \name Rig recognition
 * \{ */

static bool is_rig_object(const Object *arm_ob)
{
  if (arm_ob == nullptr || arm_ob->type != OB_ARMATURE || arm_ob->data == nullptr) {
    return false;
  }
  const bArmature *arm = id_cast<const bArmature *>(arm_ob->data);
  const IDProperty *props = arm->id.properties;
  if (props == nullptr) {
    return false;
  }
  const IDProperty *origin = IDP_GetPropertyFromGroup(props, PROP_ORIGIN);
  return origin != nullptr && origin->type == IDP_STRING &&
         STREQ(IDP_string_get(origin), ORIGIN_VALUE);
}

/** The armature object a mesh uses through an Armature modifier and that this tool made. */
static Object *rig_of(const Object *ob)
{
  for (const ModifierData &md_ref : ob->modifiers) {
    const ModifierData *md = &md_ref;
    if (md->type == eModifierType_Armature) {
      Object *arm_ob = reinterpret_cast<const ArmatureModifierData *>(md)->object;
      if (is_rig_object(arm_ob)) {
        return arm_ob;
      }
    }
  }
  return nullptr;
}

static void tag_rig(bArmature &arm)
{
  IDProperty *group = IDP_EnsureProperties(&arm.id);
  IDP_AddToGroup(group, bke::idprop::create(PROP_VERSION, RIG_VERSION).release());
  IDP_AddToGroup(group, bke::idprop::create(PROP_PROV, "kit").release());
  IDP_AddToGroup(group, bke::idprop::create(PROP_ORIGIN, ORIGIN_VALUE).release());
}

static bool poll_object_or_edit_mesh_with_selection(bContext *C)
{
  const eContextObjectMode mode = CTX_data_mode_enum(C);
  if (mode != CTX_MODE_OBJECT && mode != CTX_MODE_EDIT_MESH) {
    return false;
  }
  /* Not "a mesh is selected": the redo panel checks the poll in the state AFTER the operator (the
   * armature is selected then, the meshes are not), and refuses to repeat when it fails. */
  return CTX_DATA_COUNT(C, selected_objects) > 0;
}

static void collect_bone_names(const Bone *bone, Vector<std::string> &r_names)
{
  r_names.append(bone->name);
  for (const Bone &child_ref : bone->childbase) {
    const Bone *child = &child_ref;
    collect_bone_names(child, r_names);
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Parents (BFA, #7373 hardening)
 *
 * A mesh that already has a parent (a group empty, a controller, another armature, a bone, a
 * vertex) keeps its place in the hierarchy: the new rig takes that parent (same type, bone and
 * parent inverse), and the mesh becomes a child of the rig with its world matrix unchanged. The
 * run never decomposes a matrix of the mesh: its own transform values stay as they are and only
 * the parent inverse is computed. So a negative or zero scale, a rotation, a constraint or an
 * animated value is left alone (the matrix before the constraints is what is preserved).
 * \{ */

static bool same_parent(const ParentRecord &a, const ParentRecord &b)
{
  return a.parent == b.parent && a.partype == b.partype && STREQ(a.bone, b.bone) &&
         a.par[0] == b.par[0] && a.par[1] == b.par[1] && a.par[2] == b.par[2];
}

static ParentRecord read_parent(Depsgraph *depsgraph, Scene *scene, Object *ob)
{
  ParentRecord rec;
  rec.parent = ob->parent;
  rec.partype = ob->partype;
  for (int k = 0; k < 3; k++) {
    rec.par[k] = (&ob->par1)[k];
  }
  STRNCPY(rec.bone, ob->parsubstr);
  copy_m4_m4(rec.parentinv, ob->parentinv);
  rec.tail_factor = ob->parent_bone_head_tail_factor;
  if (rec.parent != nullptr) {
    rec.parent_matrix = BKE_object_calc_parent(depsgraph, scene, ob);
  }
  return rec;
}

/** Set the parent fields of \a ob from a record (no matrix is computed). */
static void apply_record(Object &ob, const ParentRecord &rec)
{
  ob.parent = rec.parent;
  ob.partype = eObject_Partype(rec.partype);
  for (int k = 0; k < 3; k++) {
    (&ob.par1)[k] = rec.par[k];
  }
  STRNCPY(ob.parsubstr, rec.bone);
  copy_m4_m4(ob.parentinv, rec.parentinv);
  ob.parent_bone_head_tail_factor = rec.tail_factor;
}

static float max_abs_difference(const float4x4 &a, const float4x4 &b)
{
  float worst = 0.0f;
  for (int c = 0; c < 4; c++) {
    for (int r = 0; r < 4; r++) {
      worst = std::max(worst, std::abs(a[c][r] - b[c][r]));
    }
  }
  return worst;
}

static float max_abs_entry(const float4x4 &a)
{
  float worst = 0.0f;
  for (int c = 0; c < 4; c++) {
    for (int r = 0; r < 4; r++) {
      worst = std::max(worst, std::abs(a[c][r]));
    }
  }
  return worst;
}

/** Two matrices are the same when they differ by less than float rounding of their size. */
static bool matrices_equal(const float4x4 &a, const float4x4 &b)
{
  return max_abs_difference(a, b) <= 1e-4f * (1.0f + std::max(max_abs_entry(a), max_abs_entry(b)));
}

/** The matrix of the local transform values of \a ob (loc, rot, scale and deltas). */
static float4x4 local_matrix(const Object &ob)
{
  float4x4 m;
  BKE_object_to_mat4(&ob, m.ptr());
  return m;
}

static void set_property(IDProperty *group,
                         std::unique_ptr<IDProperty, bke::idprop::IDPropertyDeleter> prop)
{
  IDP_ReplaceInGroup(group, prop.release());
}

/** Remember the old parent on the mesh object (see #PROP_PARENTED). */
static void write_parent_props(Object &ob,
                               const ParentRecord &rec,
                               const ParentKeys &keys = MESH_PARENT_KEYS)
{
  IDProperty *group = IDP_EnsureProperties(&ob.id);
  set_property(group, bke::idprop::create(keys.parented, 1));
  if (rec.parent != nullptr) {
    set_property(group, bke::idprop::create(keys.parent, &rec.parent->id));
  }
  else if (IDProperty *old = IDP_GetPropertyFromGroup(group, keys.parent)) {
    IDP_FreeFromGroup(group, old);
  }
  const int ints[4] = {rec.partype, rec.par[0], rec.par[1], rec.par[2]};
  set_property(group, bke::idprop::create(keys.ints, Span<int32_t>(ints, 4)));
  set_property(group, bke::idprop::create(keys.bone, rec.bone));
  float matrix[17];
  memcpy(matrix, rec.parentinv, sizeof(float) * 16);
  matrix[16] = rec.tail_factor;
  set_property(group, bke::idprop::create(keys.matrix, Span<float>(matrix, 17)));
}

/** The stored parent of a mesh object; false when the run did not write one (older rigs). */
static bool read_parent_props(const Object &ob,
                              ParentRecord &r_rec,
                              const ParentKeys &keys = MESH_PARENT_KEYS)
{
  const IDProperty *group = ob.id.properties;
  if (group == nullptr || IDP_GetPropertyFromGroup(group, keys.parented) == nullptr) {
    return false;
  }
  const IDProperty *parent = IDP_GetPropertyFromGroup(group, keys.parent);
  if (parent != nullptr && parent->type == IDP_ID) {
    ID *id = IDP_ID_get(parent);
    r_rec.parent = (id != nullptr && GS(id->name) == ID_OB) ? reinterpret_cast<Object *>(id) :
                                                              nullptr;
  }
  const IDProperty *ints = IDP_GetPropertyFromGroup(group, keys.ints);
  if (ints != nullptr && ints->type == IDP_ARRAY && ints->subtype == IDP_INT && ints->len == 4) {
    const int *values = static_cast<const int *>(ints->data.pointer);
    r_rec.partype = values[0];
    for (int k = 0; k < 3; k++) {
      r_rec.par[k] = values[k + 1];
    }
  }
  const IDProperty *bone = IDP_GetPropertyFromGroup(group, keys.bone);
  if (bone != nullptr && bone->type == IDP_STRING) {
    STRNCPY(r_rec.bone, IDP_string_get(bone));
  }
  const IDProperty *matrix = IDP_GetPropertyFromGroup(group, keys.matrix);
  if (matrix != nullptr && matrix->type == IDP_ARRAY && matrix->subtype == IDP_FLOAT &&
      matrix->len == 17)
  {
    const float *values = static_cast<const float *>(matrix->data.pointer);
    memcpy(r_rec.parentinv, values, sizeof(float) * 16);
    r_rec.tail_factor = values[16];
  }
  return true;
}

static void remove_parent_props(Object &ob, const ParentKeys &keys = MESH_PARENT_KEYS)
{
  IDProperty *group = ob.id.properties;
  if (group == nullptr) {
    return;
  }
  for (const char *name : {keys.parented, keys.parent, keys.ints, keys.bone, keys.matrix}) {
    if (IDProperty *prop = IDP_GetPropertyFromGroup(group, name)) {
      IDP_FreeFromGroup(group, prop);
    }
  }
}

/**
 * The rig takes over the parent \a ref of a mesh. Its own transform values come from the matrix
 * that places it in world space as \a world, with the same parent inverse the mesh had, so a
 * rig under a posed controller moves with it. When that matrix has shear (a parent with a
 * non-uniform scale and a turn) the values cannot hold it: the values stay at identity and the
 * parent inverse carries the whole offset, which is exact. Returns the world matrix the rig has
 * in the end (equal to \a world up to float rounding).
 */
static float4x4 adopt_parent(Object &armature, const float4x4 &world, const ParentRecord &ref)
{
  apply_record(armature, ref);
  if (armature.partype == PARSKEL) {
    /* A rig cannot deform like a mesh does; the matrices of the two types are the same. */
    armature.partype = PAROBJECT;
  }
  const float4x4 base = ref.parent_matrix * float4x4(ref.parentinv);
  bool ok = false;
  const float4x4 base_inverse = math::invert(base, ok);
  if (ok) {
    const float4x4 wanted_local = base_inverse * world;
    BKE_object_apply_mat4(&armature, wanted_local.ptr(), false, false);
    if (matrices_equal(local_matrix(armature), wanted_local)) {
      return base * local_matrix(armature);
    }
  }
  /* The parent inverse carries the offset and the local values are identity. */
  BKE_object_apply_mat4(&armature, float4x4::identity().ptr(), false, false);
  bool parent_ok = false;
  const float4x4 parent_inverse = math::invert(ref.parent_matrix, parent_ok);
  if (!parent_ok) {
    /* A parent that cannot be inverted (zero scale) cannot hold anything: no parent. */
    armature.parent = nullptr;
    armature.partype = PAROBJECT;
    armature.parsubstr[0] = '\0';
    unit_m4(armature.parentinv);
    BKE_object_apply_mat4(&armature, world.ptr(), false, false);
    return world;
  }
  const float4x4 inverse = parent_inverse * world;
  copy_m4_m4(armature.parentinv, inverse.ptr());
  return ref.parent_matrix * inverse;
}

/**
 * The mesh becomes the child of the rig and keeps the matrix it had before the constraints: its
 * parent inverse is `inverse(rig) * old parent * old inverse`, so (rig * inverse * local values)
 * is what (old parent * old inverse * local values) was. Nothing of the mesh is decomposed.
 */
static void set_mesh_parent(Object &mesh_ob,
                            Object &armature,
                            const float4x4 &armature_world,
                            const ParentRecord &old)
{
  mesh_ob.parent = &armature;
  mesh_ob.partype = PAROBJECT;
  mesh_ob.parsubstr[0] = '\0';
  bool ok = false;
  const float4x4 armature_inverse = math::invert(armature_world, ok);
  if (!ok) {
    return;
  }
  const float4x4 inverse = armature_inverse * old.parent_matrix * old.inverse_matrix();
  copy_m4_m4(mesh_ob.parentinv, inverse.ptr());
}

/**
 * The stored old parent of \a ob, when it can still be its parent; else null. BFA - review 12: the
 * property keeps an object the user deleted alive (it is a user of it) but out of every scene;
 * parenting the mesh to it hid the parent, and the file lost it on the next save (an object no
 * scene holds has no user left once the property is gone), so the mesh jumped after a reload.
 */
static Object *usable_old_parent(Scene *scene, const Object *ob, Object *parent)
{
  if (parent == nullptr ||
      !BKE_collection_has_object_recursive(scene->master_collection, parent) ||
      BKE_object_parent_loop_check(parent, ob))
  {
    return nullptr;
  }
  return parent;
}

/**
 * Give a mesh back its parent from the properties of the run. The local transform values are not
 * touched when the place the mesh has now (before constraints) is what the old parent gives with
 * them, which is the normal case, also for a negative or zero scale. Only when the user moved the
 * rig or the mesh since (the mesh is not where the old parent would put it) the world matrix wins
 * and the values are re-derived from it (the old behavior). Returns false for a rig of an older
 * version that did not store the parent.
 *
 * BFA - "Selected Objects" (#7373): \a restoring holds the objects this Remove gives back. When
 * the old parent is one of them, or hangs below one (a finger bone the run left alone, on one that
 * is posed), it is not where it was yet, so the stored values are not compared. A prop hangs on a
 * bone: it is compared with the bone at REST, a posed rig leaves nothing posed.
 */
static bool restore_parent(Depsgraph *depsgraph,
                           Scene *scene,
                           Object *ob,
                           const Object *rig,
                           const Set<const Object *> *restoring)
{
  ParentRecord old;
  if (!read_parent_props(*ob, old)) {
    return false;
  }
  if (ob->parent == nullptr || (ob->parent != rig && !is_rig_object(ob->parent))) {
    /* The user parented the mesh elsewhere: the stored parent is not ours to put back. (A mesh
     * without a parent goes through #restore_parent_without_rig.) */
    return true;
  }
  old.parent = usable_old_parent(scene, ob, old.parent);
  /* Where the mesh is now (before its constraints), then with the old parent and its stored
   * inverse and the same local values. */
  const float4x4 basis = local_matrix(*ob);
  float4x4 rig_matrix = BKE_object_calc_parent(depsgraph, scene, ob);
  if (ob->partype == PARBONE && ob->parent->type == OB_ARMATURE) {
    const Bone *bone = BKE_armature_find_bone_name(id_cast<bArmature *>(ob->parent->data),
                                                   ob->parsubstr);
    if (bone != nullptr && (bone->flag & BONE_RELATIVE_PARENTING) == 0) {
      float4x4 rest(bone->arm_mat);
      rest.location() += float3(rest.y_axis()) * bone->length * ob->parent_bone_head_tail_factor;
      rig_matrix = ob->parent->object_to_world() * rest;
    }
  }
  const float4x4 world = rig_matrix * float4x4(ob->parentinv) * basis;
  bool parent_restored_too = false;
  for (const Object *above = old.parent; above != nullptr; above = above->parent) {
    parent_restored_too |= restoring != nullptr && restoring->contains(above);
  }
  apply_record(*ob, old);
  float4x4 old_parent_matrix = float4x4::identity();
  if (ob->parent != nullptr) {
    old_parent_matrix = BKE_object_calc_parent(depsgraph, scene, ob);
  }
  const float4x4 base = old_parent_matrix * old.inverse_matrix();
  if (!parent_restored_too && !matrices_equal(base * basis, world)) {
    bool ok = false;
    const float4x4 base_inverse = math::invert(base, ok);
    if (ok) {
      const float4x4 local = base_inverse * world;
      BKE_object_apply_mat4(ob, local.ptr(), false, false);
    }
  }
  return true;
}

/**
 * Give the old parent back to a mesh that has no parent now. BFA - review 12: there are two ways
 * to get there. The user deleted the rig: Blender drops the link and the mesh jumps by what the
 * rig and the old parent added. Or the user cleared the parent of the mesh. With \a keep_world
 * the mesh stays where it is now: the old parent comes back with a parent inverse that cancels
 * it, and no matrix is decomposed. The run needs that (the analysis has seen the mesh where it is
 * now; moving it afterwards put the new rig 2.5 heights away from a mesh under an offset group
 * empty), and so does Remove after a cleared parent. Without \a keep_world (Remove after the rig
 * was deleted) the stored values come back as they were, which puts the mesh back where it was
 * before the run.
 */
static void restore_parent_without_rig(Depsgraph *depsgraph,
                                       Scene *scene,
                                       Object *ob,
                                       const bool keep_world)
{
  ParentRecord old;
  if (!read_parent_props(*ob, old)) {
    return;
  }
  old.parent = usable_old_parent(scene, ob, old.parent);
  /* Without a parent the inverse does not count, so the stored one (the one the mesh had before
   * the run, not the one the deleted rig left) comes back without moving anything. */
  apply_record(*ob, old);
  if (!keep_world || ob->parent == nullptr) {
    return;
  }
  bool ok = false;
  const float4x4 parent_inverse = math::invert(BKE_object_calc_parent(depsgraph, scene, ob), ok);
  if (ok) {
    copy_m4_m4(ob->parentinv, parent_inverse.ptr());
  }
  else {
    /* A parent that cannot be inverted (zero scale) cannot hold the mesh where it is. */
    apply_record(*ob, ParentRecord());
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Weights
 * \{ */

/** Bones as capsules for the own weights; joints from the bone list (or equal positions). */
static Vector<WeightBone> weight_bones(Span<BoneSpec> bones)
{
  Vector<float3> joints;
  auto position_joint = [&](const float3 &p) {
    for (const int i : joints.index_range()) {
      if (joints[i] == p) {
        return 1000000 + i;
      }
    }
    joints.append(p);
    return 1000000 + int(joints.size()) - 1;
  };
  Vector<WeightBone> out;
  for (const BoneSpec &b : bones) {
    WeightBone w;
    w.head = b.head;
    w.tail = b.tail;
    w.radius_head = b.weight_radius_head > 0.0f ? b.weight_radius_head : b.radius_head;
    w.radius_tail = b.radius_tail;
    w.joint_head = b.joint_head >= 0 ? b.joint_head : position_joint(b.head);
    w.joint_tail = b.joint_tail >= 0 ? b.joint_tail : position_joint(b.tail);
    out.append(w);
  }
  return out;
}

static Array<float3> world_vertices(const Object &ob)
{
  const Mesh &mesh = *id_cast<const Mesh *>(ob.data);
  const float4x4 object_to_world = ob.object_to_world();
  const Span<float3> local = mesh.vert_positions();
  Array<float3> world(local.size());
  for (const int i : local.index_range()) {
    world[i] = math::transform_point(object_to_world, local[i]);
  }
  return world;
}

/** Write per-vertex weights into vertex groups named after the bones (groups made by parenting).
 */
static void write_weights(Object &ob,
                          Span<BoneSpec> bones,
                          const VertexWeights &weights,
                          const bool keep_mirror_partners,
                          const Span<int> creation_order,
                          const Set<int> &filled_later = {})
{
  Mesh &mesh = *id_cast<Mesh *>(ob.data);
  /* BFA - hardening (#7373): the groups are made here, for the bones that carry a weight on this
   * mesh, in the order of the armature's bones (depth first, as parenting made them). Parenting
   * with "bone names" made a group for EVERY bone of the rig on every object and deleted the
   * unused ones afterwards: with 1000 objects and 1000 bones that was a million groups. Groups
   * that already exist (made by the Automatic weights path before it fell back) are used as they
   * are. */
  Array<bool> used(bones.size(), false);
  for (const int i : IndexRange(mesh.verts_num)) {
    for (int k = 0; k < MAX_INFLUENCES; k++) {
      const int b = weights.bone[i][k];
      if (b >= 0 && b < bones.size() && weights.weight[i][k] > 0.0f) {
        used[b] = true;
      }
    }
  }
  /* BFA - heads round 2 (#7373): the jaw gets its weights after this (#split_jaw_weights). */
  for (const int b : filled_later) {
    used[b] = true;
  }
  /* BFA - a Mirror modifier flips the groups of its copy by name (hand.L to hand.R): the group of
   * the other side of a used bone must exist, even without a weight on this mesh. */
  Array<bool> needed = used;
  if (keep_mirror_partners) {
    for (const int b : bones.index_range()) {
      if (!used[b]) {
        continue;
      }
      char flipped[MAX_VGROUP_NAME];
      BLI_string_flip_side_name(flipped, bones[b].name.c_str(), false);
      for (const int other : bones.index_range()) {
        needed[other] = needed[other] || (!bones[other].no_deform && bones[other].name == flipped);
      }
    }
  }
  Array<int> group_of_bone(bones.size(), -1);
  for (const int b : bones.index_range()) {
    /* BFA - the root bone has no group: a group of the user called "root" is left alone. */
    if (bones[b].no_deform) {
      continue;
    }
    group_of_bone[b] = BKE_id_defgroup_name_index(&mesh.id, bones[b].name);
  }
  for (const int b : creation_order) {
    if (!bones[b].no_deform && group_of_bone[b] < 0 && needed[b]) {
      BKE_object_defgroup_add_name(&ob, bones[b].name.c_str());
      group_of_bone[b] = BLI_listbase_count(BKE_object_defgroup_list(&ob)) - 1;
    }
  }
  /* BFA - review 9: only the bone groups are rewritten. Clearing the whole vertex wiped the user's
   * own groups (masks, cloth pins, locked groups) with Smooth, Rigid, Separate Pieces and every
   * failed Automatic run: Keep (0.7 everywhere) lost on 8,313 of 20,569 vertices of
   * `qt_adventurer`, also after Remove. */
  const int groups_num = BLI_listbase_count(BKE_object_defgroup_list(&ob));
  Array<bool> is_bone_group(groups_num, false);
  for (const int g : group_of_bone) {
    if (g >= 0 && g < groups_num) {
      is_bone_group[g] = true;
    }
  }
  MutableSpan<MDeformVert> dverts = mesh.deform_verts_for_write();
  for (const int i : IndexRange(mesh.verts_num)) {
    MDeformVert &dv = dverts[i];
    for (int k = dv.totweight - 1; k >= 0; k--) {
      if (dv.dw[k].def_nr < groups_num && is_bone_group[dv.dw[k].def_nr]) {
        BKE_defvert_remove_group(&dv, &dv.dw[k]);
      }
    }
    for (int k = 0; k < MAX_INFLUENCES; k++) {
      const int b = weights.bone[i][k];
      if (b >= 0 && group_of_bone[b] >= 0 && weights.weight[i][k] > 0.0f) {
        BKE_defvert_add_index_notest(&dverts[i], group_of_bone[b], weights.weight[i][k]);
      }
    }
  }
  DEG_id_tag_update(&mesh.id, ID_RECALC_GEOMETRY);
}

static bool is_bone_name(Span<BoneSpec> bones, const char *name)
{
  for (const BoneSpec &b : bones) {
    /* BFA - the root bone never has a group: a group of the user called "root" is not ours. */
    if (b.name == name && !b.no_deform) {
      return true;
    }
  }
  return false;
}

/** Vertex groups only for bones that carry weight on that mesh (as the prototype). */
static void remove_unused_bone_groups(Object &ob,
                                      Span<BoneSpec> bones,
                                      const bool keep_mirror_partners = false)
{
  Mesh &mesh = *id_cast<Mesh *>(ob.data);
  const int ngroups = BLI_listbase_count(BKE_object_defgroup_list(&ob));
  Vector<bool> used(ngroups, false);
  for (const MDeformVert &dv : mesh.deform_verts()) {
    for (int k = 0; k < dv.totweight; k++) {
      if (dv.dw[k].def_nr < ngroups && dv.dw[k].weight > 0.0f) {
        used[dv.dw[k].def_nr] = true;
      }
    }
  }
  Vector<bDeformGroup *> remove;
  int index = 0;
  for (bDeformGroup &dg_ref : *BKE_object_defgroup_list_mutable(&ob)) {
    bDeformGroup *dg = &dg_ref;
    if (!used[index] && is_bone_name(bones, dg->name)) {
      /* BFA - a Mirror modifier with Vertex Groups flips the groups by name: the group of the
       * other side (hand.R for hand.L) must exist, even without a weight on the half, or the
       * mirrored copy gets nothing from it. */
      bool partner_used = false;
      if (keep_mirror_partners) {
        char flipped[MAX_VGROUP_NAME];
        BLI_string_flip_side_name(flipped, dg->name, false);
        if (!STREQ(flipped, dg->name)) {
          int other = 0;
          for (const bDeformGroup &other_ref : *BKE_object_defgroup_list(&ob)) {
            partner_used |= used[other] && STREQ(other_ref.name, flipped);
            other++;
          }
        }
      }
      if (!partner_used) {
        remove.append(dg);
      }
    }
    index++;
  }
  for (bDeformGroup *dg : remove) {
    BKE_object_defgroup_remove(&ob, dg);
  }
}

/** Shell labels of the vertices of the original mesh (for Rigid weights). */
static Vector<int> original_vertex_shells(const Object &ob)
{
  const Mesh &mesh = *id_cast<const Mesh *>(ob.data);
  const Array<float3> world = world_vertices(ob);
  const Span<int> corner_verts = mesh.corner_verts();
  const Span<int3> corner_tris = mesh.corner_tris();
  Vector<int3> tris;
  for (const int3 &t : corner_tris) {
    tris.append(int3(corner_verts[t.x], corner_verts[t.y], corner_verts[t.z]));
  }
  return vertex_shells({world, tris});
}

/**
 * BFA - bone heat near the world origin (review 17, #7373). The solver works in world space and
 * starts its visibility rays 1e-5 of their length off the skin. A few meters from the origin that
 * is less than one float step: the rays hit the triangle they start from and the bone counts as
 * hidden. A dressed body (13,380 vertices) had wrong weights on 440 vertices at 3.5 m and on
 * nearly all of them at 35 m. While this object lives the mesh and the rig have the matrices they
 * would have with the body standing on the origin, where a character is usually modeled, so that
 * it gets the same weights there and elsewhere. Only this operator reads them in that time.
 *
 * A body that is not farther from the origin than its own size keeps its matrices, so that it gets
 * the same weights as from Blender's own parenting, bit for bit.
 *
 * With a \a scale other than one the body and the rig are also that much larger while this object
 * lives (see #heat_scale_of_small_mesh).
 */
class HeatNearOrigin {
 public:
  HeatNearOrigin(Object &mesh_ob, Object &armature, const float scale)
      : scale(scale), objects_{&mesh_ob, &armature}
  {
    const Array<float3> world = world_vertices(mesh_ob);
    const std::optional<Bounds<float3>> bounds = bounds::min_max(world.as_span());
    const bool far_away = bounds && math::length(bounds->center()) > math::length(bounds->size());
    if (!far_away && scale == 1.0f) {
      return;
    }
    if (far_away) {
      offset = float3(bounds->center().x, bounds->center().y, bounds->min.z);
    }
    for (const int i : IndexRange(2)) {
      old_[i] = objects_[i]->runtime->object_to_world;
      float4x4 &matrix = objects_[i]->runtime->object_to_world;
      matrix.location() -= offset;
      if (scale != 1.0f) {
        matrix = math::from_scale<float4x4>(float3(scale)) * matrix;
      }
    }
    moved_ = true;
  }
  ~HeatNearOrigin()
  {
    for (const int i : IndexRange(2)) {
      if (moved_) {
        objects_[i]->runtime->object_to_world = old_[i];
      }
    }
  }
  HeatNearOrigin(const HeatNearOrigin &) = delete;
  HeatNearOrigin &operator=(const HeatNearOrigin &) = delete;

  /** Where the solver has a world position. */
  float3 to_solver(const float3 &world) const
  {
    return (world - offset) * scale;
  }

  /** What was taken off every world position, zero for a body near the origin. */
  float3 offset = float3(0.0f);
  float scale = 1.0f;

 private:
  std::array<Object *, 2> objects_;
  std::array<float4x4, 2> old_;
  bool moved_ = false;
};

/**
 * BFA - same mesh, same rig (#7373): bone heat on a small mesh. Blender's cotangent helper gives
 * every triangle below a fixed area (#FLT_EPSILON, about 0.35 mm a side) the weight zero. Such a
 * triangle conducts no heat, so a figure of 20 cm with the triangles of a character fails and gets
 * Smooth weights, while the same figure at 2 m gets the bone heat. When the heat failed on a mesh
 * smaller than a meter that has such triangles, it is solved once more on a copy of this scale.
 * Returns 1 when a second try is not worth its time. A result that worked is never replaced.
 */
static float heat_scale_of_small_mesh(const Object &ob)
{
  constexpr float SMALL = 1.0f;
  constexpr float SOLVE_SIZE = 10.0f;
  /* The solver needs most of the time of a dense mesh, no second try there. */
  constexpr int MAX_TRIANGLES = 200000;
  const Mesh &mesh = *id_cast<const Mesh *>(ob.data);
  const Array<float3> world = world_vertices(ob);
  const std::optional<Bounds<float3>> bounds = bounds::min_max(world.as_span());
  const Span<int3> corner_tris = mesh.corner_tris();
  if (!bounds || corner_tris.size() > MAX_TRIANGLES) {
    return 1.0f;
  }
  const float size = math::length(bounds->size());
  if (size >= SMALL || size <= 0.0f) {
    return 1.0f;
  }
  const float scale = SOLVE_SIZE / size;
  const Span<int> corner_verts = mesh.corner_verts();
  for (const int3 &t : corner_tris) {
    const float3 &a = world[corner_verts[t.x]];
    const float area2 = math::length(
        math::cross(world[corner_verts[t.y]] - a, world[corner_verts[t.z]] - a));
    if (area2 <= FLT_EPSILON && area2 * scale * scale > FLT_EPSILON) {
      return scale;
    }
  }
  return 1.0f;
}

/**
 * BFA - Automatic weights on the merged copy of one object (#7373). Bone heat needs a surface
 * without split seams: on a game model whose faces are cut apart along the UV seams every seam
 * is a wall the heat cannot cross, the solver fails and the object got Smooth weights (95 of 281
 * test units). The analysis already holds the merged copy, so the heat runs on a temporary mesh
 * made from it, and every vertex of the user's mesh takes the weights of the merged vertex it
 * became. Nothing of the scene is touched but the vertex groups of \a mesh_ob, which must exist
 * (parenting with empty groups). The temporary mesh and object are not in Main and are freed here.
 *
 * Only for an object the merge changed (fewer merged vertices than original ones): a mesh
 * without split vertices keeps the call of Blender's own parenting, bit for bit.
 * Returns false when the solver failed or a vertex got no weight; the caller undoes the parenting
 * and goes on.
 */
static bool merged_heat_weights(Object &mesh_ob,
                                Object &armature,
                                const GatheredMesh &gathered,
                                const int object_index,
                                const RigResult &rig,
                                const float heat_scale)
{
  Mesh &mesh = *id_cast<Mesh *>(mesh_ob.data);
  const int source_first = gathered.source_offsets[object_index];
  const int analysis_first = gathered.object_offsets[object_index];
  const int merged_num = gathered.object_offsets[object_index + 1] - analysis_first;

  /* The first original vertex of every merged vertex gives its position (exact, no frame round
   * trip). */
  Array<int> first_original(merged_num, -1);
  for (const int i : IndexRange(mesh.verts_num)) {
    int &slot = first_original[gathered.source_to_analysis[source_first + i] - analysis_first];
    if (slot < 0) {
      slot = i;
    }
  }
  /* The triangles of this object, in the numbering of the merged vertices. */
  Vector<int3> tris;
  for (const int3 &t : gathered.tris) {
    if (t.x >= analysis_first && t.x < analysis_first + merged_num) {
      tris.append(t - int3(analysis_first));
    }
  }
  if (tris.is_empty() || first_original.as_span().contains(-1)) {
    return false;
  }

  Mesh *temp_mesh = BKE_mesh_new_nomain(merged_num, 0, tris.size(), tris.size() * 3);
  {
    MutableSpan<float3> positions = temp_mesh->vert_positions_for_write();
    const Span<float3> original = mesh.vert_positions();
    for (const int i : IndexRange(merged_num)) {
      positions[i] = original[first_original[i]];
    }
    MutableSpan<int> face_offsets = temp_mesh->face_offsets_for_write();
    MutableSpan<int> corner_verts = temp_mesh->corner_verts_for_write();
    for (const int f : tris.index_range()) {
      face_offsets[f] = 3 * f;
      for (int k = 0; k < 3; k++) {
        corner_verts[3 * f + k] = tris[f][k];
      }
    }
  }
  BKE_defgroup_copy_list(&temp_mesh->vertex_group_names, &mesh.vertex_group_names);
  Object *temp_ob = BKE_id_new_nomain<Object>("AfmHeat");
  temp_ob->type = OB_MESH;
  temp_ob->data = &temp_mesh->id;

  /* The deform bones in the order of the rig, with their groups, and the world positions. */
  const HeatNearOrigin near_origin(mesh_ob, armature, heat_scale);
  Vector<bDeformGroup *> groups;
  Vector<float3> roots, tips;
  for (const BoneSpec &bone : rig.bones) {
    if (bone.no_deform) {
      continue;
    }
    bDeformGroup *group = BKE_object_defgroup_find_name(temp_ob, bone.name);
    if (group == nullptr) {
      continue;
    }
    groups.append(group);
    roots.append(near_origin.to_solver(bone.head));
    tips.append(near_origin.to_solver(bone.tail));
  }
  Array<float3> verts(merged_num);
  const float4x4 object_to_world = mesh_ob.object_to_world();
  for (const int i : IndexRange(merged_num)) {
    verts[i] = math::transform_point(object_to_world, temp_mesh->vert_positions()[i]);
  }
  Array<bool> selected(groups.size(), true);
  bool ok = !groups.is_empty() && BKE_object_defgroup_data_create(&temp_mesh->id) != nullptr;
  if (ok) {
    const char *error = nullptr;
    heat_bone_weighting(temp_ob,
                        temp_mesh,
                        reinterpret_cast<float (*)[3]>(verts.data()),
                        int(groups.size()),
                        groups.data(),
                        nullptr,
                        reinterpret_cast<float (*)[3]>(roots.data()),
                        reinterpret_cast<float (*)[3]>(tips.data()),
                        selected.data(),
                        &error);
    ok = error == nullptr;
  }
  if (ok) {
    /* Every merged vertex needs a weight of a bone group, else the object falls back. */
    const Span<MDeformVert> solved = temp_mesh->deform_verts();
    ok = solved.size() == merged_num;
    for (const int i : IndexRange(ok ? merged_num : 0)) {
      float sum = 0.0f;
      for (int k = 0; k < solved[i].totweight; k++) {
        sum += solved[i].dw[k].weight;
      }
      ok &= sum > 1e-6f;
    }
  }
  if (ok) {
    /* BFA - review 8: only the groups of the deform bones are written, as Blender's own parenting
     * does. Copying the whole vertex wiped the weights of the user's own groups (a mask, the pin
     * group of a cloth, locked groups) on every object that took this path, and Remove could not
     * bring them back. The group lists are copies, so an index means the same group in both. */
    Vector<int> bone_group_indices;
    for (bDeformGroup *group : groups) {
      bone_group_indices.append(BLI_findindex(&temp_mesh->vertex_group_names, group));
    }
    MutableSpan<MDeformVert> dverts = mesh.deform_verts_for_write();
    const Span<MDeformVert> solved = temp_mesh->deform_verts();
    for (const int i : IndexRange(mesh.verts_num)) {
      MDeformVert &dvert = dverts[i];
      for (const int index : bone_group_indices) {
        if (MDeformWeight *weight = BKE_defvert_find_index(&dvert, index)) {
          BKE_defvert_remove_group(&dvert, weight);
        }
      }
      const MDeformVert &source =
          solved[gathered.source_to_analysis[source_first + i] - analysis_first];
      for (int k = 0; k < source.totweight; k++) {
        BKE_defvert_ensure_index(&dvert, source.dw[k].def_nr)->weight = source.dw[k].weight;
      }
    }
    DEG_id_tag_update(&mesh.id, ID_RECALC_GEOMETRY);
  }
  BKE_id_free(nullptr, temp_ob);
  BKE_id_free(nullptr, temp_mesh);
  return ok;
}

/**
 * BFA - hardening (#7373): the mesh becomes the child of the rig with its Armature modifier, and
 * nothing is evaluated. `parent_set` evaluates the whole depsgraph on every call (and every added
 * modifier asks for new relations), so with 1000 objects the run spent most of its time there; and
 * it decomposes the matrix of a mesh that has a parent. Here the parent inverse is computed from
 * the matrices (see #set_mesh_parent), the local transform values are never touched, and the
 * depsgraph is evaluated once, after the rig exists (the weights read the rig's matrix).
 */
static void parent_without_evaluation(wmOperator *op,
                                      Main *bmain,
                                      Scene *scene,
                                      Object *mesh_ob,
                                      Object *armature,
                                      const float4x4 &armature_world,
                                      const ParentRecord &old)
{
  set_mesh_parent(*mesh_ob, *armature, armature_world, old);
  BKE_collection_object_parented_sort_index_reset(*bmain, *mesh_ob);
  if (ModifierData *md = ed::object::modifier_add(
          op->reports, bmain, scene, mesh_ob, nullptr, eModifierType_Armature))
  {
    reinterpret_cast<ArmatureModifierData *>(md)->object = armature;
  }
  DEG_id_tag_update(&mesh_ob->id, ID_RECALC_TRANSFORM | ID_RECALC_GEOMETRY);
}

/**
 * Parent the mesh to the new armature, with the vertex groups of the mode: empty groups named
 * after the bones, or the bone heat (Blender's own call, which reads the matrices of the mesh and
 * the rig as the last evaluation left them; the mesh has not moved, so they are right). A failure
 * of the bone heat is written to \a heat_reports, and to nowhere when that is null.
 */
static void parent_to_armature(bContext *C,
                               wmOperator *op,
                               Scene *scene,
                               Object *mesh_ob,
                               Object *armature,
                               const float4x4 &armature_world,
                               const ParentRecord &old,
                               const ed::object::eParentType type,
                               ReportList *heat_reports = nullptr,
                               const float heat_scale = 1.0f)
{
  parent_without_evaluation(op, CTX_data_main(C), scene, mesh_ob, armature, armature_world, old);
  if (type == ed::object::PAR_ARMATURE_NAME) {
    ED_object_vgroup_calc_from_armature(
        op->reports, nullptr, scene, mesh_ob, armature, ARM_GROUPS_NAME, false);
  }
  else if (type == ed::object::PAR_ARMATURE_AUTO) {
    const HeatNearOrigin near_origin(*mesh_ob, *armature, heat_scale);
    ED_object_vgroup_calc_from_armature(
        heat_reports, nullptr, scene, mesh_ob, armature, ARM_GROUPS_AUTO, false);
  }
}

/** Parent with empty groups named after the bones ("with bone names"). */
static void parent_with_empty_groups(bContext *C,
                                     wmOperator *op,
                                     Scene *scene,
                                     Object *mesh_ob,
                                     Object *armature,
                                     const float4x4 &armature_world,
                                     const ParentRecord &old)
{
  parent_to_armature(
      C, op, scene, mesh_ob, armature, armature_world, old, ed::object::PAR_ARMATURE_NAME);
}

}  // namespace

/* BFA - declared in from_mesh_parent.hh. */
namespace ed::armature::from_mesh {

void parent_to_bone(Main *bmain,
                    Depsgraph *depsgraph,
                    Scene *scene,
                    Object &mesh_ob,
                    Object &armature,
                    const char *bone_name,
                    const ParentRecord &old)
{
  mesh_ob.parent = &armature;
  mesh_ob.partype = PARBONE;
  STRNCPY(mesh_ob.parsubstr, bone_name);
  mesh_ob.parent_bone_head_tail_factor = 1.0f;
  unit_m4(mesh_ob.parentinv);
  const float4x4 bone_matrix = BKE_object_calc_parent(depsgraph, scene, &mesh_ob);
  bool ok = false;
  const float4x4 bone_inverse = math::invert(bone_matrix, ok);
  if (ok) {
    const float4x4 inverse = bone_inverse * old.parent_matrix * old.inverse_matrix();
    copy_m4_m4(mesh_ob.parentinv, inverse.ptr());
  }
  BKE_collection_object_parented_sort_index_reset(*bmain, mesh_ob);
  DEG_id_tag_update(&mesh_ob.id, ID_RECALC_TRANSFORM);
}

}  // namespace ed::armature::from_mesh

namespace {

/** The Mirror modifiers that are shown in the viewport (the evaluated mesh the analysis reads). */
static bool is_viewport_modifier(const ModifierData &md, const ModifierType type)
{
  return md.type == type && (md.mode & eModifierMode_Realtime) != 0;
}

/**
 * Does the Mirror modifier mirror across the plane of the rig, and only across it? BFA - review
 * 12: the modifier flips .L and .R names on every axis it mirrors, so only a mirror across the
 * rig's own plane gives each side the bones of its side. The axis is the object's own, or the
 * mirror object's.
 */
static bool mirrors_across_plane(const Object &ob,
                                 const MirrorModifierData &mmd,
                                 const float3 &plane_normal)
{
  const int axis_flags[3] = {MOD_MIR_AXIS_X, MOD_MIR_AXIS_Y, MOD_MIR_AXIS_Z};
  int axes = 0;
  int axis = 0;
  for (int k = 0; k < 3; k++) {
    if ((int(mmd.flag) & axis_flags[k]) != 0) {
      axes++;
      axis = k;
    }
  }
  if (axes != 1) {
    return false;
  }
  const float4x4 &frame = mmd.mirror_ob != nullptr ? mmd.mirror_ob->object_to_world() :
                                                     ob.object_to_world();
  const float3 direction = math::normalize(frame[axis].xyz());
  return std::abs(math::dot(direction, math::normalize(plane_normal))) > 0.99f;
}

/**
 * The Armature modifier goes first in the stack (before Subdivision, Solidify, Displace, ...:
 * Blender's own parenting puts it last, which deforms the subdivided surface wrongly). BFA -
 * hardening: with a Mirror modifier and a mirrored rig it goes right AFTER the last Mirror
 * modifier instead: the modifier flips the vertex groups of the copy by their .L / .R names, so
 * the copy follows the bones of its own side only when the Armature modifier sees that copy.
 */
static void put_armature_modifier_first(wmOperator *op,
                                        Object *mesh_ob,
                                        Object *armature,
                                        const bool after_mirror = false)
{
  ModifierData *armature_md = nullptr;
  for (ModifierData &md_ref : mesh_ob->modifiers) {
    ModifierData *md = &md_ref;
    if (md->type == eModifierType_Armature &&
        reinterpret_cast<ArmatureModifierData *>(md)->object == armature)
    {
      armature_md = md;
      break;
    }
  }
  if (armature_md == nullptr) {
    return;
  }
  int target = 0;
  if (after_mirror) {
    int index = 0;
    for (ModifierData &md_ref : mesh_ob->modifiers) {
      if (&md_ref == armature_md) {
        continue;
      }
      index++;
      if (is_viewport_modifier(md_ref, eModifierType_Mirror)) {
        target = index;
      }
    }
  }
  ed::object::modifier_move_to_index(
      op->reports, RPT_WARNING, mesh_ob, armature_md, target, false);
}

/** Undo what a failed Automatic weights run left on the object: modifier, groups, parent. */
static void undo_parenting(Main *bmain,
                           Scene *scene,
                           Object *mesh_ob,
                           Object *armature,
                           Span<BoneSpec> bones,
                           const ParentRecord &old)
{
  Vector<ModifierData *> mods;
  for (ModifierData &md_ref : mesh_ob->modifiers) {
    ModifierData *md = &md_ref;
    if (md->type == eModifierType_Armature &&
        reinterpret_cast<ArmatureModifierData *>(md)->object == armature)
    {
      mods.append(md);
    }
  }
  for (ModifierData *md : mods) {
    ed::object::modifier_remove(nullptr, bmain, scene, mesh_ob, md);
  }
  Vector<bDeformGroup *> groups;
  for (bDeformGroup &dg_ref : *BKE_object_defgroup_list_mutable(mesh_ob)) {
    bDeformGroup *dg = &dg_ref;
    if (is_bone_name(bones, dg->name)) {
      groups.append(dg);
    }
  }
  for (bDeformGroup *dg : groups) {
    BKE_object_defgroup_remove(mesh_ob, dg);
  }
  if (mesh_ob->parent == armature) {
    /* BFA - the old parent, type, bone and inverse come back as they were; the local transform
     * values were never touched, so the mesh is where it was. */
    apply_record(*mesh_ob, old);
    DEG_id_tag_update(&mesh_ob->id, ID_RECALC_TRANSFORM);
  }
}

static Vector<bool> bone_group_flags(const Object &ob, Span<BoneSpec> bones)
{
  Vector<bool> flags;
  for (const bDeformGroup &dg_ref : *BKE_object_defgroup_list(&ob)) {
    const bDeformGroup *dg = &dg_ref;
    flags.append(is_bone_name(bones, dg->name));
  }
  return flags;
}

/** Every vertex has weight on a bone group: the check of Automatic weights. */
static bool all_vertices_weighted(const Object &ob, Span<BoneSpec> bones)
{
  const Mesh &mesh = *id_cast<const Mesh *>(ob.data);
  const Vector<bool> is_bone_group = bone_group_flags(ob, bones);
  const Span<MDeformVert> dverts = mesh.deform_verts();
  if (dverts.size() != mesh.verts_num) {
    return false;
  }
  for (const MDeformVert &dv : dverts) {
    float sum = 0.0f;
    for (int k = 0; k < dv.totweight; k++) {
      if (dv.dw[k].def_nr < is_bone_group.size() && is_bone_group[dv.dw[k].def_nr]) {
        sum += dv.dw[k].weight;
      }
    }
    if (!(sum > 1e-6f)) {
      return false;
    }
  }
  return true;
}

/** Normalise the bone-group weights of every vertex to sum 1 (the prototype ran Normalize All). */
static void normalize_bone_weights(Object &ob, Span<BoneSpec> bones)
{
  Mesh &mesh = *id_cast<Mesh *>(ob.data);
  const Vector<bool> is_bone_group = bone_group_flags(ob, bones);
  for (MDeformVert &dv : mesh.deform_verts_for_write()) {
    float sum = 0.0f;
    for (int k = 0; k < dv.totweight; k++) {
      if (dv.dw[k].def_nr < is_bone_group.size() && is_bone_group[dv.dw[k].def_nr]) {
        sum += dv.dw[k].weight;
      }
    }
    if (sum > 1e-9f) {
      for (int k = 0; k < dv.totweight; k++) {
        if (dv.dw[k].def_nr < is_bone_group.size() && is_bone_group[dv.dw[k].def_nr]) {
          dv.dw[k].weight /= sum;
        }
      }
    }
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Left-overs (BFA, #7373 hardening)
 *
 * What the run writes, so that Remove (and the next run) can clean up even when the user has
 * deleted the rig, its modifier or some of its bones by hand:
 * - on the mesh DATA: `bfa_rig_groups`, the names of the vertex groups the tool made, one per
 * line. Groups live on the data, so the list does too. Only these are ever removed; a group the
 * user made, also one named like a bone, is never touched.
 * - on the mesh OBJECT: `bfa_rig_modifier` (name of the Armature modifier), `bfa_rig_active` (it
 *   was the active object), and the parent properties of #write_parent_props, whose
 *   `bfa_rig_parented` is the marker "the tool ran on this object".
 * - with Squash and Stretch, on every mesh: `bfa_rig_squash_modifier`, the name of its Lattice
 *   modifier. A prop that rides on another prop has only this and `bfa_rig_follows`.
 * - on a follower ("Selected Objects"), of any object type: `bfa_rig_follows` and the parent
 *   properties; clothes also the modifier name and the group list. A prop (bone parent) has no
 *   modifier name: Remove never touches its vertex groups or data.
 * A rig of an older version has none of them: it is recognized by its modifier and tagged
 * armature, and its groups are the ones named like its bones, as before.
 * \{ */

static void write_group_list(Mesh &mesh, const Span<std::string> names)
{
  IDProperty *group = IDP_EnsureProperties(&mesh.id);
  if (IDProperty *old = IDP_GetPropertyFromGroup(group, PROP_GROUPS)) {
    IDP_FreeFromGroup(group, old);
  }
  std::string joined;
  for (const std::string &name : names) {
    joined += name;
    joined += '\n';
  }
  IDP_AddToGroup(group, bke::idprop::create(PROP_GROUPS, joined).release());
}

/** The remembered group names of a mesh; false when the data carries no list. */
static bool read_group_list(const Mesh &mesh, Vector<std::string> &r_names)
{
  const IDProperty *prop = mesh.id.properties ?
                               IDP_GetPropertyFromGroup(mesh.id.properties, PROP_GROUPS) :
                               nullptr;
  if (prop == nullptr || prop->type != IDP_STRING) {
    return false;
  }
  const std::string text = IDP_string_get(prop);
  size_t start = 0;
  while (start < text.size()) {
    const size_t end = text.find('\n', start);
    if (end == std::string::npos) {
      break;
    }
    if (end > start) {
      r_names.append(text.substr(start, end - start));
    }
    start = end + 1;
  }
  return true;
}

static void remove_group_list(Mesh &mesh)
{
  if (mesh.id.properties != nullptr) {
    if (IDProperty *prop = IDP_GetPropertyFromGroup(mesh.id.properties, PROP_GROUPS)) {
      IDP_FreeFromGroup(mesh.id.properties, prop);
    }
  }
}

static bool has_run_marker(const Object &ob)
{
  return ob.id.properties != nullptr &&
         IDP_GetPropertyFromGroup(ob.id.properties, PROP_PARENTED) != nullptr;
}

/** BFA - Squash and Stretch (#7373): the run gave it a Lattice modifier. It may have no run
 * marker: an object that rides on a prop keeps its parent. */
static bool has_squash_modifier(const Object &ob)
{
  return ob.id.properties != nullptr &&
         IDP_GetPropertyFromGroup(ob.id.properties, PROP_SQUASH_MODIFIER) != nullptr;
}

/** The rigged mesh \a ob follows (#PROP_FOLLOWS), null for any other object. */
static const Object *followed_mesh(const Object &ob)
{
  const IDProperty *prop = ob.id.properties != nullptr ?
                               IDP_GetPropertyFromGroup(ob.id.properties, PROP_FOLLOWS) :
                               nullptr;
  const ID *id = prop != nullptr && prop->type == IDP_ID ? IDP_ID_get(prop) : nullptr;
  return id != nullptr && GS(id->name) == ID_OB ? id_cast<const Object *>(id) : nullptr;
}

/** Another object that uses the same mesh data and has a live rig from the tool. */
static bool shares_data_with_live_rig(Main *bmain, const Object *ob)
{
  for (Object &other_ref : bmain->objects) {
    const Object *other = &other_ref;
    if (other != ob && other->type == OB_MESH && other->data == ob->data && rig_of(other)) {
      return true;
    }
  }
  return false;
}

/** The armature object Remove takes away for this mesh: its modifier's, else its tagged parent. */
static Object *rig_to_remove_of(const Object *ob)
{
  if (Object *armature = rig_of(ob)) {
    return armature;
  }
  if (has_run_marker(*ob) && ob->parent != nullptr && is_rig_object(ob->parent)) {
    return ob->parent;
  }
  return nullptr;
}

/** Does the mesh still carry something of the tool (a rig, a marker, a list of groups)? */
static bool has_leftovers(Main *bmain, const Object *ob)
{
  if (rig_to_remove_of(ob) != nullptr || has_run_marker(*ob) || has_squash_modifier(*ob)) {
    return true;
  }
  if (ob->type != OB_MESH) {
    return false;
  }
  Vector<std::string> list;
  return read_group_list(*id_cast<const Mesh *>(ob->data), list) &&
         !shares_data_with_live_rig(bmain, ob);
}

/** The names of the bones of \a armature that deform: only they ever get a vertex group. */
static Vector<std::string> deform_bone_names(const Object &armature)
{
  bArmature *arm = id_cast<bArmature *>(armature.data);
  Vector<std::string> all;
  for (const Bone &root_ref : arm->bonebase) {
    collect_bone_names(&root_ref, all);
  }
  Vector<std::string> names;
  for (std::string &name : all) {
    const Bone *bone = BKE_armature_find_bone_name(arm, name.c_str());
    if (bone != nullptr && (bone->flag & BONE_NO_DEFORM) == 0) {
      names.append(std::move(name));
    }
  }
  return names;
}

/** A deleted object the custom properties of a follower still hold is in no scene. */
static bool in_any_scene(const Main *bmain, const Object *ob)
{
  for (Scene &scene : bmain->scenes) {
    if (BKE_collection_has_object_recursive(scene.master_collection, const_cast<Object *>(ob))) {
      return true;
    }
  }
  return false;
}

/** Is a mesh still using this armature through a modifier, or a prop on one of its bones? */
static bool armature_in_use(Main *bmain, const Object *armature)
{
  for (const Object &ob_ref : bmain->objects) {
    const Object *ob = &ob_ref;
    if (!in_any_scene(bmain, ob)) {
      continue;
    }
    /* BFA - an object that hangs on a bone of the rig (a prop) uses it without a modifier. */
    if (ob->parent == armature && ob->partype == PARBONE && has_run_marker(*ob)) {
      return true;
    }
    for (const ModifierData &md_ref : ob->modifiers) {
      const ModifierData *md = &md_ref;
      if (md->type == eModifierType_Armature &&
          reinterpret_cast<const ArmatureModifierData *>(md)->object == armature)
      {
        return true;
      }
    }
  }
  return false;
}

/**
 * Take everything of the tool off one mesh: the Armature modifier (its own, or one the rig left
 * dangling), the vertex groups the tool made, the parent link (the old parent comes back), and all
 * the properties. Groups are only removed when no other object that shares the data still has a
 * live rig. \a r_rigs gets the armature object of the mesh, to be deleted when nothing uses it.
 * \a keep_world (the run): a mesh without a parent stays where it is, also when its rig is gone
 * (see #restore_parent_without_rig). \a ob may be any object: a follower of "Selected Objects".
 * \a restoring: see #restore_parent.
 * Returns false when the object carried nothing.
 */
static bool clean_mesh(Main *bmain,
                       Scene *scene,
                       Depsgraph *depsgraph,
                       ReportList *reports,
                       Object *ob,
                       Vector<Object *> &r_rigs,
                       const bool keep_world,
                       Vector<Object *> &r_lattices,
                       const Set<const Object *> *restoring = nullptr)
{
  if (!has_leftovers(bmain, ob)) {
    return false;
  }
  Object *armature = rig_to_remove_of(ob);
  std::string modifier_name;
  if (ob->id.properties != nullptr) {
    if (const IDProperty *prop = IDP_GetPropertyFromGroup(ob->id.properties, PROP_MODIFIER)) {
      if (prop->type == IDP_STRING) {
        modifier_name = IDP_string_get(prop);
      }
    }
  }
  /* BFA - a prop has the marker but no modifier: its data was never written, also when it shares
   * the data of a mesh that was. */
  Mesh *mesh = ob->type == OB_MESH && ID_IS_EDITABLE(ob->data) &&
                       (!modifier_name.empty() || !has_run_marker(*ob) || rig_of(ob) != nullptr) ?
                   id_cast<Mesh *>(ob->data) :
                   nullptr;

  /* The names to remove: the remembered list; a rig of an older version stored none, its groups
   * are the ones named like its deform bones. */
  Vector<std::string> group_names;
  const bool has_list = mesh != nullptr && read_group_list(*mesh, group_names);
  if (mesh != nullptr && !has_list && armature != nullptr) {
    group_names = deform_bone_names(*armature);
  }
  /* BFA - review 12: renaming a bone renames its vertex group too (Blender does that), but the
   * list keeps the old name, and Remove left the renamed groups with their weights behind (the
   * older Remove, by bone names, took them). When a listed group is missing, the groups named like
   * the rig's deform bones now are taken as well: in a run with weights a group of the user with
   * such a name was refused, so they are the tool's. An empty list (Weights None, where groups of
   * the user may carry bone names) never takes more. */
  if (has_list && armature != nullptr && !group_names.is_empty()) {
    bool listed_group_missing = false;
    for (const std::string &name : group_names) {
      listed_group_missing |= BKE_object_defgroup_find_name(ob, name.c_str()) == nullptr;
    }
    if (listed_group_missing) {
      for (std::string &name : deform_bone_names(*armature)) {
        if (!group_names.as_span().contains(name)) {
          group_names.append(std::move(name));
        }
      }
    }
  }
  Vector<ModifierData *> mods;
  for (ModifierData &md_ref : ob->modifiers) {
    ModifierData *md = &md_ref;
    if (md->type != eModifierType_Armature) {
      continue;
    }
    const Object *md_rig = reinterpret_cast<const ArmatureModifierData *>(md)->object;
    if ((armature != nullptr && md_rig == armature) ||
        (!modifier_name.empty() && modifier_name == md->name &&
         (md_rig == nullptr || is_rig_object(md_rig))))
    {
      mods.append(md);
    }
  }
  for (ModifierData *md : mods) {
    ed::object::modifier_remove(reports, bmain, scene, ob, md);
  }
  /* BFA - Squash and Stretch (#7373): also of objects that follow by a bone parent. */
  std::string squash_name;
  if (ob->id.properties != nullptr) {
    if (const IDProperty *prop = IDP_GetPropertyFromGroup(ob->id.properties, PROP_SQUASH_MODIFIER))
    {
      if (prop->type == IDP_STRING) {
        squash_name = IDP_string_get(prop);
      }
    }
  }
  remove_squash_modifiers(bmain, scene, reports, *ob, armature, squash_name, r_lattices);

  if (mesh != nullptr && !shares_data_with_live_rig(bmain, ob)) {
    Vector<bDeformGroup *> groups;
    for (bDeformGroup &dg_ref : *BKE_object_defgroup_list_mutable(ob)) {
      bDeformGroup *dg = &dg_ref;
      if (std::find(group_names.begin(), group_names.end(), std::string(dg->name)) !=
          group_names.end())
      {
        groups.append(dg);
      }
    }
    for (bDeformGroup *dg : groups) {
      BKE_object_defgroup_remove(ob, dg);
    }
    remove_group_list(*mesh);
  }

  /* The old parent comes back (type, bone, inverse); a rig of an older version stored none and
   * the mesh is unparented with its world matrix kept, as before. */
  if (armature != nullptr && ob->parent == armature) {
    if (!restore_parent(depsgraph, scene, ob, armature, restoring)) {
      ed::object::parent_clear(bmain, ob, ed::object::CLEAR_PARENT_KEEP_TRANSFORM);
    }
  }
  else if (ob->parent == nullptr) {
    /* Only a link that a deleted rig dropped gives the mesh its old place back: the rig is gone
     * and the inverse the run computed is still there. A parent that was cleared (by the user,
     * or by the Remove of an older build that kept the mesh in place) has an identity inverse,
     * Blender resets it; with the rig still there the user cleared it. Then the mesh stays where
     * it is. */
    const bool dropped_by_deleted_rig = armature == nullptr && !is_identity_m4(ob->parentinv);
    restore_parent_without_rig(depsgraph, scene, ob, keep_world || !dropped_by_deleted_rig);
  }
  remove_parent_props(*ob);
  if (ob->id.properties != nullptr) {
    for (const char *name : {PROP_MODIFIER, PROP_ACTIVE, PROP_FOLLOWS, PROP_SQUASH_MODIFIER}) {
      if (IDProperty *prop = IDP_GetPropertyFromGroup(ob->id.properties, name)) {
        IDP_FreeFromGroup(ob->id.properties, prop);
      }
    }
  }
  DEG_id_tag_update(&ob->id, ID_RECALC_GEOMETRY | ID_RECALC_TRANSFORM);
  if (mesh != nullptr) {
    DEG_id_tag_update(&mesh->id, ID_RECALC_GEOMETRY);
  }
  if (armature != nullptr && !r_rigs.as_span().contains(armature)) {
    r_rigs.append(armature);
  }
  return true;
}

/**
 * Delete the armature objects and data nothing uses any more; a bone shape object only when its
 * name starts with BendyShape and nothing else uses it.
 */
static void delete_unused_rigs(Main *bmain,
                               Scene *scene,
                               ReportList *reports,
                               Span<Object *> armatures)
{
  for (Object *armature : armatures) {
    if (armature_in_use(bmain, armature)) {
      continue;
    }
    /* BFA - Squash and Stretch (#7373): the lattice is a part of the rig. */
    delete_squash_lattices(bmain, scene, armature);
    /* BFA - objects the user hung on the rig later (a prop on a bone, a controller) would jump
     * when the rig goes: they are unparented first and keep their place in the world, as the
     * pose is right now. A mesh the run rigged is not among them, its parent was given back. */
    int unparented = 0;
    for (Object &child_ref : bmain->objects) {
      Object *child = &child_ref;
      if (child->parent == armature) {
        ed::object::parent_clear(bmain, child, ed::object::CLEAR_PARENT_KEEP_TRANSFORM);
        unparented++;
      }
    }
    if (unparented > 0) {
      BKE_reportf(reports,
                  RPT_INFO,
                  RPT_("Objects parented to the rig were unparented and stay where they are: %d"),
                  unparented);
    }
    /* BFA - review 12: said only when the rig is the action's last user; an action with a fake
     * user or used elsewhere stays in the file. */
    const bAction *action = armature->adt != nullptr ? armature->adt->action : nullptr;
    if (action != nullptr && (action->id.flag & ID_FLAG_FAKEUSER) == 0 && action->id.us <= 1) {
      BKE_report(reports,
                 RPT_INFO,
                 RPT_("The rig had an animation. Its action has no user now and is not saved "
                      "unless it gets a fake user"));
    }
    Vector<Object *> shapes;
    if (armature->pose != nullptr) {
      for (bPoseChannel &pchan_ref : armature->pose->chanbase) {
        bPoseChannel *pchan = &pchan_ref;
        Object *shape = pchan->custom;
        if (shape != nullptr && STRPREFIX(shape->id.name + 2, BENDY_SHAPE_PREFIX) &&
            !shapes.as_span().contains(shape))
        {
          shapes.append(shape);
        }
      }
    }
    bArmature *arm = id_cast<bArmature *>(armature->data);
    ed::object::base_free_and_unlink(bmain, scene, armature);
    if (arm != nullptr && arm->id.us == 0) {
      BKE_id_delete(bmain, arm);
    }
    for (Object *shape : shapes) {
      bool used = false;
      for (const Object &other_ref : bmain->objects) {
        const Object *other = &other_ref;
        if (other->pose == nullptr) {
          continue;
        }
        for (const bPoseChannel &pchan_ref : other->pose->chanbase) {
          const bPoseChannel *pchan = &pchan_ref;
          used |= pchan->custom == shape;
        }
      }
      if (!used) {
        ed::object::base_free_and_unlink(bmain, scene, shape);
      }
    }
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Selected Objects (BFA, #7373)
 *
 * The active mesh is rigged, or the parts of the model it belongs to (#model_parts). Every other
 * selected object follows: clothes get weights copied from the mesh (`from_mesh_follow.cc`) and an
 * Armature modifier, props become the child of the one bone under them.
 *
 * Rules: an object that cannot be bound without moving or changing it is skipped with a warning,
 * for the reasons of Armature from Selection. Everything is decided (old parents, shapes, skips)
 * before the first change. No mesh geometry is changed; a prop's data is not written at all.
 * \{ */

using ed::armature::from_selection::Lines;
using ed::armature::from_selection::warn_object;

struct Follower {
  Object *ob = nullptr;
  ParentRecord old;
  /** The surface as evaluated before the run, in world space. */
  FollowShape shape;
  bool clothes = false;
  /** Why the automatic choice does not bind it (a report format), else null. */
  const char *left_alone = nullptr;
};

static int hierarchy_depth(const Object *ob)
{
  int depth = 0;
  for (const Object *p = ob->parent; p != nullptr; p = p->parent) {
    depth++;
  }
  return depth;
}

/** Every selected object but the rigged mesh, parents before their children, then by name. */
static Vector<Object *> selected_followers(bContext *C, const Object *body)
{
  Vector<Object *> out;
  CTX_DATA_BEGIN (C, Object *, ob, selected_objects) {
    if (ob != body) {
      out.append(ob);
    }
  }
  CTX_DATA_END;
  std::sort(out.begin(), out.end(), [](const Object *a, const Object *b) {
    const int depth_a = hierarchy_depth(a), depth_b = hierarchy_depth(b);
    return depth_a != depth_b ? depth_a < depth_b : strcmp(a->id.name, b->id.name) < 0;
  });
  return out;
}

/** The objects a modifier of \a ob reads: a mirror object, a lattice, a curve. */
static Set<const ID *> modifier_links(Object &ob)
{
  Set<const ID *> links;
  BKE_modifiers_foreach_ID_link(
      &ob,
      [](void *data, Object * /*ob*/, ID **id, const LibraryForeachIDCallbackFlag /*flag*/) {
        if (*id != nullptr) {
          static_cast<Set<const ID *> *>(data)->add(*id);
        }
      },
      &links);
  return links;
}

/** Objects that already belong to a rig of either tool are not touched by a run. */
static bool has_live_rig(Main &bmain, Object &ob)
{
  /* BFA - Squash and Stretch (#7373): what rides on a prop has a lattice of the rig, no link to it
   * of its own. */
  const Object *followed = has_squash_modifier(ob) ? followed_mesh(ob) : nullptr;
  return rig_to_remove_of(&ob) != nullptr ||
         (followed != nullptr && rig_to_remove_of(followed) != nullptr) ||
         ed::armature::from_selection::live_rig(bmain, ob) != nullptr;
}

/**
 * The followers that can be bound, with what has to be read before anything changes. The others
 * get a warning line each.
 */
static Vector<Follower> read_followers(Main &bmain,
                                       Depsgraph *depsgraph,
                                       Scene *scene,
                                       Span<Object *> bodies,
                                       const Object *holder,
                                       Span<Object *> objects,
                                       Lines &lines)
{
  Set<const ID *> used_by_body;
  Set<const Object *> ancestors;
  for (Object *body : bodies) {
    for (const ID *id : modifier_links(*body)) {
      used_by_body.add(id);
    }
  }
  /* What the rig will hang on. For parts of one model that is what is above their selected meshes
   * (`topmost`), a selected mesh between two parts is bound like any other object. */
  for (const Object *p = holder->parent; p != nullptr; p = p->parent) {
    ancestors.add(p);
  }
  Vector<Follower> out;
  for (Object *ob : objects) {
    const bool holds_body = ancestors.contains(ob);
    bool has_armature = false;
    for (const ModifierData &md : ob->modifiers) {
      has_armature |= md.type == eModifierType_Armature;
    }
    const char *reason = nullptr;
    if (ob->type == OB_ARMATURE) {
      reason = RPT_("Skipped: %s - an armature is not a part");
    }
    else if (!ID_IS_EDITABLE(&ob->id)) {
      reason = RPT_("Skipped: %s - linked from another file, it cannot be edited");
    }
    else if (has_live_rig(bmain, *ob)) {
      reason = RPT_("Skipped: %s - already has a generated armature, remove it first");
    }
    else if (holds_body) {
      reason = RPT_("Not bound: %s - the active mesh hangs on it");
    }
    else if (used_by_body.contains(&ob->id)) {
      reason = RPT_("Not bound: %s - a modifier of the active mesh uses it");
    }
    else if (has_armature) {
      reason = RPT_("Not bound: %s - it already has an Armature modifier");
    }
    else if (find_invalid_input(*depsgraph, {ob}) != nullptr) {
      /* Weights and bones cannot be measured from values that are not numbers. */
      reason = RPT_("Not bound: %s - its coordinates are not valid numbers or far too large");
    }
    else {
      reason = ed::armature::from_selection::parent_is_needed(*ob);
    }
    if (reason != nullptr) {
      warn_object(lines, reason, *ob);
      continue;
    }
    Follower follower;
    follower.ob = ob;
    follower.old = read_parent(depsgraph, scene, ob);
    const Object *ob_eval = DEG_get_evaluated(depsgraph, ob);
    ed::armature::from_selection::read_shape(*ob_eval, follower.shape.points, follower.shape.tris);
    if (math::determinant(float3x3(ob_eval->object_to_world())) < 0.0f) {
      for (int3 &tri : follower.shape.tris) {
        std::swap(tri.y, tri.z);
      }
    }
    out.append(std::move(follower));
  }
  return out;
}

/** The rigged meshes (one, or the parts of one model) as evaluated now, as one surface with its
 * weights as indices into \a bones. */
static std::unique_ptr<FollowBody> follow_body(const Depsgraph *depsgraph,
                                               Span<Object *> bodies,
                                               const Map<const Object *, int> &stiff_bones,
                                               Span<BoneSpec> bones,
                                               Span<WeightBone> capsules,
                                               Span<int> deform_ids)
{
  Map<StringRef, int> bone_of_name;
  for (const int i : bones.index_range()) {
    if (!bones[i].no_deform) {
      /* BFA - face extras (#7373): clothes and props take the face of the body as head, a hat or
       * glasses do not move with a brow. */
      bone_of_name.add(bones[i].name, bones[i].face ? bones[i].parent : i);
    }
  }
  Vector<float3> positions;
  Vector<int3> tris;
  Vector<int4> bone_weights;
  Vector<float4> share_weights;
  Vector<int> unweighted;
  for (Object *body : bodies) {
    const Object *body_eval = DEG_get_evaluated(depsgraph, body);
    const Mesh *mesh = BKE_object_get_evaluated_mesh(body_eval);
    if (mesh == nullptr || mesh->faces_num == 0) {
      mesh = id_cast<const Mesh *>(body->data);
    }
    const float4x4 matrix = body_eval->object_to_world();
    const bool mirrored = math::determinant(float3x3(matrix)) < 0.0f;
    const int first = int(positions.size());
    for (const float3 &p : mesh->vert_positions()) {
      positions.append(math::transform_point(matrix, p));
    }
    const Span<int> corner_verts = mesh->corner_verts();
    for (const int3 &tri : mesh->corner_tris()) {
      const int a = corner_verts[tri.x], b = corner_verts[tri.y], c = corner_verts[tri.z];
      tris.append((mirrored ? int3(a, c, b) : int3(a, b, c)) + int3(first));
    }

    const int stiff_bone = stiff_bones.lookup_default(body, -1);
    Vector<int> bone_of_group;
    for (const bDeformGroup &group : mesh->vertex_group_names) {
      bone_of_group.append(bone_of_name.lookup_default(group.name, -1));
    }
    const Span<MDeformVert> dverts = mesh->deform_verts();
    bone_weights.resize(first + mesh->verts_num, int4(-1));
    share_weights.resize(first + mesh->verts_num, float4(0.0f));
    for (const int i : IndexRange(mesh->verts_num)) {
      if (stiff_bone >= 0) {
        bone_weights[first + i][0] = stiff_bone;
        share_weights[first + i][0] = 1.0f;
        continue;
      }
      Vector<std::pair<float, int>> influences;
      if (i < dverts.size()) {
        for (const MDeformWeight &dw : Span(dverts[i].dw, dverts[i].totweight)) {
          const int bone = dw.def_nr < bone_of_group.size() ? bone_of_group[dw.def_nr] : -1;
          if (bone >= 0 && dw.weight > 0.0f) {
            influences.append({-dw.weight, bone});
          }
        }
      }
      if (influences.is_empty()) {
        unweighted.append(first + i);
        continue;
      }
      /* BFA - face extras (#7373): head and face groups of one vertex are one head weight. */
      for (int a = int(influences.size()) - 1; a > 0; a--) {
        for (int b = 0; b < a; b++) {
          if (influences[a].second == influences[b].second) {
            influences[b].first += influences[a].first;
            influences.remove(a);
            break;
          }
        }
      }
      std::sort(influences.begin(), influences.end());
      const int count = std::min<int>(influences.size(), MAX_INFLUENCES);
      float sum = 0.0f;
      for (const int k : IndexRange(count)) {
        sum -= influences[k].first;
      }
      for (const int k : IndexRange(count)) {
        bone_weights[first + i][k] = influences[k].second;
        share_weights[first + i][k] = -influences[k].first / sum;
      }
    }
  }
  VertexWeights weights;
  weights.bone = Array<int4>(bone_weights.as_span());
  weights.weight = Array<float4>(share_weights.as_span());
  /* Weights None, or a part of the mesh no group reaches: the nearest bone. */
  if (!unweighted.is_empty() && !capsules.is_empty()) {
    Array<float3> points(unweighted.size());
    for (const int k : unweighted.index_range()) {
      points[k] = positions[unweighted[k]];
    }
    const Array<int> nearest = nearest_bones(points, capsules);
    for (const int k : unweighted.index_range()) {
      weights.bone[unweighted[k]][0] = deform_ids[nearest[k]];
      weights.weight[unweighted[k]][0] = 1.0f;
    }
  }
  return std::make_unique<FollowBody>(
      positions,
      tris,
      std::move(weights),
      bones,
      analysis_axes(DEG_get_evaluated(depsgraph, bodies.first())->object_to_world()));
}

/**
 * Why \a mode does not bind this object: it looks selected by accident (Select All takes the
 * camera, the lights and the floor too). Props binds everything, Clothes also what is large.
 * Null when it is bound.
 */
static const char *reason_to_leave(const FollowBody &body,
                                   const FollowMode mode,
                                   const Follower &follower,
                                   const float3 &origin)
{
  if (mode == FollowMode::Props) {
    return nullptr;
  }
  if (ELEM(follower.ob->type, OB_CAMERA, OB_LAMP, OB_LIGHTPROBE, OB_SPEAKER)) {
    return RPT_("Not bound: %s - cameras and lights stay, choose Props to bind them");
  }
  switch (body.place(follower.shape, origin)) {
    case FollowPlace::Near:
      return nullptr;
    case FollowPlace::Far:
      return RPT_("Not bound: %s - too far from the active mesh, choose Props to bind it");
    case FollowPlace::Floor:
      return mode == FollowMode::Clothes ?
                 nullptr :
                 RPT_("Not bound: %s - it lies under the active mesh, choose Props to bind it");
    case FollowPlace::Huge:
      return mode == FollowMode::Clothes ?
                 nullptr :
                 RPT_("Not bound: %s - much larger than the active mesh, choose Props to bind it");
  }
  return nullptr;
}

/**
 * BFA - Auto picks Blocks (#7373): the bone that carries an object on top of a body of blocks
 * without a head: that object is the head. By the skin under it it would hang on one of the arms,
 * or its lower half would bend with both. -1 when it is something else.
 */
static int bone_under_head(const RigResult &rig, const Span<Object *> bodies, const Object &ob)
{
  if (!rig.head_apart || ob.type != OB_MESH) {
    return -1;
  }
  int top = -1;
  for (const int i : rig.bones.index_range()) {
    const BoneSpec &b = rig.bones[i];
    if (!b.no_deform && b.group == BoneGroup::Center && StringRef(b.name).startswith("spine") &&
        (top < 0 || b.tail.z > rig.bones[top].tail.z))
    {
      top = i;
    }
  }
  Vector<float3> body_points;
  for (const Object *body : bodies) {
    body_points.extend(world_vertices(*body).as_span());
  }
  const std::optional<Bounds<float3>> below = bounds::min_max(body_points.as_span());
  const std::optional<Bounds<float3>> above = bounds::min_max(world_vertices(ob).as_span());
  if (top < 0 || !below || !above) {
    return -1;
  }
  const float height = below->max.z - below->min.z;
  const float3 off = math::midpoint(above->min, above->max) - rig.bones[top].tail;
  const bool on_top = above->min.z > below->max.z - 0.15f * height &&
                      math::length(float2(off.x, off.y)) < 0.15f * height;
  return on_top ? top : -1;
}

/** Clothes or prop: what "Selected Objects" asks for, and whether the object can take weights. */
static void classify_follower(const Depsgraph *depsgraph,
                              const FollowBody &body,
                              const FollowMode mode,
                              Follower &follower,
                              Lines &lines)
{
  Object &ob = *follower.ob;
  follower.left_alone = reason_to_leave(
      body, mode, follower, DEG_get_evaluated(depsgraph, &ob)->object_to_world().location());
  if (follower.left_alone != nullptr) {
    return;
  }
  const Mesh *mesh = ob.type == OB_MESH ? id_cast<const Mesh *>(ob.data) : nullptr;
  const bool wanted = mode == FollowMode::Clothes ?
                          mesh != nullptr :
                          (mode == FollowMode::Auto && mesh != nullptr && mesh->faces_num > 0 &&
                           body.is_clothes(follower.shape));
  if (!wanted) {
    return;
  }
  const char *reason = nullptr;
  if (mesh->faces_num == 0 || follower.shape.tris.is_empty()) {
    reason = RPT_("Props: %s - it has no faces to bend");
  }
  else if (!ID_IS_EDITABLE(&mesh->id) || ID_IS_OVERRIDE_LIBRARY(&mesh->id) ||
           ID_REAL_USERS(&mesh->id) > 1)
  {
    /* Weights live on the data: two objects cannot have their own. */
    reason = RPT_("Props: %s - its mesh data is shared or linked");
  }
  else if (ed::armature::from_selection::is_flat(
               DEG_get_evaluated(depsgraph, &ob)->object_to_world()))
  {
    /* The modifier works through the inverse of the object's matrix, which does not exist. */
    reason = RPT_("Props: %s - it is scaled flat");
  }
  else if (!body.touches(follower.shape.points)) {
    reason = RPT_("Props: %s - too far from the body to take its weights");
  }
  if (reason != nullptr) {
    warn_object(lines, reason, ob);
    return;
  }
  follower.clothes = true;
}

/** Up to #MAX_NAMED names in one line, then a count. */
static void add_group_line(Lines &lines, const char *format, Span<const Object *> objects)
{
  using namespace ed::armature::from_selection;
  if (objects.is_empty()) {
    return;
  }
  std::string names;
  for (const int i : IndexRange(std::min<int>(objects.size(), MAX_NAMED))) {
    names += (i > 0 ? ", " : "") + short_name(*objects[i]);
  }
  if (objects.size() > MAX_NAMED) {
    names += format_count(RPT_(" and %d more"), int(objects.size()) - MAX_NAMED);
  }
  lines.info(format_name(format, names).c_str());
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Operator: Armature from Mesh
 * \{ */

/**
 * What the generative modifiers of \a ob mean for its weights: true when the Armature modifier
 * goes after its Mirror modifiers; notes for what cannot follow.
 *
 * BFA - hardening (#7373): the rig is built from the evaluated mesh (every copy a modifier makes),
 * but the weights are written on the vertices of the original. A Mirror modifier flips the vertex
 * groups of its copy by name, so with a mirrored rig (.L and .R bones) and Mirror modifiers that
 * mirror across the rig's own plane (#mirrors_across_plane) the Armature modifier goes after them
 * and both sides follow their own bones. An Array modifier copies the weights of the original: its
 * copies follow the bones of the original only.
 */
static bool check_modifiers(const Object &ob,
                            const RigResult &rig,
                            Vector<std::string> &modifier_notes)
{
  bool mirror = false;
  bool across_rig_plane = true;
  bool flips = true;
  bool array = false;
  for (const ModifierData &md_ref : ob.modifiers) {
    if (is_viewport_modifier(md_ref, eModifierType_Mirror)) {
      const MirrorModifierData &mmd = reinterpret_cast<const MirrorModifierData &>(md_ref);
      mirror = true;
      across_rig_plane &= rig.symmetric && mirrors_across_plane(ob, mmd, rig.plane_normal);
      flips &= (mmd.flag & MOD_MIR_VGROUP) != 0;
    }
    array |= is_viewport_modifier(md_ref, eModifierType_Array);
  }
  bool after_mirror = false;
  char line[256];
  if (mirror) {
    if (!rig.symmetric) {
      BLI_snprintf_utf8(line,
                        sizeof(line),
                        RPT_("%s has a Mirror modifier but the rig is not symmetric, so the "
                             "mirrored side cannot follow its own bones. Apply the modifier "
                             "first to rig both sides"),
                        ob.id.name + 2);
    }
    else if (!across_rig_plane) {
      /* BFA - review 12: a Mirror on another axis (front to back) flips .L and .R as well, so
       * after it the copy followed the bones of the other side. The Armature modifier stays
       * first: the copy then mirrors what the original does. */
      BLI_snprintf_utf8(line,
                        sizeof(line),
                        RPT_("%s has a Mirror modifier across another plane than the rig's. The "
                             "mirrored copy follows the bones of the original only. Apply the "
                             "modifier first to rig both sides"),
                        ob.id.name + 2);
    }
    else {
      after_mirror = true;
      BLI_snprintf_utf8(line,
                        sizeof(line),
                        flips ? RPT_("%s has a Mirror modifier: the Armature modifier was placed "
                                     "after it, so both sides follow their own bones") :
                                RPT_("%s has a Mirror modifier with Vertex Groups turned off. "
                                     "Turn it on so both sides follow their own bones"),
                        ob.id.name + 2);
    }
    modifier_notes.append(line);
  }
  if (array) {
    BLI_snprintf_utf8(line,
                      sizeof(line),
                      RPT_("%s has an Array modifier. The copies follow the bones of the "
                           "original only. Apply the modifier first to rig the copies"),
                      ob.id.name + 2);
    modifier_notes.append(line);
  }
  return after_mirror;
}

/** Selected editable mesh objects (a linked library object is not editable). */
static Vector<Object *> selected_editable_meshes(bContext *C)
{
  Vector<Object *> meshes;
  CTX_DATA_BEGIN (C, Object *, ob, selected_editable_objects) {
    if (ob->type == OB_MESH) {
      meshes.append(ob);
    }
  }
  CTX_DATA_END;
  return meshes;
}

/**
 * The collection the rig goes into: a collection that holds the mesh and is included and visible
 * in the view layer. BFA - hardening: the first collection of the mesh used to win even when it
 * was excluded or hidden, and the rig (and so the active object) vanished from the view. When
 * none of the mesh's collections qualifies the active collection is used.
 */
static Collection *collection_for_rig(Main *bmain,
                                      Scene *scene,
                                      ViewLayer *view_layer,
                                      const Object *ob)
{
  BKE_view_layer_synced_ensure(*bmain, scene, view_layer);
  auto usable = [&](Collection *collection) {
    const LayerCollection *lc = BKE_layer_collection_first_from_scene_collection(view_layer,
                                                                                 collection);
    return lc != nullptr && (lc->flag & (LAYER_COLLECTION_EXCLUDE | LAYER_COLLECTION_HIDE)) == 0 &&
           (lc->runtime_flag & LAYER_COLLECTION_VISIBLE_VIEW_LAYER) != 0 &&
           (lc->runtime_flag & LAYER_COLLECTION_HIDE_VIEWPORT) == 0;
  };
  if (BKE_collection_has_object(scene->master_collection, ob) && usable(scene->master_collection))
  {
    return scene->master_collection;
  }
  Collection *found = nullptr;
  FOREACH_SCENE_COLLECTION_BEGIN (scene, collection) {
    if (found == nullptr && BKE_collection_has_object(collection, ob) && usable(collection)) {
      found = collection;
    }
  }
  FOREACH_SCENE_COLLECTION_END;
  if (found != nullptr) {
    return found;
  }
  const LayerCollection *active = BKE_layer_collection_get_active(view_layer);
  return active != nullptr ? active->collection : scene->master_collection;
}

/**
 * BFA - bone names that fit (hardening, #7373). A bone name is at most 63 bytes. The analysis
 * names the bones of separate pieces `<object>.NNN`, so a long object name made a longer name; the
 * armature cut it, the vertex group lookup used the uncut one, and with 60 or more characters
 * every vertex ended without weights while the report said the weights were done. The names are
 * made final here, once, before anything else uses them: the base is cut (on a character boundary
 * of UTF-8) to leave room for the ".NNN" number or side suffix, and a name that then equals
 * another one gets the next free number. Everything after this (the armature, the groups, the
 * weights, Remove) uses these names, so there is no second place where a name could be cut
 * differently.
 *
 * Two bones with one name (the palms of both hands without Symmetry) get different ones here too,
 * the way the armature would number them: it renamed the second one by itself, its vertex group
 * was then not known to be the tool's, and Remove left it on the mesh.
 */
static void make_bone_names_fit(MutableSpan<BoneSpec> bones)
{
  constexpr int MAX_BYTES = 63;
  {
    Set<std::string> all, seen;
    for (const BoneSpec &bone : bones) {
      all.add(bone.name);
    }
    for (BoneSpec &bone : bones) {
      if (seen.add(bone.name)) {
        continue;
      }
      std::string base = bone.name;
      const size_t dot = base.rfind('.');
      if (dot != std::string::npos && dot + 1 < base.size() &&
          base.find_first_not_of("0123456789", dot + 1) == std::string::npos)
      {
        base.resize(dot);
      }
      for (int number = 1; all.contains(bone.name) || seen.contains(bone.name); number++) {
        char suffix[16];
        BLI_snprintf(suffix, sizeof(suffix), ".%03d", number);
        bone.name = base + suffix;
      }
      seen.add(bone.name);
    }
  }
  Set<std::string> used;
  for (const BoneSpec &bone : bones) {
    if (int(bone.name.size()) <= MAX_BYTES) {
      used.add(bone.name);
    }
  }
  auto cut = [](const std::string &text, const int max_bytes) {
    int end = std::min(int(text.size()), max_bytes);
    while (end > 0 && end < int(text.size()) && (uint8_t(text[end]) & 0xC0) == 0x80) {
      end--;
    }
    return text.substr(0, end);
  };
  for (BoneSpec &bone : bones) {
    if (int(bone.name.size()) <= MAX_BYTES) {
      continue;
    }
    /* Keep a short tail such as ".001" or ".L" (a dot and at most 3 more characters). */
    const size_t dot = bone.name.rfind('.');
    const std::string tail = (dot != std::string::npos && bone.name.size() - dot <= 4) ?
                                 bone.name.substr(dot) :
                                 "";
    const std::string base = bone.name.substr(0, bone.name.size() - tail.size());
    std::string candidate = cut(base, MAX_BYTES - int(tail.size())) + tail;
    for (int number = 1; used.contains(candidate); number++) {
      char suffix[8];
      BLI_snprintf(suffix, sizeof(suffix), ".%03d", number);
      candidate = cut(base, MAX_BYTES - 4) + suffix;
    }
    used.add(candidate);
    bone.name = candidate;
  }
}

/**
 * The self-check of the weights of separate pieces: a bone whose piece has vertices must carry a
 * weight on some mesh. One that does not is a bug (it was the long name bug), and is counted so
 * that the run says so instead of "done". BFA - review 12: only the pieces of \a direct objects
 * count, those whose vertices took the bone of their piece one by one. Others have no such
 * promise and are not bugs: the copies of an Array or Mirror modifier (the original vertices
 * follow the nearest bone), a second object that shares the data, Smooth weights.
 */
static int piece_bones_without_weights(Span<Object *> meshes,
                                       const RigResult &rig,
                                       const GatheredMesh &gathered,
                                       const Span<bool> direct)
{
  if (!direct.contains(true)) {
    return 0;
  }
  Set<std::string> weighted;
  for (Object *ob : meshes) {
    const Mesh &mesh = *id_cast<const Mesh *>(ob->data);
    const int groups_num = BLI_listbase_count(BKE_object_defgroup_list(ob));
    Vector<bool> used(groups_num, false);
    for (const MDeformVert &dv : mesh.deform_verts()) {
      for (int k = 0; k < dv.totweight; k++) {
        if (dv.dw[k].def_nr < groups_num && dv.dw[k].weight > 0.0f) {
          used[dv.dw[k].def_nr] = true;
        }
      }
    }
    int index = 0;
    for (const bDeformGroup &dg_ref : *BKE_object_defgroup_list(ob)) {
      if (used[index++]) {
        weighted.add(dg_ref.name);
      }
    }
  }
  Vector<bool> has_vertices(rig.bones.size(), false);
  for (const int object_index : direct.index_range()) {
    if (!direct[object_index]) {
      continue;
    }
    for (const int source : IndexRange::from_begin_end(gathered.source_offsets[object_index],
                                                       gathered.source_offsets[object_index + 1]))
    {
      const int b = rig.vertex_bone[gathered.source_to_analysis[source]];
      if (b >= 0 && b < rig.bones.size()) {
        has_vertices[b] = true;
      }
    }
  }
  int missing = 0;
  for (const int b : rig.bones.index_range()) {
    missing += has_vertices[b] && !rig.bones[b].no_deform && !weighted.contains(rig.bones[b].name);
  }
  return missing;
}

/**
 * BFA - smart parts (#7373): what was recognized, one translated sentence per group of equal
 * hands. Whole sentences for one hand, two hands and more, so every language can word each of
 * them. A count never stands in front of a noun ("Recognized hands: 3", "fingers: 4"): Blender's
 * translations have no plural forms, and Slavic languages change the noun with the number (review
 * 7). Nothing when nothing was recognized.
 */
static Vector<std::string> summary_parts_text(const RigResult &rig)
{
  Vector<std::string> out;
  for (const RecognizedHand &h : rig.hands) {
    char line[160];
    if (h.mitten) {
      if (h.count == 1) {
        BLI_snprintf_utf8(line, sizeof(line), "%s", RPT_("Recognized: one mitten hand (thumb)"));
      }
      else if (h.count == 2) {
        BLI_snprintf_utf8(line, sizeof(line), "%s", RPT_("Recognized: two mitten hands (thumb)"));
      }
      else {
        BLI_snprintf_utf8(
            line, sizeof(line), RPT_("Recognized mitten hands: %d (thumb)"), h.count);
      }
    }
    else if (h.count == 1) {
      BLI_snprintf_utf8(
          line, sizeof(line), RPT_("Recognized: one hand (fingers: %d, thumb)"), h.fingers);
    }
    else if (h.count == 2) {
      BLI_snprintf_utf8(
          line, sizeof(line), RPT_("Recognized: two hands (fingers: %d, thumb)"), h.fingers);
    }
    else {
      BLI_snprintf_utf8(line,
                        sizeof(line),
                        RPT_("Recognized hands: %d (fingers: %d, thumb)"),
                        h.count,
                        h.fingers);
    }
    out.append(line);
  }
  /* BFA - feet round (#7373): the same sentences for feet; "toes" when separate toes were found,
   * else one toe bone. */
  for (const RecognizedFoot &f : rig.feet) {
    char line[160];
    if (f.toes > 0) {
      if (f.count == 1) {
        BLI_snprintf_utf8(line, sizeof(line), RPT_("Recognized: one foot (toes: %d)"), f.toes);
      }
      else if (f.count == 2) {
        BLI_snprintf_utf8(line, sizeof(line), RPT_("Recognized: two feet (toes: %d)"), f.toes);
      }
      else {
        BLI_snprintf_utf8(
            line, sizeof(line), RPT_("Recognized feet: %d (toes: %d)"), f.count, f.toes);
      }
    }
    else if (f.toe_bones == 2) {
      /* BFA - pieces and presets (#7373): a shoe at High, two bones across the front. */
      if (f.count == 1) {
        BLI_snprintf_utf8(line, sizeof(line), "%s", RPT_("Recognized: one foot (two toe bones)"));
      }
      else if (f.count == 2) {
        BLI_snprintf_utf8(line, sizeof(line), "%s", RPT_("Recognized: two feet (two toe bones)"));
      }
      else {
        BLI_snprintf_utf8(
            line, sizeof(line), RPT_("Recognized feet: %d (two toe bones)"), f.count);
      }
    }
    else if (f.count == 1) {
      BLI_snprintf_utf8(line, sizeof(line), "%s", RPT_("Recognized: one foot (one toe bone)"));
    }
    else if (f.count == 2) {
      BLI_snprintf_utf8(line, sizeof(line), "%s", RPT_("Recognized: two feet (one toe bone)"));
    }
    else {
      BLI_snprintf_utf8(line, sizeof(line), RPT_("Recognized feet: %d (one toe bone)"), f.count);
    }
    out.append(line);
  }
  /* BFA - heads (#7373): one sentence for every head, from the bones the rig really has. */
  for (const RecognizedHead &h : rig.heads) {
    auto has = [&](const char *name) {
      return std::any_of(rig.bones.begin(), rig.bones.end(), [&](const BoneSpec &b) {
        return b.name == h.prefix + name;
      });
    };
    if (!has("head")) {
      continue;
    }
    const bool jaw = has("jaw");
    int ears = int(has("ear.L")) + int(has("ear.R"));
    char line[160];
    if (h.animal) {
      /* BFA - heads round 2 (#7373): an animal can have a second pair, and two bones an ear. */
      ears += int(has("ear.01.L")) + int(has("ear.01.R")) + int(has("ear.B.L")) +
              int(has("ear.B.R")) + int(has("ear.B.01.L")) + int(has("ear.B.01.R"));
      if (jaw && ears > 0) {
        BLI_snprintf_utf8(
            line, sizeof(line), RPT_("Recognized: animal head (jaw, ears: %d)"), ears);
      }
      else if (jaw) {
        BLI_snprintf_utf8(line, sizeof(line), "%s", RPT_("Recognized: animal head (jaw)"));
      }
      else if (ears > 0) {
        BLI_snprintf_utf8(line, sizeof(line), RPT_("Recognized: animal head (ears: %d)"), ears);
      }
      else {
        BLI_snprintf_utf8(line, sizeof(line), "%s", RPT_("Recognized: animal head"));
      }
    }
    else if (jaw && ears > 0) {
      BLI_snprintf_utf8(line, sizeof(line), RPT_("Recognized: head (jaw, ears: %d)"), ears);
    }
    else if (jaw) {
      BLI_snprintf_utf8(line, sizeof(line), "%s", RPT_("Recognized: head (jaw)"));
    }
    else {
      BLI_snprintf_utf8(line, sizeof(line), "%s", RPT_("Recognized: head"));
    }
    out.append(line);
    /* BFA - face extras (#7373): what was added to the face, from the bones the rig really has.
     * Brows only come with eyes. */
    const bool nose = has("nose"), eyes = has("eye.L"), brows = has("brow.L");
    if (nose && eyes) {
      out.append(brows ? RPT_("Recognized: face (nose, eyes, brows)") :
                         RPT_("Recognized: face (nose, eyes)"));
    }
    else if (eyes) {
      out.append(brows ? RPT_("Recognized: face (eyes, brows)") : RPT_("Recognized: face (eyes)"));
    }
    else if (nose) {
      out.append(RPT_("Recognized: face (nose)"));
    }
  }
  return out;
}

/** True when the property has a value other than its default (the user changed it). */
static bool option_changed(PointerRNA *ptr, const char *name)
{
  PropertyRNA *prop = RNA_struct_find_property(ptr, name);
  switch (RNA_property_type(prop)) {
    case PROP_FLOAT:
      return RNA_property_float_get(ptr, prop) != RNA_property_float_get_default(ptr, prop);
    case PROP_INT:
      return RNA_property_int_get(ptr, prop) != RNA_property_int_get_default(ptr, prop);
    case PROP_ENUM:
      return RNA_property_enum_get(ptr, prop) != RNA_property_enum_get_default(ptr, prop);
    case PROP_BOOLEAN:
      return RNA_property_boolean_get(ptr, prop) != RNA_property_boolean_get_default(ptr, prop);
    default:
      return false;
  }
}

/**
 * BFA - options that could not take effect, said in the summary line (#7373): a changed option
 * that does nothing looked like a redo panel that does not rebuild. Separate rigid pieces are one
 * bone per part, so the options of the centre line rules do not reach them; and a Variation number
 * that found no clearly different rig shows the closest one.
 */
static Vector<std::string> summary_option_text(PointerRNA *ptr, const RigResult &rig)
{
  Vector<std::string> out;
  /* BFA - Blocks (#7373): the bones come from the boxes, not from a center line. */
  if (rig.method == "BLOCKS" &&
      (option_changed(ptr, "straighten") || option_changed(ptr, "spacing") ||
       option_changed(ptr, "root") || option_changed(ptr, "bone_length_auto") ||
       option_changed(ptr, "variation") || option_changed(ptr, "recognize_parts")))
  {
    out.append(RPT_("Shape: Blocks - some changed options do not apply"));
  }
  /* BFA - Prop (#7373): Detail does apply. */
  else if (rig.prop && (option_changed(ptr, "straighten") || option_changed(ptr, "spacing") ||
                        option_changed(ptr, "root") || option_changed(ptr, "bone_length_auto") ||
                        option_changed(ptr, "variation")))
  {
    out.append(RPT_("Shape: Prop - some changed options do not apply"));
  }
  else if (!rig.prop && rig.method == "PIECES" &&
           (option_changed(ptr, "detail") || option_changed(ptr, "straighten") ||
            option_changed(ptr, "spacing") || option_changed(ptr, "root") ||
            option_changed(ptr, "bone_length_auto") || option_changed(ptr, "variation")))
  {
    out.append(RPT_("Shape: Separate Pieces - some changed options do not apply"));
  }
  else {
    for (const NamedValue &v : rig.info) {
      if (STREQ(v.name, "variation_note_best") || STREQ(v.name, "variation_note_nearest")) {
        out.append(RPT_("Variation: closest rig shown - no clearly different one was found"));
        break;
      }
    }
  }
  /* BFA - review 7: a hand that was recognized as the whole selection is built from the template
   * (a forearm and the fingers at their fixed places), so the options of the center line rules
   * never reach it and changing them looked like a redo panel that does nothing. */
  bool lone_hand = false;
  for (const RecognizedHand &hand : rig.hands) {
    lone_hand |= hand.separate;
  }
  if (lone_hand && (option_changed(ptr, "straighten") || option_changed(ptr, "spacing") ||
                    option_changed(ptr, "root") || option_changed(ptr, "bone_length_auto") ||
                    option_changed(ptr, "bone_length")))
  {
    out.append(RPT_("Recognize Parts: hand - some changed options do not apply"));
  }
  return out;
}

/**
 * BFA - cleanup (#7373): what the cleanup did, in plain words, and only when it mattered: at least
 * #CLEANUP_NOTE_MIN_PATCHES separate surface pieces became one by the merge, or at least
 * #CLEANUP_NOTE_MIN_PARTS small loose shells follow the body.
 */
static Vector<std::string> summary_cleanup_text(const CleanupStats &cleanup, const RigResult &rig)
{
  Vector<std::string> out;
  char line[160];
  const int patches = cleanup.shells_before - cleanup.shells_after;
  if (patches >= CLEANUP_NOTE_MIN_PATCHES) {
    char count[BLI_STR_FORMAT_INT32_GROUPED_SIZE];
    BLI_str_format_int_grouped(count, patches);
    BLI_snprintf_utf8(line, sizeof(line), RPT_("Loose patches merged: %s"), count);
    out.append(line);
  }
  if (rig.set_aside.size() >= CLEANUP_NOTE_MIN_PARTS) {
    BLI_snprintf_utf8(line,
                      sizeof(line),
                      RPT_("Small loose parts that follow the body: %d"),
                      int(rig.set_aside.size()));
    out.append(line);
  }
  return out;
}

/**
 * BFA - the stage lines of the last run (#7373, review 10). Every step of a slider drag in the
 * Adjust Last Operation panel is a redo, and each redo sent the whole cascade again: one drag of
 * Detail across its range made 18 redos and 153 lines in the Info editor (115 before the cascade).
 * A redo now sends only the stage lines whose text changed since the last run, and always the
 * final line, so the Info editor still says what changed and the status bar is current; the drag
 * gives 51 lines. A run that is not a redo sends every line. A `std::vector`, not a
 * `blender::Vector`: a static that lives until exit must not use the guarded allocator, which
 * would list it as not freed.
 */
static std::vector<std::string> &last_stage_lines()
{
  static std::vector<std::string> lines;
  return lines;
}

/** BFA - why Blocks did not take the mesh (#7373), for the end of a summary line. */
static const char *blocks_refusal_text(const BlocksRefusal refusal)
{
  switch (refusal) {
    case BlocksRefusal::NotBoxy:
      return RPT_("the mesh is not made of boxes");
    case BlocksRefusal::TooManyShells:
      return RPT_("too many loose parts");
    case BlocksRefusal::TooFewParts:
      return RPT_("too few blocks were found");
    case BlocksRefusal::Apart:
      return RPT_("some parts float too far from the rest");
    case BlocksRefusal::Flush:
      return RPT_("no creases between the blocks");
    case BlocksRefusal::TooRound:
      return RPT_("the blocks are not clean boxes");
    case BlocksRefusal::None:
      break;
  }
  return "";
}

/** The method that ran, in the words of the Shape option. */
static std::string summary_method_text(const RigResult &rig)
{
  /* BFA - the rigs made when the chosen method found no center line say so. */
  switch (rig.fallback) {
    case FallbackKind::OtherMethod:
      return rig.method == "BLOB" ? RPT_("Shape: Blob - the center line found nothing") :
                                    RPT_("Shape: Limbs and Sheets - the volume found nothing");
    case FallbackKind::Pieces:
      return RPT_("Shape: Separate Pieces - no center line found");
    case FallbackKind::SingleBone:
      return RPT_("Shape: one bone on the longest axis - no center line found");
    case FallbackKind::NoPieces:
      /* BFA - Separate Pieces was chosen on a selection without separate parts. */
      return rig.method == "BLOB" ? RPT_("Shape: Blob - no separate pieces found") :
                                    RPT_("Shape: Limbs and Sheets - no separate pieces found");
    case FallbackKind::NoBlocks: {
      /* BFA - Blocks (#7373) was chosen on a mesh that is not made of blocks: the rig Auto makes,
       * with what it used and why. */
      const char *used = rig.method == "PIECES" ? RPT_("Separate Pieces") :
                         rig.method == "BLOB"   ? RPT_("Blob") :
                         rig.method == "SINGLE" ? RPT_("one bone") :
                                                  RPT_("Limbs and Sheets");
      /* Two translated texts in a third: languages with three bytes a letter need the room. */
      char line[512];
      BLI_snprintf_utf8(line,
                        sizeof(line),
                        RPT_("Shape: %s - no Blocks, %s"),
                        used,
                        blocks_refusal_text(rig.blocks_refusal));
      return line;
    }
    case FallbackKind::None:
      break;
  }
  /* BFA - Prop (#7373): chosen, or found by Auto. */
  if (rig.prop) {
    return RPT_("Shape: Prop");
  }
  /* BFA - a rule of Shape Auto (#7373): say why, the user chose Auto. */
  if (rig.auto_rule == AutoRule::BoxParts && rig.method == "PIECES") {
    return RPT_("Shape: Separate Pieces - many box-like parts");
  }
  if (rig.auto_rule == AutoRule::Thing && rig.method == "PIECES") {
    return RPT_("Shape: Separate Pieces - thin parts with square edges");
  }
  if (rig.auto_rule == AutoRule::Lump && rig.method == "BLOB") {
    return RPT_("Shape: Blob - one thick lump");
  }
  if (rig.auto_rule == AutoRule::Shells && rig.method == "BLOB") {
    return RPT_("Shape: Blob - a character of several large parts");
  }
  if (rig.method == "PIECES") {
    /* BFA - rigid parts (#7373): said why, so that switching Weights visibly rebuilds the rig. */
    return rig.pieces_for_rigid_weights ?
               RPT_("Shape: Separate Pieces - Weights is set to Rigid") :
               RPT_("Shape: Separate Pieces");
  }
  /* BFA - large to small Blob (#7373): a plate has no large shapes to start from. */
  if (rig.blob_thin) {
    return RPT_("Shape: Limbs and Sheets - too thin for Blob");
  }
  if (rig.method == "BLOB") {
    return RPT_("Shape: Blob");
  }
  if (rig.method == "BLOCKS") {
    /* BFA - Auto picks Blocks (#7373): say why, the user chose Auto. */
    return rig.blocks_by_auto ? RPT_("Shape: Blocks - the mesh is made of boxes") :
                                RPT_("Shape: Blocks");
  }
  return RPT_("Shape: Limbs and Sheets");
}

/**
 * What the mirror step found, as one whole translated sentence; empty when there is nothing to
 * say (the option is off, or the rig is separate pieces: the method sentence says it).
 */
static std::string summary_symmetry_text(const RigResult &rig)
{
  switch (rig.symmetry_status) {
    case SymmetryStatus::Off:
    case SymmetryStatus::Pieces:
      return "";
    case SymmetryStatus::Plain:
      return RPT_("Symmetry: plain rig - the shape is not symmetric");
    case SymmetryStatus::NotEnough:
      return rig.symmetry_refusal == SymmetryRefusal::HalfOutside ?
                 RPT_("Symmetry: plain rig - one half does not fit the other") :
                 RPT_("Symmetry: plain rig - a mirrored center line would fall apart");
    case SymmetryStatus::Symmetric:
      return RPT_("Symmetry: mirrored, with .L and .R bones - the shape is symmetric");
  }
  return "";
}

/**
 * BFA - pieces and presets (#7373): Weights Auto takes the weights that fit how the rig was built,
 * and says which and why (the stage line). Separate pieces are weighted Rigid, a shape the user
 * set to Blob Smooth, everything else Automatic (which still falls back to Smooth when the bone
 * heat fails or the mesh is heavy). An explicit choice is never changed. Shape Auto also builds
 * hands, feet, people and animals from the volume (the Blob method); they keep the bone heat of
 * the old default, which holds fingers and legs apart better than Smooth.
 */
static WeightMode resolve_auto_weights(const WeightMode requested,
                                       const RigResult &rig,
                                       const bool blob_chosen,
                                       std::string &r_line)
{
  if (requested != WeightMode::Auto) {
    return requested;
  }
  if (rig.method == "PIECES") {
    r_line = RPT_("Weights: Rigid - separate pieces in one object");
    return WeightMode::Rigid;
  }
  /* BFA - Blocks (#7373): a block moves as a whole, see #RigResult::vertex_bone. */
  if (rig.method == "BLOCKS") {
    r_line = RPT_("Weights: Rigid - every block follows its own bones");
    return WeightMode::Rigid;
  }
  if (rig.method == "BLOB") {
    if (blob_chosen) {
      r_line = RPT_("Weights: Smooth - the shape was built as a blob");
      return WeightMode::Smooth;
    }
    r_line = RPT_("Weights: Automatic - the shape was built from the volume");
    return WeightMode::Automatic;
  }
  r_line = RPT_("Weights: Automatic - the shape was built from limbs or sheets");
  return WeightMode::Automatic;
}

/** The mirrored name of a bone (.L <-> .R), empty when it has no side. */
static std::string mirrored_bone_name(const std::string &name)
{
  if (name.size() > 2 &&
      (name.compare(name.size() - 2, 2, ".L") == 0 || name.compare(name.size() - 2, 2, ".R") == 0))
  {
    return name.substr(0, name.size() - 1) + (name.back() == 'L' ? 'R' : 'L');
  }
  return "";
}

/**
 * BFA - pieces and presets (#7373): with Rigid weights a vertex follows one bone, so a bone that
 * holds no vertex and has no bone below it that stays is not needed (an empty tip of a tail, a
 * toe, an ear). Those bones are dissolved. A bone that holds nothing but carries bones that stay
 * is kept: it is the joint they turn around (the hip of a leg whose upper part the body holds, the
 * head above the face bones, a spine bone between two others). The root handle stays, and so does
 * a bone whose mirrored twin stays, so the .L and .R pairs stay complete. \a used has one flag per
 * bone. Returns the old index of every bone mapped to its new one (-1 for a dissolved bone); the
 * list is as long as the old bone list.
 */
static Vector<int> dissolve_unused_bones(Vector<BoneSpec> &bones, const Span<bool> used)
{
  const int n = bones.size();
  Map<std::string, int> index_of;
  for (const int i : IndexRange(n)) {
    index_of.add(bones[i].name, i);
  }
  Vector<bool> keep(n, true);
  for (const int i : IndexRange(n)) {
    keep[i] = i == 0 || bones[i].no_deform || used[i];
  }
  /* A kept bone keeps every bone above it, and a twin keeps its twin; repeated until nothing
   * changes (each pass only adds bones, so it ends). */
  for (bool changed = true; changed;) {
    changed = false;
    for (const int i : IndexRange(n)) {
      if (!keep[i]) {
        continue;
      }
      const int parent = bones[i].parent;
      if (parent >= 0 && !keep[parent]) {
        keep[parent] = true;
        changed = true;
      }
      const std::string twin = mirrored_bone_name(bones[i].name);
      const int *t = twin.empty() ? nullptr : index_of.lookup_ptr(twin);
      if (t != nullptr && !keep[*t]) {
        keep[*t] = true;
        changed = true;
      }
    }
  }
  Vector<int> remap(n, -1);
  int next = 0;
  for (const int i : IndexRange(n)) {
    if (keep[i]) {
      remap[i] = next++;
    }
  }
  Vector<BoneSpec> kept;
  for (const int i : IndexRange(n)) {
    if (!keep[i]) {
      continue;
    }
    /* The parent of a kept bone is kept (see above), so the chain and its connections stay. */
    BoneSpec bone = std::move(bones[i]);
    bone.parent = bone.parent >= 0 ? remap[bone.parent] : -1;
    kept.append(std::move(bone));
  }
  bones = std::move(kept);
  return remap;
}

/**
 * Triangles of the selection, counted the way the gather step reads them: the evaluated mesh (so
 * modifiers count), where a face with n corners gives n - 2 triangles, that is corners - 2 x faces
 * for the whole mesh, without triangulating anything. In Edit Mode the evaluated mesh is the edit
 * mesh wrapper; the mesh data as it was when Edit Mode was entered is counted instead (an estimate
 * that is exact unless the edits changed the face count a lot).
 */
static int64_t selected_triangle_count(bContext *C, Span<Object *> meshes)
{
  const Depsgraph *depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
  int64_t total = 0;
  for (Object *ob : meshes) {
    const Mesh *mesh = (ob->mode & OB_MODE_EDIT) ?
                           id_cast<const Mesh *>(ob->data) :
                           BKE_object_get_evaluated_mesh(DEG_get_evaluated(depsgraph, ob));
    if (mesh != nullptr) {
      total += std::max(0, mesh->corners_num - 2 * mesh->faces_num);
    }
  }
  return total;
}

/**
 * BFA - parts of one model (#7373): the bone a stiff part hangs on, by how many of its vertices
 * are nearest to each bone. Of nearly equal ones the outer bone, so that rounding does not give
 * the left toes the toe bone and the right ones the foot.
 */
static int most_voted_bone(const Span<BoneSpec> bones, const Span<int> votes, const int fallback)
{
  constexpr float NEARLY_EQUAL = 0.75f;
  const int most = votes.is_empty() ? 0 : *std::max_element(votes.begin(), votes.end());
  int found = fallback, deepest = -1;
  for (const int i : votes.index_range()) {
    if (votes[i] == 0 || votes[i] < NEARLY_EQUAL * most) {
      continue;
    }
    int depth = 0;
    for (int p = bones[i].parent; p >= 0; p = bones[p].parent) {
      depth++;
    }
    if (depth > deepest) {
      found = i;
      deepest = depth;
    }
  }
  return found;
}

/** BFA - models made of many objects (#7373): the main one of \a body and \a others, by the
 * rule of #part_order. */
static const Object &main_part(const Depsgraph &depsgraph,
                               const Object *body,
                               Span<const Object *> others)
{
  Vector<const Object *> objects = {body};
  objects.extend(others);
  Vector<FollowShape> shapes(objects.size());
  Vector<PartCandidate> candidates;
  Vector<int> all;
  for (const int i : objects.index_range()) {
    ed::armature::from_selection::read_shape(
        *DEG_get_evaluated(&depsgraph, objects[i]), shapes[i].points, shapes[i].tris);
    candidates.append({objects[i]->id.name + 2, &shapes[i]});
    all.append(i);
  }
  return *objects[part_order(candidates, all).first()];
}

/**
 * BFA - models made of many objects (#7373): the meshes that are rigged together with the active
 * one \a body, the main part first. Only \a body when the other selected objects follow it as
 * clothes and props. Only meshes that can take weights of their own, or hang on one bone, are
 * parts; all others are left to the followers, which say why they stay unbound.
 * \a r_figure: the shapes show a figure (see #find_body_parts), also asked with "Parts".
 */
static Vector<Object *> model_parts(Main &bmain,
                                    Depsgraph *depsgraph,
                                    Object *body,
                                    Span<Object *> others,
                                    const FollowMode mode,
                                    bool *r_figure = nullptr)
{
  Vector<Object *> objects = {body};
  if (!ELEM(mode, FollowMode::Auto, FollowMode::Parts) || others.is_empty() ||
      find_invalid_input(*depsgraph, {body}) != nullptr)
  {
    return objects;
  }
  const Set<const Object *> local_space = ed::armature::from_selection::local_space_objects(bmain);
  Vector<Object *> meshes = {body};
  for (Object *ob : others) {
    if (ob->type != OB_MESH || !ID_IS_EDITABLE(&ob->id) ||
        !ID_IS_EDITABLE(static_cast<const ID *>(ob->data)) ||
        ID_IS_OVERRIDE_LIBRARY(static_cast<const ID *>(ob->data)) || has_live_rig(bmain, *ob) ||
        (ob->parent == nullptr && local_space.contains(ob)) ||
        find_invalid_input(*depsgraph, {ob}) != nullptr ||
        ed::armature::from_selection::parent_is_needed(*ob) != nullptr)
    {
      continue;
    }
    bool has_armature = false;
    for (const ModifierData &md : ob->modifiers) {
      /* One without an object does nothing: the rig of an earlier run was deleted by hand. */
      has_armature |= md.type == eModifierType_Armature &&
                      reinterpret_cast<const ArmatureModifierData &>(md).object != nullptr;
    }
    if (!has_armature) {
      meshes.append(ob);
    }
  }
  Vector<FollowShape> shapes(meshes.size());
  Vector<PartCandidate> candidates;
  Vector<int> with_faces;
  for (const int i : meshes.index_range()) {
    const Object *ob_eval = DEG_get_evaluated(depsgraph, meshes[i]);
    if (!ed::armature::from_selection::is_flat(ob_eval->object_to_world())) {
      ed::armature::from_selection::read_shape(*ob_eval, shapes[i].points, shapes[i].tris);
    }
    candidates.append({meshes[i]->id.name + 2, &shapes[i]});
    if (!shapes[i].tris.is_empty()) {
      with_faces.append(i);
    }
  }
  /* The active mesh without faces is refused further on, as before. */
  if (shapes[0].tris.is_empty()) {
    return objects;
  }
  const Vector<int> parts = mode == FollowMode::Parts ? part_order(candidates, with_faces) :
                                                        find_body_parts(candidates, 0);
  if (parts.size() < 2) {
    return objects;
  }
  if (r_figure != nullptr) {
    /* Without the active object, "Parts" must give the same rig whichever one was clicked. */
    *r_figure = mode == FollowMode::Auto || !find_body_parts(candidates, -1).is_empty();
  }
  objects.clear();
  for (const int i : parts) {
    objects.append(meshes[i]);
  }
  return objects;
}

/**
 * BFA - "Selected Objects" (#7373): the mesh to rig is the active object. With no active object in
 * the selection a single selected mesh is taken. Null with \a r_error when there is none.
 * An active empty (the root of an imported model) gives the most detailed mesh and an error that
 * stands when that mesh is not one of several parts of a model.
 */
static Object *body_mesh(bContext *C, const char **r_error)
{
  Object *active = CTX_data_active_object(C);
  Vector<Object *> selected_meshes;
  bool active_selected = false;
  CTX_DATA_BEGIN (C, Object *, ob, selected_objects) {
    active_selected |= ob == active;
    if (ob->type == OB_MESH) {
      selected_meshes.append(ob);
    }
  }
  CTX_DATA_END;
  if (selected_meshes.is_empty()) {
    *r_error = RPT_("Select one or more mesh objects");
    return nullptr;
  }
  Object *body = nullptr;
  if (active_selected) {
    if (active->type != OB_MESH) {
      *r_error = RPT_("The active object is not a mesh. Click the mesh to rig last");
      if (active->type != OB_EMPTY) {
        return nullptr;
      }
      body = *std::max_element(
          selected_meshes.begin(), selected_meshes.end(), [](const Object *a, const Object *b) {
            return id_cast<const Mesh *>(a->data)->verts_num <
                   id_cast<const Mesh *>(b->data)->verts_num;
          });
    }
    else {
      body = active;
    }
  }
  else if (selected_meshes.size() == 1) {
    body = selected_meshes[0];
  }
  else {
    *r_error = RPT_("Click the mesh to rig last, it becomes the active one");
    return nullptr;
  }
  /* BFA - a mesh that is linked from a library is not editable: say so. Its data counts as well:
   * the weights are written there, undo does not cover a linked file and an override does not save
   * them. */
  const ID &data = *static_cast<const ID *>(body->data);
  if (!selected_editable_meshes(C).as_span().contains(body) || !ID_IS_EDITABLE(&data) ||
      ID_IS_OVERRIDE_LIBRARY(&data))
  {
    *r_error = RPT_("The active mesh is linked and cannot be edited");
    return nullptr;
  }
  return body;
}

/** The volume of the box around an object as it is shown. */
static float bounds_volume(const Depsgraph *depsgraph, Object &ob)
{
  const Object *ob_eval = DEG_get_evaluated(depsgraph, &ob);
  const std::optional<Bounds<float3>> bounds = BKE_object_boundbox_get(ob_eval);
  if (!bounds) {
    return 0.0f;
  }
  const float3 size = bounds->max - bounds->min;
  return std::abs(size.x * size.y * size.z *
                  math::determinant(float3x3(ob_eval->object_to_world())));
}

/** The largest other selected mesh, when it is clearly larger than \a body, else null. */
static const Object *larger_selected_mesh(const Depsgraph *depsgraph,
                                          Object &body,
                                          Span<Object *> others)
{
  float largest = LARGER_MESH_RATIO * bounds_volume(depsgraph, body);
  const Object *found = nullptr;
  for (Object *ob : others) {
    if (ob->type != OB_MESH) {
      continue;
    }
    const float volume = bounds_volume(depsgraph, *ob);
    if (volume > largest) {
      largest = volume;
      found = ob;
    }
  }
  return found;
}

/** BFA - Squash and Stretch (#7373): the deform bone that is an ancestor of every deform bone,
 * else the root above them all, else empty. */
static std::string common_bone(const Span<BoneSpec> bones)
{
  int common = -2;
  for (const int i : bones.index_range()) {
    if (bones[i].no_deform) {
      continue;
    }
    if (common == -2) {
      common = i;
      continue;
    }
    /* Up from the common bone until it is above this one too. */
    for (; common >= 0; common = bones[common].parent) {
      int b = i;
      while (b >= 0 && b != common) {
        b = bones[b].parent;
      }
      if (b == common) {
        break;
      }
    }
  }
  return common >= 0 ? bones[common].name : std::string();
}

static wmOperatorStatus armature_from_mesh_exec(bContext *C, wmOperator *op)
{
  Main *bmain = CTX_data_main(C);
  Scene *scene = CTX_data_scene(C);
  ViewLayer *view_layer = CTX_data_view_layer(C);

  /* BFA - "Selected Objects" (#7373): only the active mesh is rigged (in Edit Mode: the whole
   * mesh). */
  const char *error = nullptr;
  Object *body = body_mesh(C, &error);
  if (body == nullptr) {
    BKE_report(op->reports, RPT_ERROR, error);
    return OPERATOR_CANCELLED;
  }
  Object *active = CTX_data_active_object(C);
  /* BFA - a mesh whose rig still exists is refused, also one the user changed (bones deleted or
   * renamed, the modifier deleted, posed): review 12 found that cleaning such a rig inside the
   * run deleted a rig whose bones the user had renamed, and that a posed one gave a new rig of
   * the posed shape for a mesh at rest. Remove takes it away, then the run starts clean. A rig of
   * Armature from Selection (#7381) counts too. */
  if (has_live_rig(*bmain, *body)) {
    BKE_reportf(op->reports,
                RPT_ERROR,
                RPT_("%s already has a generated armature. Remove it first."),
                body->id.name + 2);
    return OPERATOR_CANCELLED;
  }
  Vector<Object *> meshes = {body};
  Vector<Object *> others = selected_followers(C, body);
  RNA_boolean_set(op->ptr, "has_followers", !others.is_empty());

  RigOptions options;
  options.shape = Shape(RNA_enum_get(op->ptr, "shape"));
  options.detail = RNA_float_get(op->ptr, "detail");
  /* BFA - polish round 13 (#7373): the slider is only shown for Shape Blob, so a value left from
   * an earlier run changes nothing for the other shapes. */
  options.blob_sensitivity = options.shape == Shape::Blob ?
                                 RNA_float_get(op->ptr, "blob_sensitivity") :
                                 1.0f;
  options.bone_length = RNA_boolean_get(op->ptr, "bone_length_auto") ?
                            0.0f :
                            RNA_float_get(op->ptr, "bone_length");
  options.max_bones = RNA_int_get(op->ptr, "max_bones");
  options.straighten = RNA_float_get(op->ptr, "straighten");
  options.spacing = Spacing(RNA_enum_get(op->ptr, "spacing"));
  options.root = RootMode(RNA_enum_get(op->ptr, "root"));
  options.symmetry = RNA_boolean_get(op->ptr, "symmetry");
  /* BFA - smart parts (#7373): on by default, off gives the rig the tool made before. */
  options.recognize_parts = RNA_boolean_get(op->ptr, "recognize_parts");
  /* BFA - rigid parts (#7373): the weights choice also decides how a selection of several parts is
   * built (see #RigOptions::rigid_parts). */
  options.rigid_parts = WeightMode(RNA_enum_get(op->ptr, "weights")) == WeightMode::Rigid;
  options.group_small_parts = RNA_boolean_get(op->ptr, "group_small_parts");
  options.variation = RNA_int_get(op->ptr, "variation");
  const WeightMode requested_weights = WeightMode(RNA_enum_get(op->ptr, "weights"));
  const bool bone_colors = RNA_boolean_get(op->ptr, "bone_colors");
  const bool in_front = RNA_boolean_get(op->ptr, "in_front");
  const bool apply = RNA_boolean_get(op->ptr, "apply_transforms");
  const int display_type = RNA_enum_get(op->ptr, "display_type");
  /* The edits of Edit Mode are written to the mesh; the undo step of this operator returns to
   * Edit Mode with them. */
  const bool from_edit_mode = CTX_data_mode_enum(C) == CTX_MODE_EDIT_MESH;
  if (from_edit_mode) {
    ed::object::mode_set(C, OB_MODE_OBJECT);
  }
  /* A refusal after leaving Edit Mode goes back to it: a cancelled operator pushes no undo step,
   * so nothing else would bring the user back to where they were. */
  auto cancel = [&]() {
    if (from_edit_mode) {
      ed::object::mode_set(C, OB_MODE_EDIT);
    }
    return OPERATOR_CANCELLED;
  };

  const double t_start = now_seconds();
  Depsgraph *depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
  /* BFA - the active object before the run (the new rig becomes the active one): Remove makes it
   * active again. */
  const Object *active_at_start = active;
  /* BFA - models made of many objects (#7373): the parts are analyzed as one shape, `body` is the
   * main one from here on. Shape Prop has its own rule for the objects of a thing. */
  bool figure_of_parts = false;
  if (options.shape != Shape::Prop) {
    meshes = model_parts(*bmain,
                         depsgraph,
                         body,
                         others,
                         FollowMode(RNA_enum_get(op->ptr, "selected_objects")),
                         &figure_of_parts);
  }
  const bool parts_of_model = meshes.size() > 1;
  if (error != nullptr && !parts_of_model) {
    /* The active object is an empty, see #body_mesh. */
    BKE_report(op->reports, RPT_ERROR, error);
    return cancel();
  }
  if (parts_of_model) {
    if (meshes[0] != body) {
      others.append(body);
      body = meshes[0];
    }
    others.remove_if([&](Object *ob) { return meshes.contains(ob); });
  }
  /* BFA - a heavy mesh (the same total the dialog counts) gets Smooth weights where Automatic was
   * asked: bone heat cannot be stopped with Esc and takes many minutes on it. */
  const bool heavy_mesh = selected_triangle_count(C, meshes) > HEAVY_MESH_TRIANGLES;
  /* The analysis frame takes the axes of the rigged mesh, stood upright. */
  Object *reference = body;
  /* BFA - hardening: a value that is not a number, or absurdly large, in the vertices or the
   * object matrix is refused here, naming the object, before anything is analysed. */
  if (const Object *bad = find_invalid_input(*depsgraph, meshes)) {
    BKE_reportf(op->reports,
                RPT_ERROR,
                RPT_("%s has vertex coordinates or a transform that are not valid numbers or are "
                     "far too large. Fix them first. Nothing was changed."),
                bad->id.name + 2);
    return cancel();
  }
  const GatheredMesh gathered = gather_meshes(*depsgraph, meshes, reference, parts_of_model);
  if (gathered.tris.is_empty()) {
    /* BFA - cleanup (#7373): faces that all collapsed in the merge (every vertex on one point) are
     * still faces: the refusal is the one that mesh got before the merge existed. */
    /* BFA - hardening: a mesh that has faces but whose modifiers (Geometry Nodes, Boolean, Mask)
     * leave none is not "without faces": the stack is named as the reason. */
    const Object *emptied = nullptr;
    for (const Object *ob : meshes) {
      const Mesh *mesh = id_cast<const Mesh *>(ob->data);
      if (emptied == nullptr && mesh->faces_num > 0 && !BLI_listbase_is_empty(&ob->modifiers)) {
        emptied = ob;
      }
    }
    if (emptied != nullptr && gathered.cleanup.degenerate_triangles == 0) {
      BKE_reportf(op->reports,
                  RPT_ERROR,
                  RPT_("%s has faces, but its modifiers leave no faces to rig. Check the modifier "
                       "stack"),
                  emptied->id.name + 2);
      return cancel();
    }
    BKE_report(op->reports,
               RPT_ERROR,
               gathered.cleanup.degenerate_triangles > 0 ?
                   RPT_("No center line found in the active mesh") :
                   RPT_("The active mesh has no faces"));
    return cancel();
  }

  /* Estimate of the whole run: 0.09 s per 1000 faces. */
  const float estimate = EST_SECONDS_PER_KFACE * float(gathered.tris.size()) / 1000.0f;
  /* No panel without a window system (background runs). Made here, before anything in the scene
   * is changed: it takes its picture of the window now. */
  ProgressPanel panel(C, estimate >= PROGRESS_MIN_SECONDS && !G.background);

  Vector<std::string> names;
  for (const Object *ob : meshes) {
    names.append(ob->id.name + 2);
  }
  AnalysisInput input;
  input.mesh = {gathered.positions, gathered.tris};
  input.object_offsets = gathered.object_offsets;
  input.object_names = names;
  input.patches_merged = gathered.cleanup.shells_before - gathered.cleanup.shells_after;
  const float3x3 reference_rotation = analysis_axes(reference->object_to_world());
  {
    const float4x4 m = reference->object_to_world();
    /* BFA - same mesh, same rig (#7373): the X of the analysis axes, not of the object. A quarter
     * turn of an import and a mirroring are invisible, applying them must not change the rig. */
    input.local_x = math::normalize(gathered.frame.dir_to_frame(reference_rotation.x_axis()));
    input.object_origin = gathered.frame.point_to_frame(m.location());
  }
  /* BFA - "world X" is the X axis of the reference object's analysis axes, so the candidate stays
   * the same when the object is turned (it is world X for an object without rotation). */
  input.world_x = math::normalize(gathered.frame.dir_to_frame(reference_rotation.x_axis()));
  input.world_origin = gathered.frame.point_to_frame(float3(0.0f));
  /* BFA - a cursor that is not a number is no cursor (it would poison the root choice). */
  const float3 cursor_world(scene->cursor.location);
  input.has_cursor = std::isfinite(cursor_world.x) && std::isfinite(cursor_world.y) &&
                     std::isfinite(cursor_world.z);
  input.cursor = input.has_cursor ? gathered.frame.point_to_frame(cursor_world) : float3(0.0f);

  /* BFA - face extras (#7373): eyes are often objects of their own among the selected ones. Only
   * Detail High looks for them. */
  Vector<float3> other_positions;
  Vector<int3> other_tris;
  /* BFA - Prop (#7373): the other meshes that belong to the thing are parts of it and get bones of
   * their own. What Selected Objects leaves alone (a floor, something far away) is no part, and
   * nothing is when they are asked to bend as Clothes. */
  const bool prop_chosen = options.shape == Shape::Prop;
  Vector<const Object *> prop_parts;
  Vector<int> prop_offsets;
  Vector<std::string> prop_names;
  if (prop_chosen && !others.is_empty() &&
      FollowMode(RNA_enum_get(op->ptr, "selected_objects")) != FollowMode::Clothes)
  {
    const FollowMode mode = FollowMode(RNA_enum_get(op->ptr, "selected_objects"));
    /* The same list as later, its warnings come from there. */
    Lines unused;
    const Vector<Follower> found = read_followers(
        *bmain, depsgraph, scene, meshes, body, others, unused);
    /* These stay unbound below, a bone of their own would move nothing. */
    const Set<const Object *> not_bound = ed::armature::from_selection::local_space_objects(
        *bmain);
    /* Near the thing as far as it is known: the back of a chair touches its posts and not the
     * seat that was clicked, so it is asked again when a part has been added. */
    Vector<float3> thing(gathered.positions);
    Vector<int3> thing_tris(gathered.tris);
    Vector<bool> taken(found.size(), false);
    for (bool added = true; added;) {
      added = false;
      const FollowBody place_of(thing, thing_tris, {}, {}, float3x3::identity());
      for (const int i : found.index_range()) {
        const Follower &follower = found[i];
        if (taken[i] || follower.ob->type != OB_MESH || follower.shape.tris.is_empty() ||
            not_bound.contains(follower.ob))
        {
          continue;
        }
        FollowShape shape;
        for (const float3 &p : follower.shape.points) {
          shape.points.append(gathered.frame.point_to_frame(p));
        }
        shape.tris = follower.shape.tris;
        if (reason_to_leave(place_of, mode, {follower.ob, {}, shape}, float3(0.0f)) != nullptr &&
            !place_of.is_foot(shape))
        {
          continue;
        }
        taken[i] = added = true;
        const int first = int(other_positions.size());
        prop_parts.append(follower.ob);
        prop_offsets.append(first);
        prop_names.append(follower.ob->id.name + 2);
        other_positions.extend(shape.points);
        for (const int3 &tri : shape.tris) {
          other_tris.append(tri + int3(first));
        }
        const int in_thing = int(thing.size());
        thing.extend(shape.points);
        for (const int3 &tri : shape.tris) {
          thing_tris.append(tri + int3(in_thing));
        }
      }
    }
    if (!prop_parts.is_empty()) {
      prop_offsets.append(int(other_positions.size()));
    }
    input.others_offsets = prop_offsets;
    input.others_names = prop_names;
  }
  if (!prop_chosen && options.detail >= HAND_DEPTH_HIGH_FROM && options.recognize_parts) {
    for (Object *ob : others) {
      if (ob->type != OB_MESH || find_invalid_input(*depsgraph, {ob}) != nullptr) {
        continue;
      }
      const Mesh &mesh = *id_cast<const Mesh *>(ob->data);
      const int first = int(other_positions.size());
      for (const float3 &p : world_vertices(*ob)) {
        other_positions.append(gathered.frame.point_to_frame(p));
      }
      const Span<int> corner_verts = mesh.corner_verts();
      for (const int3 &tri : mesh.corner_tris()) {
        other_tris.append(int3(corner_verts[tri.x], corner_verts[tri.y], corner_verts[tri.z]) +
                          int3(first));
      }
    }
  }
  input.others = {other_positions, other_tris};
  input.figure_of_parts = parts_of_model && figure_of_parts;

  /* Esc: the analysis runs inside this callback and never returns to the main loop, so the
   * window system's events are read from the progress callback (at most every EscPoll interval).
   * Nothing is changed in the scene before the analysis has finished, so stopping here leaves no
   * object and no undo step. From the redo panel the undo system brings the previous result back
   * when this operator returns cancelled (#ED_undo_operator_repeat). */
  G.is_break = false;
  bool stopped_by_user = false;
  double last_poll = now_seconds();
  auto progress = [&](const float f) {
    panel.update(ANALYSE_SHARE * f);
    /* A stop stays a stop: a call inside the poll interval must not answer "go on" again. */
    if (stopped_by_user) {
      return false;
    }
    const double now = now_seconds();
    if (now - last_poll >= ESC_POLL_SECONDS) {
      last_poll = now;
      if (WM_window_poll_break()) {
        stopped_by_user = true;
        return false;
      }
    }
    return true;
  };
  RigResult rig = analyse_rig(input, options, progress);
  /* BFA - the analysis runs in its own frame (see #AnalysisFrame): everything below is world. */
  frame_result_to_world(rig, gathered.frame);
  if (stopped_by_user) {
    G.is_break = false;
    /* In the status bar, as the summary of a finished run: the reports of a cancelled operator are
     * shown nowhere, and after a stop from the redo panel the panel keeps the new values while
     * the previous rig is back, so the user needs to see that the run was stopped. */
    BKE_report(CTX_wm_reports(C), RPT_INFO, RPT_("Armature from Mesh cancelled"));
    WM_report_banner_show(CTX_wm_manager(C), CTX_wm_window(C));
    return cancel();
  }
  if (!rig.finished || rig.bones.is_empty()) {
    BKE_report(op->reports, RPT_ERROR, RPT_("No center line found in the active mesh"));
    return cancel();
  }
  /* BFA - models made of many objects (#7373): parts that share mesh data are stiff, they cannot
   * have weights of their own. */
  Vector<bool> shared_data(meshes.size(), false);
  for (const int i : meshes.index_range()) {
    shared_data[i] = parts_of_model && ID_REAL_USERS(static_cast<const ID *>(meshes[i]->data)) > 1;
  }
  /* The rigs with one bone per piece or block (they have `vertex_bone`) fit the parts already. */
  if (input.figure_of_parts && rig.vertex_bone.is_empty()) {
    Vector<ModelPart> parts;
    for (const int i : meshes.index_range()) {
      parts.append({world_vertices(*meshes[i]), shared_data[i]});
    }
    fit_bones_to_parts(rig.bones, parts);
  }
  make_bone_names_fit(rig.bones);
  RNA_boolean_set(op->ptr, "used_pieces", rig.method == "PIECES");
  RNA_boolean_set(op->ptr, "used_prop", rig.prop);
  RNA_boolean_set(op->ptr, "used_blocks", rig.method == "BLOCKS");
  bool lone_hand = false;
  for (const RecognizedHand &hand : rig.hands) {
    lone_hand |= hand.separate;
  }
  RNA_boolean_set(op->ptr, "lone_hand", lone_hand);
  /* "Group Small Parts" is offered for a mesh with more loose parts than an assembly may have. */
  {
    const Vector<int> shells = vertex_shells({gathered.positions, gathered.tris});
    Set<int> loose;
    for (const int shell : shells) {
      loose.add(shell);
    }
    RNA_boolean_set(op->ptr, "many_parts", loose.size() > MANY_LOOSE_PARTS);
  }

  /* BFA - pieces and presets (#7373): Weights Auto becomes the weights that fit how the rig was
   * built; the heavy-mesh rule then applies to an Automatic pick as it does to an explicit one. */
  std::string auto_pick_line;
  const WeightMode weight_mode = resolve_auto_weights(
      requested_weights, rig, options.shape == Shape::Blob, auto_pick_line);
  if (prop_chosen) {
    /* BFA - Prop (#7373): its parts are no "separate pieces in one object". */
    auto_pick_line.clear();
  }
  const bool heavy_smooth = weight_mode == WeightMode::Automatic && heavy_mesh;

  /* BFA - the weights of a Rigid body are made before the armature exists: bones that carry no
   * vertex are dissolved from the rig (see #dissolve_unused_bones), so the capsules, the merged
   * shells and the Rigid weights are prepared here, and the weights are written below. */
  Vector<WeightBone> capsules;
  Vector<int> deform_ids;
  auto refresh_capsules = [&]() {
    /* BFA - the root bone never deforms: the own weights see only the deform bones, and their
     * results are turned back into indices of the whole bone list. */
    const Vector<WeightBone> all_capsules = weight_bones(rig.bones);
    capsules.clear();
    deform_ids.clear();
    for (const int i : rig.bones.index_range()) {
      /* BFA - face extras (#7373): weighted last, by #apply_face_weights. */
      if (!rig.bones[i].no_deform && !rig.bones[i].face) {
        capsules.append(all_capsules[i]);
        deform_ids.append(i);
      }
    }
  };
  refresh_capsules();
  auto to_bones = [](VertexWeights w, const Span<int> bone_ids) {
    for (int4 &b : w.bone) {
      for (int k = 0; k < 4; k++) {
        b[k] = b[k] >= 0 ? bone_ids[b[k]] : -1;
      }
    }
    return w;
  };
  auto to_all_bones = [&](VertexWeights w) { return to_bones(std::move(w), deform_ids); };
  /* BFA - cleanup: Rigid weights follow the shells of the merged copy, so a seam split of the
   * original mesh does not send the two sides of a seam to different bones. Computed once, when
   * needed; a mesh the modifiers changed in vertex count has no map and uses its own shells. */
  Vector<int> analysis_shell;
  auto merged_vertex_shells = [&](const Object &ob, const int object_index) {
    const Mesh &mesh = *id_cast<const Mesh *>(ob.data);
    const int first = gathered.source_offsets[object_index];
    if (gathered.source_offsets[object_index + 1] - first != mesh.verts_num) {
      return original_vertex_shells(ob);
    }
    if (analysis_shell.is_empty()) {
      analysis_shell = vertex_shells({gathered.positions, gathered.tris});
    }
    Vector<int> out(mesh.verts_num);
    for (const int i : IndexRange(mesh.verts_num)) {
      out[i] = analysis_shell[gathered.source_to_analysis[first + i]];
    }
    return out;
  };
  Vector<VertexWeights> rigid_of_part(meshes.size());
  int dissolved_bones = 0;
  /* BFA - Blocks (#7373) has the bone of every vertex, and its bones are all used. */
  if (weight_mode == WeightMode::Rigid && rig.method != "PIECES" && rig.method != "BLOCKS" &&
      !capsules.is_empty())
  {
    Vector<bool> used(rig.bones.size(), false);
    for (const int part : meshes.index_range()) {
      rigid_of_part[part] = to_all_bones(rigid_weights(
          world_vertices(*meshes[part]), capsules, merged_vertex_shells(*meshes[part], part)));
      for (const int4 &b : rigid_of_part[part].bone) {
        if (b[0] >= 0) {
          used[b[0]] = true;
        }
      }
    }
    /* BFA - face extras (#7373): an eye bone whose eyeball is there holds it. The nose, brows and
     * eyes without a ball move nothing with Rigid weights and are dissolved. */
    for (const RecognizedHead &head : rig.heads) {
      for (const FaceFeature &feature : head.face) {
        for (const int i : rig.bones.index_range()) {
          used[i] = used[i] || (feature.eyeball > 0.0f && rig.bones[i].name == feature.name);
        }
      }
    }
    /* BFA - puppet jaws (#7373): the two jaws get their vertices after this. */
    for (const int i : mouth_bones(rig)) {
      used[i] = true;
    }
    const Vector<int> remap = dissolve_unused_bones(rig.bones, used);
    dissolved_bones = remap.size() - rig.bones.size();
    if (dissolved_bones > 0) {
      for (VertexWeights &weights : rigid_of_part) {
        for (int4 &b : weights.bone) {
          b[0] = b[0] >= 0 ? remap[b[0]] : -1;
        }
      }
      refresh_capsules();
    }
  }

  /* BFA - vertex groups named like a new bone (hardening, #7373). The root bone never gets a
   * group, so only the deform bones count. A group the tool made on an earlier run (the remembered
   * list) is a left-over and is cleaned below; that is no clash. A group of the user with such a
   * name cannot be given to the tool without wrecking it: the run is refused, with all the names
   * (the first few) and the way out. With Weights None the tool writes no weights, the groups stay
   * as they are and act as the weights of the bones of that name: that is said in a stage line. */
  Set<StringRef> deform_names;
  for (const BoneSpec &bone : rig.bones) {
    if (!bone.no_deform) {
      deform_names.add(bone.name);
    }
  }
  /* BFA - parts of one model: a part with such groups is not refused, it hangs on one bone below:
   * that needs no groups and leaves the user's as they are. */
  Set<const Object *> clashing;
  if (parts_of_model && weight_mode != WeightMode::None) {
    for (Object *ob : meshes) {
      Vector<std::string> own;
      read_group_list(*id_cast<const Mesh *>(ob->data), own);
      for (const bDeformGroup &dg : *BKE_object_defgroup_list(ob)) {
        if (deform_names.contains(dg.name) && !own.as_span().contains(dg.name)) {
          clashing.add(ob);
          break;
        }
      }
    }
  }
  constexpr int MAX_NAMED_CLASHES = 5;
  Vector<std::string> clash_names;
  int clash_total = 0;
  if (!clashing.contains(body)) {
    Vector<std::string> own;
    read_group_list(*id_cast<const Mesh *>(body->data), own);
    for (const bDeformGroup &dg_ref : *BKE_object_defgroup_list(body)) {
      const bDeformGroup *dg = &dg_ref;
      if (deform_names.contains(dg->name) &&
          std::find(own.begin(), own.end(), std::string(dg->name)) == own.end())
      {
        if (clash_names.size() < MAX_NAMED_CLASHES) {
          clash_names.append(dg->name);
        }
        clash_total++;
      }
    }
  }
  Vector<std::string> shadow_notes;
  if (clash_total > 0 && weight_mode == WeightMode::None) {
    char line[256];
    std::string names;
    for (const std::string &name : clash_names) {
      names += names.empty() ? name : ", " + name;
    }
    BLI_snprintf_utf8(line,
                      sizeof(line),
                      RPT_("Vertex groups of %s with the same names as the new bones act as their "
                           "weights: %s"),
                      body->id.name + 2,
                      names.c_str());
    shadow_notes.append(line);
    if (clash_total > int(clash_names.size())) {
      BLI_snprintf_utf8(line,
                        sizeof(line),
                        RPT_("More groups with the same names: %d"),
                        clash_total - int(clash_names.size()));
      shadow_notes.append(line);
    }
  }
  else if (clash_total > 0) {
    char text[384];
    std::string names;
    for (const std::string &name : clash_names) {
      names += names.empty() ? name : ", " + name;
    }
    if (clash_total > int(clash_names.size())) {
      BLI_snprintf_utf8(text,
                        sizeof(text),
                        RPT_("%s has vertex groups named like the new bones: %s. More groups: %d. "
                             "Rename or delete these groups, or set Weights to None. Nothing was "
                             "changed."),
                        body->id.name + 2,
                        names.c_str(),
                        clash_total - int(clash_names.size()));
    }
    else {
      BLI_snprintf_utf8(text,
                        sizeof(text),
                        RPT_("%s has vertex groups named like the new bones: %s. Rename or "
                             "delete these groups, or set Weights to None. Nothing was changed."),
                        body->id.name + 2,
                        names.c_str());
    }
    BKE_report(op->reports, RPT_ERROR, text);
    return cancel();
  }

  /* BFA - left-overs of an earlier run whose rig the user deleted by hand (groups, a dangling
   * modifier, the properties) are cleaned away now that the analysis has succeeded, so the run
   * goes on instead of asking for a Remove first. Objects whose rig still exists are skipped, so
   * there is no rig to delete here, and nothing moves in world space. */
  {
    Vector<Object *> no_rigs, old_lattices;
    Vector<Object *> leftovers = meshes;
    for (Object *ob : others) {
      if (ID_IS_EDITABLE(&ob->id) && !has_live_rig(*bmain, *ob)) {
        leftovers.append(ob);
      }
    }
    /* BFA - also what a deleted rig of Armature from Selection left (#7381). */
    int cleaned = ed::armature::from_selection::clean_leftovers(C, op->reports, leftovers);
    if (cleaned > 0) {
      depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
    }
    for (Object *ob : leftovers) {
      cleaned += clean_mesh(bmain, scene, depsgraph, op->reports, ob, no_rigs, true, old_lattices);
    }
    delete_unused_squash_lattices(bmain, scene, old_lattices);
    if (cleaned > 0) {
      char line[160];
      BLI_snprintf_utf8(line,
                        sizeof(line),
                        RPT_("Leftovers of an earlier rig were removed first (objects: %d)"),
                        cleaned);
      shadow_notes.append(line);
      DEG_relations_tag_update(bmain);
      depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
    }
  }

  /* BFA - parents (#7373): what the mesh had as parent, read before anything is changed. The rig
   * takes it. */
  /* BFA - parts of one model: the rig takes the parent above all of them, a part that is a child
   * of another part must not give the rig a parent that will be its child. */
  Object *topmost = body;
  for (Object *p = body->parent; p != nullptr && parts_of_model; p = p->parent) {
    if (meshes.contains(p) || (p->type == OB_MESH && others.contains(p))) {
      topmost = p;
    }
  }
  const ParentRecord old_parent = read_parent(depsgraph, scene, topmost);
  Vector<ParentRecord> part_parents;
  for (Object *ob : meshes) {
    part_parents.append(read_parent(depsgraph, scene, ob));
  }
  const bool rig_has_parent = old_parent.parent != nullptr;
  Lines follow_lines;
  Vector<Follower> followers = read_followers(
      *bmain, depsgraph, scene, meshes, topmost, others, follow_lines);
  /* Read before the run parents anything: a new parent changes what Local Space means. */
  const Set<const Object *> local_space = followers.is_empty() ?
                                              Set<const Object *>() :
                                              ed::armature::from_selection::local_space_objects(
                                                  *bmain);

  /* Armature object: its origin is the first bone's head; a symmetric rig has the origin ON the
   * plane and its local X is the plane's normal (X-Mirror works). */
  /* Past the analysis nothing looks for Esc anymore: the panel stops offering it. */
  panel.update(ANALYSE_SHARE, ProgressStage::Armature);
  float3 origin = rig.bones[0].head;
  /* BFA - the armature object is turned like the mesh (#analysis_axes: without the quarter turn of
   * an import), so the rig sits in the same axes and its local X is the mirror normal of a
   * symmetric mesh. When the plane is not the X of those axes (the world candidate of several
   * objects) the X is the normal and the Z stays as near to theirs as it can. */
  float3x3 armature_rotation = reference_rotation;
  if (rig.symmetric) {
    const float3 n = math::normalize(rig.plane_normal);
    origin -= n * (math::dot(n, origin) - rig.plane_d);
    float3 z = reference_rotation.z_axis() - n * math::dot(n, reference_rotation.z_axis());
    if (math::length_squared(z) < 1e-6f) {
      z = reference_rotation.y_axis() - n * math::dot(n, reference_rotation.y_axis());
    }
    z = math::normalize(z);
    armature_rotation.x_axis() = n;
    armature_rotation.y_axis() = math::cross(z, n);
    armature_rotation.z_axis() = z;
  }
  float4x4 object_to_world = float4x4(armature_rotation);
  object_to_world.location() = origin;
  BuildParams params;
  params.use_bone_colors = bone_colors;
  params.show_in_front = in_front;
  params.display_type = display_type;
  char armature_name[MAX_ID_NAME];
  /* BFA - models made of many objects (#7373): the name of the main part, whichever object was
   * clicked last. `body` is it already for parts of one model, not for a Prop of several. */
  const Object *named_after = prop_parts.is_empty() ? body :
                                                      &main_part(*depsgraph, body, prop_parts);
  BLI_snprintf(armature_name, sizeof(armature_name), "%s Rig", named_after->id.name + 2);
  Object *armature = build_armature_object(
      *bmain, *scene, *view_layer, armature_name, object_to_world, rig.bones, params);
  tag_rig(*id_cast<bArmature *>(armature->data));
  float4x4 armature_world = object_to_world;
  if (rig_has_parent) {
    armature_world = adopt_parent(*armature, object_to_world, old_parent);
  }
  BKE_collection_object_move(
      bmain, scene, collection_for_rig(bmain, scene, view_layer, body), nullptr, armature);

  /* BFA - face extras (#7373): the bone heat must not see the face bones, the weights of all other
   * bones are the ones of a rig without them. Blender's bone heat reads the flag of the armature.
   */
  auto set_face_deform = [&](const bool deform) {
    bArmature &arm = *id_cast<bArmature *>(armature->data);
    for (const BoneSpec &b : rig.bones) {
      Bone *bone = b.face ? BKE_armature_find_bone_name(&arm, b.name.c_str()) : nullptr;
      if (bone != nullptr) {
        SET_FLAG_FROM_TEST(bone->flag, !deform, BONE_NO_DEFORM);
        DEG_id_tag_update(&arm.id, ID_RECALC_SYNC_TO_EVAL);
      }
    }
  };
  set_face_deform(false);

  /* Weights. The depsgraph is evaluated once here: the rig's matrix must be in the object before
   * the weights read it (see #parent_without_evaluation). */
  depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
  const ProgressStage last_stage = weight_mode == WeightMode::None ? ProgressStage::Armature :
                                                                     ProgressStage::Weights;
  panel.update(ARMATURE_SHARE, last_stage);
  int fell_back = 0;
  bool heavy_used = false;
  /* The order in which the groups of this rig are made: the bones of the armature depth first. */
  Vector<int> group_order;
  {
    Vector<std::string> names;
    for (const Bone &root_ref : id_cast<const bArmature *>(armature->data)->bonebase) {
      collect_bone_names(&root_ref, names);
    }
    Map<StringRef, int> index_of;
    for (const int b : rig.bones.index_range()) {
      index_of.add(rig.bones[b].name, b);
    }
    for (const std::string &name : names) {
      if (const int *b = index_of.lookup_ptr(name)) {
        group_order.append(*b);
      }
    }
  }
  Vector<std::string> modifier_notes;
  bool after_mirror = false;
  if (weight_mode != WeightMode::None) {
    after_mirror = check_modifiers(*body, rig, modifier_notes);
  }
  /* BFA - the weights live on the mesh data: other objects that use it get the groups but no
   * modifier, said in a line. An animated object keeps its animation (it is not moved or baked):
   * the rig takes its parent slot and was built at the current frame. */
  Vector<std::string> data_notes;
  {
    /* Objects are counted, not the users of the data: a fake user is no object. */
    int object_users = 0;
    for (const Object &other : bmain->objects) {
      object_users += other.data == body->data;
    }
    char line[256];
    if (object_users > 1 && weight_mode != WeightMode::None) {
      BLI_snprintf_utf8(line,
                        sizeof(line),
                        RPT_("%s shares its mesh data with other objects. They get the vertex "
                             "groups but no armature"),
                        body->id.name + 2);
      data_notes.append(line);
    }
    if (body->adt != nullptr &&
        (body->adt->action != nullptr || !BLI_listbase_is_empty(&body->adt->drivers)))
    {
      BLI_snprintf_utf8(line,
                        sizeof(line),
                        RPT_("%s has animation. The rig was built for the current frame, the mesh "
                             "keeps its animation and follows the rig"),
                        body->id.name + 2);
      data_notes.append(line);
    }
  }
  /* The objects whose pieces got the weight of their own bone directly (see the self-check). */
  Vector<bool> direct_pieces(meshes.size(), false);
  /* What Remove needs when the rig is gone (see the block "Left-overs"): the name of the modifier
   * and, with weights, the groups the tool made. Every group named like a deform bone is the
   * tool's: an object with such a group of the user was refused or skipped above. */
  auto remember = [&](Object *mesh_ob, const bool with_groups) {
    IDProperty *props = IDP_EnsureProperties(&mesh_ob->id);
    for (const ModifierData &md_ref : mesh_ob->modifiers) {
      const ModifierData *md = &md_ref;
      if (md->type == eModifierType_Armature &&
          reinterpret_cast<const ArmatureModifierData *>(md)->object == armature)
      {
        set_property(props, bke::idprop::create(PROP_MODIFIER, md->name));
        break;
      }
    }
    /* The list is written even when empty (Weights None): a rig of this version never falls back
     * to deleting groups by the names of its bones. */
    Vector<std::string> made;
    if (with_groups) {
      for (const bDeformGroup &dg_ref : *BKE_object_defgroup_list(mesh_ob)) {
        if (deform_names.contains(dg_ref.name)) {
          made.append(dg_ref.name);
        }
      }
    }
    write_group_list(*id_cast<Mesh *>(mesh_ob->data), made);
  };
  /* BFA - parts of one model: the bone heat of all of them at once, so that where two parts meet
   * they get the same weights. Solved when the first part asks for it. */
  std::optional<std::optional<VertexWeights>> parts_heat;
  /* For every vertex of a part the vertex of the analysis: the one it was merged into, or the
   * nearest one when a modifier made another vertex count. */
  auto analysis_vertices = [&](const Object &ob, const int index) {
    const Mesh &mesh = *id_cast<const Mesh *>(ob.data);
    const int first = gathered.source_offsets[index];
    Array<int> out(mesh.verts_num);
    if (gathered.source_offsets[index + 1] - first == mesh.verts_num) {
      for (const int i : out.index_range()) {
        out[i] = gathered.source_to_analysis[first + i];
      }
    }
    else {
      const KDTree<float3> tree(gathered.positions.as_span());
      const Array<float3> world = world_vertices(ob);
      for (const int i : out.index_range()) {
        out[i] = tree.find_nearest(gathered.frame.point_to_frame(world[i]));
      }
    }
    return out;
  };
  /* The rigged meshes. */
  auto bind_body = [&](Object *body, const int object_index) {
    const ParentRecord &old_parent = part_parents[object_index];
    const bool after_mirror_part = object_index == 0 || weight_mode == WeightMode::None ?
                                       after_mirror :
                                       check_modifiers(*body, rig, modifier_notes);
    write_parent_props(*body, old_parent);
    if (object_index > 0) {
      /* A part belongs to the main one: Remove finds it also when the rig was deleted. */
      set_property(IDP_EnsureProperties(&body->id),
                   bke::idprop::create(PROP_FOLLOWS, &meshes[0]->id));
    }
    if (body == active_at_start) {
      set_property(IDP_EnsureProperties(&body->id), bke::idprop::create(PROP_ACTIVE, 1));
    }
    if (weight_mode == WeightMode::None) {
      parent_without_evaluation(op, bmain, scene, body, armature, armature_world, old_parent);
      put_armature_modifier_first(op, body, armature);
      remember(body, false);
      return;
    }
    const Mesh &mesh = *id_cast<const Mesh *>(body->data);
    bool done = false;
    /* BFA - Blocks (#7373): Rigid gives every vertex the bone of its block; Automatic is the
     * bone heat like for every other shape. */
    /* BFA - Prop (#7373): every bone moves its part stiffly, with every weight method. */
    if (prop_chosen ||
        (rig.method == "PIECES" &&
         (weight_mode == WeightMode::Automatic || weight_mode == WeightMode::Rigid)) ||
        (rig.method == "BLOCKS" && weight_mode == WeightMode::Rigid))
    {
      /* An assembly of parts: every part follows its own bone with weight 1. When the original
       * mesh has another vertex count than the evaluated one (a modifier that changes it), the
       * mesh falls back to rigid weights by the nearest bone. */
      parent_without_evaluation(op, bmain, scene, body, armature, armature_world, old_parent);
      /* BFA - cleanup: the bone list belongs to the merged analysis copy; every original vertex
       * takes the bone of the vertex it was merged into. */
      const int first = gathered.source_offsets[object_index];
      const int n_eval = gathered.source_offsets[object_index + 1] - first;
      VertexWeights w;
      if (n_eval == mesh.verts_num && !rig.vertex_bone.is_empty()) {
        direct_pieces[object_index] = true;
        w.bone = Array<int4>(mesh.verts_num, int4(-1));
        w.weight = Array<float4>(mesh.verts_num, float4(0.0f));
        /* BFA - a part that Max Bones took away hands its vertices to its parent; when that is
         * the root (it does not deform, it has no vertex group) they would stay without weights
         * (found by the review 7 fuzz run: 112 vertices of a creature at Max Bones 8). Such
         * vertices take the nearest deform bone. */
        Vector<int> orphans;
        for (const int i : IndexRange(mesh.verts_num)) {
          const int b = rig.vertex_bone[gathered.source_to_analysis[first + i]];
          w.bone[i][0] = b;
          w.weight[i][0] = 1.0f;
          if ((b < 0 || rig.bones[b].no_deform) && !capsules.is_empty()) {
            orphans.append(i);
          }
        }
        if (!orphans.is_empty()) {
          const Array<float3> world = world_vertices(*body);
          Array<float3> points(orphans.size());
          for (const int k : orphans.index_range()) {
            points[k] = world[orphans[k]];
          }
          const Array<int> nearest = nearest_bones(points, capsules);
          for (const int k : orphans.index_range()) {
            w.bone[orphans[k]][0] = deform_ids[nearest[k]];
          }
        }
      }
      else if (rig.method == "BLOCKS" && !rig.vertex_bone.is_empty()) {
        /* BFA - Blocks (#7373): a modifier made another vertex count (half a figure and a Mirror
         * modifier, a Bevel). Every original vertex takes the bone of the evaluated vertex nearest
         * to it; the nearest bone alone gave the chin to the chest. */
        const KDTree<float3> tree(gathered.positions.as_span().take_front(rig.vertex_bone.size()));
        const Array<float3> world = world_vertices(*body);
        w.bone = Array<int4>(world.size(), int4(-1));
        w.weight = Array<float4>(world.size(), float4(0.0f));
        for (const int i : world.index_range()) {
          const int v = tree.find_nearest(gathered.frame.point_to_frame(world[i]));
          int b = rig.vertex_bone[v];
          if ((b < 0 || rig.bones[b].no_deform) && !capsules.is_empty()) {
            b = deform_ids[nearest_bones(world.as_span().slice(i, 1), capsules)[0]];
          }
          w.bone[i][0] = b;
          w.weight[i][0] = 1.0f;
        }
      }
      else {
        w = to_all_bones(
            rigid_weights(world_vertices(*body), capsules, original_vertex_shells(*body)));
      }
      write_weights(*body, rig.bones, w, after_mirror_part, group_order);
      done = true;
    }
    else if (heavy_smooth) {
      /* Smooth weights below (the fallback path of failed automatic weights). */
      heavy_used = true;
    }
    else if (weight_mode == WeightMode::Automatic && parts_of_model) {
      if (!parts_heat) {
        parts_heat = heat_weights_of_parts(gathered, rig);
        if (!*parts_heat && shared_data.contains(true)) {
          /* The stiff parts take one bone and no weights: without them the solver has less that
           * can fail. It weights the skin of the realistic figure, which else was Smooth. */
          parts_heat = heat_weights_of_parts(gathered, rig, shared_data);
        }
      }
      if (*parts_heat) {
        const VertexWeights &heat = **parts_heat;
        const Array<int> vertex = analysis_vertices(*body, object_index);
        VertexWeights w;
        w.bone = Array<int4>(vertex.size(), int4(-1));
        w.weight = Array<float4>(vertex.size(), float4(0.0f));
        for (const int i : vertex.index_range()) {
          w.bone[i] = heat.bone[vertex[i]];
          w.weight[i] = heat.weight[vertex[i]];
        }
        parent_without_evaluation(op, bmain, scene, body, armature, armature_world, old_parent);
        write_weights(*body, rig.bones, w, after_mirror_part, group_order);
        done = true;
      }
      else {
        fell_back++;
      }
    }
    else if (weight_mode == WeightMode::Automatic) {
      /* BFA - a mesh the merge changed gets the heat of its merged copy first (see
       * #merged_heat_weights); when that fails Blender's own call runs as before. */
      const bool has_map = gathered.source_offsets[1] - gathered.source_offsets[0] ==
                           mesh.verts_num;
      /* Without parts the one mesh is object 0 of the analysis. */
      const int merged_num = gathered.object_offsets[1] - gathered.object_offsets[0];
      auto solve_heat = [&](const float heat_scale, ReportList *reports) {
        if (has_map && merged_num < mesh.verts_num) {
          parent_with_empty_groups(C, op, scene, body, armature, armature_world, old_parent);
          if (body->parent == armature &&
              merged_heat_weights(*body, *armature, gathered, 0, rig, heat_scale))
          {
            return true;
          }
          undo_parenting(bmain, scene, body, armature, rig.bones, old_parent);
        }
        parent_to_armature(C,
                           op,
                           scene,
                           body,
                           armature,
                           armature_world,
                           old_parent,
                           ed::object::PAR_ARMATURE_AUTO,
                           reports,
                           heat_scale);
        if (body->parent == armature && all_vertices_weighted(*body, rig.bones)) {
          return true;
        }
        undo_parenting(bmain, scene, body, armature, rig.bones, old_parent);
        return false;
      };
      /* Only the last try may report its failure. */
      const float small_scale = heat_scale_of_small_mesh(*body);
      done = solve_heat(1.0f, small_scale == 1.0f ? op->reports : nullptr) ||
             (small_scale != 1.0f && solve_heat(small_scale, op->reports));
      if (done) {
        normalize_bone_weights(*body, rig.bones);
      }
      else {
        fell_back++;
      }
    }
    const bool heat_done = done;
    if (!done) {
      parent_without_evaluation(op, bmain, scene, body, armature, armature_world, old_parent);
      if (weight_mode == WeightMode::Rigid) {
        /* BFA - pieces and presets (#7373): a body's Rigid weights were made before the armature
         * (see #dissolve_unused_bones). */
        write_weights(*body,
                      rig.bones,
                      !rigid_of_part[object_index].bone.is_empty() ?
                          std::move(rigid_of_part[object_index]) :
                          to_all_bones(rigid_weights(world_vertices(*body),
                                                     capsules,
                                                     merged_vertex_shells(*body, object_index))),
                      after_mirror_part,
                      group_order);
      }
      else {
        /* BFA - heads round 2 (#7373): a jaw that is split off below gets no weights here. It
         * shares no joint with the head, so its region would end in a hard edge: a torn neck when
         * the head turns. */
        Set<int> split_jaws = rig.method != "PIECES" ? jaws_to_split(rig) : Set<int>();
        /* BFA - puppet jaws (#7373): filled by #apply_mouth_weights. */
        for (const int i : mouth_bones(rig)) {
          split_jaws.add(i);
        }
        Vector<WeightBone> smooth_capsules;
        Vector<int> smooth_ids;
        for (const int k : capsules.index_range()) {
          if (!split_jaws.contains(deform_ids[k])) {
            smooth_capsules.append(capsules[k]);
            smooth_capsules.last().digit = is_digit_bone(rig.bones[deform_ids[k]].name);
            smooth_ids.append(deform_ids[k]);
          }
        }
        write_weights(
            *body,
            rig.bones,
            to_bones(smooth_weights(world_vertices(*body), smooth_capsules, 1.2f), smooth_ids),
            after_mirror_part,
            group_order,
            split_jaws);
      }
    }
    /* BFA - heads round 2 (#7373): the jaw moves the lower face only. Rigid weights give every
     * vertex one bone, nothing to split. `done` here means the bone heat succeeded. */
    if (weight_mode != WeightMode::Rigid && rig.method != "PIECES") {
      split_jaw_weights(*body, rig, weight_mode == WeightMode::Automatic && heat_done);
    }
    /* BFA - puppet jaws (#7373): an open mouth is cut at the mouth line, with any weights. */
    apply_mouth_weights(*body, rig, weight_mode == WeightMode::Rigid);
    /* BFA - face extras (#7373): after every other weight. Separate pieces and Blocks have no
     * face bones. */
    if (rig.method != "PIECES") {
      apply_face_weights(
          *body, rig, merged_vertex_shells(*body, object_index), weight_mode != WeightMode::Rigid);
    }
    remove_unused_bone_groups(*body, rig.bones, after_mirror_part);
    put_armature_modifier_first(op, body, armature, after_mirror_part);
    remember(body, true);
  };
  /* BFA - a part that shares its mesh data with another object cannot have weights of its own, one
   * with groups named like the bones must not get any: they hang on one bone, after the others are
   * bound. */
  Vector<int> stiff_parts;
  Vector<Object *> bound_parts;
  for (const int index : meshes.index_range()) {
    Object *ob = meshes[index];
    if (shared_data[index] || clashing.contains(ob)) {
      stiff_parts.append(index);
    }
    else {
      bind_body(ob, index);
      bound_parts.append(ob);
    }
  }
  set_face_deform(true);
  /* The rest are the clothes and props. Bone heat ended the busy cursor, this brings it back. */
  panel.update(BODY_SHARE, last_stage);

  /* BFA - "Selected Objects": decide about all of them first, then bind. */
  const FollowMode follow_mode = FollowMode(RNA_enum_get(op->ptr, "selected_objects"));
  Vector<const Object *> clothes_objects, prop_objects;
  /* BFA - Apply Transforms (#7373): everything an Armature modifier deforms, the body first. */
  Vector<Object *> deformed = bound_parts;
  int constrained = 0, animated = 0;
  for (Object *ob : meshes.as_span().drop_front(1)) {
    animated += ed::armature::from_selection::is_animated(*ob);
  }
  Map<const Object *, int> stiff_bones;
  if (!stiff_parts.is_empty()) {
    depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
    for (const int index : stiff_parts) {
      Object &ob = *meshes[index];
      /* The bone most of its vertices are nearest to. */
      Vector<int> votes(rig.bones.size(), 0);
      if (rig.vertex_bone.is_empty()) {
        for (const int k : nearest_bones(world_vertices(ob), capsules)) {
          votes[deform_ids[k]]++;
        }
      }
      else {
        for (const int v : analysis_vertices(ob, index)) {
          if (rig.vertex_bone[v] >= 0 && !rig.bones[rig.vertex_bone[v]].no_deform) {
            votes[rig.vertex_bone[v]]++;
          }
        }
      }
      const int bone = most_voted_bone(
          rig.bones, votes, deform_ids.is_empty() ? 0 : deform_ids[0]);
      stiff_bones.add(&ob, rig.bones[bone].face ? rig.bones[bone].parent : bone);
      write_parent_props(ob, part_parents[index]);
      if (&ob != body) {
        set_property(IDP_EnsureProperties(&ob.id), bke::idprop::create(PROP_FOLLOWS, &body->id));
      }
      if (&ob == active_at_start) {
        set_property(IDP_EnsureProperties(&ob.id), bke::idprop::create(PROP_ACTIVE, 1));
      }
      parent_to_bone(bmain,
                     depsgraph,
                     scene,
                     ob,
                     *armature,
                     rig.bones[bone].name.c_str(),
                     part_parents[index]);
      DEG_id_tag_update(&ob.id, ID_RECALC_TRANSFORM | ID_RECALC_SYNC_TO_EVAL);
    }
  }
  if (!followers.is_empty()) {
    depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
    const std::unique_ptr<FollowBody> follow = follow_body(
        depsgraph, meshes, stiff_bones, rig.bones, capsules, deform_ids);
    for (Follower &follower : followers) {
      /* BFA - Prop (#7373): a part of the thing is stiff and never left alone, it has its bone. */
      if (!prop_parts.contains(follower.ob)) {
        classify_follower(depsgraph, *follow, follow_mode, follower, follow_lines);
        if (parts_of_model && follower.left_alone != nullptr) {
          /* Not the advice to choose Props: that would take the parts apart. */
          follower.left_alone = RPT_("Not bound: %s - it does not belong to the model");
        }
      }
    }
    /* Mesh props and what hangs on them. */
    Set<const Object *> riding;
    for (Follower &follower : followers) {
      Object &ob = *follower.ob;
      /* A prop hung on a mesh prop stays there and rides with it.
       * BFA - Prop (#7373): not a part of the thing, it has a bone of its own. */
      const int part = int(prop_parts.first_index_of_try(&ob));
      if (!follower.clothes && part < 0 && follower.old.parent != nullptr &&
          riding.contains(follower.old.parent))
      {
        riding.add(&ob);
        prop_objects.append(&ob);
        continue;
      }
      if (follower.left_alone != nullptr) {
        warn_object(follow_lines, follower.left_alone, ob);
        continue;
      }
      /* Local Space of an object is relative to its parent object. A bone parent changes that, an
       * object parent (clothes) only when there was no parent before. */
      if ((!follower.clothes || follower.old.parent == nullptr) && local_space.contains(&ob)) {
        warn_object(
            follow_lines, RPT_("Not bound: %s - a constraint or driver uses its Local Space"), ob);
        continue;
      }
      if (follower.clothes) {
        Vector<std::string> own;
        read_group_list(*id_cast<const Mesh *>(ob.data), own);
        bool clash = false;
        for (const bDeformGroup &dg : *BKE_object_defgroup_list(&ob)) {
          clash |= deform_names.contains(dg.name) &&
                   std::find(own.begin(), own.end(), std::string(dg.name)) == own.end();
        }
        if (clash && weight_mode != WeightMode::None) {
          warn_object(
              follow_lines, RPT_("Not bound: %s - it has vertex groups named like the bones"), ob);
          continue;
        }
      }
      for (const bConstraint &con : ob.constraints) {
        if ((con.flag & CONSTRAINT_OFF) == 0) {
          constrained++;
          break;
        }
      }
      animated += ed::armature::from_selection::is_animated(ob);
      write_parent_props(ob, follower.old);
      set_property(IDP_EnsureProperties(&ob.id), bke::idprop::create(PROP_FOLLOWS, &body->id));
      /* BFA - face extras (#7373): eyeballs that are an object of their own follow their eye
       * bones, whatever the object was taken for: one eye by a bone parent, two in one object by
       * weights (not with Weights None or shared mesh data, then it stays on the head). */
      std::string eye_bone;
      const int eyes = ob.type == OB_MESH ? eyes_holding(rig, world_vertices(ob), eye_bone) : 0;
      if (eyes == 1) {
        follower.clothes = false;
      }
      else if (eyes > 1) {
        const Mesh &eye_mesh = *id_cast<const Mesh *>(ob.data);
        follower.clothes = weight_mode != WeightMode::None && ID_IS_EDITABLE(&eye_mesh.id) &&
                           !ID_IS_OVERRIDE_LIBRARY(&eye_mesh.id) &&
                           ID_REAL_USERS(&eye_mesh.id) == 1;
      }
      const int head_carrier = follow_mode == FollowMode::Clothes ?
                                   -1 :
                                   bone_under_head(rig, meshes, ob);
      follower.clothes = follower.clothes && head_carrier < 0;
      /* BFA - puppet jaws (#7373): teeth, a tongue or gums in the mouth follow their jaw, as a
       * whole. Upper and lower teeth in one object follow by weights. */
      VertexWeights mouth_weights;
      int mouth_bone = -1;
      if (follow_mode != FollowMode::Clothes && eyes == 0 && ob.type == OB_MESH) {
        const Mesh &part = *id_cast<const Mesh *>(ob.data);
        const Array<float3> points = world_vertices(ob);
        /* The edges of the mesh as it is, a modifier that adds vertices has none for them. */
        if (points.size() == part.verts_num) {
          mouth_bone = mouth_bone_holding(
              rig, ob.id.name + 2, points, part.edges(), !follower.clothes, mouth_weights);
        }
      }
      if (mouth_bone == MOUTH_BOTH) {
        const Mesh &part = *id_cast<const Mesh *>(ob.data);
        if (weight_mode == WeightMode::None || !ID_IS_EDITABLE(&part.id) ||
            ID_IS_OVERRIDE_LIBRARY(&part.id) || ID_REAL_USERS(&part.id) > 1)
        {
          /* No weights of its own: it stays on the skull as before. */
          mouth_bone = -1;
        }
        else {
          follower.clothes = true;
        }
      }
      else if (mouth_bone >= 0) {
        follower.clothes = false;
      }
      if (follower.clothes) {
        const bool weighted = weight_mode != WeightMode::None;
        const bool mirrored_weights = weighted && check_modifiers(ob, rig, modifier_notes);
        FollowShape original;
        original.points = Vector<float3>(world_vertices(ob).as_span());
        parent_without_evaluation(op, bmain, scene, &ob, armature, armature_world, follower.old);
        if (weighted) {
          const Mesh &mesh = *id_cast<const Mesh *>(ob.data);
          const bool mirrored = math::determinant(float3x3(ob.object_to_world())) < 0.0f;
          const Span<int> corner_verts = mesh.corner_verts();
          for (const int3 &tri : mesh.corner_tris()) {
            const int a = corner_verts[tri.x], b = corner_verts[tri.y], c = corner_verts[tri.z];
            original.tris.append(mirrored ? int3(a, c, b) : int3(a, b, c));
          }
          write_weights(ob,
                        rig.bones,
                        mouth_bone == MOUTH_BOTH ?
                            std::move(mouth_weights) :
                            follow->clothes_weights(
                                original, mesh.edges(), weight_mode == WeightMode::Rigid),
                        mirrored_weights,
                        group_order);
          /* BFA - face extras (#7373): two eyeballs in one object, each follows its own. */
          apply_face_weights(ob, rig, original_vertex_shells(ob), false);
          remove_unused_bone_groups(ob, rig.bones, mirrored_weights);
        }
        put_armature_modifier_first(op, &ob, armature, mirrored_weights);
        remember(&ob, weighted);
        clothes_objects.append(&ob);
        deformed.append(&ob);
      }
      else {
        const float3 location = DEG_get_evaluated(depsgraph, &ob)->object_to_world().location();
        int bone = follow->prop_bone(follower.shape, location);
        for (const int i : rig.bones.index_range()) {
          bone = eyes == 1 && rig.bones[i].name == eye_bone ? i : bone;
        }
        bone = head_carrier >= 0 ? head_carrier : bone;
        bone = mouth_bone >= 0 ? mouth_bone : bone;
        bone = part >= 0 ? rig.other_bones[part] : bone;
        parent_to_bone(
            bmain, depsgraph, scene, ob, *armature, rig.bones[bone].name.c_str(), follower.old);
        if (ob.type == OB_MESH) {
          riding.add(&ob);
        }
        prop_objects.append(&ob);
      }
      DEG_id_tag_update(&ob.id, ID_RECALC_TRANSFORM | ID_RECALC_SYNC_TO_EVAL);
    }
  }
  /* BFA - self-check (hardening): a bone of separate pieces whose piece has vertices must carry a
   * weight. Not "done" when it does not. */
  const int missing_weights = piece_bones_without_weights(meshes, rig, gathered, direct_pieces);
  panel.update(1.0f, last_stage);

  /* BFA - Apply Transforms (#7373): after everything is built and weighted, so the rig does not
   * depend on the option. */
  Vector<std::string> apply_notes;
  if (apply) {
    DEG_relations_tag_update(bmain);
    ApplyRig apply_rig;
    apply_rig.armature = armature;
    apply_rig.symmetric = rig.symmetric;
    apply_rig.plane_normal = rig.plane_normal;
    apply_notes = apply_transforms(
        C, apply_rig, deformed, {MESH_PARENT_KEYS, ed::armature::from_selection::PARENT_KEYS});
  }

  /* BFA - Squash and Stretch (#7373): last, so that the box holds everything as it ends up and
   * Apply Transforms does not have to see it. */
  int squash_bones = 0;
  Vector<std::string> squash_notes;
  if (rig.prop && RNA_boolean_get(op->ptr, "squash_and_stretch")) {
    Vector<Object *> moved = deformed;
    for (const Object *ob : prop_objects) {
      moved.append_non_duplicates(const_cast<Object *>(ob));
    }
    SquashRig squash;
    squash.armature = armature;
    squash.anchor = common_bone(rig.bones);
    squash.objects = moved;
    squash.axes = reference_rotation;
    squash.bone_colors = bone_colors;
    squash_bones = add_squash_stretch(C, op->reports, squash, squash_notes);
    /* An object that rides on a prop keeps its own parent, so nothing but its Lattice modifier is
     * the rig's. This link to the body is how Remove finds it. */
    for (Object *ob : moved) {
      if (has_squash_modifier(*ob) && !has_run_marker(*ob)) {
        set_property(IDP_EnsureProperties(&ob->id), bke::idprop::create(PROP_FOLLOWS, &body->id));
      }
    }
  }

  /* Selection: the armature alone, active. */
  BKE_view_layer_synced_ensure(*bmain, scene, view_layer);
  Vector<Object *> deselect = others;
  deselect.extend(meshes);
  /* BFA - Squash and Stretch (#7373): a new object is selected. */
  for (Object &ob : bmain->objects) {
    if (ob.parent == armature && is_squash_lattice(ob)) {
      deselect.append(&ob);
    }
  }
  for (Object *ob : deselect) {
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
  /* BFA - the summary goes to the window manager's report list (status bar) and not to the
   * operator's: the window manager logs every finished operator's reports to the console, which
   * flooded it with one line per redo panel change. The banner shows it in the status bar. */
  /* BFA - status messages follow the rigging stages (maintainer feedback, #7373). Review 7 had
   * packed everything into one line of up to 118 characters; now the Info editor tells what was
   * built and why in the order the tool works, one plain sentence per stage that has something to
   * say: what was read (cleanup), how the shape was understood (method, symmetry), what was
   * recognized, the bones, the weights, notes about options that did nothing. The LAST report is
   * the one that stays in the status bar: short, done, bones and seconds, and, as a warning (it is
   * colored), the one thing that needs a look. Every sentence is translated as a whole. */
  const std::string built_as = summary_method_text(rig);
  const std::string symmetry = summary_symmetry_text(rig);
  const Vector<std::string> cleanup_notes = summary_cleanup_text(gathered.cleanup, rig);
  const Vector<std::string> parts_notes = summary_parts_text(rig);
  const Vector<std::string> option_notes = summary_option_text(op->ptr, rig);

  /* The weights stage: what really ran. A failed Automatic run says so (it was a warning of the
   * operator that the redo panel never showed). */
  std::string weights_line;
  char text[192];
  if (heavy_used) {
    weights_line = RPT_("Weights: Smooth - the mesh is heavy");
  }
  else if (fell_back > 0) {
    BLI_snprintf_utf8(text,
                      sizeof(text),
                      RPT_("Weights: Smooth - automatic weights failed (objects: %d)"),
                      fell_back);
    weights_line = text;
  }
  else if (weight_mode == WeightMode::None) {
    weights_line = RPT_("Weights: None - the mesh is not weighted to the bones yet");
  }
  else if (prop_chosen) {
    weights_line = RPT_("Weights: Rigid - every vertex follows one bone");
  }
  else if (rig.method == "PIECES" &&
           (weight_mode == WeightMode::Automatic || weight_mode == WeightMode::Rigid))
  {
    weights_line = RPT_("Weights: one bone per piece - the rig is separate pieces");
  }
  else if (rig.method == "BLOCKS" && weight_mode == WeightMode::Rigid) {
    weights_line = RPT_("Weights: Rigid - every block follows its own bones");
  }
  else if (weight_mode == WeightMode::Automatic) {
    weights_line = RPT_("Weights: Automatic - the mesh follows the bones smoothly");
  }
  else if (weight_mode == WeightMode::Rigid) {
    weights_line = RPT_("Weights: Rigid - every vertex follows one bone");
  }
  else {
    weights_line = RPT_("Weights: Smooth - set from the distance to the bones");
  }
  char bones_line[192];
  BLI_snprintf_utf8(bones_line,
                    sizeof(bones_line),
                    RPT_("Bones: %d. The root bone is a handle and deforms nothing"),
                    int(rig.bones.size()) + squash_bones);

  ReportList *reports = CTX_wm_reports(C);
  Vector<std::pair<eReportType, std::string>> stage_lines;
  auto add_lines = [&](Span<std::string> lines) {
    for (const std::string &line : lines) {
      stage_lines.append({RPT_INFO, line});
    }
  };
  add_lines(cleanup_notes);
  add_lines(shadow_notes);
  add_lines({built_as});
  if (!symmetry.empty()) {
    add_lines({symmetry});
  }
  add_lines(parts_notes);
  add_lines({bones_line});
  /* BFA - leftovers (#7373): one line for the weights. The pick of Weights Auto says why; when the
   * weights then fell back, what really ran replaces it. */
  const bool auto_said_it = !auto_pick_line.empty() && !heavy_used && fell_back == 0;
  add_lines({auto_said_it ? auto_pick_line : weights_line});
  if (dissolved_bones > 0) {
    char dissolved_line[160];
    BLI_snprintf_utf8(dissolved_line,
                      sizeof(dissolved_line),
                      RPT_("Bones: %d left out - without a vertex to move"),
                      dissolved_bones);
    add_lines({dissolved_line});
  }
  add_lines(modifier_notes);
  add_lines(data_notes);
  add_lines(apply_notes);
  add_lines(squash_notes);
  if (parts_of_model) {
    char line[192];
    BLI_snprintf_utf8(line,
                      sizeof(line),
                      RPT_("Selected Objects: Parts - %d meshes analyzed as one model"),
                      int(meshes.size()));
    add_lines({line});
    Vector<const Object *> shared, clash;
    for (const int index : stiff_parts) {
      (clashing.contains(meshes[index]) ? clash : shared).append(meshes[index]);
    }
    Lines groups;
    add_group_line(groups,
                   RPT_("Parts with one bone each: %s - shared mesh data cannot hold weights of "
                        "its own"),
                   shared);
    add_group_line(groups,
                   RPT_("Parts with one bone each: %s - their vertex groups named like the bones "
                        "are kept"),
                   clash);
    stage_lines.extend(groups.lines);
  }
  /* BFA - "Selected Objects": what was decided about them and why, then the ones left alone. */
  if (!clothes_objects.is_empty() || !prop_objects.is_empty()) {
    const char *format =
        follow_mode == FollowMode::Clothes ?
            RPT_("Selected Objects: clothes: %d, props: %d - Clothes was chosen") :
        follow_mode == FollowMode::Props ?
            RPT_("Selected Objects: clothes: %d, props: %d - Props was chosen") :
            RPT_("Selected Objects: clothes: %d, props: %d - by how they sit on the body");
    char line[192];
    BLI_snprintf_utf8(
        line, sizeof(line), format, int(clothes_objects.size()), int(prop_objects.size()));
    add_lines({line});
    Lines groups;
    add_group_line(groups, RPT_("Clothes: %s - they bend with the body"), clothes_objects);
    add_group_line(groups, RPT_("Props: %s - each one follows one bone"), prop_objects);
    using ed::armature::from_selection::format_count;
    if (constrained > 0) {
      groups.info(format_count(RPT_("Constraints: still apply on top of the bones (objects: %d)"),
                               constrained)
                      .c_str());
    }
    if (animated > 0) {
      groups.info(format_count(RPT_("Animation: stays on the objects and can move them off the "
                                    "bones (objects: %d)"),
                               animated)
                      .c_str());
    }
    stage_lines.extend(groups.lines);
  }
  /* Also when nothing was bound. */
  ed::armature::from_selection::warn_rest(follow_lines);
  stage_lines.extend(follow_lines.lines);
  /* The dialog of the invoke asks about this; scripts and the redo panel get this line.
   * BFA - Prop (#7373): not about the parts, they are rigged with the active mesh. Parts of one
   * model are chosen by their shapes, which one is active does not matter. */
  Vector<Object *> not_rigged;
  for (Object *ob : others) {
    if (!prop_parts.contains(ob) && !parts_of_model) {
      not_rigged.append(ob);
    }
  }
  if (const Object *larger = larger_selected_mesh(depsgraph, *body, not_rigged)) {
    char line[256];
    BLI_snprintf_utf8(line,
                      sizeof(line),
                      RPT_("Selected Objects: %s is larger than the active mesh %s - the active "
                           "mesh is rigged"),
                      ed::armature::from_selection::short_name(*larger).c_str(),
                      ed::armature::from_selection::short_name(*body).c_str());
    stage_lines.append({RPT_WARNING, line});
  }
  if (missing_weights > 0) {
    char missing_line[192];
    BLI_snprintf_utf8(missing_line,
                      sizeof(missing_line),
                      RPT_("Some bones have no weights although their parts have vertices (bones: "
                           "%d). This is a bug, please report it"),
                      missing_weights);
    stage_lines.append({RPT_WARNING, missing_line});
  }
  /* BFA - Blender's own notes of the weights stage (the bone heat solver's "failed to find a
   * solution for one or more bones") are in the operator's list, which the window manager appends
   * AFTER the operator returns: in a real window they came after the conclusive line and took its
   * place in the status bar (review 10, the adventurer). They join the weights stage here, with
   * their own type, and the operator's list is emptied. */
  if (op->reports) {
    for (const Report &report : op->reports->list) {
      stage_lines.append({eReportType(report.type), report.message});
    }
    BKE_reports_clear(op->reports);
  }
  add_lines(option_notes);
  /* A redo sends only the stage lines that changed (see #last_stage_lines). */
  const bool redo = (op->flag & OP_IS_REPEAT) != 0;
  std::vector<std::string> &last = last_stage_lines();
  std::vector<std::string> sent;
  for (const auto &[type, line] : stage_lines) {
    sent.push_back(line);
    if (redo && std::find(last.begin(), last.end(), line) != last.end()) {
      continue;
    }
    BKE_report(reports, type, line.c_str());
  }
  last = std::move(sent);

  /* The last report, the one that stays in the status bar. At most one thing needs a look, in this
   * order: the weights fell back, the rig was built another way than asked, a changed option did
   * nothing, the shape is not symmetric although Symmetry is on. */
  const double seconds = now_seconds() - t_start;
  const char *final_text;
  eReportType final_type = RPT_INFO;
  if (missing_weights > 0) {
    final_text = RPT_(
        "Armature from Mesh done. Bones: %d, %.1f s. Weights: some missing - see the Info "
        "editor");
    final_type = RPT_WARNING;
  }
  else if (fell_back > 0) {
    final_text = RPT_(
        "Armature from Mesh done. Bones: %d, %.1f s. Weights: Smooth fallback - see the Info "
        "editor");
    final_type = RPT_WARNING;
  }
  else if (rig.fallback == FallbackKind::NoBlocks) {
    /* BFA - Blocks (#7373): the Blocks button stays pressed, so say what was built instead. */
    final_text = RPT_(
        "Armature from Mesh done. Bones: %d, %.1f s. Shape: no Blocks, built as Auto - see the "
        "Info editor");
    final_type = RPT_WARNING;
  }
  else if (rig.fallback != FallbackKind::None) {
    final_text = RPT_(
        "Armature from Mesh done. Bones: %d, %.1f s. Shape: not as asked - see the Info "
        "editor");
    final_type = RPT_WARNING;
  }
  else if (!option_notes.is_empty()) {
    final_text = RPT_(
        "Armature from Mesh done. Bones: %d, %.1f s. Options: some had no effect - see the Info "
        "editor");
    final_type = RPT_WARNING;
  }
  else if (follow_lines.warned) {
    final_text = RPT_(
        "Armature from Mesh done. Bones: %d, %.1f s. Objects: some need a look - see the Info "
        "editor");
    final_type = RPT_WARNING;
  }
  else if (rig.symmetry_status == SymmetryStatus::Plain ||
           rig.symmetry_status == SymmetryStatus::NotEnough)
  {
    final_text = RPT_(
        "Armature from Mesh done. Bones: %d, %.1f s. Symmetry: plain rig - see the Info "
        "editor");
    /* BFA - review 10: most shapes are not symmetric (a sword, a snake, a posed character) and
     * Symmetry is on by default, so a plain rig of a shape no plane fit is the normal case and
     * gets a normal line. Only a shape that came close (a plane was found, the mirrored half did
     * not fit) is worth the warning color: the user may have expected a mirrored rig. */
    final_type = rig.symmetry_status == SymmetryStatus::NotEnough ? RPT_WARNING : RPT_INFO;
  }
  else if (!clothes_objects.is_empty() || !prop_objects.is_empty()) {
    final_text = RPT_(
        "Armature from Mesh done. Bones: %d, %.1f s. Clothes: %d, props: %d. See the Info editor");
  }
  else {
    final_text = RPT_("Armature from Mesh done. Bones: %d, %.1f s. More in the Info editor");
  }
  char summary[256];
  /* Only the text with the two object counts reads the last two numbers. */
  BLI_snprintf_utf8(summary,
                    sizeof(summary),
                    final_text,
                    int(rig.bones.size()) + squash_bones,
                    seconds,
                    int(clothes_objects.size()),
                    int(prop_objects.size()));
  BKE_report(reports, final_type, summary);
  WM_report_banner_show(CTX_wm_manager(C), CTX_wm_window(C));
  return OPERATOR_FINISHED;
}

/**
 * From a menu or a key: a very heavy mesh (see #HEAVY_MESH_TRIANGLES), or an active mesh that is
 * not the largest selected one (see #LARGER_MESH_RATIO), asks first; one dialog for both. The rest
 * runs at once. The redo panel and Python's EXEC_DEFAULT call the exec function directly and never
 * ask. OK in the dialog runs the operator with an undo step; cancel does nothing. The active
 * object is never changed by the tool.
 */
static wmOperatorStatus armature_from_mesh_invoke(bContext *C,
                                                  wmOperator *op,
                                                  const wmEvent * /*event*/)
{
  const char *error = nullptr;
  Object *body = body_mesh(C, &error);
  if (body == nullptr) {
    /* The exec function reports why. */
    return armature_from_mesh_exec(C, op);
  }
  std::string message;
  Depsgraph *depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
  /* BFA - Prop (#7373): larger parts are rigged too. One that is left alone is said afterwards. */
  const Shape chosen = Shape(RNA_enum_get(op->ptr, "shape"));
  const Object *larger = nullptr;
  Vector<Object *> meshes = {body};
  if (chosen != Shape::Prop) {
    const Vector<Object *> others = selected_followers(C, body);
    /* BFA - parts of one model are all rigged, a larger one is nothing to ask about. */
    meshes = model_parts(*CTX_data_main(C),
                         depsgraph,
                         body,
                         others,
                         FollowMode(RNA_enum_get(op->ptr, "selected_objects")));
    if (meshes.size() == 1) {
      larger = larger_selected_mesh(depsgraph, *body, others);
    }
  }
  if (error != nullptr && meshes.size() == 1) {
    /* The active object is an empty: refused by the exec function. */
    return armature_from_mesh_exec(C, op);
  }
  if (larger != nullptr) {
    char text[384];
    BLI_snprintf_utf8(text,
                      sizeof(text),
                      IFACE_("The armature is built for the active mesh: %s\n%s is larger. It is "
                             "not rigged, it can only follow as clothes or a prop"),
                      ed::armature::from_selection::short_name(*body).c_str(),
                      ed::armature::from_selection::short_name(*larger).c_str());
    message = text;
  }
  const int64_t triangles = selected_triangle_count(C, meshes);
  if (triangles > HEAVY_MESH_TRIANGLES) {
    char count[BLI_STR_FORMAT_INT32_GROUPED_SIZE];
    BLI_str_format_int_grouped(count, int(std::min<int64_t>(triangles, INT_MAX)));
    char text[320];
    BLI_snprintf_utf8(text,
                      sizeof(text),
                      IFACE_("The mesh has %s triangles. This can take several minutes."),
                      count);
    const WeightMode weights = WeightMode(RNA_enum_get(op->ptr, "weights"));
    /* BFA - the exec function does this, the user is told before it runs. */
    const char *note = nullptr;
    /* BFA - Prop (#7373): weighted stiffly whatever the choice, nothing to say. */
    if (chosen == Shape::Prop) {
      note = nullptr;
    }
    else if (weights == WeightMode::Automatic) {
      note = IFACE_("Smooth weights are used instead of automatic weights.");
    }
    else if (weights == WeightMode::Auto) {
      /* BFA - leftovers (#7373): Auto is only known after the rig is built, separate pieces are
       * weighted rigid and this does not concern them. */
      const bool pieces = chosen == Shape::Pieces;
      note = pieces ? nullptr :
                      IFACE_("If Weights Auto picks automatic weights, Smooth weights are used.");
    }
    message += message.empty() ? "" : "\n";
    message += text;
    if (note != nullptr) {
      message += std::string(" ") + note;
    }
  }
  if (!message.empty()) {
    return WM_operator_confirm_ex(C,
                                  op,
                                  IFACE_("Armature from Mesh"),
                                  message.c_str(),
                                  IFACE_("Build Armature"),
                                  ui::AlertIcon::Warning,
                                  false);
  }
  return armature_from_mesh_exec(C, op);
}

static float preset_value(const DetailPreset preset)
{
  return preset == DetailPreset::Low  ? DETAIL_LOW :
         preset == DetailPreset::High ? DETAIL_HIGH :
                                        DETAIL_MEDIUM;
}

/** Clicking a preset sets the Detail value (the slider stays for fine values). */
static void detail_preset_update(Main * /*bmain*/, Scene * /*scene*/, PointerRNA *ptr)
{
  const DetailPreset preset = DetailPreset(RNA_enum_get(ptr, "detail_preset"));
  if (preset != DetailPreset::Custom) {
    RNA_float_set(ptr, "detail", preset_value(preset));
  }
}

static DetailPreset preset_of_detail(const float detail)
{
  for (const DetailPreset p : {DetailPreset::Low, DetailPreset::Medium, DetailPreset::High}) {
    if (std::abs(detail - preset_value(p)) < 1e-4f) {
      return p;
    }
  }
  return DetailPreset::Custom;
}

/** The redo panel: the order of the Python prototype, the Detail presets directly under the
 * slider, checkboxes before their label. */
static void armature_from_mesh_ui(bContext * /*C*/, wmOperator *op)
{
  ui::Layout &layout = *op->layout;
  PointerRNA *ptr = op->ptr;
  layout.use_property_decorate_set(false);
  layout.use_property_split_set(true);

  /* BFA - the building method as a grid of icon buttons at the top: it was hidden in a
   * dropdown and the maintainer did not find the modes (#7373). Auto on a row of its own, the
   * four ways to build below it in two rows of two, Prop last. */
  {
    layout.use_property_split_set(false);
    /* BFA - pieces and presets (#7373): the property's name above the grid (plain text, no icon)
     * and a separator below it before the other options. */
    layout.label(IFACE_("Shape"), ICON_NONE);
    ui::Layout &grid = layout.column(true);
    ui::Layout &top = grid.row(true);
    top.prop_enum(ptr, "shape", "AUTO", std::nullopt, ICON_AUTO);
    ui::Layout &middle = grid.row(true);
    middle.prop_enum(ptr, "shape", "LIMBS", std::nullopt, ICON_BONE_DATA);
    middle.prop_enum(ptr, "shape", "BLOB", std::nullopt, ICON_META_BALL);
    ui::Layout &bottom = grid.row(true);
    bottom.prop_enum(ptr, "shape", "PIECES", std::nullopt, ICON_SEPARATE_LOOSE);
    bottom.prop_enum(ptr, "shape", "BLOCKS", std::nullopt, ICON_MESH_CUBE);
    /* BFA - Prop (#7373): on a row of its own like Auto, it is not a way to build a body. */
    ui::Layout &last = grid.row(true);
    last.prop_enum(ptr, "shape", "PROP", std::nullopt, ICON_PACKAGE);
    layout.separator();
    layout.use_property_split_set(true);
  }
  /* BFA - an option that does nothing for the last run is not shown (#7373). Separate pieces are
   * one bone per part: nothing of the center line reaches them. A lone recognized hand is built
   * from a template. */
  const bool pieces = RNA_boolean_get(ptr, "used_pieces");
  const bool template_only = RNA_boolean_get(ptr, "lone_hand");
  const Shape shape = Shape(RNA_enum_get(ptr, "shape"));
  /* BFA - Blocks (#7373): no center line, no parts templates (not after a fallback to Auto). */
  const bool blocks = RNA_boolean_get(ptr, "used_blocks");
  if (RNA_boolean_get(ptr, "has_followers")) {
    layout.prop(ptr, "selected_objects", UI_ITEM_NONE, std::nullopt, ICON_NONE);
  }
  /* BFA - Blocks that fell back are built as Auto, with its options. */
  const bool as_auto = shape == Shape::Auto || (shape == Shape::Blocks && !blocks);
  /* BFA - few bones for props (#7373): nothing to group there, but their bone count follows
   * Detail. */
  const bool used_prop = RNA_boolean_get(ptr, "used_prop");
  if (shape == Shape::Pieces ||
      (as_auto && !used_prop && (pieces || RNA_boolean_get(ptr, "many_parts"))))
  {
    layout.use_property_split_set(false);
    layout.prop(ptr, "group_small_parts", UI_ITEM_NONE, std::nullopt, ICON_NONE);
    layout.use_property_split_set(true);
  }
  if (!pieces || used_prop) {
    layout.prop(ptr, "detail", ui::ITEM_R_SLIDER, std::nullopt, ICON_NONE);
    /* The preset row shows which preset the slider value matches (none when it matches none). */
    RNA_enum_set(ptr, "detail_preset", int(preset_of_detail(RNA_float_get(ptr, "detail"))));
    /* With property split on, the first button's name would be drawn as the row label (and the
     * Low button left empty): split by hand, an empty label column under "Detail", the three
     * buttons under the slider. 0.4 is the factor of the property split. */
    layout.use_property_split_set(false);
    ui::Layout &split = layout.split(0.4f, true);
    split.label("", ICON_NONE);
    ui::Layout &row = split.row(true);
    row.prop_enum(ptr, "detail_preset", "LOW", std::nullopt, ICON_NONE);
    row.prop_enum(ptr, "detail_preset", "MEDIUM", std::nullopt, ICON_NONE);
    row.prop_enum(ptr, "detail_preset", "HIGH", std::nullopt, ICON_NONE);
    layout.use_property_split_set(true);
  }
  if (shape == Shape::Blob && !pieces && !template_only) {
    layout.prop(ptr, "blob_sensitivity", ui::ITEM_R_SLIDER, std::nullopt, ICON_NONE);
  }
  if (!pieces && !template_only && !blocks) {
    /* BFA - Bone Length has its place under Auto Bone Length, shown when that is off, with the
     * disclosure triangle of the Bforartists sub-sections. */
    const bool automatic = RNA_boolean_get(ptr, "bone_length_auto");
    layout.use_property_split_set(false);
    ui::Layout &row = layout.row(true);
    row.alignment_set(ui::LayoutAlign::Left);
    row.prop(ptr, "bone_length_auto", UI_ITEM_NONE, std::nullopt, ICON_NONE);
    row.label("", automatic ? ICON_DISCLOSURE_TRI_RIGHT : ICON_DISCLOSURE_TRI_DOWN);
    layout.use_property_split_set(true);
    if (!automatic) {
      layout.prop(ptr, "bone_length", UI_ITEM_NONE, std::nullopt, ICON_NONE);
    }
  }
  layout.prop(ptr, "max_bones", UI_ITEM_NONE, std::nullopt, ICON_NONE);
  if (!pieces && !template_only && !blocks) {
    layout.prop(ptr, "straighten", UI_ITEM_NONE, std::nullopt, ICON_NONE);
    layout.prop(ptr, "spacing", UI_ITEM_NONE, std::nullopt, ICON_NONE);
    layout.prop(ptr, "root", UI_ITEM_NONE, std::nullopt, ICON_NONE);
  }
  if (shape == Shape::Prop) {
    /* BFA - Prop (#7373): its parts are stiff with every method, so the choice is weights or no
     * weights. Split by hand like the Detail presets. */
    layout.use_property_split_set(false);
    ui::Layout &split = layout.split(0.4f, true);
    split.label(IFACE_("Weights"), ICON_NONE);
    ui::Layout &row = split.row(true);
    row.prop_enum(ptr, "weights", "AUTO", std::nullopt, ICON_NONE);
    row.prop_enum(ptr, "weights", "NONE", std::nullopt, ICON_NONE);
  }
  else {
    layout.prop(ptr, "weights", UI_ITEM_NONE, std::nullopt, ICON_NONE);
  }
  layout.use_property_split_set(false);
  /* BFA - Squash and Stretch (#7373): for a prop rig only. */
  if (used_prop) {
    layout.prop(ptr, "squash_and_stretch", UI_ITEM_NONE, std::nullopt, ICON_NONE);
  }
  layout.prop(ptr, "apply_transforms", UI_ITEM_NONE, std::nullopt, ICON_NONE);
  if (!pieces) {
    layout.prop(ptr, "symmetry", UI_ITEM_NONE, std::nullopt, ICON_NONE);
    /* BFA - smart parts (#7373): checkbox before its label, like the others. */
    if (!blocks) {
      layout.prop(ptr, "recognize_parts", UI_ITEM_NONE, std::nullopt, ICON_NONE);
    }
  }
  layout.prop(ptr, "bone_colors", UI_ITEM_NONE, std::nullopt, ICON_NONE);
  layout.use_property_split_set(true);
  layout.prop(ptr, "display_type", UI_ITEM_NONE, std::nullopt, ICON_NONE);
  if (!pieces && !blocks) {
    layout.prop(ptr, "variation", UI_ITEM_NONE, std::nullopt, ICON_NONE);
  }
  layout.use_property_split_set(false);
  layout.prop(ptr, "in_front", UI_ITEM_NONE, std::nullopt, ICON_NONE);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Operator: Remove Armature from Mesh
 * \{ */

/** BFA - review 20 (#7373): nothing of a linked file (or of an override of a linked mesh) can be
 * given back, Remove said it was done and changed nothing. */
static bool can_give_back(const Object *ob)
{
  return ID_IS_EDITABLE(&ob->id) &&
         !(ob->type == OB_MESH && ID_IS_OVERRIDE_LIBRARY(&ob->id) && !ID_IS_EDITABLE(ob->data));
}

/**
 * The user bound this object to a generated rig: it uses the rig, but a run left no marker on it
 * (nor its list of groups on the mesh data). Remove called on it only unbinds it, the rig stays
 * with the meshes it was made for. A mesh of the first version of the tool has no marker either:
 * it is unbound too, its rig goes when the rig is selected.
 */
static bool bound_by_hand(Main *bmain, const Object *ob)
{
  if (rig_of(ob) == nullptr || has_run_marker(*ob)) {
    return false;
  }
  Vector<std::string> list;
  return !(ob->type == OB_MESH && read_group_list(*id_cast<const Mesh *>(ob->data), list) &&
           !shares_data_with_live_rig(bmain, ob));
}

/**
 * The selected objects the tool can have touched (meshes, and followers of any type), the
 * followers of the selected meshes, and what uses or hangs on a selected armature. A mesh the user
 * bound to a rig is only among them when that rig goes for another reason.
 */
static Vector<Object *> remove_targets(bContext *C)
{
  Main *bmain = CTX_data_main(C);
  Vector<Object *> out;
  Vector<Object *> armatures;
  Set<const ID *> selected;
  auto take = [&](Object *ob) {
    if (selected.contains(&ob->id) || !can_give_back(ob)) {
      return;
    }
    selected.add(&ob->id);
    if (ob->type == OB_ARMATURE) {
      armatures.append(ob);
    }
    /* BFA - Squash and Stretch (#7373): its lattice stands for the rig. */
    if (is_squash_lattice(*ob) && ob->parent != nullptr && is_rig_object(ob->parent)) {
      armatures.append_non_duplicates(ob->parent);
    }
    if ((ob->type == OB_MESH || has_run_marker(*ob)) && !bound_by_hand(bmain, ob)) {
      out.append(ob);
    }
  };
  /* The button in a modifier panel is about the rig of that modifier only, also when more objects
   * are selected. */
  if (Object *ob = ed::armature::from_selection::remove_context_object(C)) {
    take(ob);
  }
  else {
    CTX_DATA_BEGIN (C, Object *, ob, selected_objects) {
      take(ob);
    }
    CTX_DATA_END;
  }
  /* BFA - polish round 13 (#7373): the whole rig goes, also when only one of its meshes or a prop
   * is selected (as Armature from Selection already did): the operator is called Remove Armature.
   */
  for (const Object *ob : Vector<Object *>(out)) {
    const Object *followed = followed_mesh(*ob);
    if (Object *armature = rig_to_remove_of(followed != nullptr ? followed : ob)) {
      if (!armatures.as_span().contains(armature)) {
        armatures.append(armature);
      }
      selected.add(&armature->id);
    }
  }
  for (Object &ob_ref : bmain->objects) {
    Object *ob = &ob_ref;
    if (out.as_span().contains(ob) || !can_give_back(ob)) {
      continue;
    }
    const Object *followed = followed_mesh(*ob);
    bool uses = followed != nullptr && selected.contains(&followed->id);
    /* BFA - Squash and Stretch (#7373): what rides on a prop has no link to the rig of its own. */
    uses |= followed != nullptr && has_squash_modifier(*ob) &&
            armatures.as_span().contains(rig_to_remove_of(followed));
    uses |= ob->parent != nullptr && has_run_marker(*ob) &&
            armatures.as_span().contains(ob->parent);
    for (const ModifierData &md_ref : ob->modifiers) {
      const ModifierData *md = &md_ref;
      uses |= md->type == eModifierType_Armature &&
              armatures.as_span().contains(
                  reinterpret_cast<const ArmatureModifierData *>(md)->object);
    }
    if (uses) {
      out.append(ob);
    }
  }
  return out;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Unbind any armature (BFA, #7373)
 *
 * Remove Armature also works on what the two tools did not attach: an object the user bound or
 * parented to any armature, hand-made or generated. The object goes back to before it was
 * attached: it loses the Armature modifiers that point to the armature, the vertex groups named
 * like its bones (option) and the parent link to it. The armature is not deleted. Geometry and
 * world transforms are not changed.
 *
 * Invariant: whatever the tools made goes through #remove_tool_rigs exactly as before; the unbind
 * only takes what that path does not handle, and never keeps an armature that path deletes.
 * \{ */

/**
 * The object an armature modifier points to, null for every other modifier. Grease Pencil has an
 * armature modifier type of its own: without it here its groups were taken while it stayed bound.
 */
static Object *modifier_armature(const ModifierData &md)
{
  if (md.type == eModifierType_Armature) {
    return reinterpret_cast<const ArmatureModifierData *>(&md)->object;
  }
  if (md.type == eModifierType_GreasePencilArmature) {
    return reinterpret_cast<const GreasePencilArmatureModifierData *>(&md)->object;
  }
  return nullptr;
}

/** The armatures that deform \a ob: through a modifier, or through an armature deform parent. */
static Vector<Object *> bound_armatures(const Object &ob)
{
  Vector<Object *> armatures;
  for (const ModifierData &md : ob.modifiers) {
    Object *armature = modifier_armature(md);
    if (armature != nullptr && armature->type == OB_ARMATURE && !armatures.contains(armature)) {
      armatures.append(armature);
    }
  }
  if (ob.parent != nullptr && ob.parent->type == OB_ARMATURE &&
      (ob.partype & PARTYPE) == PARSKEL && !armatures.contains(ob.parent))
  {
    armatures.append(ob.parent);
  }
  return armatures;
}

/**
 * The armatures \a ob is attached to: those that deform it, and one it only hangs on (object or
 * bone parent). An armature that hangs on another armature is not taken: it is selected together
 * with its meshes, and would lose its place in the hierarchy of rigs.
 */
static Vector<Object *> attached_armatures(const Object &ob)
{
  Vector<Object *> armatures = bound_armatures(ob);
  if (ob.type != OB_ARMATURE && ob.parent != nullptr && ob.parent->type == OB_ARMATURE &&
      !armatures.contains(ob.parent))
  {
    armatures.append(ob.parent);
  }
  return armatures;
}

/** Armature from Selection attached \a ob, and Remove can give it back. */
static bool selection_tool_has_work(const Object *ob)
{
  return can_give_back(ob) && ed::armature::from_selection::has_marker(*ob) &&
         !ID_IS_OVERRIDE_LIBRARY(&ob->id);
}

/** One of the two tools attached \a ob to \a armature, it was not the user. */
static bool attached_by_tool(Main *bmain, const Object *ob, const Object *armature)
{
  if (is_rig_object(armature)) {
    return can_give_back(ob) && !bound_by_hand(bmain, ob) && rig_to_remove_of(ob) == armature;
  }
  return selection_tool_has_work(ob) &&
         ed::armature::from_selection::live_rig(*bmain, *ob) == armature;
}

/** Linked and library override objects come back from their file at the next load. */
static bool is_library_data(const Object &ob)
{
  const ID *data = static_cast<const ID *>(ob.data);
  return !ID_IS_EDITABLE(&ob.id) || ID_IS_OVERRIDE_LIBRARY(&ob.id) ||
         (data != nullptr && (!ID_IS_EDITABLE(data) || ID_IS_OVERRIDE_LIBRARY(data)));
}

struct Unbind {
  Object *object;
  Vector<Object *> armatures;
  /* Those of them that deform the object. Only their bones count for the vertex groups: a group on
   * an object that only hangs on an armature never belonged to it. */
  Vector<Object *> deforming;
};

struct RemovePlan {
  Vector<Unbind> unbind;
  /* Objects that would be unbound but cannot be edited. */
  Vector<Object *> refused;
  /* False when the button of a modifier asks for an armature the user attached: then nothing of
   * the tools is touched, also when the object has a generated armature too. */
  bool tools = true;
};

/**
 * Who is unbound from what. The modifier button states its object (context, and by name for the
 * redo panel, which has no context) and its armature; without them it is the selection.
 * Must run before anything changes.
 */
static RemovePlan remove_plan(bContext *C,
                              const StringRefNull object_name,
                              const StringRefNull armature_name,
                              const Span<Object *> targets)
{
  Main *bmain = CTX_data_main(C);
  RemovePlan plan;
  auto take = [&](Object *ob, const Span<Object *> armatures) {
    if (armatures.is_empty()) {
      return;
    }
    if (is_library_data(*ob)) {
      plan.refused.append(ob);
    }
    else {
      Vector<Object *> deforming;
      for (Object *armature : bound_armatures(*ob)) {
        if (armatures.contains(armature)) {
          deforming.append(armature);
        }
      }
      plan.unbind.append({ob, Vector<Object *>(armatures), std::move(deforming)});
    }
  };

  Object *button_object = ed::armature::from_selection::remove_context_object(C);
  Object *named = button_object;
  if (named == nullptr && !object_name.is_empty()) {
    /* Local only: nothing of a linked object was unbound, it can have the same name. */
    named = id_cast<Object *>(BKE_libblock_find_name(bmain, ID_OB, object_name.c_str(), nullptr));
  }
  if (named != nullptr && !armature_name.is_empty()) {
    for (Object *armature : bound_armatures(*named)) {
      if (armature_name == StringRef(armature->id.name + 2)) {
        if (!attached_by_tool(bmain, named, armature)) {
          plan.tools = false;
          take(named, {armature});
        }
        return plan;
      }
    }
    /* Not bound any more (Repeat Last after the button): the selection, as from the menu. */
  }

  Vector<Object *> objects;
  if (button_object != nullptr) {
    objects.append(button_object);
  }
  else {
    CTX_DATA_BEGIN (C, Object *, ob, selected_objects) {
      objects.append(ob);
    }
    CTX_DATA_END;
  }
  /* The generated armatures the tool path deletes, or keeps for their other users. It deals with
   * what hangs on them itself, and the pointers are not valid afterwards. */
  Set<const Object *> handled;
  for (const Object *ob : targets) {
    if (const Object *armature = rig_to_remove_of(ob)) {
      handled.add(armature);
    }
  }
  for (const Object &ob : bmain->objects) {
    if (!selection_tool_has_work(&ob)) {
      continue;
    }
    Object *armature = ed::armature::from_selection::live_rig(*bmain, ob);
    if (armature != nullptr &&
        (objects.contains(const_cast<Object *>(&ob)) || objects.contains(armature)))
    {
      handled.add(armature);
    }
  }
  for (Object *ob : objects) {
    if ((targets.contains(ob) && has_leftovers(bmain, ob)) || selection_tool_has_work(ob)) {
      continue;
    }
    Vector<Object *> armatures;
    for (Object *armature : attached_armatures(*ob)) {
      if (!handled.contains(armature)) {
        armatures.append(armature);
      }
    }
    take(ob, armatures);
  }
  return plan;
}

static bool has_bone(const Span<Object *> armatures, const char *name)
{
  for (const Object *armature : armatures) {
    bArmature *arm = id_cast<bArmature *>(armature->data);
    if (BKE_armature_find_bone_name(arm, name) != nullptr) {
      return true;
    }
  }
  return false;
}

/**
 * The world matrix of an object the dependency graph does not evaluate (disabled in viewports, in
 * an excluded collection) is old, or identity after loading a file: with Keep Transform the object
 * jumped to it. The modifier button reaches such objects, they can be active or pinned.
 * Without constraints: they stay on the object and act again on the kept transform.
 */
static void ensure_world_matrix(Depsgraph *depsgraph, Scene *scene, Object *ob)
{
  if (DEG_get_evaluated(depsgraph, ob) != ob) {
    return;
  }
  float4x4 world = local_matrix(*ob);
  if (ob->parent != nullptr) {
    ensure_world_matrix(depsgraph, scene, ob->parent);
    world = BKE_object_calc_parent(depsgraph, scene, ob) * float4x4(ob->parentinv) * world;
  }
  copy_m4_m4(ob->runtime->object_to_world.ptr(), world.ptr());
}

/**
 * Take the armatures of \a jobs off their objects. The armatures themselves are not touched.
 * Returns whether there are vertex groups to remove, also when \a remove_groups is off: the redo
 * panel shows the option only then.
 */
static bool unbind_armatures(bContext *C,
                             ReportList *reports,
                             const Span<Unbind> jobs,
                             const bool remove_groups)
{
  Main *bmain = CTX_data_main(C);
  Scene *scene = CTX_data_scene(C);
  /* Clearing the parent with Keep Transform reads the evaluated world matrices. */
  Depsgraph *depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
  for (const Unbind &job : jobs) {
    Object *ob = job.object;
    Vector<ModifierData *> mods;
    for (ModifierData &md : ob->modifiers) {
      Object *armature = modifier_armature(md);
      if (armature != nullptr && job.armatures.contains(armature)) {
        mods.append(&md);
      }
    }
    for (ModifierData *md : mods) {
      ed::object::modifier_remove(reports, bmain, scene, ob, md);
    }
    if (ob->parent != nullptr && job.armatures.contains(ob->parent)) {
      ensure_world_matrix(depsgraph, scene, ob);
      ed::object::parent_clear(bmain, ob, ed::object::CLEAR_PARENT_KEEP_TRANSFORM);
    }
    DEG_id_tag_update(&ob->id, ID_RECALC_GEOMETRY | ID_RECALC_TRANSFORM);
  }

  /* Groups last: every binding that is left now is one that stays. */
  bool has_groups = false;
  for (const Unbind &job : jobs) {
    Object *ob = job.object;
    if (job.deforming.is_empty() || !BKE_object_supports_vertex_groups(ob)) {
      continue;
    }
    /* Groups live on the object data: another binding on this data (the same object, or one that
     * shares the mesh) still needs the groups named like its bones. */
    Vector<Object *> staying;
    for (const Object &other : bmain->objects) {
      if (other.data == ob->data) {
        staying.extend(bound_armatures(other));
      }
    }
    Vector<bDeformGroup *> groups;
    int kept = 0;
    for (bDeformGroup &dg : *BKE_object_defgroup_list_mutable(ob)) {
      if (!has_bone(job.deforming, dg.name)) {
        continue;
      }
      if (has_bone(staying, dg.name)) {
        kept++;
      }
      else {
        groups.append(&dg);
      }
    }
    has_groups |= !groups.is_empty();
    if (!remove_groups) {
      continue;
    }
    for (bDeformGroup *dg : groups) {
      BKE_object_defgroup_remove(ob, dg);
    }
    if (kept > 0) {
      BKE_reportf(
          reports,
          RPT_INFO,
          RPT_("Vertex Groups: kept on %s - another armature still uses them (groups: %d)"),
          ob->id.name + 2,
          kept);
    }
    DEG_id_tag_update(static_cast<ID *>(ob->data), ID_RECALC_GEOMETRY);
  }

  BKE_reportf(reports,
              RPT_INFO,
              RPT_("Armature: kept - only the objects were unbound (objects: %d)"),
              int(jobs.size()));
  DEG_relations_tag_update(bmain);
  WM_event_add_notifier(C, NC_OBJECT | ND_MODIFIER, nullptr);
  WM_event_add_notifier(C, NC_OBJECT | ND_PARENT, nullptr);
  WM_event_add_notifier(C, NC_OBJECT | ND_DRAW, nullptr);
  WM_event_add_notifier(C, NC_GEOM | ND_VERTEX_GROUP, nullptr);
  return has_groups;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Remove Armature: poll, exec, redo panel
 * \{ */

/**
 * Available when a selected mesh (or a mesh of a selected rig) still carries something of the
 * tools: its rig, its modifier, its vertex groups or its properties (not only while the rig
 * lives: a user who deleted the rig by hand needs Remove to clean the rest), and when a selected
 * object is attached to any armature.
 */
static bool remove_poll(bContext *C)
{
  if (CTX_data_mode_enum(C) != CTX_MODE_OBJECT) {
    return false;
  }
  /* The redo panel checks the poll in the state after the operator, where nothing is bound any
   * more, and refuses to repeat when it fails: the Vertex Groups checkbox would do nothing. */
  const wmOperator *last = WM_operator_last_redo(C);
  if (last != nullptr && STREQ(last->type->idname, "OBJECT_OT_armature_from_mesh_remove") &&
      RNA_boolean_get(last->ptr, "has_unbind"))
  {
    return true;
  }
  Main *bmain = CTX_data_main(C);
  const Vector<Object *> targets = remove_targets(C);
  for (Object *ob : targets) {
    if (has_leftovers(bmain, ob)) {
      return true;
    }
  }
  /* BFA - one Remove for both tools (#7381). */
  if (ed::armature::from_selection::can_remove(C)) {
    return true;
  }
  const RemovePlan plan = remove_plan(C, "", "", targets);
  if (!plan.unbind.is_empty() || !plan.refused.is_empty()) {
    return true;
  }
  CTX_wm_operator_poll_msg_set(C, TIP_("No armature to remove from the selected objects"));
  return false;
}

/**
 * Remove what the two tools made: what is stored and restored (see the blocks "Parents" and
 * "Left-overs"): the Armature modifier, the vertex groups the tool made (the remembered list,
 * never a group of the user), the parent of the mesh with its type, bone and inverse, the
 * selection (the meshes are selected and the one that was active is active again), and the
 * armature object when nothing uses it. Returns false when there was nothing to remove.
 * \a targets come from #remove_targets, read before anything changes.
 */
static bool remove_tool_rigs(bContext *C, wmOperator *op, const Span<Object *> targets)
{
  Main *bmain = CTX_data_main(C);
  Scene *scene = CTX_data_scene(C);
  ViewLayer *view_layer = CTX_data_view_layer(C);
  Depsgraph *depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
  Vector<Object *> armatures_touched;
  Vector<Object *> cleaned;
  Vector<Object *> old_lattices;
  Object *was_active = nullptr;
  /* BFA - one Remove for both tools (#7381): rigs of Armature from Selection first. The targets of
   * this tool are read before that, it selects the objects it gives back. */
  const int restored = ed::armature::from_selection::remove_selected(C, op->reports);
  depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
  /* Read before the first one is cleaned (see #restore_parent). */
  Set<const Object *> restoring;
  for (const Object *ob : targets) {
    if (has_run_marker(*ob)) {
      restoring.add(ob);
    }
  }
  for (Object *ob : targets) {
    const bool active_flag = ob->id.properties != nullptr &&
                             IDP_GetPropertyFromGroup(ob->id.properties, PROP_ACTIVE) != nullptr;
    if (clean_mesh(bmain,
                   scene,
                   depsgraph,
                   op->reports,
                   ob,
                   armatures_touched,
                   false,
                   old_lattices,
                   &restoring))
    {
      cleaned.append(ob);
      if (active_flag) {
        was_active = ob;
      }
    }
  }
  if (cleaned.is_empty()) {
    return restored > 0;
  }
  delete_unused_rigs(bmain, scene, op->reports, armatures_touched);
  /* BFA - Squash and Stretch (#7373): a lattice whose rig the user had deleted. */
  delete_unused_squash_lattices(bmain, scene, old_lattices);

  /* The meshes are selected again and the active one is the one that was: the state the run
   * started from. */
  BKE_view_layer_synced_ensure(*bmain, scene, view_layer);
  for (Object *ob : cleaned) {
    if (Base *base = BKE_view_layer_base_find(view_layer, ob)) {
      ed::object::base_select(base, ed::object::BA_SELECT);
    }
  }
  if (Base *base = BKE_view_layer_base_find(view_layer,
                                            was_active != nullptr ? was_active : cleaned[0]))
  {
    ed::object::base_activate(C, base);
  }
  DEG_relations_tag_update(bmain);
  DEG_id_tag_update(&scene->id, ID_RECALC_SELECT);
  WM_event_add_notifier(C, NC_OBJECT | ND_DRAW, nullptr);
  WM_event_add_notifier(C, NC_SCENE | ND_OB_ACTIVE, scene);
  return true;
}

static wmOperatorStatus armature_from_mesh_remove_exec(bContext *C, wmOperator *op)
{
  const std::string object_name = RNA_string_get(op->ptr, "object_name");
  const std::string armature_name = RNA_string_get(op->ptr, "armature_name");
  /* Both are read before the tool path, which changes the selection. */
  const Vector<Object *> targets = remove_targets(C);
  const RemovePlan plan = remove_plan(C, object_name, armature_name, targets);
  RNA_boolean_set(op->ptr, "has_unbind", !plan.unbind.is_empty());
  RNA_boolean_set(op->ptr, "has_groups", false);

  const bool removed = plan.tools && remove_tool_rigs(C, op, targets);
  if (!plan.unbind.is_empty()) {
    const bool has_groups = unbind_armatures(
        C, op->reports, plan.unbind, RNA_boolean_get(op->ptr, "vertex_groups"));
    RNA_boolean_set(op->ptr, "has_groups", has_groups);
  }
  for (const Object *ob : plan.refused) {
    BKE_reportf(op->reports,
                RPT_WARNING,
                RPT_("Remove Armature: skipped %s - linked or library override data, it cannot be "
                     "edited"),
                ob->id.name + 2);
  }
  if (removed || !plan.unbind.is_empty()) {
    return OPERATOR_FINISHED;
  }
  if (plan.refused.is_empty()) {
    BKE_report(op->reports, RPT_WARNING, RPT_("No armature to remove from the selected objects"));
  }
  return OPERATOR_CANCELLED;
}

/** The redo panel: the only option is about groups of objects the user attached. */
static void armature_from_mesh_remove_ui(bContext * /*C*/, wmOperator *op)
{
  if (RNA_boolean_get(op->ptr, "has_groups")) {
    ui::Layout &layout = *op->layout;
    layout.use_property_decorate_set(false);
    layout.use_property_split_set(false);
    layout.prop(op->ptr, "vertex_groups", UI_ITEM_NONE, std::nullopt, ICON_NONE);
  }
}

/** \} */

}  // namespace

/* BFA - shared with Armature from Selection (#7381), see from_mesh_parent.hh. */
namespace ed::armature::from_mesh {

ParentRecord record_parent(Depsgraph *depsgraph, Scene *scene, Object *ob)
{
  return read_parent(depsgraph, scene, ob);
}
bool same_parent_record(const ParentRecord &a, const ParentRecord &b)
{
  return same_parent(a, b);
}
void apply_parent_fields(Object &ob, const ParentRecord &rec)
{
  apply_record(ob, rec);
}
void write_parent_record(Object &ob, const ParentRecord &rec, const ParentKeys &keys)
{
  write_parent_props(ob, rec, keys);
}
bool read_parent_record(const Object &ob, ParentRecord &r_rec, const ParentKeys &keys)
{
  return read_parent_props(ob, r_rec, keys);
}
void remove_parent_record(Object &ob, const ParentKeys &keys)
{
  remove_parent_props(ob, keys);
}
Object *usable_parent(Scene *scene, const Object *ob, Object *parent)
{
  return usable_old_parent(scene, ob, parent);
}
float4x4 adopt_rig_parent(Object &armature, const float4x4 &world, const ParentRecord &ref)
{
  return adopt_parent(armature, world, ref);
}
void set_object_parent(Object &ob,
                       Object &armature,
                       const float4x4 &armature_world,
                       const ParentRecord &old)
{
  set_mesh_parent(ob, armature, armature_world, old);
}
Collection *rig_collection(Main *bmain, Scene *scene, ViewLayer *view_layer, const Object *ob)
{
  return collection_for_rig(bmain, scene, view_layer, ob);
}
bool has_mesh_rig(const Object &ob)
{
  return rig_to_remove_of(&ob) != nullptr;
}
int clean_mesh_leftovers(bContext *C, ReportList *reports, const Span<Object *> objects)
{
  Main *bmain = CTX_data_main(C);
  Scene *scene = CTX_data_scene(C);
  Depsgraph *depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
  Vector<Object *> no_rigs, old_lattices;
  int cleaned = 0;
  for (Object *ob : objects) {
    if (ID_IS_EDITABLE(&ob->id) && (ob->type != OB_MESH || ID_IS_EDITABLE(ob->data)) &&
        rig_to_remove_of(ob) == nullptr)
    {
      cleaned += clean_mesh(bmain, scene, depsgraph, reports, ob, no_rigs, true, old_lattices);
    }
  }
  delete_unused_squash_lattices(bmain, scene, old_lattices);
  if (cleaned > 0) {
    DEG_relations_tag_update(bmain);
  }
  return cleaned;
}
void delete_rigs_if_unused(Main *bmain,
                           Scene *scene,
                           ReportList *reports,
                           Span<Object *> armatures)
{
  delete_unused_rigs(bmain, scene, reports, armatures);
}

/* BFA - the items of the armature's own Display As (Viewport Display panel), with the same
 * names and descriptions so that the existing translations apply. The armature's list is a
 * static array inside rna_armature.cc and not exported; Armature Defined is left out (it is
 * only for single bones). Armature from Selection (#7381) offers the same choice.
 * The armature's list has no icons, these are existing ones that show each shape: the bone, a
 * line, boxes, the Envelope modifier and wire shading. */
const EnumPropertyItem rig_display_items[] = {
    {ARM_DRAW_TYPE_OCTA,
     "OCTAHEDRAL",
     ICON_BONE_DATA,
     "Octahedral",
     "Display bones as octahedral shape (default)"},
    {ARM_DRAW_TYPE_STICK,
     "STICK",
     ICON_MESH_LINE,
     "Stick",
     "Display bones as simple 2D lines with dots"},
    {ARM_DRAW_TYPE_B_BONE,
     "BBONE",
     ICON_MESH_CUBE,
     "B-Bone",
     "Display bones as boxes, showing subdivision and B-Splines"},
    {ARM_DRAW_TYPE_ENVELOPE,
     "ENVELOPE",
     ICON_MOD_ENVELOPE,
     "Envelope",
     "Display bones as extruded spheres, showing deformation influence volume"},
    {ARM_DRAW_TYPE_WIRE,
     "WIRE",
     ICON_SHADING_WIRE,
     "Wire",
     "Display bones as thin wires, showing subdivision and B-Splines"},
};

}  // namespace ed::armature::from_mesh

void OBJECT_OT_armature_from_mesh(wmOperatorType *ot)
{
  ot->name = "Armature from Mesh";
  ot->idname = "OBJECT_OT_armature_from_mesh";
  /* BFA - the result is a base rig to start from, not a finished rig: said in the tooltip so the
   * expectation is right before the first click (maintainer feedback, #7373). The note is a second
   * line (the tooltip adds the final period itself, so the text ends without one); the first line
   * no longer says "a start to adjust" again. */
  ot->description =
      "Make a base rig from the active mesh. Other selected objects follow it as clothes or "
      "props\n"
      "Note: These rigs are meant to be starter pose rigs. Please adjust to your needs";

  ot->invoke = armature_from_mesh_invoke;
  ot->exec = armature_from_mesh_exec;
  ot->poll = poll_object_or_edit_mesh_with_selection;
  ot->ui = armature_from_mesh_ui;
  ot->flag = OPTYPE_REGISTER | OPTYPE_UNDO;

  static const EnumPropertyItem shape_items[] = {
      {int(Shape::Auto),
       "AUTO",
       ICON_AUTO,
       "Auto",
       /* BFA - Auto picks Blocks (#7373): blocky figures named. */
       "Look at the mesh and pick: a blocky figure, separate rigid parts, an open cloth-like "
       "mesh, a fat blob or limbs"},
      {int(Shape::Limbs),
       "LIMBS",
       ICON_BONE_DATA,
       "Limbs and Sheets",
       "Mesh contraction: tubes, trees, flat parts, several objects"},
      {int(Shape::Blob),
       "BLOB",
       ICON_META_BALL,
       "Blob",
       "Voxel thinning: fat shapes with thick side lobes (a rubber duck), open cloth-like meshes"},
      {int(Shape::Pieces),
       "PIECES",
       ICON_SEPARATE_LOOSE,
       "Separate Pieces",
       "One bone per separate part, joints where the parts touch (lamps, chairs, robot arms)"},
      {int(Shape::Blocks),
       "BLOCKS",
       ICON_MESH_CUBE,
       "Blocks",
       "For blocky and voxel style meshes: cut into box-like parts with one bone each, elbows and "
       "knees. Other meshes are built as with Auto"},
      /* BFA - Prop (#7373). */
      {int(Shape::Prop),
       "PROP",
       ICON_PACKAGE,
       "Prop",
       "A few bones to move an object and swing its parts, with no limbs (furniture, tools, "
       "vehicles)"},
  };
  /* BFA - pieces and presets (#7373): icons on the entries of Spacing, Root and Weights (existing
   * icons, dedicated ones can replace them later). */
  static const EnumPropertyItem spacing_items[] = {
      {int(Spacing::Auto),
       "AUTO",
       ICON_AUTO,
       "Auto",
       "Even bones unless the chain bends in one or two places (elbow, knee)"},
      {int(Spacing::Even),
       "EVEN",
       ICON_SNAP_INCREMENT,
       "Even",
       "Every chain gets bones of equal length; a side branch hangs from the nearest bone"},
      {int(Spacing::Follow),
       "FOLLOW",
       ICON_CURVE_PATH,
       "Follow Bends",
       "Joints at the bends and at every side branch"},
  };
  static const EnumPropertyItem root_items[] = {
      {int(RootMode::Lowest),
       "LOWEST",
       ICON_ANCHOR_BOTTOM,
       "Lowest Point",
       "The root sits on the ground: things stand on it"},
      {int(RootMode::Thickest),
       "THICKEST",
       ICON_SNAP_VOLUME,
       "Thickest Point",
       "The root sits where the shape is thickest"},
      {int(RootMode::Cursor),
       "CURSOR",
       ICON_PIVOT_CURSOR,
       "3D Cursor",
       "The root sits at the 3D cursor"},
  };
  /* BFA - pieces and presets (#7373): Auto first and the default. The identifier of Blender's bone
   * heat item is AUTOMATIC now (it was AUTO); nothing in the scripts or keymaps states it. */
  static const EnumPropertyItem weight_items[] = {
      {int(WeightMode::Auto),
       "AUTO",
       ICON_AUTO,
       "Auto",
       "Pick the weights that fit how the rig was built: Rigid for separate pieces and Blocks, "
       "Smooth when the Shape is Blob, Automatic for the rest"},
      {int(WeightMode::Automatic),
       "AUTOMATIC",
       ICON_MOD_VERTEX_WEIGHT,
       "Automatic",
       "The automatic weights (bone heat); falls back to Smooth when they fail"},
      {int(WeightMode::Smooth),
       "SMOOTH",
       ICON_MOD_SMOOTH,
       "Smooth",
       "Own weights from the distance to the bones; work on loose parts and open meshes"},
      {int(WeightMode::Rigid),
       "RIGID",
       ICON_CUBE,
       "Rigid Pieces",
       /* BFA - pieces and presets (#7373): Rigid also weights bodies now (each vertex its nearest
        * bone), the tooltip says so. */
       "Every vertex follows one bone: a separate piece moves whole (lamps, robots), a body moves "
       "in rigid parts"},
      {int(WeightMode::None), "NONE", ICON_X, "None", "No weights: only the armature"},
  };
  /* BFA - "Selected Objects" (#7373). */
  static const EnumPropertyItem follow_items[] = {
      {int(FollowMode::Auto),
       "AUTO",
       ICON_AUTO,
       "Auto",
       "Clothes for what covers skin that several bones move, Props for the rest. Cameras, "
       "lights, floors and what is far away stay as they are"},
      {int(FollowMode::Parts),
       "PARTS",
       ICON_GROUP,
       "Parts",
       "The selected meshes are parts of one model and get one common armature, without joining "
       "them. Auto does this for meshes that form one figure"},
      {int(FollowMode::Clothes),
       "CLOTHES",
       ICON_MOD_CLOTH,
       "Clothes",
       "They bend with the active mesh: its weights are copied to them"},
      {int(FollowMode::Props),
       "PROPS",
       ICON_PARENT_BONE,
       "Props",
       "Each one stays stiff and follows the bone under it, its mesh is not touched"},
  };
  /* BFA - no icons (#7373): these are only drawn as three buttons under the Detail slider, too
   * narrow for icon and text ("Medium" gets cut off). */
  static const EnumPropertyItem preset_items[] = {
      {int(DetailPreset::Low),
       "LOW",
       0,
       "Low",
       "Few bones: only the big parts, cut coarsely (Detail 0.3)"},
      {int(DetailPreset::Medium),
       "MEDIUM",
       0,
       "Medium",
       "Everything the shape clearly has (Detail 0.6, the default)"},
      {int(DetailPreset::High),
       "HIGH",
       0,
       "High",
       "Keep nearly everything the shape has, cut finely (Detail 0.9)"},
      {int(DetailPreset::Custom), "CUSTOM", 0, "Custom", "A Detail value set with the slider"},
  };

  rna::StructBuilder srna = ot->srna;
  srna.add_enum("shape")
      .label("Shape")
      .description("How the center lines of the shape are found")
      .items(shape_items)
      .default_value(int(Shape::Auto));
  srna.add_enum("selected_objects")
      .label("Selected Objects")
      .description("How the other selected objects follow the active mesh")
      .items(follow_items)
      .default_value(int(FollowMode::Auto));
  /* BFA - skip_save: off again at every new run. Left on after a machine, it made one stiff bone
   * of the sweater and both arms of the next character, also where the panel does not show it. */
  srna.add_bool("group_small_parts")
      .label("Group Small Parts")
      .description(
          "Count tiny loose parts such as screws, spokes and bolts as one with the larger part "
          "they sit on, so that a detailed model gets one bone per real part. The mesh is not "
          "changed")
      .default_value(false)
      .skip_save();
  /* BFA - what the last run was, for the redo panel: which options it shows. */
  for (const char *name :
       {"has_followers", "used_pieces", "used_blocks", "used_prop", "many_parts", "lone_hand"})
  {
    srna.add_bool(name).default_value(false).hidden().skip_save();
  }
  srna.add_float("detail", PROP_FACTOR)
      .label("Detail")
      .description(
          "How small a limb still gets a chain, and how finely the chains are cut into bones")
      .default_value(DETAIL_MEDIUM)
      .range(0.0f, 1.0f);
  srna.add_enum("detail_preset")
      .label("Detail Preset")
      .description("Set the Detail value to Low, Medium or High; the slider stays for fine values")
      .items(preset_items)
      .default_value(int(DetailPreset::Medium))
      .update(detail_preset_update);
  srna.add_float("blob_sensitivity", PROP_FACTOR)
      .label("Sensitivity")
      .description(
          "How small a bump of a Blob still gets a bone of its own: higher finds small stubs such "
          "as fingers, lower keeps only the big parts")
      .default_value(1.0f)
      .range(0.25f, 4.0f)
      .soft_range(0.5f, 2.0f);
  srna.add_bool("bone_length_auto")
      .label("Auto Bone Length")
      .description(
          "Each limb gets a bone count from its length: a twig 2 or 3, a tentacle about 6")
      .default_value(true);
  srna.add_float("bone_length")
      .label("Bone Length")
      .description("Length of one bone in thicknesses of its limb (larger = fewer bones)")
      .default_value(12.0f)
      .range(1.0f, 40.0f);
  srna.add_int("max_bones")
      .label("Max Bones")
      .description("Safety limit for the number of bones")
      .default_value(400)
      .range(8, 5000);
  srna.add_float("straighten")
      .label("Straighten")
      .description("Nearly straight runs become one bone (tolerance in local radii)")
      .default_value(1.0f)
      .range(0.0f, 3.0f);
  srna.add_enum("spacing")
      .label("Spacing")
      .description("Where the joints of a chain go")
      .items(spacing_items)
      .default_value(int(Spacing::Auto));
  srna.add_enum("root")
      .label("Root")
      .description("Where the root of the rig sits")
      .items(root_items)
      .default_value(int(RootMode::Lowest));
  srna.add_enum("weights")
      .label("Weights")
      .description("How the mesh is weighted to the new bones")
      .items(weight_items)
      .default_value(int(WeightMode::Auto));
  /* BFA - (#7373): importers leave rotation and scale on objects, which is easily overlooked. */
  srna.add_bool("apply_transforms")
      .label("Apply Transforms")
      .description(
          "Apply the rotation and scale of the meshes and the armature. Nothing moves, and a mesh "
          "where this is not safe is skipped")
      .default_value(true);
  /* BFA - Squash and Stretch (#7373): for a prop rig only, see #add_squash_stretch. */
  srna.add_bool("squash_and_stretch")
      .label("Squash and Stretch")
      .description(
          "Add a lattice around the prop with a control at the top and one at the bottom, to "
          "squash, stretch and bend it in Pose Mode. Its bones do not count toward Max Bones")
      .default_value(false);
  srna.add_bool("symmetry")
      .label("Symmetry")
      .description(
          "A mirror symmetric shape gets a symmetric rig with .L and .R names; the mirror plane "
          "is found from the shape (across the object's X axis, or its Y axis when the shape "
          "faces along X)")
      .default_value(true);
  /* BFA - smart parts (#7373), stage 1. The wording also fits the parts that follow (feet, heads,
   * wings), so the property keeps its name when they are added. */
  srna.add_bool("recognize_parts")
      .label("Recognize Parts")
      .description(
          /* BFA - heads round 2 (#7373): heads named, people recognize them since this round. */
          /* BFA - face extras (#7373): nose, brows and eyes named, with their Detail. */
          "Recognize parts such as hands, feet and heads and build them from a simple template "
          "(palm, fingers and thumb, foot and toes, head, jaw and ears), with the knee and elbow "
          "at their joint. At Detail High a head also gets nose, brows and eyes. What is not "
          "recognized keeps the plain result")
      .default_value(true);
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
      .items(rig_display_items)
      .default_value(int(ARM_DRAW_TYPE_OCTA));
  srna.add_int("variation")
      .label("Variation")
      .description(
          "Try another solution: every number gives another repeatable result (0 = the smart "
          "default). Each number rebuilds the armature in a different way, and it can take a "
          "moment")
      .default_value(0)
      /* BFA - the maintainer asked for more numbers to pick from (was a soft range of 20). Every
       * number up to 64 gives its own repeatable rig (port/stable/STABLE.md). */
      .range(0, 64)
      .soft_range(0, 64);
  srna.add_bool("in_front")
      .label("In Front")
      .description("Draw the bones in front of the mesh")
      .default_value(true);
}

void OBJECT_OT_armature_from_mesh_remove(wmOperatorType *ot)
{
  /* BFA - one Remove for Armature from Mesh and Armature from Selection (#7381). */
  ot->name = "Remove Armature";
  ot->idname = "OBJECT_OT_armature_from_mesh_remove";
  ot->description =
      "Delete the armature that Armature from Mesh or Armature from Selection made, with the "
      "vertex groups and Armature modifiers it added, and give the objects the parents they had "
      "before. Your own vertex groups and modifiers stay. An object you attached to an "
      "armature yourself is only taken off it, with its Armature modifier, vertex groups and "
      "parent, and the armature stays";

  ot->exec = armature_from_mesh_remove_exec;
  ot->poll = remove_poll;
  ot->ui = armature_from_mesh_remove_ui;
  ot->flag = OPTYPE_REGISTER | OPTYPE_UNDO;

  rna::StructBuilder srna = ot->srna;
  /* BFA - skip_save: on again at every new use, groups are not left behind by an old choice. */
  srna.add_bool("vertex_groups")
      .label("Vertex Groups")
      .description(
          "Also remove the vertex groups named like the bones from the objects you attached to an "
          "armature yourself")
      .default_value(true)
      .skip_save();
  /* What the modifier button was pressed on, kept for the redo panel. */
  for (const char *name : {"object_name", "armature_name"}) {
    srna.add_string(name).maxlength(MAX_ID_NAME - 2).hidden().skip_save();
  }
  /* For the poll of a redo, and for the redo panel. */
  for (const char *name : {"has_unbind", "has_groups"}) {
    srna.add_bool(name).default_value(false).hidden().skip_save();
  }
}

}  // namespace blender
