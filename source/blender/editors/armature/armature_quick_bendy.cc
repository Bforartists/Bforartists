/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Quick Bendy Bone (#7292), Bforartists only: operators and data writing.
 *
 * `ARMATURE_OT_quick_bendy_bone` turns a selected chain of bones into bendy bones with head and
 * tail controls, or grows one unit from the active bone. `ARMATURE_OT_quick_bendy_remove` makes
 * plain bones of units; the bones the chain had before are not stored anywhere and do not come
 * back. The decisions are in `quick_bendy_recipe.cc`, this file only reads and writes.
 *
 * Design and invariants:
 * - The result is plain data: bones, Stretch To constraints, bone collections, vertex groups and
 * the F-curves of the armature object. No drivers, no helper objects, no new DNA, so the file
 * opens and plays the same in Blender.
 * - Both operators change edit bones AND pose constraints AND vertex groups. An undo step pushed
 * in Armature Edit Mode only stores edit bones and could not take the rest back. So the operators
 * END IN POSE MODE: the step is then a full step that restores everything, and Pose Mode is where
 * the animator pulls the controls. Do not change the end mode without solving undo.
 * - Edit bones are written first, then the armature is flushed, then everything that needs pose
 *   channels. Edit bone pointers do not survive the flush, so later steps work by name.
 * - Every check that can refuse runs before the first change.
 * - Stretch To works in Pose Space: in World Space (the default) an uneven or mirrored object
 * scale shears the bone axes and the mesh changes shape at rest.
 * - Whatever pointed at a replaced bone (children, bone parented objects, constraints, custom
 *   handles) goes on with a new bone at the same place. What cannot follow is named in a report.
 * - Where no new bone can stand in for a replaced one without a change (a point on the curve
 * between two controls, or other axes), a hidden anchor bone holds the old place and rides on the
 * bendy bone through an Armature constraint. Follow B-Bone on the constraint of the user itself is
 * not enough: the curve of a merged chain misses the old joints, so its target would jump at rest.
 * Anchors are only made for something that needs one. An anchor has NO parent: the constraint
 * carries the whole transform of the bendy bone, a parent would add it twice.
 * - Only the bendy bones deform. A bendy bone is never the parent of its tail control (Stretch To
 *   would depend on itself).
 */

#include <algorithm>
#include <memory>
#include <string>

#include "MEM_guardedalloc.h"

#include "BLI_array.hh"
#include "BLI_function_ref.hh"
#include "BLI_listbase.hh"
#include "BLI_map.hh"
#include "BLI_math_base.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_matrix_c.hh"
#include "BLI_math_rotation_c.hh"
#include "BLI_math_vector.hh"
#include "BLI_math_vector_c.hh"
#include "BLI_set.hh"
#include "BLI_string.hh"
#include "BLI_string_utf8.hh"
#include "BLI_string_utils.hh"
#include "BLI_vector.hh"
#include "BLI_vector_set.hh"

#include "BLT_translation.hh"

#include "BKE_action.hh"
#include "BKE_anim_data.hh"
#include "BKE_armature.hh"
#include "BKE_constraint.h"
#include "BKE_context.hh"
#include "BKE_deform.hh"
#include "BKE_fcurve.hh"
#include "BKE_fcurve_driver.h"
#include "BKE_idprop.hh"
#include "BKE_layer.hh"
#include "BKE_lib_id.hh"
#include "BKE_library.hh"
#include "BKE_main.hh"
#include "BKE_modifier.hh"
#include "BKE_node.hh"
#include "BKE_object.hh"
#include "BKE_object_deform.h"
#include "BKE_report.hh"

#include "DNA_action_types.h"
#include "DNA_anim_types.h"
#include "DNA_armature_types.h"
#include "DNA_constraint_types.h"
#include "DNA_key_types.h"
#include "DNA_mesh_types.h"
#include "DNA_meshdata_types.h"
#include "DNA_modifier_types.h"
#include "DNA_node_types.h"
#include "DNA_object_types.h"
#include "DNA_particle_types.h"

#include "DEG_depsgraph.hh"
#include "DEG_depsgraph_build.hh"

#include "RNA_access.hh"
#include "RNA_builder.hh"
#include "RNA_prototypes.hh"

#include "ANIM_action.hh"
#include "ANIM_armature.hh"
#include "ANIM_bone_collections.hh"

#include "UI_interface_layout.hh"
#include "UI_resources.hh"

#include "WM_api.hh"
#include "WM_types.hh"

#include "ED_armature.hh"
#include "ED_object.hh"
#include "ED_outliner.hh"

#include "armature_intern.hh"
#include "quick_bendy_recipe.hh"

namespace blender {

namespace qb = ed::quick_bendy;

static constexpr const char *COLLECTION_CONTROLS = "Bendy Controls";
static constexpr const char *COLLECTION_DEFORM = "Bendy Deform";
static constexpr const char *COLLECTION_ANCHORS = "Bendy Anchors";
static constexpr const char *FOLLOW_NAME = "Bendy Follow";
static constexpr const char *STRETCH_NAME = "Bendy Stretch";
/* Theme color sets, the same meaning as in Armature from Mesh: center orange, left blue, right
 * red. Not green: that is how Pose Mode draws the bendy bones, as bones with a constraint. */
static constexpr int PALETTE_CENTER = 2, PALETTE_LEFT = 4, PALETTE_RIGHT = 1;

enum class Action : int { Auto = 0, Convert = 1, Grow = 2 };
enum class GrowFrom : int { Tail = 0, Head = 1 };

/* -------------------------------------------------------------------- */
/** \name Messages
 * \{ */

/** The status bar shows only the last report, so: summary first, warnings last. */
struct Messages {
  Vector<std::string> infos;
  Vector<std::string> warnings;

  void info(const std::string &text)
  {
    infos.append(text);
  }
  void warning(const std::string &text)
  {
    warnings.append(text);
  }
  void flush(ReportList *reports, const std::string &summary)
  {
    if (!summary.empty()) {
      BKE_report(reports, RPT_INFO, summary.c_str());
    }
    for (const std::string &text : infos) {
      BKE_report(reports, RPT_INFO, text.c_str());
    }
    for (const std::string &text : warnings) {
      BKE_report(reports, RPT_WARNING, text.c_str());
    }
  }
};

/** "a, b, c, d, e, f ..." */
static std::string name_list(const Span<std::string> names)
{
  Vector<std::string> sorted(names);
  std::sort(sorted.begin(), sorted.end());
  std::string text;
  for (const int i : IndexRange(std::min<int64_t>(sorted.size(), 6))) {
    text += (i ? ", " : "") + sorted[i];
  }
  if (sorted.size() > 6) {
    text += " ...";
  }
  return text;
}

static std::string format(const char *pattern, const int a)
{
  char buffer[512];
  SNPRINTF_UTF8(buffer, pattern, a);
  return buffer;
}

static std::string format(const char *pattern, const int a, const int b)
{
  char buffer[512];
  SNPRINTF_UTF8(buffer, pattern, a, b);
  return buffer;
}

static std::string format(const char *pattern, const std::string &a)
{
  char buffer[1024];
  SNPRINTF_UTF8(buffer, pattern, a.c_str());
  return buffer;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Reading
 * \{ */

/** All objects that use this armature data, each has its own pose. */
static Vector<Object *> armature_users(Main &bmain, const bArmature &arm)
{
  Vector<Object *> users;
  for (Object &ob : bmain.objects) {
    if (ob.type == OB_ARMATURE && ob.data == id_cast<const ID *>(&arm)) {
      users.append(&ob);
    }
  }
  return users;
}

static bool is_deformed_by(const Object &ob, const Set<Object *> &users)
{
  VirtualModifierData virtual_data;
  for (ModifierData *md = BKE_modifiers_get_virtual_modifierlist(&ob, &virtual_data); md;
       md = md->next)
  {
    if (md->type == eModifierType_Armature &&
        users.contains(reinterpret_cast<ArmatureModifierData *>(md)->object))
    {
      return true;
    }
  }
  return false;
}

/** Meshes deformed by the armature, one object per mesh data. */
static Vector<Object *> bound_meshes(Main &bmain, const Span<Object *> armature_objects)
{
  Set<Object *> users;
  users.add_multiple(armature_objects);
  Set<const ID *> seen;
  Vector<Object *> meshes;
  for (Object &ob : bmain.objects) {
    if (ob.type == OB_MESH && ob.data && is_deformed_by(ob, users) && seen.add(ob.data)) {
      meshes.append(&ob);
    }
  }
  return meshes;
}

/** Lattices and Grease Pencil bound to one of `bones`: their weights are not moved. */
static void find_other_bound(Main &bmain,
                             const Span<Object *> armature_objects,
                             const Set<std::string> &bones,
                             VectorSet<std::string> &r_names)
{
  Set<Object *> users;
  users.add_multiple(armature_objects);
  for (Object &ob : bmain.objects) {
    if (ob.type == OB_MESH || !BKE_object_supports_vertex_groups(&ob) ||
        !is_deformed_by(ob, users))
    {
      continue;
    }
    for (const bDeformGroup &group : *BKE_object_defgroup_list(&ob)) {
      if (bones.contains(group.name)) {
        r_names.add(ob.id.name + 2);
        break;
      }
    }
  }
}

/** Snapshot of the edit bones, in list order. */
static void snap_armature(const bArmature &arm,
                          Vector<EditBone *> &r_ebones,
                          Vector<qb::BoneSnap> &r_snaps)
{
  Map<const EditBone *, int> index;
  for (EditBone &eb : *arm.edbo) {
    index.add(&eb, int(r_ebones.size()));
    r_ebones.append(&eb);
  }
  for (EditBone *eb : r_ebones) {
    float mat[3][3];
    ED_armature_ebone_to_mat3(eb, mat);
    qb::BoneSnap snap;
    snap.name = eb->name;
    snap.head = eb->head;
    snap.tail = eb->tail;
    snap.zaxis = float3(mat[2]);
    snap.parent = eb->parent ? index.lookup_default(eb->parent, -1) : -1;
    /* Many rigs (Mixamo style) parent without the Connected flag although the head sits on the
     * parent's tail: a gap under 0.2 % of the parent's length counts as connected too. */
    snap.connected = eb->flag & BONE_CONNECTED;
    if (eb->parent && !snap.connected) {
      const float length = len_v3v3(eb->parent->head, eb->parent->tail);
      snap.connected = len_v3v3(eb->head, eb->parent->tail) < std::max(1e-5f, 0.002f * length);
    }
    r_snaps.append(std::move(snap));
  }
}

/** A control: a custom handle of another bone, or a non-deforming bone of the controls collection.
 */
static bool is_control(const bArmature &arm, const EditBone &bone)
{
  for (const EditBone &other : *arm.edbo) {
    if (&other != &bone && (other.bbone_prev == &bone || other.bbone_next == &bone)) {
      return true;
    }
  }
  if (bone.flag & BONE_NO_DEFORM) {
    for (const BoneCollectionReference &ref : bone.bone_collections) {
      if (STREQ(ref.bcoll->name, COLLECTION_CONTROLS)) {
        return true;
      }
    }
  }
  return false;
}

static bool is_anchor(const EditBone &bone);

/** Within rounding of each other, for bones of about this length. */
static bool same_place(const float a[3], const float b[3], const float length)
{
  return len_v3v3(a, b) < std::max(1e-5f, 1e-4f * length);
}

/** Already a part of a bendy unit (or a hand-made bendy bone): never converted again. */
static bool is_part_of_unit(const bArmature &arm, const EditBone &bone)
{
  return bone.segments > 1 || bone.bbone_prev || bone.bbone_next || is_control(arm, bone) ||
         is_anchor(bone);
}

/** Selected bones the user can see. In Pose Mode `pose_selection` holds the pose selection. */
static Vector<EditBone *> selected_bones(const bArmature &arm,
                                         const Set<std::string> *pose_selection)
{
  Vector<EditBone *> bones;
  for (EditBone &eb : *arm.edbo) {
    bool selected;
    if (pose_selection) {
      selected = pose_selection->contains(eb.name);
    }
    else {
      selected = ((eb.flag & BONE_SELECTED) ||
                  ((eb.flag & BONE_ROOTSEL) && (eb.flag & BONE_TIPSEL))) &&
                 animrig::bone_is_visible(&arm, &eb);
    }
    if (selected) {
      bones.append(&eb);
    }
  }
  return bones;
}

/** The pose selection is separate from the edit bone flags, read it before entering edit mode. */
static Set<std::string> read_pose_selection(Object &ob)
{
  Set<std::string> names;
  const bArmature &arm = *id_cast<const bArmature *>(ob.data);
  for (bPoseChannel &pchan : ob.pose->chanbase) {
    if ((pchan.flag & POSE_SELECTED) && animrig::bone_is_visible(&arm, pchan.bone_get(ob))) {
      names.add(pchan.name);
    }
  }
  return names;
}

/** Add the other side of every bone. */
static void add_mirrored(const bArmature &arm, Vector<EditBone *> &bones)
{
  Set<EditBone *> present;
  present.add_multiple(bones);
  const int original = int(bones.size());
  for (const int i : IndexRange(original)) {
    EditBone *mirrored = ED_armature_ebone_get_mirrored(arm.edbo, bones[i]);
    if (mirrored && present.add(mirrored)) {
      bones.append(mirrored);
    }
  }
}

static bool use_mirror(const Object &ob, const bArmature &arm, const bool from_pose)
{
  return (arm.flag & ARM_MIRROR_EDIT) ||
         (from_pose && ob.pose && (ob.pose->flag & POSE_MIRROR_EDIT));
}

/** Median distance of the vertices mainly weighted to the chain from its center line, 0 unknown.
 */
static float measure_radius(const Object &arm_ob,
                            const Span<Object *> meshes,
                            const Span<qb::BoneSnap> snaps,
                            const qb::Chain &chain)
{
  Vector<float3> points = {snaps[chain.bones.first()].head};
  for (const int i : chain.bones) {
    points.append(snaps[i].tail);
  }
  float arm_inverse[4][4];
  invert_m4_m4(arm_inverse, arm_ob.object_to_world().ptr());

  Vector<float> distances;
  for (Object *ob : meshes) {
    const Mesh &mesh = *id_cast<const Mesh *>(ob->data);
    Set<int> groups;
    for (const int i : chain.bones) {
      const int index = BKE_object_defgroup_name_index(ob, snaps[i].name.c_str());
      if (index != -1) {
        groups.add(index);
      }
    }
    const Span<MDeformVert> dverts = mesh.deform_verts();
    if (groups.is_empty() || dverts.is_empty()) {
      continue;
    }
    Vector<int> verts;
    for (const int v : dverts.index_range()) {
      float weight = 0.0f;
      for (const MDeformWeight &dw : Span<MDeformWeight>(dverts[v].dw, dverts[v].totweight)) {
        if (groups.contains(dw.def_nr)) {
          weight += dw.weight;
        }
      }
      if (weight > 0.5f) {
        verts.append(v);
      }
    }
    if (verts.is_empty()) {
      continue;
    }
    const int step = verts.size() > 4000 ? std::max<int>(1, int(verts.size() / 4000)) : 1;
    float to_armature[4][4];
    mul_m4_m4m4(to_armature, arm_inverse, ob->object_to_world().ptr());
    const Span<float3> positions = mesh.vert_positions();
    for (int i = 0; i < verts.size(); i += step) {
      float co[3];
      mul_v3_m4v3(co, to_armature, positions[verts[i]]);
      const float3 p(co);
      float best = 1e30f;
      for (const int s : points.index_range().drop_back(1)) {
        const float3 ab = points[s + 1] - points[s];
        const float t = std::clamp(
            math::dot(p - points[s], ab) / std::max(math::length_squared(ab), 1e-18f), 0.0f, 1.0f);
        best = std::min(best, math::distance(p, points[s] + ab * t));
      }
      distances.append(best);
    }
  }
  if (distances.is_empty()) {
    return 0.0f;
  }
  std::sort(distances.begin(), distances.end());
  const int64_t n = distances.size();
  return n % 2 ? distances[n / 2] : 0.5f * (distances[n / 2 - 1] + distances[n / 2]);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Edit Bone Writing
 * \{ */

/** A newly written bone. */
struct NewBone {
  EditBone *bone = nullptr;
  float3 head;
  float3 tail;
  bool control = false;
};

/** The color set of a control, by the side its name ends with. */
static int control_palette(const StringRef name)
{
  std::string base, side;
  qb::split_side(name, base, side);
  if (side.size() < 2) {
    return PALETTE_CENTER;
  }
  return ELEM(side[1], 'L', 'l') ? PALETTE_LEFT : PALETTE_RIGHT;
}

/** The new bone nearest to `point`. A control wins a tie: what hung on a joint hangs on it. */
static EditBone *nearest_new(const Span<NewBone> bones, const float3 &point)
{
  EditBone *best = nullptr;
  float best_distance = 1e30f;
  float length = 0.0f;
  for (const NewBone &b : bones) {
    length += math::distance(b.head, b.tail);
  }
  const float tolerance = std::max(1e-6f, 1e-5f * length);
  for (const NewBone &b : bones) {
    const float3 ab = b.tail - b.head;
    const float t = std::clamp(
        math::dot(point - b.head, ab) / std::max(math::length_squared(ab), 1e-18f), 0.0f, 1.0f);
    const float d = math::distance(point, b.head + ab * t);
    if (d < best_distance - tolerance || (std::abs(d - best_distance) <= tolerance && b.control)) {
      best = b.bone;
      best_distance = d;
    }
  }
  return best;
}

static EditBone *add_bone(bArmature &arm,
                          const std::string &name,
                          const float3 &head,
                          const float3 &tail,
                          const float3 &zref)
{
  EditBone *eb = ED_armature_ebone_add(&arm, name.c_str());
  copy_v3_v3(eb->head, head);
  copy_v3_v3(eb->tail, tail);
  eb->roll = ED_armature_ebone_roll_to_vector(eb, zref, false);
  eb->flag &= ~BONE_TIPSEL;
  return eb;
}

/** Show `eb` in the bone collections of `source` too. Controls keep to their own collection. */
static void copy_collections(const EditBone &source, EditBone &eb)
{
  for (const BoneCollectionReference &ref : source.bone_collections) {
    if (!STREQ(ref.bcoll->name, COLLECTION_CONTROLS)) {
      ANIM_armature_bonecoll_assign_editbone(ref.bcoll, &eb);
    }
  }
}

/** Get or create a collection that shows the new bones. */
static BoneCollection *ensure_collection(bArmature &arm, const char *name)
{
  BoneCollection *collection = ANIM_armature_bonecoll_get_by_name(&arm, name);
  if (!collection) {
    collection = ANIM_armature_bonecoll_new(&arm, name, -1);
  }
  ANIM_bonecoll_show(&arm, collection);
  /* With any collection solo'd, the others are hidden: the new units would seem to be gone. */
  if (arm.flag & ARM_BCOLL_SOLO_ACTIVE) {
    ANIM_armature_bonecoll_solo_set(&arm, collection, true);
  }
  return collection;
}

/** A bone placed to hold the place of a replaced one, see #anchor_bone. */
static bool is_anchor(const EditBone &bone)
{
  if (!(bone.flag & BONE_NO_DEFORM)) {
    return false;
  }
  for (const BoneCollectionReference &ref : bone.bone_collections) {
    if (STREQ(ref.bcoll->name, COLLECTION_ANCHORS)) {
      return true;
    }
  }
  return false;
}

/** The length of the longest bone outside the tool's own that starts or ends at `point`. */
static float longest_bone_at(const bArmature &arm,
                             const float3 &point,
                             const float chain_length,
                             const Set<const EditBone *> &replaced)
{
  float longest = 0.0f;
  for (const EditBone &eb : *arm.edbo) {
    if (replaced.contains(&eb) || is_part_of_unit(arm, eb)) {
      continue;
    }
    const float length = len_v3v3(eb.head, eb.tail);
    if (same_place(eb.head, point, chain_length) || same_place(eb.tail, point, chain_length)) {
      longest = std::max(longest, length);
    }
  }
  return longest;
}

/**
 * Create the edit bones of one plan. `control_parent` is what the first control hangs from,
 * `reuse_head` an existing control used as the head control. Returns the controls.
 */
static void write_plan(bArmature &arm,
                       const qb::ChainPlan &plan,
                       const qb::Params &params,
                       const float radius,
                       EditBone *control_parent,
                       EditBone *reuse_head,
                       const Set<const EditBone *> &replaced,
                       Vector<NewBone> &r_created,
                       Vector<EditBone *> &r_controls,
                       Vector<EditBone *> &r_bendy)
{
  BoneCollection *control_collection = params.controls ?
                                           ensure_collection(arm, COLLECTION_CONTROLS) :
                                           nullptr;
  BoneCollection *deform_collection = ensure_collection(arm, COLLECTION_DEFORM);
  const float thickness = radius > 0.0f ? radius : plan.length / 40.0f;
  const float display = std::max(thickness * 0.5f, 1e-4f);

  if (params.controls) {
    for (const int j : plan.bounds.index_range()) {
      if (j == 0 && reuse_head) {
        r_controls.append(reuse_head);
        continue;
      }
      const qb::Boundary &b = plan.bounds[j];
      float unit_length = 0.0f;
      for (const qb::Unit &unit : plan.units) {
        if (ELEM(j, unit.b0, unit.b1)) {
          unit_length = std::max(unit_length, unit.length);
        }
      }
      /* A control must be grabbed although a hand or another bone starts at the same joint. Where
       * bones overlap, a click takes the one whose surface is nearest to the eye: the control is a
       * box thicker than that bone's root and than the bendy bone, and no longer than half of that
       * bone, so the bone stays clickable beyond it. (Joint and envelope balls do not count there,
       * Blender picks them at their center.) Plain B-Bone data, the file looks the same anywhere.
       */
      const float outer = longest_bone_at(arm, b.pos, plan.length, replaced);
      float width = std::max({1.35f * display, 0.15f * outer, 1e-4f});
      float control_length = std::max({b.control_length, width, 1e-4f});
      if (outer > 0.0f) {
        control_length = std::min(control_length, std::max(0.5f * outer, 1e-4f));
      }
      EditBone *eb = add_bone(arm, b.name, b.pos, b.pos + b.tangent * control_length, b.zref);
      eb->flag |= BONE_NO_DEFORM;
      eb->xwidth = eb->zwidth = width;
      eb->color.palette_index = control_palette(b.name);
      eb->drawtype = ARM_DRAW_TYPE_B_BONE;
      ANIM_armature_bonecoll_assign_editbone(control_collection, eb);
      eb->parent = j == 0 ? control_parent : r_controls[j - 1];
      r_controls.append(eb);
      r_created.append({eb, float3(eb->head), float3(eb->tail), true});
    }
  }

  EditBone *previous = nullptr;
  for (const qb::Unit &unit : plan.units) {
    const qb::Boundary &b0 = plan.bounds[unit.b0];
    const qb::Boundary &b1 = plan.bounds[unit.b1];
    const float3 chord = b1.pos - b0.pos;
    float3 zref = b0.zref + b1.zref;
    zref -= math::normalize(chord) * math::dot(zref, math::normalize(chord));
    if (math::length(zref) < 1e-6f) {
      zref = b0.zref;
    }
    EditBone *eb = add_bone(arm, unit.name, b0.pos, b1.pos, math::normalize(zref));
    eb->segments = short(unit.segments);
    eb->xwidth = eb->zwidth = display;
    eb->ease1 = unit.ease_in;
    eb->ease2 = unit.ease_out;
    /* Vertices pick their segment along the curve, not along the straight chord. */
    eb->bbone_mapping_mode = BBONE_MAPPING_CURVED;
    /* The bend is only visible in B-Bone display. Set per bone, the rest of the rig keeps its
     * look.
     */
    eb->drawtype = ARM_DRAW_TYPE_B_BONE;
    ANIM_armature_bonecoll_assign_editbone(deform_collection, eb);
    if (params.controls) {
      eb->parent = r_controls[unit.b0];
      eb->bbone_prev_type = eb->bbone_next_type = params.handle_type == qb::HandleType::Tangent ?
                                                      BBONE_HANDLE_TANGENT :
                                                      BBONE_HANDLE_ABSOLUTE;
      eb->bbone_prev = r_controls[unit.b0];
      eb->bbone_next = r_controls[unit.b1];
    }
    else {
      /* No controls: a plain connected chain of bendy bones, the neighbors are the handles. */
      if (previous) {
        eb->parent = previous;
        eb->flag |= BONE_CONNECTED;
      }
      else {
        eb->parent = control_parent;
      }
    }
    previous = eb;
    r_bendy.append(eb);
    r_created.append({eb, float3(eb->head), float3(eb->tail), false});
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Selection
 * \{ */

static void deselect_edit_bones(bArmature &arm)
{
  for (EditBone &eb : *arm.edbo) {
    eb.flag &= ~(BONE_SELECTED | BONE_ROOTSEL | BONE_TIPSEL);
  }
}

static void select_edit_bone(EditBone &eb)
{
  eb.flag |= BONE_SELECTED | BONE_ROOTSEL | BONE_TIPSEL;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Animation
 * \{ */

/** The F-curves the object plays: the channels of its action slot. */
static animrig::Channelbag *object_channelbag(Object &ob, animrig::Action **r_action = nullptr)
{
  AnimData *adt = BKE_animdata_from_id(&ob.id);
  if (!adt || !adt->action) {
    return nullptr;
  }
  animrig::Action &action = adt->action->wrap();
  if (r_action) {
    *r_action = &action;
  }
  return animrig::channelbag_for_action_slot(action, adt->slot_handle);
}

static std::string bone_path_prefix(const StringRef bone)
{
  return "pose.bones[\"" + BLI_str_escape(bone) + "\"]";
}

/** The names among `bones` that have F-curves in `channels`. */
static void keyed_bones(const Span<FCurve *> fcurves,
                        const Set<std::string> &bones,
                        VectorSet<std::string> &r_keyed)
{
  for (const std::string &name : bones) {
    const std::string prefix = bone_path_prefix(name);
    for (const FCurve *fcu : fcurves) {
      if (fcu->rna_path().startswith(prefix)) {
        r_keyed.add(name);
        break;
      }
    }
  }
}

/** Transform values of a pose channel that is about to be removed. */
struct StaticPose {
  eRotationModes rotmode = ROT_MODE_QUAT;
  float loc[3], scale[3], quat[4], eul[3], axis[3], angle;
};

struct KeyMove {
  std::string new_name;
  /** Rest rotation of the old bone seen from the new bone: a pure rotation about the shared joint.
   */
  float to_new[3][3];
};

static StaticPose static_pose(const bPoseChannel &pchan)
{
  StaticPose pose;
  pose.rotmode = pchan.rotmode;
  copy_v3_v3(pose.loc, pchan.loc);
  copy_v3_v3(pose.scale, pchan.scale);
  copy_qt_qt(pose.quat, pchan.quat);
  copy_v3_v3(pose.eul, pchan.eul);
  copy_v3_v3(pose.axis, pchan.rotAxis);
  pose.angle = pchan.rotAngle;
  return pose;
}

static bool is_rest_pose(const StaticPose &st)
{
  float quat[4];
  if (st.rotmode == ROT_MODE_QUAT) {
    copy_qt_qt(quat, st.quat);
  }
  else if (st.rotmode == ROT_MODE_AXISANGLE) {
    axis_angle_to_quat(quat, st.axis, st.angle);
  }
  else {
    eulO_to_quat(quat, st.eul, st.rotmode);
  }
  normalize_qt(quat);
  const float one[3] = {1.0f, 1.0f, 1.0f};
  return len_v3(st.loc) < 1e-6f && compare_v3v3(st.scale, one, 1e-5f) &&
         std::abs(quat[0]) > 1.0f - 1e-7f;
}

/** The old bone's local transform at `frame`: static values overridden by the curves. */
static void old_local(const StaticPose &st,
                      const Map<std::string, Map<int, FCurve *>> &channels,
                      const float frame,
                      float r_loc[3],
                      float r_quat[4])
{
  const auto values = [&](const char *property, const Span<float> base, MutableSpan<float> r) {
    r.copy_from(base);
    if (const Map<int, FCurve *> *curves = channels.lookup_ptr(property)) {
      for (const auto item : curves->items()) {
        if (item.key >= 0 && item.key < r.size()) {
          r[item.key] = evaluate_fcurve(item.value, frame);
        }
      }
    }
  };
  values("location", Span<float>(st.loc, 3), MutableSpan<float>(r_loc, 3));
  if (st.rotmode == ROT_MODE_QUAT) {
    values("rotation_quaternion", Span<float>(st.quat, 4), MutableSpan<float>(r_quat, 4));
    if (dot_qtqt(r_quat, r_quat) > 1e-24f) {
      normalize_qt(r_quat);
    }
  }
  else if (st.rotmode == ROT_MODE_AXISANGLE) {
    float base[4] = {st.angle, st.axis[0], st.axis[1], st.axis[2]};
    float value[4];
    values("rotation_axis_angle", Span<float>(base, 4), MutableSpan<float>(value, 4));
    if (len_v3(value + 1) > 1e-12f) {
      axis_angle_to_quat(r_quat, value + 1, value[0]);
    }
    else {
      unit_qt(r_quat);
    }
  }
  else {
    float euler[3];
    values("rotation_euler", Span<float>(st.eul, 3), MutableSpan<float>(euler, 3));
    eulO_to_quat(r_quat, euler, st.rotmode);
  }
}

/** True when both bones have the same axes at rest: every channel can be taken over as it is. */
static bool same_axes(const KeyMove &move, float r_rotation[4])
{
  mat3_to_quat(r_rotation, move.to_new);
  /* The vector part: the cosine of a small angle is 1.0 in float precision. */
  return len_v3(r_rotation + 1) < 1e-4f;
}

/** Give the new bones the pose their old bone had, in the same rotation mode. */
static void move_pose(Object &ob,
                      const Map<std::string, KeyMove> &moves,
                      const Map<std::string, StaticPose> &statics,
                      Set<std::string> &r_moved,
                      VectorSet<std::string> &r_scale)
{
  for (const auto item : moves.items()) {
    const StaticPose *st = statics.lookup_ptr(item.key);
    bPoseChannel *pchan = BKE_pose_channel_find_name(ob.pose, item.value.new_name.c_str());
    if (!st || !pchan) {
      continue;
    }
    r_moved.add(item.key);
    pchan->rotmode = st->rotmode;
    float rotation[4];
    if (same_axes(item.value, rotation)) {
      copy_v3_v3(pchan->loc, st->loc);
      copy_v3_v3(pchan->scale, st->scale);
      copy_qt_qt(pchan->quat, st->quat);
      copy_v3_v3(pchan->eul, st->eul);
      copy_v3_v3(pchan->rotAxis, st->axis);
      pchan->rotAngle = st->angle;
      continue;
    }
    float loc[3], quat[4], turned[4], inverse[4];
    old_local(*st, {}, 0.0f, loc, quat);
    mul_v3_m3v3(pchan->loc, item.value.to_new, loc);
    conjugate_qt_qt(inverse, rotation);
    mul_qt_qtqt(turned, rotation, quat);
    mul_qt_qtqt(quat, turned, inverse);
    if (st->rotmode == ROT_MODE_QUAT) {
      copy_qt_qt(pchan->quat, quat);
    }
    else if (st->rotmode == ROT_MODE_AXISANGLE) {
      quat_to_axis_angle(pchan->rotAxis, &pchan->rotAngle, quat);
    }
    else {
      quat_to_eulO(pchan->eul, st->rotmode, quat);
    }
    const float one[3] = {1.0f, 1.0f, 1.0f};
    if (!compare_v3v3(st->scale, one, 1e-5f)) {
      r_scale.add(item.key);
    }
  }
}

/** The keys of one frame, taken over by every new curve of a property. */
struct KeyFrame {
  float frame;
  /** The type of key and segment, Bezier where the old curves disagree. */
  BezTriple source;
};

/** The frames the old curves of a bone have keys (or baked samples) on. */
static Vector<KeyFrame> key_frames(const Span<FCurve *> curves)
{
  Vector<KeyFrame> frames;
  const auto add = [&](const float frame, const BezTriple *bezt) {
    BezTriple source = {};
    if (bezt) {
      source = *bezt;
    }
    else {
      source.ipo = BEZT_IPO_LIN;
    }
    for (KeyFrame &key : frames) {
      if (std::abs(key.frame - frame) < 1e-3f) {
        if (key.source.ipo != source.ipo || key.source.easing != source.easing) {
          key.source.ipo = BEZT_IPO_BEZ;
          key.source.easing = BEZT_IPO_EASE_AUTO;
        }
        return;
      }
    }
    frames.append({frame, source});
  };
  for (const FCurve *fcu : curves) {
    for (const int k : IndexRange(fcu->totvert)) {
      if (fcu->bezt) {
        add(fcu->bezt[k].vec[1][0], &fcu->bezt[k]);
      }
      else if (fcu->fpt) {
        add(fcu->fpt[k].vec[0], nullptr);
      }
    }
  }
  std::sort(frames.begin(), frames.end(), [](const KeyFrame &a, const KeyFrame &b) {
    return a.frame < b.frame;
  });
  return frames;
}

/**
 * True when the curves have the same keys, handle times and kinds of segment. A sum of such curves
 * is exactly the curve with the summed values and handles, at every frame between the keys too.
 */
static bool same_timing(const Span<const FCurve *> curves)
{
  const FCurve *first = nullptr;
  for (const FCurve *fcu : curves) {
    if (!fcu) {
      continue;
    }
    if (!fcu->bezt) {
      return false;
    }
    if (!first) {
      first = fcu;
      continue;
    }
    if (fcu->totvert != first->totvert || fcu->extend != first->extend) {
      return false;
    }
    for (const int k : IndexRange(fcu->totvert)) {
      const BezTriple &a = first->bezt[k];
      const BezTriple &b = fcu->bezt[k];
      if (a.ipo != b.ipo || a.easing != b.easing || a.back != b.back ||
          std::abs(a.vec[1][0] - b.vec[1][0]) > 1e-4f ||
          std::abs(a.vec[0][0] - b.vec[0][0]) > 1e-3f ||
          std::abs(a.vec[2][0] - b.vec[2][0]) > 1e-3f)
      {
        return false;
      }
    }
  }
  return first != nullptr;
}

/** A curve of the new bone, emptied and ready for `keys_num` keys. */
static FCurve &new_curve(animrig::Channelbag &channels,
                         Main &bmain,
                         const std::string &path,
                         const int array_index,
                         const PropertySubType subtype,
                         const std::string &group,
                         const int keys_num)
{
  FCurve &fcu = channels.fcurve_ensure(
      &bmain, {path, array_index, PROP_FLOAT, subtype, std::optional<StringRefNull>(group)});
  BKE_fcurve_bezt_resize(fcu, keys_num);
  return fcu;
}

/**
 * The new curves of a property whose new components are sums of the old ones (location,
 * quaternion: a turned rest frame is a linear map on both). Keys, handles and segment types are
 * those of the old curves, so the motion is the same at every frame. `missing` are the values of
 * the components that have no curve.
 */
static void sum_curves(animrig::Channelbag &channels,
                       Main &bmain,
                       const std::string &path,
                       const PropertySubType subtype,
                       const std::string &group,
                       const Span<const FCurve *> old,
                       const Span<float> missing,
                       const float matrix[4][4],
                       const bool keep_cycles)
{
  const FCurve *model = nullptr;
  for (const FCurve *fcu : old) {
    model = model ? model : fcu;
  }
  const int keys_num = model->totvert;
  const int size = int(old.size());
  for (const int i : IndexRange(size)) {
    FCurve &fcu = new_curve(channels, bmain, path, i, subtype, group, keys_num);
    for (const int k : IndexRange(keys_num)) {
      BezTriple &bezt = fcu.bezt[k];
      bezt = model->bezt[k];
      bool free = false;
      for (const int h : IndexRange(3)) {
        float value = 0.0f;
        for (const int j : IndexRange(size)) {
          value += matrix[j][i] * (old[j] ? old[j]->bezt[k].vec[h][1] : missing[j]);
        }
        bezt.vec[h][1] = value;
      }
      /* The handles are given: an automatic type would compute other ones. */
      for (const int j : IndexRange(size)) {
        if (old[j]) {
          const BezTriple &b = old[j]->bezt[k];
          free |= ELEM(b.h1, HD_FREE, HD_VECT) || ELEM(b.h2, HD_FREE, HD_VECT);
        }
      }
      bezt.h1 = bezt.h2 = free ? HD_FREE : HD_ALIGN;
    }
    fcu.extend = model->extend;
    if (keep_cycles && BLI_listbase_is_empty(&fcu.modifiers)) {
      copy_fmodifiers(&fcu.modifiers, &model->modifiers);
    }
    BKE_fcurve_handles_recalc(fcu);
  }
}

/** True when every curve has the same Cycles modifier or none has any: those survive a sum. */
static bool same_cycles(const Span<const FCurve *> curves)
{
  const FModifier *model = nullptr;
  bool first = true;
  for (const FCurve *fcu : curves) {
    if (!fcu) {
      continue;
    }
    const FModifier *fcm = fcu->modifiers.first();
    if (fcm && (fcm->type != FMODIFIER_TYPE_CYCLES || fcm->next ||
                (fcm->flag & (FMODIFIER_FLAG_RANGERESTRICT | FMODIFIER_FLAG_USEINFLUENCE))))
    {
      return false;
    }
    if (first) {
      model = fcm;
      first = false;
      continue;
    }
    if (bool(model) != bool(fcm)) {
      return false;
    }
    if (model) {
      const FMod_Cycles *a = static_cast<const FMod_Cycles *>(model->data);
      const FMod_Cycles *b = static_cast<const FMod_Cycles *>(fcm->data);
      if (a->before_mode != b->before_mode || a->after_mode != b->after_mode ||
          a->before_cycles != b->before_cycles || a->after_cycles != b->after_cycles)
      {
        return false;
      }
    }
  }
  return true;
}

/**
 * New keys on the given frames. The handles are fitted to the slope that `value_at` has on each
 * side of a key, so the motion between the keys stays close to the converted motion.
 */
static Vector<FCurve *> set_keys(
    animrig::Channelbag &channels,
    Main &bmain,
    const std::string &path,
    const PropertySubType subtype,
    const std::string &group,
    const Span<KeyFrame> frames,
    const int components,
    const FunctionRef<void(float frame, const float *near, float *r_value)> value_at,
    const FCurve *model)
{
  const int keys_num = int(frames.size());
  Vector<float> values(keys_num * components);
  Vector<float> slopes(keys_num * components * 2, 0.0f);
  for (const int k : IndexRange(keys_num)) {
    float *value = &values[k * components];
    value_at(frames[k].frame, k ? &values[(k - 1) * components] : nullptr, value);
    for (const int side : IndexRange(2)) {
      const int other = k + (side ? 1 : -1);
      if (other < 0 || other >= keys_num) {
        continue;
      }
      const float step = (frames[other].frame - frames[k].frame) * 0.01f;
      float next[4];
      value_at(frames[k].frame + step, value, next);
      for (const int i : IndexRange(components)) {
        slopes[(k * 2 + side) * components + i] = (next[i] - value[i]) / step;
      }
    }
  }
  Vector<FCurve *> curves;
  for (const int i : IndexRange(components)) {
    FCurve &fcu = new_curve(channels, bmain, path, i, subtype, group, keys_num);
    curves.append(&fcu);
    for (const int k : IndexRange(keys_num)) {
      BezTriple &bezt = fcu.bezt[k];
      const float frame = frames[k].frame;
      const float value = values[k * components + i];
      bezt = frames[k].source;
      /* The first and last key have one neighbor, the outer handle continues its slope. */
      const int left = (k > 0) ? 0 : 1;
      const int right = (k < keys_num - 1) ? 1 : 0;
      const float slope_left = slopes[(k * 2 + left) * components + i];
      const float slope_right = slopes[(k * 2 + right) * components + i];
      const float before = k ? (frame - frames[k - 1].frame) / 3.0f : 1.0f;
      const float after = (k < keys_num - 1) ? (frames[k + 1].frame - frame) / 3.0f : 1.0f;
      bezt.vec[1][0] = frame;
      bezt.vec[1][1] = value;
      bezt.vec[0][0] = frame - before;
      bezt.vec[0][1] = value - slope_left * before;
      bezt.vec[2][0] = frame + after;
      bezt.vec[2][1] = value + slope_right * after;
      bezt.h1 = bezt.h2 = (std::abs(slope_left - slope_right) < 1e-4f) ? HD_ALIGN : HD_FREE;
    }
    if (model) {
      fcu.extend = model->extend;
      if (BLI_listbase_is_empty(&fcu.modifiers)) {
        copy_fmodifiers(&fcu.modifiers, &model->modifiers);
      }
    }
    BKE_fcurve_handles_recalc(fcu);
  }
  return curves;
}

/**
 * Hand the F-curves of replaced bones to their new controls. The controls are chained like the old
 * bones, so re-expressing each local transform in the control's rest frame keeps the motion. Runs
 * after `move_pose`, which set the values that are not animated. Keys stay on the frames they were
 * on. When both frames are the same the curves are only renamed. Location and quaternion curves
 * with matching timing are summed into the new frame, exact at every frame. Everything else
 * (Euler angles, keys on different frames per component) is converted on the key frames, with a
 * key in between only where the motion would drift away from the old one.
 */
static void move_keys(Main &bmain,
                      Object &ob,
                      const Map<std::string, KeyMove> &moves,
                      const Map<std::string, StaticPose> &statics,
                      VectorSet<std::string> &r_moved,
                      VectorSet<std::string> &r_resampled,
                      VectorSet<std::string> &r_scale,
                      VectorSet<std::string> &r_other,
                      VectorSet<std::string> &r_modifiers)
{
  animrig::Action *action = nullptr;
  animrig::Channelbag *channels = object_channelbag(ob, &action);
  if (!channels) {
    return;
  }
  for (const auto move_item : moves.items()) {
    const std::string &old_name = move_item.key;
    const KeyMove &move = move_item.value;
    const std::string prefix = bone_path_prefix(old_name) + ".";
    Vector<std::pair<std::string, FCurve *>> items;
    for (FCurve *fcu : channels->fcurves()) {
      const StringRef path = fcu->rna_path();
      if (!path.startswith(prefix)) {
        continue;
      }
      const std::string property = path.drop_prefix(int64_t(prefix.size()));
      if (property.find_first_of(".[") == std::string::npos) {
        items.append({property, fcu});
      }
    }
    if (items.is_empty()) {
      continue;
    }
    const StaticPose *st = statics.lookup_ptr(old_name);
    bPoseChannel *pchan = BKE_pose_channel_find_name(ob.pose, move.new_name.c_str());
    if (!st || !pchan) {
      continue;
    }

    float rotation[4];
    const bool identity = same_axes(move, rotation);
    float rotation_inverse[4];
    conjugate_qt_qt(rotation_inverse, rotation);
    const std::string new_prefix = bone_path_prefix(move.new_name) + ".";

    if (identity) {
      /* Same axes: only the name changes, any rotation mode, scale and modifiers stay. */
      bActionGroup &group = channels->channel_group_ensure(move.new_name);
      for (const auto &[property, fcu] : items) {
        fcu->rna_path_set(new_prefix + property);
        channels->fcurve_assign_to_channel_group(*fcu, group);
      }
      r_moved.add(old_name);
      continue;
    }

    const char *rotation_property = st->rotmode == ROT_MODE_QUAT      ? "rotation_quaternion" :
                                    st->rotmode == ROT_MODE_AXISANGLE ? "rotation_axis_angle" :
                                                                        "rotation_euler";
    Map<std::string, Map<int, FCurve *>> sampled;
    Vector<FCurve *> used;
    for (const auto &[property, fcu] : items) {
      if (property == rotation_property || property == "location") {
        sampled.lookup_or_add_default(property).add_overwrite(fcu->array_index, fcu);
        used.append(fcu);
      }
      else if (property == "scale") {
        r_scale.add(old_name);
      }
      else {
        r_other.add(old_name);
      }
    }
    if (used.is_empty()) {
      continue;
    }
    const Vector<KeyFrame> frames = key_frames(used);
    if (frames.is_empty()) {
      r_other.add(old_name);
      continue;
    }

    /* The rotation of the frame change as a matrix on (w, x, y, z), and on a location. */
    float linear[4][4] = {};
    linear[0][0] = 1.0f;
    float turn[3][3];
    quat_to_mat3(turn, rotation);
    for (const int i : IndexRange(3)) {
      for (const int j : IndexRange(3)) {
        linear[j + 1][i + 1] = turn[j][i];
      }
    }
    float moved_location[4][4] = {};
    for (const int i : IndexRange(3)) {
      for (const int j : IndexRange(3)) {
        moved_location[j][i] = move.to_new[j][i];
      }
    }

    const auto curves_of = [&](const char *property, const int size) {
      Vector<const FCurve *> curves(size, nullptr);
      if (const Map<int, FCurve *> *found = sampled.lookup_ptr(property)) {
        for (const auto item : found->items()) {
          if (item.key >= 0 && item.key < size) {
            curves[item.key] = item.value;
          }
        }
      }
      return curves;
    };

    bool resampled = false;
    for (const bool is_location : {true, false}) {
      const char *property = is_location ? "location" : rotation_property;
      if (!sampled.contains(property)) {
        continue;
      }
      /* Euler orders are the positive rotation modes. */
      const int components = is_location ? 3 : (st->rotmode > 0) ? 3 : 4;
      const Vector<const FCurve *> curves = curves_of(property, components);
      const PropertySubType subtype = is_location                  ? PROP_TRANSLATION :
                                      st->rotmode == ROT_MODE_QUAT ? PROP_QUATERNION :
                                      st->rotmode > 0              ? PROP_EULER :
                                                                     PROP_AXISANGLE;
      const bool cycles = same_cycles(curves);
      if (!cycles) {
        r_modifiers.add(old_name);
      }
      const float axis_angle[4] = {st->angle, st->axis[0], st->axis[1], st->axis[2]};
      /* Euler angles of a turned frame are not sums of the old ones, the rest are. */
      if ((is_location || st->rotmode <= 0) && same_timing(curves)) {
        sum_curves(*channels,
                   bmain,
                   new_prefix + property,
                   subtype,
                   move.new_name,
                   curves,
                   is_location                  ? Span<float>(st->loc, 3) :
                   st->rotmode == ROT_MODE_QUAT ? Span<float>(st->quat, 4) :
                                                  Span<float>(axis_angle, 4),
                   is_location ? moved_location : linear,
                   cycles);
        continue;
      }
      const FCurve *model = nullptr;
      for (const FCurve *fcu : curves) {
        model = model ? model : fcu;
      }

      /* The key frames. Where Euler angles turn more than 90 degrees between two of them, frames
       * in between every 45 degrees: a turned frame mixes the angles, two keys would not hold it.
       */
      Vector<KeyFrame> at = {frames.first()};
      for (const int k : IndexRange(1, std::max<int64_t>(frames.size() - 1, 0))) {
        const float from = frames[k - 1].frame;
        const float to = frames[k].frame;
        float turned_by = 0.0f;
        if (!is_location && st->rotmode > 0) {
          for (const FCurve *fcu : curves) {
            if (fcu) {
              turned_by = std::max(turned_by,
                                   std::abs(evaluate_fcurve(const_cast<FCurve *>(fcu), to) -
                                            evaluate_fcurve(const_cast<FCurve *>(fcu), from)));
            }
          }
        }
        const int steps = turned_by > float(M_PI_2) + 1e-4f ?
                              std::min(int(std::ceil(turned_by / float(M_PI_4) - 1e-4f)), 64) :
                              1;
        for (const int s : IndexRange(1, std::max(steps - 1, 0))) {
          KeyFrame between = frames[k - 1];
          between.frame = std::round(from + (to - from) * float(s) / float(steps));
          if (between.frame > at.last().frame && between.frame < to) {
            at.append(between);
          }
        }
        at.append(frames[k]);
      }

      /* `near` is a neighboring value: the same rotation, without a long way round from it. */
      const auto value_at = [&](const float frame, const float *near, float *r_value) {
        float loc[3], quat[4], turned[4], result[4];
        if (!is_location && st->rotmode == ROT_MODE_AXISANGLE) {
          /* Angle and axis as they are keyed, only the axis turns. */
          float raw[4];
          for (const int i : IndexRange(4)) {
            raw[i] = curves[i] ? evaluate_fcurve(const_cast<FCurve *>(curves[i]), frame) :
                                 axis_angle[i];
          }
          r_value[0] = raw[0];
          mul_v3_m3v3(r_value + 1, turn, raw + 1);
          return;
        }
        old_local(*st, sampled, frame, loc, quat);
        if (is_location) {
          mul_v3_m3v3(r_value, move.to_new, loc);
          return;
        }
        mul_qt_qtqt(turned, rotation, quat);
        mul_qt_qtqt(result, turned, rotation_inverse);
        if (st->rotmode == ROT_MODE_QUAT) {
          if (near && dot_qtqt(result, near) < 0.0f) {
            negate_v4(result);
          }
          copy_qt_qt(r_value, result);
        }
        else {
          float matrix[3][3], euler[3];
          quat_to_mat3(matrix, result);
          if (near) {
            mat3_normalized_to_compatible_eulO(euler, near, st->rotmode, matrix);
          }
          else {
            mat3_normalized_to_eulO(euler, st->rotmode, matrix);
          }
          copy_v3_v3(r_value, euler);
        }
      };
      const auto rotation_of = [&](const float *value, float r_quat[4]) {
        if (st->rotmode == ROT_MODE_QUAT) {
          normalize_qt_qt(r_quat, value);
        }
        else if (st->rotmode == ROT_MODE_AXISANGLE) {
          axis_angle_to_quat(r_quat, value + 1, value[0]);
        }
        else {
          eulO_to_quat(r_quat, value, st->rotmode);
        }
      };

      /* Write the keys, compare with the old motion between them, and add a key in the middle of a
       * stretch that turns more than 1.5 degrees away from it. A few rounds are enough. */
      float difference = 0.0f, largest = 0.0f;
      for (const int round : IndexRange(4)) {
        const Vector<FCurve *> written = set_keys(*channels,
                                                  bmain,
                                                  new_prefix + property,
                                                  subtype,
                                                  move.new_name,
                                                  at,
                                                  components,
                                                  value_at,
                                                  cycles ? model : nullptr);
        difference = 0.0f;
        Vector<KeyFrame> refined = {at.first()};
        for (const int k : at.index_range().drop_front(1)) {
          const float from = at[k - 1].frame, to = at[k].frame;
          const int steps = std::clamp(int(to - from), 2, 200);
          float worst = 0.0f;
          for (const int i : IndexRange(1, steps - 1)) {
            const float frame = from + (to - from) * float(i) / float(steps);
            float expected[4] = {}, found[4] = {};
            value_at(frame, nullptr, expected);
            for (const int c : IndexRange(components)) {
              found[c] = evaluate_fcurve(written[c], frame);
            }
            if (is_location) {
              worst = std::max(worst, len_v3v3(expected, found));
              largest = std::max(largest, len_v3(expected));
            }
            else {
              float quat_a[4], quat_b[4];
              rotation_of(expected, quat_a);
              rotation_of(found, quat_b);
              worst = std::max(worst, 2.0f * math::safe_acos(std::abs(dot_qtqt(quat_a, quat_b))));
            }
          }
          difference = std::max(difference, worst);
          if (!is_location && worst > DEG2RADF(1.5f)) {
            KeyFrame between = at[k - 1];
            between.frame = std::round(0.5f * (from + to));
            if (between.frame > from && between.frame < to) {
              refined.append(between);
            }
          }
          refined.append(at[k]);
        }
        if (refined.size() == at.size() || round == 3) {
          break;
        }
        at = std::move(refined);
      }
      /* Said only where it can be seen: half a degree, or half a percent of the way of a location.
       */
      resampled |= difference > (is_location ? 0.005f * largest : DEG2RADF(0.5f));
    }
    for (FCurve *fcu : used) {
      channels->fcurve_remove(*fcu);
    }
    r_moved.add(old_name);
    if (resampled) {
      r_resampled.add(old_name);
    }
  }

  /* Empty groups of the old bones. */
  for (const std::string &old_name : moves.keys()) {
    bActionGroup *group = channels->channel_group_find(old_name);
    if (group && group->fcurve_range_length == 0) {
      channels->channel_group_remove(*group);
    }
  }
  DEG_id_tag_update(&action->id, ID_RECALC_ANIMATION);
  DEG_id_tag_update(&ob.id, ID_RECALC_ANIMATION);
}

/** True when another rig plays the same channels: renaming them would take its keys away. */
static const Object *other_action_user(Main &bmain, Object &ob)
{
  const AnimData *adt = BKE_animdata_from_id(&ob.id);
  if (!adt || !adt->action) {
    return nullptr;
  }
  for (Object &other : bmain.objects) {
    if (&other == &ob || other.data == ob.data) {
      continue;
    }
    const AnimData *other_adt = BKE_animdata_from_id(&other.id);
    if (other_adt && other_adt->action == adt->action &&
        other_adt->slot_handle == adt->slot_handle)
    {
      return &other;
    }
  }
  return nullptr;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name References to Replaced Bones
 * \{ */

/** Where something that used a removed bone goes on. */
struct BoneTarget {
  std::string name;
  /** Place along the new bone. */
  float head_tail = 0.0f;
  /** The place is on the curve of a bendy bone, not on its straight line. */
  bool on_curve = false;
  /** A control sits exactly at the place. */
  bool control = false;
  /** Rest matrix of the new bone, armature space. */
  float4x4 rest;
};

/** What a reference reads of the bone it names, which decides what can stand in for it. */
enum class Need : int {
  /** A point on the bone. */
  Point,
  /** A point and the directions of the axes. */
  Frame,
  /** The whole rest matrix: UV Warp, Warp and drivers reading where the bone is. */
  Matrix,
  /** Follows the bone as if parented to it, with an inverse to correct (Child Of, Hook). */
  Rigid,
  /** The Armature constraint, it binds to the curve of a bendy bone by itself. */
  Armature,
  /** The bone's own pose channels. */
  Local,
};

/** Where `bone` at `head_tail` goes on, for a reference that needs `need`. */
using BoneTargetFn = FunctionRef<BoneTarget(StringRef bone, float head_tail, Need need)>;

static Need constraint_need(const bConstraint &con)
{
  if (!ELEM(con.tarspace, CONSTRAINT_SPACE_WORLD, CONSTRAINT_SPACE_POSE, CONSTRAINT_SPACE_CUSTOM))
  {
    return Need::Local;
  }
  switch (con.type) {
    case CONSTRAINT_TYPE_ARMATURE:
      return Need::Armature;
    case CONSTRAINT_TYPE_CHILDOF:
      return Need::Rigid;
    case CONSTRAINT_TYPE_ROTLIKE:
    case CONSTRAINT_TYPE_SIZELIKE:
    case CONSTRAINT_TYPE_TRANSLIKE:
    case CONSTRAINT_TYPE_TRANSFORM:
    case CONSTRAINT_TYPE_ACTION:
      return Need::Frame;
    case CONSTRAINT_TYPE_KINEMATIC:
      return (static_cast<const bKinematicConstraint *>(con.data)->flag & CONSTRAINT_IK_ROT) ?
                 Need::Frame :
                 Need::Point;
    default:
      return Need::Point;
  }
}

/**
 * Point constraints anywhere in the file at the new bones, so that nothing moves at rest. With
 * `dry_run` nothing is written, `target_of` is only asked so that anchor bones can be made while
 * there are edit bones. A copied rotation follows the axes of the new bone: `r_turned` names the
 * constraints where those differ.
 */
static void redirect_constraints(Main &bmain,
                                 const Set<Object *> &users,
                                 const Map<std::string, float4x4> &old_rests,
                                 const BoneTargetFn target_of,
                                 const bool dry_run,
                                 int &r_count,
                                 VectorSet<std::string> &r_turned)
{
  const auto redirect = [&](ListBaseT<bConstraint> &constraints, const char *owner) {
    bool any = false;
    for (bConstraint &con : constraints) {
      ListBaseT<bConstraintTarget> targets = {nullptr, nullptr};
      if (!BKE_constraint_targets_get(&con, &targets)) {
        continue;
      }
      const Need need = constraint_need(con);
      bool changed = false, first = true;
      for (bConstraintTarget &ct : targets) {
        const float4x4 *old_rest = users.contains(ct.tar) ? old_rests.lookup_ptr(ct.subtarget) :
                                                            nullptr;
        if (old_rest) {
          const float head_tail = ELEM(need, Need::Rigid, Need::Armature) ? 0.0f : con.headtail;
          const BoneTarget target = target_of(ct.subtarget, head_tail, need);
          if (!dry_run) {
            STRNCPY_UTF8(ct.subtarget, target.name.c_str());
            if (con.type == CONSTRAINT_TYPE_CHILDOF) {
              bChildOfConstraint *data = static_cast<bChildOfConstraint *>(con.data);
              const float4x4 inverse = math::invert(target.rest) * *old_rest *
                                       float4x4(data->invmat);
              copy_m4_m4(data->invmat, inverse.ptr());
            }
            else if (!ELEM(need, Need::Rigid, Need::Armature) && first) {
              con.headtail = target.head_tail;
              SET_FLAG_FROM_TEST(con.flag, target.on_curve, CONSTRAINT_BBONE_SHAPE);
            }
            if (ELEM(con.type,
                     CONSTRAINT_TYPE_ROTLIKE,
                     CONSTRAINT_TYPE_TRANSLIKE,
                     CONSTRAINT_TYPE_TRANSFORM,
                     CONSTRAINT_TYPE_ACTION))
            {
              float a[3][3], b[3][3], delta[3][3];
              copy_m3_m4(a, old_rest->ptr());
              copy_m3_m4(b, target.rest.ptr());
              transpose_m3(b);
              mul_m3_m3m3(delta, a, b);
              float quat[4];
              mat3_to_quat(quat, delta);
              if (std::abs(quat[0]) < std::cos(0.005f)) {
                r_turned.add(std::string(owner) + " > " + con.name);
              }
            }
            changed = true;
            r_count++;
          }
        }
        first = false;
      }
      BKE_constraint_targets_flush(&con, &targets, !changed);
      any |= changed;
    }
    return any;
  };
  for (Object &ob : bmain.objects) {
    if (!ID_IS_EDITABLE(&ob.id) || ID_IS_OVERRIDE_LIBRARY(&ob.id)) {
      continue; /* Stays as it is, #find_references names it. */
    }
    bool changed = redirect(ob.constraints, ob.id.name + 2);
    if (ob.pose) {
      for (bPoseChannel &pchan : ob.pose->chanbase) {
        /* Constraints on the replaced bones are removed with them. */
        if (users.contains(&ob) && old_rests.contains(pchan.name)) {
          continue;
        }
        changed |= redirect(pchan.constraints, pchan.name);
      }
    }
    if (changed) {
      DEG_id_tag_update(&ob.id, ID_RECALC_TRANSFORM | ID_RECALC_GEOMETRY);
    }
  }
}

/**
 * Point the bone targets of Hook, UV Warp and Warp modifiers at the new bones. An empty name from
 * `target_of` leaves the modifier as it is, #find_references names it.
 */
static void redirect_modifiers(Main &bmain,
                               const Set<Object *> &users,
                               const Map<std::string, float4x4> &old_rests,
                               const BoneTargetFn target_of,
                               const bool dry_run,
                               int &r_count)
{
  for (Object &ob : bmain.objects) {
    if (!ID_IS_EDITABLE(&ob.id) || ID_IS_OVERRIDE_LIBRARY(&ob.id)) {
      continue;
    }
    bool changed = false;
    const auto redirect = [&](const Object *target_ob,
                              char *bone,
                              const size_t bone_maxncpy,
                              float (*inverse)[4] = nullptr) {
      const float4x4 *old_rest = users.contains(const_cast<Object *>(target_ob)) ?
                                     old_rests.lookup_ptr(bone) :
                                     nullptr;
      if (!old_rest) {
        return;
      }
      const BoneTarget target = target_of(bone, 0.0f, inverse ? Need::Rigid : Need::Matrix);
      if (!dry_run && !target.name.empty()) {
        if (inverse) {
          const float4x4 corrected = math::invert(target.rest) * *old_rest * float4x4(inverse);
          copy_m4_m4(inverse, corrected.ptr());
        }
        BLI_strncpy_utf8(bone, target.name.c_str(), bone_maxncpy);
        changed = true;
        r_count++;
      }
    };
    for (ModifierData &md : ob.modifiers) {
      if (md.type == eModifierType_Hook) {
        HookModifierData &hook = reinterpret_cast<HookModifierData &>(md);
        redirect(hook.object, hook.subtarget, sizeof(hook.subtarget), hook.parentinv);
      }
      else if (md.type == eModifierType_UVWarp) {
        UVWarpModifierData &warp = reinterpret_cast<UVWarpModifierData &>(md);
        redirect(warp.object_src, warp.bone_src, sizeof(warp.bone_src));
        redirect(warp.object_dst, warp.bone_dst, sizeof(warp.bone_dst));
      }
      else if (md.type == eModifierType_Warp) {
        WarpModifierData &warp = reinterpret_cast<WarpModifierData &>(md);
        redirect(warp.object_from, warp.bone_from, sizeof(warp.bone_from));
        redirect(warp.object_to, warp.bone_to, sizeof(warp.bone_to));
      }
    }
    if (changed) {
      DEG_id_tag_update(&ob.id, ID_RECALC_GEOMETRY);
    }
  }
}

/**
 * Point the variables of drivers at the new bones where they keep their meaning: a place in the
 * world goes to a bone at that place, a pose channel only to the control that took its keys over,
 * a custom property to the bendy bone that carries it now. Everything else is left and reported.
 * `local_of` gives the control for a pose channel, `property_of` the bone for a custom property,
 * both empty for none.
 */
static void redirect_drivers(Main &bmain,
                             const Set<Object *> &users,
                             const bArmature &arm,
                             const Map<std::string, float4x4> &old_rests,
                             const BoneTargetFn target_of,
                             const FunctionRef<std::string(StringRef bone)> local_of,
                             const FunctionRef<std::string(StringRef bone)> property_of,
                             const bool dry_run,
                             int &r_count)
{
  BKE_animdata_main_cb(&bmain, [&](ID *id, AnimData *adt) {
    if (!ID_IS_EDITABLE(id) || ID_IS_OVERRIDE_LIBRARY(id)) {
      return;
    }
    for (FCurve &fcu : adt->drivers) {
      if (!fcu.driver) {
        continue;
      }
      bool changed = false;
      for (DriverVar &dvar : fcu.driver->variables) {
        DRIVER_TARGETS_USED_LOOPER_BEGIN (&dvar) {
          const bool on_object = users.contains(reinterpret_cast<Object *>(dtar->id));
          const bool on_data = dtar->id == &arm.id;
          if (!on_object && !on_data) {
            continue;
          }
          if (dvar.type != DVAR_TYPE_SINGLE_PROP) {
            if (!on_object || !old_rests.contains(dtar->pchan_name)) {
              continue;
            }
            std::string name;
            if (dtar->flag & (DTAR_FLAG_LOCALSPACE | DTAR_FLAG_LOCAL_CONSTS)) {
              name = local_of(dtar->pchan_name);
            }
            else {
              name = target_of(dtar->pchan_name, 0.0f, Need::Matrix).name;
            }
            if (!name.empty() && !dry_run) {
              STRNCPY_UTF8(dtar->pchan_name, name.c_str());
              changed = true;
              r_count++;
            }
            continue;
          }
          if (!dtar->rna_path) {
            continue;
          }
          const StringRef path = dtar->rna_path;
          const std::string collection = on_object ? "pose.bones[\"" : "bones[\"";
          for (const std::string &old_name : old_rests.keys()) {
            const std::string prefix = collection + BLI_str_escape(old_name.c_str()) + "\"]";
            if (!path.startswith(prefix)) {
              continue;
            }
            const StringRef rest = path.drop_prefix(int64_t(prefix.size()));
            std::string name;
            if (rest.startswith("[")) {
              name = property_of(old_name);
            }
            else if (on_object && (rest.startswith(".location") || rest.startswith(".rotation") ||
                                   rest.startswith(".scale")))
            {
              name = local_of(old_name);
            }
            else if (on_object && (rest.startswith(".matrix") || rest.startswith(".head") ||
                                   rest.startswith(".tail")))
            {
              name = target_of(old_name, 0.0f, Need::Matrix).name;
            }
            if (!name.empty() && !dry_run) {
              const std::string new_path = collection + BLI_str_escape(name.c_str()) + "\"]" +
                                           std::string(rest);
              MEM_delete(dtar->rna_path);
              dtar->rna_path = BLI_strdup(new_path.c_str());
              changed = true;
              r_count++;
            }
            break;
          }
        }
        DRIVER_TARGETS_LOOPER_END;
      }
      if (changed) {
        fcu.driver->flag &= ~DRIVER_FLAG_INVALID;
        DEG_id_tag_update(id, ID_RECALC_ANIMATION);
      }
    }
  });
}

/** Constraints, modifiers and drivers anywhere that name one of `bones` of one of `users`. */
static void find_references(Main &bmain,
                            const Set<Object *> &users,
                            const Set<std::string> &bones,
                            VectorSet<std::string> &r_constraints,
                            VectorSet<std::string> &r_modifiers,
                            VectorSet<std::string> &r_drivers)
{
  const auto check_constraints = [&](ListBaseT<bConstraint> &constraints, const char *owner) {
    for (bConstraint &con : constraints) {
      ListBaseT<bConstraintTarget> targets = {nullptr, nullptr};
      if (!BKE_constraint_targets_get(&con, &targets)) {
        continue;
      }
      for (const bConstraintTarget &ct : targets) {
        if (users.contains(ct.tar) && bones.contains(ct.subtarget)) {
          r_constraints.add(std::string(owner) + " > " + con.name);
        }
      }
      BKE_constraint_targets_flush(&con, &targets, true);
    }
  };
  for (Object &ob : bmain.objects) {
    check_constraints(ob.constraints, ob.id.name + 2);
    for (const ModifierData &md : ob.modifiers) {
      const auto names_bone = [&](Object *target_ob, const char *bone) {
        return users.contains(target_ob) && bones.contains(bone);
      };
      bool hit = false;
      if (md.type == eModifierType_Hook) {
        const HookModifierData &hook = reinterpret_cast<const HookModifierData &>(md);
        hit = names_bone(hook.object, hook.subtarget);
      }
      else if (md.type == eModifierType_UVWarp) {
        const UVWarpModifierData &warp = reinterpret_cast<const UVWarpModifierData &>(md);
        hit = names_bone(warp.object_src, warp.bone_src) ||
              names_bone(warp.object_dst, warp.bone_dst);
      }
      else if (md.type == eModifierType_Warp) {
        const WarpModifierData &warp = reinterpret_cast<const WarpModifierData &>(md);
        hit = names_bone(warp.object_from, warp.bone_from) ||
              names_bone(warp.object_to, warp.bone_to);
      }
      if (hit) {
        r_modifiers.add(std::string(ob.id.name + 2) + " > " + md.name);
      }
    }
    if (ob.pose) {
      for (bPoseChannel &pchan : ob.pose->chanbase) {
        /* Constraints ON the replaced bones are reported apart. */
        if (users.contains(&ob) && bones.contains(pchan.name)) {
          continue;
        }
        check_constraints(pchan.constraints, pchan.name);
      }
    }
  }

  Vector<std::string> prefixes;
  for (const std::string &name : bones) {
    prefixes.append(bone_path_prefix(name));
  }
  const auto names_bone = [&](const char *path) {
    return path && std::any_of(prefixes.begin(), prefixes.end(), [&](const std::string &prefix) {
             return StringRef(path).find(prefix) != StringRef::not_found;
           });
  };
  BKE_animdata_main_cb(&bmain, [&](ID *id, AnimData *adt) {
    for (FCurve &fcu : adt->drivers) {
      bool hit = users.contains(reinterpret_cast<Object *>(id)) &&
                 names_bone(fcu.rna_path().c_str());
      if (fcu.driver) {
        for (DriverVar &dvar : fcu.driver->variables) {
          DRIVER_TARGETS_USED_LOOPER_BEGIN (&dvar) {
            if (users.contains(reinterpret_cast<Object *>(dtar->id)) &&
                (bones.contains(dtar->pchan_name) || names_bone(dtar->rna_path)))
            {
              hit = true;
            }
          }
          DRIVER_TARGETS_LOOPER_END;
        }
      }
      if (hit) {
        r_drivers.add(id->name + 2);
      }
    }
  });
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Vertex Groups
 * \{ */

/** Every string value in a tree of custom properties. */
static void string_properties(const IDProperty &prop, const FunctionRef<void(const char *)> fn)
{
  if (prop.type == IDP_STRING) {
    fn(IDP_string_get(&prop));
  }
  else if (prop.type == IDP_GROUP) {
    for (const IDProperty &child : prop.data.group) {
      string_properties(child, fn);
    }
  }
}

/** Every text typed into a node of a tree and its groups: a Named Attribute can read a group. */
static void node_strings(const bNodeTree *tree,
                         Set<const bNodeTree *> &seen,
                         const FunctionRef<void(const char *)> fn)
{
  if (!tree || !seen.add(tree)) {
    return;
  }
  for (const bNode &node : tree->nodes) {
    for (const bNodeSocket &socket : node.inputs) {
      if (socket.type == SOCK_STRING && socket.default_value) {
        fn(static_cast<const bNodeSocketValueString *>(socket.default_value)->value);
      }
    }
    if (node.type_legacy == NODE_GROUP) {
      node_strings(reinterpret_cast<const bNodeTree *>(node.id), seen, fn);
    }
  }
}

/**
 * The names among `bones` that something reads as a vertex group of this mesh: modifiers of the
 * objects using it (Mask, Hook, ...), Geometry Nodes inputs, shape keys and constraints that
 * target the group. The bendy bone's group holds more than the old one, so those keep the old.
 */
static void groups_in_use(Main &bmain,
                          const Object &mesh_ob,
                          const Set<std::string> &bones,
                          Set<std::string> &r_names)
{
  const auto use = [&](const char *name) {
    if (bones.contains(name) && BKE_object_defgroup_find_name(&mesh_ob, name)) {
      r_names.add(name);
    }
  };
  const Mesh &mesh = *id_cast<const Mesh *>(mesh_ob.data);
  if (mesh.key) {
    for (const KeyBlock &block : mesh.key->block) {
      use(block.vgroup);
    }
  }
  const auto check_constraints = [&](ListBaseT<bConstraint> &constraints) {
    for (bConstraint &con : constraints) {
      ListBaseT<bConstraintTarget> targets = {nullptr, nullptr};
      if (!BKE_constraint_targets_get(&con, &targets)) {
        continue;
      }
      for (const bConstraintTarget &ct : targets) {
        if (ct.tar && ct.tar->data == mesh_ob.data) {
          use(ct.subtarget);
        }
      }
      BKE_constraint_targets_flush(&con, &targets, true);
    }
  };
  for (Object &ob : bmain.objects) {
    check_constraints(ob.constraints);
    if (ob.pose) {
      for (bPoseChannel &pchan : ob.pose->chanbase) {
        check_constraints(pchan.constraints);
      }
    }
    if (ob.data != mesh_ob.data) {
      continue;
    }
    const auto use_groups_of = [&](PointerRNA &ptr) {
      RNA_STRUCT_BEGIN (&ptr, prop) {
        if (RNA_property_type(prop) == PROP_STRING &&
            StringRef(RNA_property_identifier(prop)).find("vertex_group") != StringRef::not_found)
        {
          use(RNA_property_string_get(&ptr, prop).c_str());
        }
      }
      RNA_STRUCT_END;
    };
    for (ParticleSystem &psys : ob.particlesystem) {
      PointerRNA ptr = RNA_pointer_create_discrete(&ob.id, RNA_ParticleSystem, &psys);
      use_groups_of(ptr);
    }
    for (ModifierData &md : ob.modifiers) {
      PointerRNA ptr = RNA_pointer_create_discrete(&ob.id, RNA_Modifier, &md);
      use_groups_of(ptr);
      /* Cloth, soft body and fluid keep their groups (a pinned cape) one level down. */
      for (const char *name : {"settings", "collision_settings", "flow_settings"}) {
        PropertyRNA *prop = RNA_struct_find_property(&ptr, name);
        if (prop && RNA_property_type(prop) == PROP_POINTER) {
          PointerRNA settings = RNA_property_pointer_get(&ptr, prop);
          if (settings.data) {
            use_groups_of(settings);
          }
        }
      }
      if (md.type == eModifierType_Nodes) {
        if (md.system_properties) {
          string_properties(*md.system_properties, use);
        }
        Set<const bNodeTree *> seen;
        node_strings(reinterpret_cast<const NodesModifierData &>(md).node_group, seen, use);
      }
    }
  }
}

/**
 * Merge the vertex groups of the old bones into the new bendy bones, shared by the plan's
 * fractions. The total weight of every vertex is kept, so the rest pose does not move.
 */
static void remap_weights(Object &mesh_ob,
                          const Span<qb::ChainPlan> plans,
                          const Span<Vector<std::string>> old_deform_names,
                          const Set<std::string> &in_use)
{
  Mesh &mesh = *id_cast<Mesh *>(mesh_ob.data);
  /* Old group index to (plan, bone). */
  Map<int, std::pair<int, int>> lookup;
  Vector<std::string> remove;
  for (const int p : plans.index_range()) {
    for (const int k : old_deform_names[p].index_range()) {
      const std::string &name = old_deform_names[p][k];
      const int index = name.empty() ? -1 : BKE_object_defgroup_name_index(&mesh_ob, name.c_str());
      if (index != -1) {
        lookup.add(index, {p, k});
        if (!in_use.contains(name)) {
          remove.append(name);
        }
      }
    }
  }
  if (lookup.is_empty()) {
    return;
  }

  /* One group per unit that receives weight. */
  Map<std::pair<int, int>, int> new_groups;
  for (const auto &source : lookup.values()) {
    for (const qb::WeightShare &share : plans[source.first].weights[source.second]) {
      const std::pair<int, int> key(source.first, share.unit);
      if (!new_groups.contains(key)) {
        const std::string &name = plans[source.first].units[share.unit].name;
        if (!BKE_object_defgroup_find_name(&mesh_ob, name)) {
          BKE_object_defgroup_add_name(&mesh_ob, name.c_str());
        }
        new_groups.add(key, BKE_object_defgroup_name_index(&mesh_ob, name.c_str()));
      }
    }
  }

  if (!mesh.deform_verts().is_empty()) {
    for (MDeformVert &dvert : mesh.deform_verts_for_write()) {
      Vector<std::pair<int, float>, 8> sums;
      for (int i = dvert.totweight - 1; i >= 0; i--) {
        const std::pair<int, int> *source = lookup.lookup_ptr(int(dvert.dw[i].def_nr));
        if (!source) {
          continue;
        }
        for (const qb::WeightShare &share : plans[source->first].weights[source->second]) {
          const int group = new_groups.lookup({source->first, share.unit});
          const float weight = dvert.dw[i].weight * share.fraction;
          bool found = false;
          for (std::pair<int, float> &sum : sums) {
            if (sum.first == group) {
              sum.second += weight;
              found = true;
              break;
            }
          }
          if (!found) {
            sums.append({group, weight});
          }
        }
        /* A group that something else reads stays. No bone has its name, so it deforms nothing.
         */
        const bDeformGroup *group = static_cast<bDeformGroup *>(
            BLI_findlink(&mesh.vertex_group_names, int(dvert.dw[i].def_nr)));
        if (!in_use.contains(group->name)) {
          BKE_defvert_remove_group(&dvert, &dvert.dw[i]);
        }
      }
      /* In group order, so the same input gives the same result. */
      std::sort(sums.begin(), sums.end());
      for (const std::pair<int, float> &sum : sums) {
        BKE_defvert_ensure_index(&dvert, sum.first)->weight = std::min(sum.second, 1.0f);
      }
    }
  }

  for (const std::string &name : remove) {
    if (bDeformGroup *group = BKE_object_defgroup_find_name(&mesh_ob, name)) {
      BKE_object_defgroup_remove(&mesh_ob, group);
    }
  }
  DEG_id_tag_update(&mesh.id, ID_RECALC_GEOMETRY);
}

/** A vertex group of the object names a bone of the armature. */
static bool has_bone_group(const Object &ob, const bArmature &arm)
{
  for (const bDeformGroup &group : *BKE_object_defgroup_list(&ob)) {
    if (BKE_armature_find_bone_name(const_cast<bArmature *>(&arm), group.name)) {
      return true;
    }
  }
  return false;
}

/**
 * Empty groups for the bendy bones on an object that had groups of the old ones, for when no
 * weights were moved. They are ready to paint, and they are needed: a mesh or lattice whose groups
 * name no bone at all does not wait for the pose in the dependency graph, deforms while the pose
 * is still being built and can crash (`update_depsgraph` in `MOD_armature.cc`, the same in
 * Blender).
 */
static void add_empty_groups(Object &mesh_ob,
                             const Span<qb::ChainPlan> plans,
                             const Set<std::string> &old_names)
{
  if (std::none_of(old_names.begin(),
                   old_names.end(),
                   [&](const std::string &name) {
                     return BKE_object_defgroup_find_name(&mesh_ob, name) != nullptr;
                   }))
  {
    return;
  }
  for (const qb::ChainPlan &plan : plans) {
    for (const qb::Unit &unit : plan.units) {
      if (!BKE_object_defgroup_find_name(&mesh_ob, unit.name)) {
        BKE_object_defgroup_add_name(&mesh_ob, unit.name.c_str());
      }
    }
  }
  DEG_id_tag_update(static_cast<ID *>(mesh_ob.data), ID_RECALC_GEOMETRY);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Convert and Grow
 * \{ */

/** An object parented to a replaced bone, re-parented so it stays where it is. */
struct ChildObject {
  Object *ob = nullptr;
  std::string new_parent;
  float parent_inverse[4][4];
};

/**
 * Collect the objects parented to a bone that goes away. `new_parent` gives the bone they go on
 * with, null for a bone that stays. Needs the edit bones of both.
 */
static void collect_children(
    Main &bmain,
    bArmature &arm,
    const Set<Object *> &users,
    const FunctionRef<EditBone *(const EditBone &bone, const float3 &point)> new_parent,
    Vector<ChildObject> &r_children)
{
  for (Object &ob : bmain.objects) {
    if (!ob.parent || ob.partype != PARBONE || !users.contains(ob.parent) ||
        !ID_IS_EDITABLE(&ob.id))
    {
      continue;
    }
    const EditBone *old_bone = ED_armature_ebone_find_name(arm.edbo, ob.parsubstr);
    if (!old_bone) {
      continue;
    }
    const float factor = ob.parent_bone_head_tail_factor;
    const float3 point = math::interpolate(float3(old_bone->head), float3(old_bone->tail), factor);
    const EditBone *target = new_parent(*old_bone, point);
    if (!target) {
      continue;
    }
    const Bone *bone = BKE_armature_find_bone_name(&arm, old_bone->name);
    ChildObject child;
    child.ob = &ob;
    child.new_parent = target->name;
    copy_m4_m4(child.parent_inverse, ob.parentinv);
    if (!(bone && (bone->flag & BONE_RELATIVE_PARENTING))) {
      const auto parent_matrix = [&](const EditBone &eb, float r[4][4]) {
        ED_armature_ebone_to_mat4(const_cast<EditBone *>(&eb), r);
        float y[3];
        copy_v3_v3(y, r[1]);
        mul_v3_fl(y, len_v3v3(eb.head, eb.tail) * factor);
        add_v3_v3(r[3], y);
      };
      float old_matrix[4][4], new_matrix[4][4], new_inverse[4][4];
      parent_matrix(*old_bone, old_matrix);
      parent_matrix(*target, new_matrix);
      invert_m4_m4(new_inverse, new_matrix);
      mul_m4_series(child.parent_inverse, new_inverse, old_matrix, ob.parentinv);
    }
    r_children.append(child);
  }
}

static void apply_children(const Span<ChildObject> children)
{
  for (const ChildObject &child : children) {
    STRNCPY_UTF8(child.ob->parsubstr, child.new_parent.c_str());
    copy_m4_m4(child.ob->parentinv, child.parent_inverse);
    DEG_id_tag_update(&child.ob->id, ID_RECALC_TRANSFORM);
  }
}

static float4x4 rest_matrix(EditBone &eb)
{
  float4x4 matrix;
  ED_armature_ebone_to_mat4(&eb, matrix.ptr());
  return matrix;
}

/** A replaced bone, by its place along the chain of plan `plan`. */
struct OldBone {
  int plan = 0;
  float start = 0.0f;
  float3 head;
  float3 tail;
};

/** A new bone, by the part of the chain it covers. */
struct NewSpot {
  std::string name;
  bool control = false;
  bool curved = false;
  float3 head;
  float4x4 rest;
  float start = 0.0f;
  float end = 0.0f;
};

/** A bone that holds a place of a replaced bone on a bendy bone, see #anchor_bone. */
struct Anchor {
  /** Old bone and place. */
  std::string key;
  std::string name;
  /** The bendy bone it rides on. */
  std::string unit;
  float4x4 rest;
};

/** One armature that gets new bones. */
struct Job {
  Object *ob = nullptr;
  bArmature *arm = nullptr;
  Vector<Object *> users;
  Vector<Object *> meshes;

  /** Names in use, for the anchors made while writing. */
  qb::Namer namer;

  /* Planning (edit bone pointers are only valid until the armature is flushed). */
  Vector<EditBone *> ebones;
  Vector<qb::BoneSnap> snaps;
  Vector<qb::ChainPlan> plans;
  Vector<float> radii;
  /** Grow only: the bone grown from, and whether it is the reused head control. */
  Vector<EditBone *> grow_sources;
  Vector<EditBone *> grow_reuse;
  /** Grow only: the active bone is a control, Grow From does not apply. */
  bool grow_from_control = false;

  /* What is needed after the flush, by name. */
  Vector<std::string> new_names;
  Vector<std::string> select_names;
  std::string active_name;
  Vector<std::pair<std::string, std::string>> stretch; /* Bendy bone, tail control. */
  Vector<float> stretch_lengths;
  Set<std::string> old_names;
  Vector<Vector<std::string>> old_deform_names; /* Per plan, empty for non-deforming bones. */
  Map<std::string, KeyMove> key_moves;
  Vector<Map<std::string, StaticPose>> statics; /* Per user. */
  Vector<ChildObject> children;
  Vector<std::string> constrained_old;
  Map<std::string, OldBone> old_bones;
  Map<std::string, float4x4> old_rests;
  Vector<Vector<NewSpot>> spots; /* Per plan. */
  /** Custom properties of pose bones on their way to the bendy bone, per user. Owned. */
  Vector<Vector<std::pair<std::string, IDProperty *>>> pose_props;
  /** Old bones with a custom shape, IK limits or locked channels. */
  Vector<std::string> with_settings;
  /** Children that were connected to an old bone. */
  Vector<std::string> was_connected;
  /** What hangs on the straight line of a bendy bone, between its controls. */
  Vector<std::string> on_line;
  /** Plans whose old bones lie on one line: a bendy bone's curve is that line. */
  Vector<bool> straight;
  /** Old bone to the bendy bone that took its custom properties (pose bone and bone). */
  Map<std::string, std::string> prop_owner;
  Vector<Anchor> anchors;
};

/** The new bone at the place `head_tail` of a replaced bone. */
static BoneTarget converted_target(const Job &job,
                                   const StringRef bone,
                                   const float head_tail,
                                   const bool deforming)
{
  const OldBone &old = job.old_bones.lookup_as(bone);
  const Span<NewSpot> spots = job.spots[old.plan];
  const float length = job.plans[old.plan].length;
  const float3 point = math::interpolate(old.head, old.tail, head_tail);
  if (!deforming) {
    for (const NewSpot &spot : spots) {
      if (spot.control && same_place(spot.head, point, length)) {
        return {spot.name, 0.0f, false, true, spot.rest};
      }
    }
  }
  const float place = old.start + math::distance(old.head, old.tail) * head_tail;
  const NewSpot *best = nullptr;
  for (const NewSpot &spot : spots) {
    if (!spot.control) {
      best = &spot;
      if (place < spot.end - 1e-4f * length) {
        break;
      }
    }
  }
  const float along = (place - best->start) / std::max(best->end - best->start, 1e-9f);
  return {best->name, std::clamp(along, 0.0f, 1.0f), best->curved, false, best->rest};
}

static std::string anchor_key(const StringRef bone, const float head_tail)
{
  return std::string(bone) + "\n" + std::to_string(int(std::round(head_tail * 1000.0f)));
}

/**
 * A bone that holds the place `head_tail` of a replaced bone, with the same axes: an Armature
 * constraint binds it to the bendy bone, so it rides on the curve like a vertex of the mesh. Used
 * where no new bone can stand in for the old one without a change. Made once per place, in edit
 * mode; `old` must still be there.
 */
static EditBone *anchor_bone(Job &job, const EditBone &old, const float head_tail)
{
  bArmature &arm = *job.arm;
  const std::string key = anchor_key(old.name, head_tail);
  for (const Anchor &anchor : job.anchors) {
    if (anchor.key == key) {
      return ED_armature_ebone_find_name(arm.edbo, anchor.name.c_str());
    }
  }
  const OldBone &info = job.old_bones.lookup_as(StringRef(old.name));
  const float3 along = float3(old.tail) - float3(old.head);
  const float3 head = float3(old.head) + along * head_tail;

  /* The bendy bone that covers the place binds it. */
  const float place = info.start + math::length(along) * head_tail;
  const NewSpot *unit = nullptr;
  for (const NewSpot &spot : job.spots[info.plan]) {
    if (!spot.control) {
      unit = &spot;
      if (place < spot.end - 1e-4f * job.plans[info.plan].length) {
        break;
      }
    }
  }

  std::string base, side;
  qb::split_side(old.name, base, side);
  const std::string name = job.namer.alloc(base, ".anchor", side, true);
  EditBone *eb = ED_armature_ebone_add(&arm, name.c_str());
  copy_v3_v3(eb->head, head);
  copy_v3_v3(eb->tail, head + along);
  eb->roll = old.roll;
  eb->flag &= ~BONE_TIPSEL;
  eb->flag |= BONE_NO_DEFORM;
  eb->xwidth = eb->zwidth = old.xwidth;
  /* The artist does not pose anchors: hidden, and not made solo as the collections of the other
   * new bones are. An existing collection keeps the visibility the artist gave it. */
  BoneCollection *collection = ANIM_armature_bonecoll_get_by_name(&arm, COLLECTION_ANCHORS);
  if (!collection) {
    collection = ANIM_armature_bonecoll_new(&arm, COLLECTION_ANCHORS, -1);
    ANIM_bonecoll_hide(&arm, collection);
  }
  ANIM_armature_bonecoll_assign_editbone(collection, eb);
  job.anchors.append({key, name, unit->name, rest_matrix(*eb)});
  return eb;
}

/**
 * Where a reference to `bone` at `head_tail` goes on, for one that needs `need`. In the edit mode
 * pass (`make_anchors`) the anchor bone it takes is created, later it is looked up.
 */
static BoneTarget resolve_target(Job &job,
                                 const StringRef bone,
                                 const float head_tail,
                                 const Need need,
                                 const bool make_anchors)
{
  const BoneTarget target = converted_target(job, bone, head_tail, need == Need::Armature);
  if (ELEM(need, Need::Armature, Need::Local)) {
    if (need == Need::Local) {
      /* The control that took the keys over has the same channels. */
      if (const KeyMove *move = job.key_moves.lookup_ptr_as(bone)) {
        for (const NewSpot &spot : job.spots[job.old_bones.lookup_as(bone).plan]) {
          if (spot.name == move->new_name) {
            return {spot.name, 0.0f, false, spot.control, spot.rest};
          }
        }
      }
    }
    return target;
  }

  const OldBone &old = job.old_bones.lookup_as(bone);
  const float4x4 &old_rest = job.old_rests.lookup_as(bone);
  const bool straight = job.straight[old.plan];
  const auto same_axes_as_old = [&]() {
    for (const int i : IndexRange(3)) {
      if (math::dot(math::normalize(float3(old_rest[i])),
                    math::normalize(float3(target.rest[i]))) < std::cos(0.002f))
      {
        return false;
      }
    }
    return true;
  };
  bool direct = false;
  switch (need) {
    case Need::Point:
      direct = target.control || straight;
      break;
    case Need::Frame:
      direct = (target.control || straight) && same_axes_as_old();
      break;
    case Need::Rigid:
      direct = target.control;
      break;
    case Need::Matrix:
      direct = same_axes_as_old() && math::distance(float3(old_rest[3]), float3(target.rest[3])) <
                                         1e-4f * math::distance(old.head, old.tail);
      break;
    default:
      break;
  }
  if (direct) {
    return target;
  }

  if (make_anchors) {
    EditBone *old_bone = ED_armature_ebone_find_name(job.arm->edbo, std::string(bone).c_str());
    anchor_bone(job, *old_bone, head_tail);
  }
  const std::string key = anchor_key(bone, head_tail);
  for (const Anchor &anchor : job.anchors) {
    if (anchor.key == key) {
      return {anchor.name, 0.0f, false, false, anchor.rest};
    }
  }
  return target;
}

/** Constraints, modifiers and drivers that name a replaced bone, see #redirect_constraints. */
static void redirect_references(Main &bmain,
                                Job &job,
                                const bool dry_run,
                                int &r_constraints,
                                int &r_modifiers,
                                int &r_drivers,
                                VectorSet<std::string> &r_turned)
{
  Set<Object *> users;
  users.add_multiple(job.users);
  const auto target_of = [&](const StringRef bone, const float head_tail, const Need need) {
    return resolve_target(job, bone, head_tail, need, dry_run);
  };
  redirect_constraints(bmain, users, job.old_rests, target_of, dry_run, r_constraints, r_turned);
  redirect_modifiers(bmain, users, job.old_rests, target_of, dry_run, r_modifiers);
  redirect_drivers(
      bmain,
      users,
      *job.arm,
      job.old_rests,
      target_of,
      [&](const StringRef bone) -> std::string {
        const KeyMove *move = job.key_moves.lookup_ptr_as(bone);
        float rotation[4];
        return move && same_axes(*move, rotation) ? move->new_name : "";
      },
      [&](const StringRef bone) { return job.prop_owner.lookup_default_as(bone, ""); },
      dry_run,
      r_drivers);
}

static bool has_own_settings(const bPoseChannel &pchan)
{
  const int limits = BONE_IK_NO_XDOF | BONE_IK_NO_YDOF | BONE_IK_NO_ZDOF | BONE_IK_XLIMIT |
                     BONE_IK_YLIMIT | BONE_IK_ZLIMIT;
  const int locks = OB_LOCK_LOC | OB_LOCK_ROT | OB_LOCK_ROTW | OB_LOCK_SCALE;
  return pchan.custom || (int(pchan.ikflag) & limits) || (int(pchan.protectflag) & locks) ||
         pchan.ikstretch != 0.0f || !is_zero_v3(pchan.stiffness);
}

struct Settings {
  qb::Params params;
  bool follow_curve = true;
  GrowFrom grow_from = GrowFrom::Tail;
  float grow_length = 0.0f;
};

/** Every name in use: bones, and vertex groups so no unrelated group is overwritten. */
static qb::Namer make_namer(const Job &job)
{
  qb::Namer namer;
  for (const EditBone &eb : *job.arm->edbo) {
    namer.taken.add(eb.name);
  }
  for (Object *mesh : job.meshes) {
    for (const bDeformGroup &group : *BKE_object_defgroup_list(mesh)) {
      namer.taken.add(group.name);
    }
  }
  return namer;
}

static bool is_rigify_rig(const bArmature &arm)
{
  return arm.id.properties && IDP_GetPropertyFromGroup(arm.id.properties, "rig_id");
}

/**
 * Bones Rigify needs as they are. In a generated rig its deform, original and mechanism bones, and
 * the controls those read: converting one takes its constraints away and the limb stops working,
 * without a trace in the viewport. In a meta-rig the bones of a part with a Rigify type: the rig
 * does not generate any more. What the artist added to either rig is not in the list.
 */
static void rigify_bones(const Object &ob,
                         const bArmature &arm,
                         const Span<EditBone *> ebones,
                         const Span<qb::BoneSnap> snaps,
                         Set<std::string> &r_names)
{
  const auto has_prefix = [](const StringRef name) {
    return name.startswith("DEF-") || name.startswith("ORG-") || name.startswith("MCH-");
  };
  if (is_rigify_rig(arm)) {
    for (const EditBone *eb : ebones) {
      const StringRef name = eb->name;
      if (!has_prefix(name)) {
        continue;
      }
      r_names.add(name);
      if (name.startswith("ORG-")) {
        r_names.add(name.drop_prefix(4));
      }
      if (eb->parent) {
        r_names.add(eb->parent->name);
      }
      bPoseChannel *pchan = BKE_pose_channel_find_name(ob.pose, eb->name);
      if (!pchan) {
        continue;
      }
      for (bConstraint &con : pchan->constraints) {
        ListBaseT<bConstraintTarget> targets = {nullptr, nullptr};
        if (BKE_constraint_targets_get(&con, &targets)) {
          for (const bConstraintTarget &ct : targets) {
            if (ct.tar == &ob) {
              r_names.add(ct.subtarget);
            }
          }
          BKE_constraint_targets_flush(&con, &targets, true);
        }
      }
    }
    return;
  }
  const auto has_type = [&](const char *name) {
    const bPoseChannel *pchan = BKE_pose_channel_find_name(ob.pose, name);
    if (!pchan || !pchan->system_properties) {
      return false;
    }
    const IDProperty *type = IDP_GetPropertyFromGroup(pchan->system_properties, "rigify_type");
    return type && type->type == IDP_STRING && IDP_string_get(type)[0] != '\0';
  };
  for (const int i : snaps.index_range()) {
    /* A part is its typed bone and the chain connected to it. */
    for (int b = i; b != -1; b = snaps[b].connected ? snaps[b].parent : -1) {
      if (has_type(snaps[b].name.c_str())) {
        r_names.add(snaps[i].name);
        break;
      }
    }
  }
}

/** Plan the conversion of the selected chains of one armature. */
static void plan_convert(Job &job,
                         const Settings &settings,
                         const Set<std::string> *pose_selection,
                         int &r_locked,
                         int &r_done,
                         int &r_short,
                         int &r_rigify)
{
  const bArmature &arm = *job.arm;
  Vector<EditBone *> bones = selected_bones(arm, pose_selection);
  if (use_mirror(*job.ob, arm, pose_selection != nullptr)) {
    add_mirrored(arm, bones);
  }
  snap_armature(arm, job.ebones, job.snaps);
  Map<const EditBone *, int> index;
  for (const int i : job.ebones.index_range()) {
    index.add(job.ebones[i], i);
  }
  Set<std::string> rigify;
  rigify_bones(*job.ob, arm, job.ebones, job.snaps, rigify);
  Array<bool> selected(job.ebones.size(), false);
  for (EditBone *eb : bones) {
    if (eb->flag & BONE_EDITMODE_LOCKED) {
      r_locked++;
    }
    else if (is_part_of_unit(arm, *eb)) {
      r_done++;
    }
    else if (rigify.contains(eb->name)) {
      r_rigify++;
    }
    else {
      selected[index.lookup(eb)] = true;
    }
  }

  qb::Namer &namer = job.namer;
  namer = make_namer(job);
  for (const qb::Chain &chain : qb::find_chains(job.snaps, selected)) {
    float length = 0.0f;
    for (const int i : chain.bones) {
      length += math::distance(job.snaps[i].head, job.snaps[i].tail);
    }
    if (length < 1e-4f) {
      r_short += int(chain.bones.size());
      continue;
    }
    const float radius = measure_radius(*job.ob, job.meshes, job.snaps, chain);
    job.radii.append(radius);
    job.plans.append(qb::plan_chain(job.snaps, chain, settings.params, radius, namer));
  }
}

/**
 * What the new bones take over from the old ones: bone collections, custom properties, and how the
 * chain inherits from its parent. Also notes where old and new bones lie along the chain.
 */
static void take_over_settings(Job &job,
                               const qb::ChainPlan &plan,
                               const Span<EditBone *> controls,
                               const Span<EditBone *> bendy)
{
  const int plan_index = int(job.spots.size());
  job.pose_props.resize(job.users.size());

  const EditBone &first = *job.ebones[plan.old_bones.first()];
  EditBone &root = controls.is_empty() ? *bendy.first() : *controls.first();
  const eBone_Flag inherit = BONE_HINGE | BONE_NO_LOCAL_LOCATION;
  root.flag = (root.flag & ~inherit) | (first.flag & inherit);
  root.inherit_scale_mode = first.inherit_scale_mode;

  for (const int k : plan.old_bones.index_range()) {
    EditBone &old_bone = *job.ebones[plan.old_bones[k]];
    job.old_bones.add(old_bone.name,
                      {plan_index, plan.old_starts[k], old_bone.head, old_bone.tail});
    job.old_rests.add(old_bone.name, rest_matrix(old_bone));
    for (const qb::WeightShare &share : plan.weights[k]) {
      copy_collections(old_bone, *bendy[share.unit]);
    }
    /* Custom properties: the first old bone of a unit that has some gives them. */
    EditBone &unit = *bendy[plan.weights[k].first().unit];
    if (old_bone.prop && !unit.prop) {
      unit.prop = IDP_CopyProperty(old_bone.prop);
      job.prop_owner.add(old_bone.name, unit.name);
    }
    for (const int u : job.users.index_range()) {
      const bPoseChannel *pchan = BKE_pose_channel_find_name(job.users[u]->pose, old_bone.name);
      Vector<std::pair<std::string, IDProperty *>> &props = job.pose_props[u];
      if (pchan && pchan->prop &&
          std::none_of(props.begin(),
                       props.end(),
                       [&](const auto &item) { return item.first == unit.name; }))
      {
        props.append({unit.name, IDP_CopyProperty(pchan->prop)});
        job.prop_owner.add(old_bone.name, unit.name);
      }
    }
  }

  Vector<NewSpot> spots;
  for (const int j : controls.index_range()) {
    spots.append(
        {controls[j]->name, true, false, float3(controls[j]->head), rest_matrix(*controls[j])});
  }
  for (const int i : bendy.index_range()) {
    spots.append({bendy[i]->name,
                  false,
                  true,
                  float3(bendy[i]->head),
                  rest_matrix(*bendy[i]),
                  plan.bounds[i].s,
                  plan.bounds[i + 1].s});
  }
  job.spots.append(std::move(spots));

  const float3 start = job.ebones[plan.old_bones.first()]->head;
  const float3 chord = float3(job.ebones[plan.old_bones.last()]->tail) - start;
  bool straight = true;
  for (const int i : plan.old_bones) {
    const float3 d = float3(job.ebones[i]->tail) - start;
    const float t = math::dot(d, chord) / std::max(math::length_squared(chord), 1e-18f);
    straight &= math::distance(d, chord * t) < 1e-4f * plan.length;
  }
  job.straight.append(straight);
}

/** Write the planned chains into the edit bones and collect what is needed after the flush. */
static void write_convert(Main &bmain, Job &job, const Settings &settings, int &r_handles)
{
  bArmature &arm = *job.arm;
  const qb::Params &params = settings.params;

  for (const qb::ChainPlan &plan : job.plans) {
    for (const int i : plan.old_bones) {
      job.old_names.add(job.snaps[i].name);
    }
  }
  Set<const EditBone *> old_bones;
  Map<const EditBone *, int> plan_of;
  for (const int p : job.plans.index_range()) {
    Vector<std::string> deform_names;
    for (const int i : job.plans[p].old_bones) {
      EditBone *eb = job.ebones[i];
      old_bones.add(eb);
      plan_of.add(eb, p);
      deform_names.append((eb->flag & BONE_NO_DEFORM) ? "" : eb->name);
    }
    job.old_deform_names.append(std::move(deform_names));
  }

  /* Pose data of the old bones, while their channels exist. */
  for (Object *user : job.users) {
    Map<std::string, StaticPose> statics;
    for (const std::string &name : job.old_names) {
      if (bPoseChannel *pchan = BKE_pose_channel_find_name(user->pose, name.c_str())) {
        statics.add(name, static_pose(*pchan));
        if (!BLI_listbase_is_empty(&pchan->constraints)) {
          job.constrained_old.append(name);
        }
        if (has_own_settings(*pchan)) {
          job.with_settings.append(name);
        }
      }
    }
    job.statics.append(std::move(statics));
  }

  Vector<Vector<NewBone>> created(job.plans.size());
  Vector<Vector<EditBone *>> controls(job.plans.size());
  Vector<Vector<EditBone *>> bendy(job.plans.size());
  for (const int p : job.plans.index_range()) {
    const qb::ChainPlan &plan = job.plans[p];
    EditBone *parent = plan.attach == -1 ? nullptr : job.ebones[plan.attach];
    if (parent && old_bones.contains(parent)) {
      /* Hangs on another converted chain: the nearest new bone of that chain at the joint. */
      parent = nearest_new(created[plan_of.lookup(parent)], job.snaps[plan.old_bones[0]].head);
    }
    write_plan(arm,
               plan,
               params,
               job.radii[p],
               parent,
               nullptr,
               old_bones,
               created[p],
               controls[p],
               bendy[p]);
    for (const NewBone &b : created[p]) {
      job.new_names.append(b.bone->name);
    }
    take_over_settings(job, plan, controls[p], bendy[p]);
    if (params.controls && params.stretch) {
      for (const int u : plan.units.index_range()) {
        job.stretch.append({bendy[p][u]->name, controls[p][plan.units[u].b1]->name});
        job.stretch_lengths.append(plan.units[u].length);
      }
    }
  }
  Set<const EditBone *> new_bones;
  for (const Vector<NewBone> &list : created) {
    for (const NewBone &b : list) {
      new_bones.add(b.bone);
    }
  }

  /** The place of `point` along a replaced bone. */
  const auto place_on = [](const EditBone &old_bone, const float3 &point) {
    const float3 along = float3(old_bone.tail) - float3(old_bone.head);
    return std::clamp(math::dot(point - float3(old_bone.head), along) /
                          std::max(math::length_squared(along), 1e-18f),
                      0.0f,
                      1.0f);
  };

  /* Bones that hung on the old chain stay where they are, on the nearest new bone. */
  Vector<EditBone *> others;
  for (EditBone &eb : *arm.edbo) {
    if (!old_bones.contains(&eb) && !new_bones.contains(&eb)) {
      others.append(&eb);
    }
  }
  for (EditBone *eb : others) {
    if (eb->parent && old_bones.contains(eb->parent)) {
      EditBone *old_parent = eb->parent;
      EditBone *target = nearest_new(created[plan_of.lookup(old_parent)], float3(eb->head));
      /* Between two controls: on the bendy bone itself, or on an anchor that follows its curve. */
      if (target->segments > 1) {
        if (settings.follow_curve) {
          target = anchor_bone(job, *old_parent, place_on(*old_parent, float3(eb->head)));
        }
        else if (params.controls) {
          job.on_line.append(eb->name);
        }
      }
      /* Disconnected first: a connected bone would snap to the new parent's tail. A lock on its
       * location keeps it from being torn off the chain, as the connection did. */
      if (eb->flag & BONE_CONNECTED) {
        job.was_connected.append(eb->name);
      }
      eb->flag &= ~BONE_CONNECTED;
      eb->parent = target;
    }
    /* A custom handle on a removed bone would be a dangling pointer. */
    for (EditBone **handle : {&eb->bbone_prev, &eb->bbone_next}) {
      if (*handle && old_bones.contains(*handle)) {
        *handle = nearest_new(created[plan_of.lookup(*handle)], float3((*handle)->head));
        r_handles++;
      }
    }
  }

  /* Objects parented to an old bone follow the nearest new bone and stay where they are. */
  Set<Object *> users;
  users.add_multiple(job.users);
  collect_children(
      bmain,
      arm,
      users,
      [&](const EditBone &old_bone, const float3 &point) -> EditBone * {
        if (!old_bones.contains(&old_bone)) {
          return nullptr;
        }
        EditBone *target = nearest_new(created[plan_of.lookup(&old_bone)], point);
        if (settings.follow_curve && target->segments > 1) {
          return anchor_bone(job, old_bone, place_on(old_bone, point));
        }
        return target;
      },
      job.children);
  for (const ChildObject &child : job.children) {
    const EditBone *parent = ED_armature_ebone_find_name(arm.edbo, child.new_parent.c_str());
    if (params.controls && parent->segments > 1) {
      job.on_line.append(child.ob->id.name + 2);
    }
  }

  /* Keys: a plan whose units are exactly its old bones hands its F-curves to the control at each
   * old head (without controls, to the bendy bone itself). */
  for (const int p : job.plans.index_range()) {
    const qb::ChainPlan &plan = job.plans[p];
    if (!plan.one_to_one || (plan.attach != -1 && old_bones.contains(job.ebones[plan.attach]))) {
      continue;
    }
    for (const int k : plan.old_bones.index_range()) {
      EditBone *old_bone = job.ebones[plan.old_bones[k]];
      EditBone *target = params.controls ? controls[p][k] : bendy[p][k];
      float old_matrix[3][3], new_matrix[3][3], new_inverse[3][3];
      ED_armature_ebone_to_mat3(old_bone, old_matrix);
      ED_armature_ebone_to_mat3(target, new_matrix);
      transpose_m3_m3(new_inverse, new_matrix);
      KeyMove move;
      move.new_name = target->name;
      mul_m3_m3m3(move.to_new, new_inverse, old_matrix);
      job.key_moves.add(old_bone->name, move);
    }
  }

  /* Anchor bones for what else refers to the old bones, while there are edit bones. */
  int constraints = 0, modifiers = 0, drivers = 0;
  VectorSet<std::string> turned;
  redirect_references(bmain, job, true, constraints, modifiers, drivers, turned);

  /* The bendy bones are selected, not the controls: a click on a selected bone takes the one
   * behind it, so the first click or drag on the tail control would pull the hand or head at that
   * joint. */
  for (const Vector<EditBone *> &chain : bendy) {
    for (const EditBone *eb : chain) {
      job.select_names.append(eb->name);
    }
  }
  job.active_name = bendy.last().last()->name;

  for (const qb::ChainPlan &plan : job.plans) {
    for (const int i : plan.old_bones) {
      ED_armature_ebone_remove(&arm, job.ebones[i]);
    }
  }
  deselect_edit_bones(arm);
  for (const std::string &name : job.select_names) {
    select_edit_bone(*ED_armature_ebone_find_name(arm.edbo, name.c_str()));
  }
  arm.act_edbone = ED_armature_ebone_find_name(arm.edbo, job.active_name.c_str());
}

/** Strip the tool's own name parts so a grown unit does not repeat them. */
static void base_without_tokens(const StringRef name, std::string &r_base, std::string &r_side)
{
  qb::split_side(name, r_base, r_side);
  for (const char *token : {".bendy", ".ctrl"}) {
    if (StringRef(r_base).endswith(token)) {
      r_base.resize(r_base.size() - strlen(token));
    }
  }
}

/** A bendy bone that starts at this control. */
static bool starts_unit(const bArmature &arm, const EditBone &control)
{
  for (const EditBone &eb : *arm.edbo) {
    if (eb.segments > 1 && (eb.bbone_prev == &control || eb.parent == &control) &&
        same_place(eb.head, control.head, len_v3v3(eb.head, eb.tail)))
    {
      return true;
    }
  }
  return false;
}

/**
 * Plan one unit from the active bone, and from its mirror with X-Axis Mirror. `r_taken`: there is
 * a bendy bone already where the new one would lie.
 */
static void plan_grow(Job &job, const Settings &settings, const bool from_pose, bool &r_taken)
{
  const bArmature &arm = *job.arm;
  EditBone *active = arm.act_edbone;
  if (!active) {
    return;
  }
  job.grow_from_control = is_control(arm, *active);
  Vector<EditBone *> sources = {active};
  if (use_mirror(*job.ob, arm, from_pose)) {
    add_mirrored(arm, sources);
  }
  qb::Namer namer = make_namer(job);
  for (EditBone *source : sources) {
    /* Growing on from the tip of a bendy bone shares its tail control, as neighbors do. From its
     * root the new unit hangs on the head control: a child of the bendy bone would be stretched.
     */
    const bool from_head = settings.grow_from == GrowFrom::Head;
    EditBone *from = source;
    EditBone *parent = source;
    if (!is_control(arm, *source)) {
      EditBone *handle = from_head ? source->bbone_prev : source->bbone_next;
      if (handle && is_control(arm, *handle)) {
        parent = handle;
        if (!from_head) {
          from = handle;
        }
      }
    }
    /* A control has its joint at the head, Grow From does not apply to it. */
    const bool control = is_control(arm, *from);
    if (control && starts_unit(arm, *from)) {
      r_taken = true;
      continue;
    }
    const float3 head = from->head;
    const float3 tail = from->tail;
    const float own_length = math::distance(head, tail);
    float length = settings.grow_length;
    float3 origin = head;
    if (control) {
      /* Growing from a control: it becomes the head control, as in a converted chain. */
      if (length <= 0.0f) {
        for (const EditBone &eb : *arm.edbo) {
          if (eb.bbone_next == from) {
            length = math::distance(float3(eb.head), float3(eb.tail));
          }
        }
      }
      if (length <= 0.0f) {
        length = std::max(own_length * 5.0f, 0.1f);
      }
    }
    else {
      origin = from_head ? head : tail;
      if (length <= 0.0f) {
        length = own_length;
      }
    }
    if (length < 1e-4f) {
      continue;
    }
    float matrix[3][3];
    ED_armature_ebone_to_mat3(from, matrix);
    std::string base, side;
    base_without_tokens(from->name, base, side);
    /* From the root the new unit grows backwards, not on top of the active bone. */
    const bool backwards = !control && from_head;
    const bool reuse = control && settings.params.controls;
    job.plans.append(qb::plan_grow(origin,
                                   backwards ? head - tail : tail - head,
                                   float3(matrix[2]),
                                   length,
                                   settings.params,
                                   base,
                                   side,
                                   reuse ? from->name : "",
                                   namer));
    job.grow_sources.append(parent);
    job.grow_reuse.append(reuse ? from : nullptr);
  }
}

/**
 * The thickness of a grown unit: as thick as the bendy bone it continues, otherwise a tenth of its
 * length. There is no mesh to measure, and the thickness of a long chain leaves one bone on its
 * own too thin to click.
 */
static float grow_radius(const bArmature &arm, const EditBone &source, const float length)
{
  if (!is_control(arm, source) && source.segments > 1) {
    return source.xwidth * 2.0f;
  }
  for (const EditBone &eb : *arm.edbo) {
    if (eb.segments > 1 && ELEM(&source, eb.bbone_next, eb.bbone_prev)) {
      return eb.xwidth * 2.0f;
    }
  }
  return length * 0.1f;
}

static void write_grow(Job &job, const Settings &settings)
{
  bArmature &arm = *job.arm;
  Vector<std::string> tails;
  for (const int p : job.plans.index_range()) {
    const qb::ChainPlan &plan = job.plans[p];
    Vector<NewBone> created;
    Vector<EditBone *> controls, bendy;
    EditBone *reuse = job.grow_reuse[p];
    write_plan(arm,
               plan,
               settings.params,
               grow_radius(arm, *job.grow_sources[p], plan.length),
               reuse ? nullptr : job.grow_sources[p],
               reuse,
               {},
               created,
               controls,
               bendy);
    for (const NewBone &b : created) {
      job.new_names.append(b.bone->name);
    }
    copy_collections(*job.grow_sources[p], *bendy.first());
    if (settings.params.controls && settings.params.stretch) {
      job.stretch.append({bendy.first()->name, controls.last()->name});
      job.stretch_lengths.append(plan.units.first().length);
    }
    tails.append(settings.params.controls ? controls.last()->name : bendy.last()->name);
  }
  /* Only the new tail is selected and active: the next run grows from it and shares it. */
  deselect_edit_bones(arm);
  for (const std::string &name : tails) {
    select_edit_bone(*ED_armature_ebone_find_name(arm.edbo, name.c_str()));
  }
  job.select_names = tails;
  job.active_name = tails.first();
  arm.act_edbone = ED_armature_ebone_find_name(arm.edbo, job.active_name.c_str());
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Mode Handling
 * \{ */

/** The armatures the operators work on: all armatures that share the mode of the active one. */
static Vector<Object *> armatures_in_mode(bContext *C, Object *active)
{
  Main *bmain = CTX_data_main(C);
  const Scene *scene = CTX_data_scene(C);
  ViewLayer *view_layer = CTX_data_view_layer(C);
  const eObjectMode mode = (active->mode & OB_MODE_EDIT) ? OB_MODE_EDIT : OB_MODE_POSE;
  Vector<Object *> objects = {active};
  for (Object *ob : BKE_view_layer_array_from_objects_in_mode_unique_data(
           *bmain, scene, view_layer, CTX_wm_view3d(C), mode))
  {
    if (ob->type == OB_ARMATURE && ob->data != active->data) {
      objects.append(ob);
    }
  }
  return objects;
}

static bool armature_editable(const Object &ob)
{
  /* Bones are on the data, constraints on the object. */
  return ob.data && ID_IS_EDITABLE(&ob.id) && !ID_IS_OVERRIDE_LIBRARY(&ob.id) &&
         ID_IS_EDITABLE(ob.data) && !ID_IS_OVERRIDE_LIBRARY(ob.data);
}

/**
 * Flush the edit bones into the armatures and end in Pose Mode. `objects` had their edit bones
 * changed. From Edit Mode this is a real mode switch, from Pose Mode only the data is flushed.
 */
static void flush_and_pose_mode(bContext *C, const Span<Object *> objects, const bool from_edit)
{
  Main *bmain = CTX_data_main(C);
  Scene *scene = CTX_data_scene(C);
  if (from_edit) {
    ed::object::mode_set(C, OB_MODE_POSE);
  }
  for (Object *ob : objects) {
    bArmature *arm = id_cast<bArmature *>(ob->data);
    if (!arm->edbo) {
      continue;
    }
    if (from_edit) {
      /* An armature the mode switch left in Edit Mode (not selected). */
      ed::object::editmode_exit_ex(bmain, scene, ob, ed::object::EM_FREEDATA);
    }
    else {
      ED_armature_from_edit(bmain, arm);
      ED_armature_edit_free(arm);
    }
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name After the Flush
 * \{ */

static void set_pose_selection(Object &ob, const Job &job)
{
  bArmature &arm = *id_cast<bArmature *>(ob.data);
  for (bPoseChannel &pchan : ob.pose->chanbase) {
    animrig::bone_deselect(&pchan);
  }
  for (const std::string &name : job.select_names) {
    if (bPoseChannel *pchan = BKE_pose_channel_find_name(ob.pose, name.c_str())) {
      animrig::bone_select(pchan);
    }
  }
  if (Bone *bone = BKE_armature_find_bone_name(&arm, job.active_name.c_str())) {
    arm.act_bone = bone;
  }
}

static void write_pose(Main &bmain, Job &job, const Settings &settings)
{
  bArmature &arm = *job.arm;
  for (const int u : job.users.index_range()) {
    Object *user = job.users[u];
    if (u < job.pose_props.size()) {
      for (auto &[name, prop] : job.pose_props[u]) {
        bPoseChannel *pchan = BKE_pose_channel_find_name(user->pose, name.c_str());
        if (pchan && !pchan->prop) {
          pchan->prop = prop;
        }
        else {
          IDP_FreeProperty(prop);
        }
      }
      job.pose_props[u].clear();
    }
    for (const std::string &name : job.was_connected) {
      if (bPoseChannel *pchan = BKE_pose_channel_find_name(user->pose, name.c_str())) {
        pchan->protectflag |= OB_LOCK_LOC;
      }
    }
    for (const int i : job.stretch.index_range()) {
      bPoseChannel *pchan = BKE_pose_channel_find_name(user->pose, job.stretch[i].first.c_str());
      if (!pchan) {
        continue;
      }
      bConstraint *con = BKE_constraint_add_for_pose(
          user, pchan, STRETCH_NAME, CONSTRAINT_TYPE_STRETCHTO);
      bStretchToConstraint *data = static_cast<bStretchToConstraint *>(con->data);
      data->tar = user;
      STRNCPY_UTF8(data->subtarget, job.stretch[i].second.c_str());
      data->orglength = job.stretch_lengths[i];
      data->volmode = settings.params.keep_volume ? VOLUME_XZ : NO_VOLUME;
      data->plane = PLANE_X;
      /* Pose Space, see the invariants at the top of the file. */
      con->ownspace = CONSTRAINT_SPACE_POSE;
      con->tarspace = CONSTRAINT_SPACE_POSE;
    }
    for (const Anchor &anchor : job.anchors) {
      bPoseChannel *pchan = BKE_pose_channel_find_name(user->pose, anchor.name.c_str());
      if (!pchan) {
        continue;
      }
      bConstraint *con = BKE_constraint_add_for_pose(
          user, pchan, FOLLOW_NAME, CONSTRAINT_TYPE_ARMATURE);
      bArmatureConstraint *data = static_cast<bArmatureConstraint *>(con->data);
      bConstraintTarget *ct = MEM_new<bConstraintTarget>(__func__);
      ct->tar = user;
      STRNCPY_UTF8(ct->subtarget, anchor.unit.c_str());
      ct->weight = 1.0f;
      BLI_addtail(&data->targets, ct);
    }
    set_pose_selection(*user, job);
    BKE_pose_tag_recalc(&bmain, user->pose);
    DEG_id_tag_update(&user->id, ID_RECALC_GEOMETRY | ID_RECALC_TRANSFORM);
  }
  DEG_id_tag_update(&arm.id, ID_RECALC_SYNC_TO_EVAL | ID_RECALC_SELECT);
}

static void finish(bContext *C)
{
  DEG_relations_tag_update(CTX_data_main(C));
  WM_event_add_notifier(C, NC_OBJECT | ND_POSE, nullptr);
  WM_event_add_notifier(C, NC_OBJECT | ND_BONE_SELECT, nullptr);
  WM_event_add_notifier(C, NC_OBJECT | ND_BONE_COLLECTION, nullptr);
  WM_event_add_notifier(C, NC_OBJECT | ND_CONSTRAINT, nullptr);
  WM_event_add_notifier(C, NC_GEOM | ND_DATA, nullptr);
  WM_event_add_notifier(C, NC_ANIMATION | ND_KEYFRAME | NA_EDITED, nullptr);
  ED_outliner_select_sync_from_pose_bone_tag(C);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Quick Bendy Bone Operator
 * \{ */

static bool quick_bendy_poll(bContext *C)
{
  const Object *ob = CTX_data_active_object(C);
  if (!ob || ob->type != OB_ARMATURE || !(ob->mode & (OB_MODE_EDIT | OB_MODE_POSE))) {
    CTX_wm_operator_poll_msg_set(C, "Select bones of an armature in Edit Mode or Pose Mode");
    return false;
  }
  if (!armature_editable(*ob)) {
    CTX_wm_operator_poll_msg_set(C, "The bones of a linked armature cannot be changed");
    return false;
  }
  return true;
}

static Settings settings_from_operator(wmOperator *op)
{
  Settings s;
  qb::Params &p = s.params;
  p.units = qb::Units(RNA_enum_get(op->ptr, "units"));
  p.unit_count = RNA_int_get(op->ptr, "unit_count");
  p.segments_mode = qb::SegmentsMode(RNA_enum_get(op->ptr, "segments_mode"));
  p.segments = RNA_int_get(op->ptr, "segments");
  p.segment_length = RNA_float_get(op->ptr, "segment_length");
  p.ease_in = RNA_float_get(op->ptr, "ease_in");
  p.ease_out = RNA_float_get(op->ptr, "ease_out");
  p.handle_type = qb::HandleType(RNA_enum_get(op->ptr, "handle_type"));
  p.controls = RNA_boolean_get(op->ptr, "controls");
  p.control_length = RNA_float_get(op->ptr, "control_length");
  p.stretch = RNA_boolean_get(op->ptr, "stretch");
  p.keep_volume = RNA_boolean_get(op->ptr, "keep_volume");
  p.keep_weights = RNA_boolean_get(op->ptr, "keep_weights");
  p.fit_curve = RNA_boolean_get(op->ptr, "fit_curve");
  s.follow_curve = RNA_boolean_get(op->ptr, "follow_curve");
  s.grow_from = GrowFrom(RNA_enum_get(op->ptr, "grow_from"));
  s.grow_length = RNA_float_get(op->ptr, "grow_length");
  return s;
}

/** Made by this tool: a bendy bone or control in one of its collections. */
static bool is_own_bone(const EditBone &eb)
{
  for (const BoneCollectionReference &ref : eb.bone_collections) {
    if (STREQ(ref.bcoll->name, COLLECTION_CONTROLS) || STREQ(ref.bcoll->name, COLLECTION_DEFORM)) {
      return true;
    }
  }
  return false;
}

/**
 * Automatic: convert the selected chain, or grow when there is none or a unit is selected. Several
 * bendy bones the tool did not make (the deform bones of a Rigify limb) are a chain to convert,
 * which then says they are bendy already, not a request for one more bone.
 */
static Action resolve_action(const Object &ob, const Set<std::string> *pose_selection)
{
  bArmature &arm = *id_cast<bArmature *>(ob.data);
  const Vector<EditBone *> selected = selected_bones(arm, pose_selection);
  if (selected.is_empty()) {
    return Action::Grow;
  }
  if (arm.act_edbone) {
    const bool own = std::all_of(
        selected.begin(), selected.end(), [](const EditBone *eb) { return is_own_bone(*eb); });
    if (own || selected.size() == 1) {
      for (const EditBone *eb : selected) {
        if (eb->segments > 1 || is_control(arm, *eb)) {
          return Action::Grow;
        }
      }
    }
  }
  return Action::Convert;
}

static wmOperatorStatus quick_bendy_exec(bContext *C, wmOperator *op)
{
  Main *bmain = CTX_data_main(C);
  Object *active = CTX_data_active_object(C);
  const bool from_edit = active->mode & OB_MODE_EDIT;
  const Settings settings = settings_from_operator(op);
  Action action = Action(RNA_enum_get(op->ptr, "action"));
  if (action == Action::Auto) {
    if (from_edit) {
      action = resolve_action(*active, nullptr);
    }
    else {
      const Set<std::string> pose_selection = read_pose_selection(*active);
      bArmature *arm = id_cast<bArmature *>(active->data);
      ED_armature_to_edit(arm);
      action = resolve_action(*active, &pose_selection);
      ED_armature_edit_free(arm);
    }
  }

  /* Refuse before anything changes. */
  Vector<std::unique_ptr<Job>> jobs;
  const Vector<Object *> objects = action == Action::Convert ? armatures_in_mode(C, active) :
                                                               Vector<Object *>{active};
  for (Object *ob : objects) {
    if (!armature_editable(*ob)) {
      BKE_report(op->reports,
                 RPT_ERROR,
                 RPT_("Armature: cancelled - linked or overridden data cannot be changed"));
      return OPERATOR_CANCELLED;
    }
    std::unique_ptr<Job> job = std::make_unique<Job>();
    job->ob = ob;
    job->arm = id_cast<bArmature *>(ob->data);
    job->users = armature_users(*bmain, *job->arm);
    job->meshes = bound_meshes(*bmain, job->users);
    if (action == Action::Convert && settings.params.keep_weights) {
      for (Object *mesh : job->meshes) {
        if (BKE_object_is_in_editmode(mesh)) {
          BKE_reportf(op->reports,
                      RPT_ERROR,
                      RPT_("Weights: cancelled - leave Edit Mode on the mesh \"%s\" first"),
                      mesh->id.name + 2);
          return OPERATOR_CANCELLED;
        }
      }
    }
    jobs.append(std::move(job));
  }

  /* Plan. Pose Mode has no edit bones, make them for the time of the operator. */
  int locked = 0, done = 0, too_short = 0, rigify = 0;
  bool taken = false;
  Vector<Object *> planned;
  Vector<Job *> work;
  for (std::unique_ptr<Job> &job : jobs) {
    Set<std::string> pose_selection;
    if (!from_edit) {
      pose_selection = read_pose_selection(*job->ob);
      ED_armature_to_edit(job->arm);
    }
    if (action == Action::Convert) {
      plan_convert(
          *job, settings, from_edit ? nullptr : &pose_selection, locked, done, too_short, rigify);
    }
    else {
      plan_grow(*job, settings, !from_edit, taken);
    }
    if (!job->plans.is_empty()) {
      work.append(job.get());
      planned.append(job->ob);
    }
  }

  Messages messages;
  for (const Job *job : work) {
    if (is_rigify_rig(*job->arm)) {
      messages.warning(
          RPT_("Rigify: this is a generated rig - generating it again removes the new bones"));
      break;
    }
  }
  if (done) {
    messages.warning(format(
        RPT_("Selection: %d bone(s) left as they are - they already belong to a bendy bone"),
        done));
  }
  if (locked) {
    messages.warning(
        format(RPT_("Selection: %d bone(s) skipped - locked bones are not changed"), locked));
  }
  if (rigify) {
    messages.warning(format(RPT_("Selection: %d bone(s) skipped - Rigify needs them"), rigify));
  }
  if (too_short) {
    messages.warning(
        format(RPT_("Selection: %d bone(s) skipped - the chain is too short"), too_short));
  }

  if (work.is_empty()) {
    if (!from_edit) {
      for (std::unique_ptr<Job> &job : jobs) {
        ED_armature_edit_free(job->arm);
      }
    }
    messages.flush(op->reports, "");
    /* Say why nothing was left to convert, a selection that is there must not ask for one. */
    const char *reason = taken ? RPT_(
                                     "Active Bone: cancelled - a bendy bone already starts here, "
                                     "grow from the last control of the chain") :
                         action != Action::Convert ?
                                 RPT_("Active Bone: cancelled - click a bone to grow from first") :
                         rigify ? RPT_(
                                      "Selection: cancelled - Rigify needs these bones as they "
                                      "are, convert bones you added yourself") :
                         done   ? RPT_("Selection: cancelled - the bones are already bendy") :
                         locked ? RPT_("Selection: cancelled - the bones are locked") :
                         too_short ?
                                  RPT_("Selection: cancelled - the chain is too short") :
                                  RPT_("Selection: cancelled - select the bones of a chain first");
    BKE_report(op->reports, RPT_ERROR, reason);
    return OPERATOR_CANCELLED;
  }

  /* Write the edit bones. */
  int handles = 0;
  for (Job *job : work) {
    if (action == Action::Convert) {
      write_convert(*bmain, *job, settings, handles);
    }
    else {
      write_grow(*job, settings);
    }
  }

  Vector<Object *> touched;
  for (std::unique_ptr<Job> &job : jobs) {
    touched.append(job->ob);
  }
  flush_and_pose_mode(C, touched, from_edit);

  /* Constraints, weights, keys and object parenting. */
  VectorSet<std::string> moved, resampled, scale, other, modifiers, lost;
  VectorSet<std::string> constraints, drivers, constrained_old, shared_action;
  VectorSet<std::string> turned, posed, with_settings, on_line, other_bound;
  VectorSet<std::string> kept_groups, modifiers_left;
  int chains = 0, units = 0, children = 0, redirected = 0, was_connected = 0;
  int modifier_targets = 0, driver_targets = 0, anchors = 0;
  bool merged = false, nla = false;
  std::string first_unit;
  for (Job *job : work) {
    write_pose(*bmain, *job, settings);
    chains += int(job->plans.size());
    for (const qb::ChainPlan &plan : job->plans) {
      units += int(plan.units.size());
      merged |= !plan.one_to_one;
    }
    if (first_unit.empty()) {
      first_unit = job->plans.first().units.first().name;
    }
    if (action != Action::Convert) {
      continue;
    }

    if (settings.params.keep_weights) {
      for (Object *mesh : job->meshes) {
        if (!ID_IS_EDITABLE(mesh->data) || ID_IS_OVERRIDE_LIBRARY(mesh->data)) {
          messages.warning(format(RPT_("Weights: not moved on \"%s\" - the mesh is linked"),
                                  std::string(mesh->id.name + 2)));
          continue;
        }
        Set<std::string> in_use;
        groups_in_use(*bmain, *mesh, job->old_names, in_use);
        for (const std::string &name : in_use) {
          kept_groups.add(name);
        }
        remap_weights(*mesh, job->plans, job->old_deform_names, in_use);
        if (!has_bone_group(*mesh, *job->arm)) {
          add_empty_groups(*mesh, job->plans, job->old_names);
        }
      }
      find_other_bound(*bmain, job->users, job->old_names, other_bound);
    }
    else {
      for (Object *mesh : job->meshes) {
        if (ID_IS_EDITABLE(mesh->data) && !ID_IS_OVERRIDE_LIBRARY(mesh->data)) {
          add_empty_groups(*mesh, job->plans, job->old_names);
        }
      }
    }

    Set<Object *> rigs;
    rigs.add_multiple(job->users);
    for (Object &ob : bmain->objects) {
      if (ob.type == OB_LATTICE && ID_IS_EDITABLE(ob.data) && !ID_IS_OVERRIDE_LIBRARY(ob.data) &&
          is_deformed_by(ob, rigs) && !has_bone_group(ob, *job->arm))
      {
        add_empty_groups(ob, job->plans, job->old_names);
      }
    }

    for (const int u : job->users.index_range()) {
      Object &user = *job->users[u];
      Set<std::string> pose_moved;
      move_pose(user, job->key_moves, job->statics[u], pose_moved, scale);
      if (const Object *sharer = other_action_user(*bmain, user)) {
        shared_action.add(sharer->id.name + 2);
      }
      else {
        move_keys(*bmain,
                  user,
                  job->key_moves,
                  job->statics[u],
                  moved,
                  resampled,
                  scale,
                  other,
                  modifiers);
      }
      if (animrig::Channelbag *channels = object_channelbag(user)) {
        keyed_bones(channels->fcurves(), job->old_names, lost);
      }
      for (const auto item : job->statics[u].items()) {
        if (!is_rest_pose(item.value) && !pose_moved.contains(item.key)) {
          posed.add(item.key);
        }
      }
      if (const AnimData *adt = BKE_animdata_from_id(&user.id)) {
        VectorSet<std::string> strip_keys;
        for (const NlaTrack &track : adt->nla_tracks) {
          for (const NlaStrip &strip : track.strips) {
            if (strip.act) {
              if (animrig::Channelbag *channels = animrig::channelbag_for_action_slot(
                      strip.act->wrap(), strip.action_slot_handle))
              {
                keyed_bones(channels->fcurves(), job->old_names, strip_keys);
              }
            }
          }
        }
        nla |= !strip_keys.is_empty();
      }
    }

    apply_children(job->children);
    children += int(job->children.size());

    redirect_references(*bmain, *job, false, redirected, modifier_targets, driver_targets, turned);
    anchors += int(job->anchors.size());
    Set<Object *> users;
    users.add_multiple(job->users);
    find_references(*bmain, users, job->old_names, constraints, modifiers_left, drivers);
    with_settings.add_multiple(job->with_settings);
    on_line.add_multiple(job->on_line);
    was_connected += int(job->was_connected.size());
    for (const std::string &name : job->constrained_old) {
      constrained_old.add(name);
    }
  }
  finish(C);

  /* The redo panel shows the options of what was done. */
  RNA_enum_set(op->ptr, "action", int(action));
  if (action == Action::Grow) {
    RNA_float_set(op->ptr, "grow_length", work.first()->plans.first().length);
    RNA_boolean_set(op->ptr, "from_control", work.first()->grow_from_control);
  }

  if (!moved.is_empty()) {
    messages.info(
        format(RPT_("Keys: moved from %d bone(s) to their new controls"), int(moved.size())));
  }
  if (children) {
    messages.info(format(RPT_("Children: %d object(s) re-parented to the new bones"), children));
  }
  if (handles) {
    messages.warning(
        format(RPT_("Handles: %d custom handle(s) use the new bones - the old ones were replaced"),
               handles));
  }
  if (was_connected) {
    messages.info(
        format(RPT_("Children: location locked on %d bone(s) - they were connected to the chain"),
               was_connected));
  }
  if (redirected) {
    messages.info(format(RPT_("Constraints: %d target(s) moved to the new bones"), redirected));
  }
  if (modifier_targets) {
    messages.info(
        format(RPT_("Modifiers: %d bone target(s) moved to the new bones"), modifier_targets));
  }
  if (driver_targets) {
    messages.info(format(RPT_("Drivers: %d variable(s) read the new bones now"), driver_targets));
  }
  if (anchors) {
    messages.info(format(
        RPT_("Anchors: added %d hidden bone(s) in the collection Bendy Anchors - they carry what "
             "was attached along the chain"),
        anchors));
  }
  if (!kept_groups.is_empty()) {
    messages.info(
        format(RPT_("Weights: kept old vertex group(s) too, something else uses them: %s"),
               name_list(kept_groups.as_span())));
  }
  if (!turned.is_empty()) {
    messages.warning(format(RPT_("Constraints: check the rotation - the new bone points another "
                                 "way than the old one: %s"),
                            name_list(turned.as_span())));
  }
  if (!on_line.is_empty()) {
    messages.warning(format(RPT_("Children: follow the ends of the bendy bone, not its curve - "
                                 "turn on Children Follow Curve: %s"),
                            name_list(on_line.as_span())));
  }
  if (!with_settings.is_empty()) {
    messages.warning(format(RPT_("Bone Settings: custom shapes, IK settings and locks are not "
                                 "kept - the bones were replaced: %s"),
                            name_list(with_settings.as_span())));
  }
  if (!other_bound.is_empty()) {
    messages.warning(format(RPT_("Weights: not moved - only meshes are supported: %s"),
                            name_list(other_bound.as_span())));
  }
  if (!posed.is_empty()) {
    messages.warning(
        format(RPT_("Pose: cleared - the new controls start in the rest position: %s"),
               name_list(posed.as_span())));
  }
  if (!constrained_old.is_empty()) {
    messages.warning(format(RPT_("Constraints: removed - they were on the replaced bones: %s"),
                            name_list(constrained_old.as_span())));
  }
  if (!constraints.is_empty()) {
    messages.warning(format(RPT_("Constraints: not moved - they still use the replaced bones: %s"),
                            name_list(constraints.as_span())));
  }
  if (!modifiers_left.is_empty()) {
    messages.warning(format(RPT_("Modifiers: not moved - they still use the replaced bones: %s"),
                            name_list(modifiers_left.as_span())));
  }
  if (!drivers.is_empty()) {
    messages.warning(format(RPT_("Drivers: not moved - they still use the replaced bones: %s"),
                            name_list(drivers.as_span())));
  }
  if (!shared_action.is_empty()) {
    messages.warning(format(RPT_("Keys: not moved - the action is also used by: %s"),
                            name_list(shared_action.as_span())));
  }
  if (!resampled.is_empty()) {
    messages.warning(format(RPT_("Keys: the motion between them can differ a little - the control "
                                 "points another way than the old bone: %s"),
                            name_list(resampled.as_span())));
  }
  if (!scale.is_empty()) {
    messages.warning(
        format(RPT_("Scale: not moved - the control points another way than the old bone: %s"),
               name_list(scale.as_span())));
  }
  if (!other.is_empty()) {
    messages.warning(format(RPT_("Keys: only location and rotation were moved: %s"),
                            name_list(other.as_span())));
  }
  if (!modifiers.is_empty()) {
    messages.warning(
        format(RPT_("Keys: curve modifiers are not kept - the curves have new keys: %s"),
               name_list(modifiers.as_span())));
  }
  if (nla) {
    messages.warning(
        RPT_("Keys: not moved in NLA strips - the strips still use the replaced bones"));
  }
  if (!lost.is_empty()) {
    messages.warning(format(
        merged ? RPT_("Keys: no longer used - they only follow with Bendy Bones set to "
                      "One per Bone: %s") :
                 RPT_("Keys: no longer used - they could not be moved to the new bones: %s"),
        name_list(lost.as_span())));
  }

  messages.flush(
      op->reports,
      action == Action::Convert ?
          format(RPT_("Chain: converted %d chain(s) into %d bendy bone(s)"), chains, units) :
          format(RPT_("Grow: added the bendy bone %s"), first_unit));
  return OPERATOR_FINISHED;
}

/** The Grow entry of the menus has its own name, the title of its tooltip and redo panel. */
static std::string quick_bendy_name(wmOperatorType * /*ot*/, PointerRNA *ptr)
{
  if (Action(RNA_enum_get(ptr, "action")) == Action::Grow) {
    return CTX_IFACE_(BLT_I18NCONTEXT_OPERATOR_DEFAULT, "Grow Bendy Bone");
  }
  return "";
}

/** The Grow entry of the menus has its own tooltip. */
static std::string quick_bendy_description(bContext * /*C*/,
                                           wmOperatorType * /*ot*/,
                                           PointerRNA *ptr)
{
  if (Action(RNA_enum_get(ptr, "action")) == Action::Grow) {
    return TIP_("Add one more bendy bone at the end of the active bone");
  }
  return "";
}

/**
 * Top to bottom: how many bones, how finely they bend, the curve, the controls, the mesh. Options
 * that do not apply are left out, options of a checkbox sit indented below it.
 */
static void quick_bendy_ui(bContext * /*C*/, wmOperator *op)
{
  ui::Layout &layout = *op->layout;
  PointerRNA *ptr = op->ptr;
  layout.use_property_decorate_set(false);
  layout.use_property_split_set(true);

  const bool grow = Action(RNA_enum_get(ptr, "action")) == Action::Grow;
  const bool controls = RNA_boolean_get(ptr, "controls");
  const auto prop = [&](ui::Layout &parent, const char *name) {
    parent.prop(ptr, name, UI_ITEM_NONE, std::nullopt, ICON_NONE);
  };
  /* BFA - checkboxes sit left, before their label. One with options gets the triangle. */
  const auto checkbox = [&](const char *name, const int indent, const bool has_options) {
    ui::Layout &row = layout.row(false);
    row.use_property_split_set(false);
    for ([[maybe_unused]] const int i : IndexRange(indent)) {
      row.separator();
    }
    prop(row, name);
    if (has_options) {
      row.label("",
                RNA_boolean_get(ptr, name) ? ICON_DISCLOSURE_TRI_DOWN : ICON_DISCLOSURE_TRI_RIGHT);
    }
  };
  const auto child = [&](const char *name) {
    ui::Layout &row = layout.row(false);
    row.separator();
    prop(row, name);
  };

  if (grow) {
    if (!RNA_boolean_get(ptr, "from_control")) {
      prop(layout, "grow_from");
    }
    prop(layout, "grow_length");
  }
  else {
    prop(layout, "units");
    if (qb::Units(RNA_enum_get(ptr, "units")) == qb::Units::Number) {
      prop(layout, "unit_count");
    }
  }
  prop(layout, "segments_mode");
  switch (qb::SegmentsMode(RNA_enum_get(ptr, "segments_mode"))) {
    case qb::SegmentsMode::Auto:
      break;
    case qb::SegmentsMode::Length:
      prop(layout, "segment_length");
      break;
    case qb::SegmentsMode::Number:
      prop(layout, "segments");
      break;
  }

  layout.separator();
  prop(layout, "ease_in");
  prop(layout, "ease_out");
  if (!grow && controls &&
      qb::HandleType(RNA_enum_get(ptr, "handle_type")) == qb::HandleType::Tangent)
  {
    checkbox("fit_curve", 0, false);
  }

  layout.separator();
  checkbox("controls", 0, true);
  if (controls) {
    child("control_length");
    child("handle_type");
    checkbox("stretch", 1, true);
    if (RNA_boolean_get(ptr, "stretch")) {
      checkbox("keep_volume", 2, false);
    }
  }

  if (!grow) {
    layout.separator();
    checkbox("keep_weights", 0, false);
    checkbox("follow_curve", 0, false);
  }
}

void ARMATURE_OT_quick_bendy_bone(wmOperatorType *ot)
{
  static const EnumPropertyItem action_items[] = {
      {int(Action::Auto),
       "AUTO",
       0,
       "Automatic",
       "Convert the selected chain. With a control, a bendy bone or nothing selected, grow from "
       "the "
       "active bone"},
      {int(Action::Convert),
       "CONVERT",
       0,
       "Convert Chain",
       "Turn the selected chain into bendy bones"},
      {int(Action::Grow),
       "GROW",
       0,
       "Grow",
       "Add one more bendy bone at the end of the active bone"},
  };
  static const EnumPropertyItem units_items[] = {
      {int(qb::Units::One), "ONE", 0, "One", "One bendy bone for the whole chain"},
      {int(qb::Units::PerBone),
       "PER_BONE",
       0,
       "One per Bone",
       "One bendy bone for each bone of the chain, keeps the animation of the chain. A control "
       "bends only the bones beside it, for one wide smooth bend choose One"},
      {int(qb::Units::Number),
       "NUMBER",
       0,
       "Number",
       "Split the chain evenly into this many bendy bones"},
  };
  static const EnumPropertyItem segments_items[] = {
      {int(qb::SegmentsMode::Auto),
       "AUTO",
       0,
       "Auto",
       "At least 8 segments, long bendy bones on thin meshes get more"},
      {int(qb::SegmentsMode::Length),
       "LENGTH",
       0,
       "Length",
       "As many segments as fit, all about the same length"},
      {int(qb::SegmentsMode::Number),
       "NUMBER",
       0,
       "Number",
       "The same number of segments for every bendy bone"},
  };
  static const EnumPropertyItem handle_items[] = {
      {int(qb::HandleType::Tangent),
       "TANGENT",
       0,
       "Tangent",
       "The bend follows the direction the controls point in"},
      {int(qb::HandleType::Absolute),
       "ABSOLUTE",
       0,
       "Absolute",
       "The bend also follows where the controls are, it is rounder when a control is pulled"},
  };
  static const EnumPropertyItem grow_items[] = {
      {int(GrowFrom::Tail), "TAIL", 0, "Tail", "Continue at the tip of the active bone"},
      {int(GrowFrom::Head),
       "HEAD",
       0,
       "Head",
       "Go the other way, starting at the root of the active bone"},
  };

  ot->name = "Quick Bendy Bone";
  ot->idname = "ARMATURE_OT_quick_bendy_bone";
  ot->description =
      "Turn the selected chain of bones into bendy bones with a control at each end. With a "
      "control or a bendy bone selected, add one more bendy bone to it";

  ot->exec = quick_bendy_exec;
  ot->poll = quick_bendy_poll;
  ot->ui = quick_bendy_ui;
  ot->get_name = quick_bendy_name;
  ot->get_description = quick_bendy_description;

  ot->flag = OPTYPE_REGISTER | OPTYPE_UNDO;

  rna::StructBuilder srna = ot->srna;
  /* Not remembered: after one Grow the plain menu entry must convert a chain again. */
  srna.add_enum("action")
      .label("Action")
      .items(action_items)
      .default_value(int(Action::Auto))
      .skip_save();
  srna.add_enum("units")
      .label("Bendy Bones")
      .description("How many bendy bones the chain becomes")
      .items(units_items)
      .default_value(int(qb::Units::One));
  srna.add_int("unit_count")
      .label("Bone Count")
      .description("Number of bendy bones the chain is split into")
      .range(1, 64)
      .soft_range(1, 16)
      .default_value(3);
  srna.add_enum("segments_mode")
      .label("Segments")
      .description("How finely each bendy bone bends")
      .items(segments_items)
      .default_value(int(qb::SegmentsMode::Auto));
  srna.add_int("segments")
      .label("Segment Count")
      .description("Number of segments of each bendy bone")
      .range(qb::MIN_SEGMENTS, qb::MAX_SEGMENTS)
      .default_value(qb::DEFAULT_SEGMENTS);
  srna.add_float("segment_length", PROP_DISTANCE)
      .label("Segment Length")
      .description("Length of one segment")
      .range(1e-4f, FLT_MAX)
      .soft_range(0.001f, 1.0f)
      .default_value(0.1f);
  srna.add_enum("handle_type")
      .label("Handle Type")
      .description("How the controls bend the bendy bone")
      .items(handle_items)
      .default_value(int(qb::HandleType::Tangent));
  srna.add_float("ease_in")
      .label("Ease In")
      .description(
          "How far the bend reaches from the root of each bendy bone. At 0 the root bends sharply")
      .range(0.0f, 2.0f)
      .default_value(1.0f);
  srna.add_float("ease_out")
      .label("Ease Out")
      .description(
          "How far the bend reaches from the tip of each bendy bone. At 0 the tip bends sharply")
      .range(0.0f, 2.0f)
      .default_value(1.0f);
  srna.add_bool("fit_curve")
      .label("Follow Chain Curve")
      .description(
          "Adjust Ease In and Ease Out so a bendy bone lies along the curve of the old chain")
      .default_value(true);
  srna.add_bool("controls")
      .label("Controls")
      .description(
          "Add bones to pose the bendy bones with, one at each end. Neighbors share a control")
      .default_value(true);
  srna.add_float("control_length", PROP_FACTOR)
      .label("Control Length")
      .description("Length of a control compared to its bendy bone")
      .range(0.01f, 1.0f)
      .default_value(0.15f);
  srna.add_bool("stretch")
      .label("Stretch")
      .description("The bendy bone stretches to reach its control when you pull it")
      .default_value(true);
  srna.add_bool("keep_volume")
      .label("Keep Volume")
      .description("Get thinner when stretched and thicker when squashed")
      .default_value(false);
  srna.add_bool("keep_weights")
      .label("Keep Weights")
      .description(
          "Hand the vertex weights of the old bones to the bendy bones, so the mesh follows them. "
          "Without it the mesh gets empty vertex groups to paint")
      .default_value(true);
  srna.add_bool("follow_curve")
      .label("Children Follow Curve")
      .description(
          "What is attached along the chain rides on its curve, for example arms on a spine. It "
          "hangs on a hidden bone in the collection Bendy Anchors then, not on the chain itself")
      .default_value(true);
  srna.add_enum("grow_from")
      .label("Grow From")
      .description("End of the active bone where the new bendy bone starts")
      .items(grow_items)
      .default_value(int(GrowFrom::Tail));
  /* 0 stands for the length of the active bone. The operator then writes the real length here, so
   * the redo panel shows it. Not remembered: the next bone has its own length. */
  srna.add_float("grow_length", PROP_DISTANCE)
      .label("Length")
      .description("Length of the new bendy bone")
      .range(0.0f, FLT_MAX)
      .soft_range(0.0f, 10.0f)
      .default_value(0.0f)
      .skip_save();
  /* Set by the operator for its redo panel: Grow From does not apply to a control. */
  srna.add_bool("from_control").label("From Control").hidden().skip_save();
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Remove Quick Bendy Bone Operator
 * \{ */

/** One armature that loses units. */
struct RemoveJob {
  Object *ob = nullptr;
  bArmature *arm = nullptr;
  Vector<Object *> users;
  Set<std::string> units;
  Set<std::string> gone;
  Vector<std::string> plain;
  /** Where what used a removed control or anchor goes on, by the name of that bone. */
  Map<std::string, BoneTarget> targets;
  /** Removed anchor to the unit it rode on. */
  Map<std::string, std::string> anchors;
  Map<std::string, float4x4> old_rests;
  Vector<ChildObject> children;
};

static bool in_controls_collection(const EditBone &eb)
{
  if (!(eb.flag & BONE_NO_DEFORM)) {
    return false;
  }
  for (const BoneCollectionReference &ref : eb.bone_collections) {
    if (STREQ(ref.bcoll->name, COLLECTION_CONTROLS)) {
      return true;
    }
  }
  return false;
}

/** The two controls of a bendy bone: custom handles, else the parent and the Stretch To target. */
static std::pair<EditBone *, EditBone *> unit_controls(const Object &ob,
                                                       const bArmature &arm,
                                                       const EditBone &eb)
{
  std::pair<EditBone *, EditBone *> controls(eb.bbone_prev, eb.bbone_next);
  if (!controls.first && eb.parent && in_controls_collection(*eb.parent)) {
    controls.first = eb.parent;
  }
  if (!controls.second) {
    if (const bPoseChannel *pchan = BKE_pose_channel_find_name(ob.pose, eb.name)) {
      for (const bConstraint &con : pchan->constraints) {
        if (con.type == CONSTRAINT_TYPE_STRETCHTO && STREQ(con.name, STRETCH_NAME)) {
          const bStretchToConstraint *data = static_cast<const bStretchToConstraint *>(con.data);
          controls.second = ED_armature_ebone_find_name(arm.edbo, data->subtarget);
        }
      }
    }
  }
  return controls;
}

/**
 * Which units go: the bendy bone is selected, or both its controls. One control alone selects
 * nothing, a shared control belongs to two neighboring units.
 */
static bool plan_remove(RemoveJob &job,
                        const Set<std::string> *pose_selection,
                        bool &r_control_only)
{
  bArmature &arm = *job.arm;
  Vector<EditBone *> bones = selected_bones(arm, pose_selection);
  if (use_mirror(*job.ob, arm, pose_selection != nullptr)) {
    add_mirrored(arm, bones);
  }
  Set<const EditBone *> selected;
  for (EditBone *eb : bones) {
    if (!(eb->flag & BONE_EDITMODE_LOCKED)) {
      selected.add(eb);
    }
  }
  for (const EditBone &eb : *arm.edbo) {
    if (eb.segments <= 1 || (eb.flag & BONE_EDITMODE_LOCKED)) {
      continue;
    }
    const auto [head, tail] = unit_controls(*job.ob, arm, eb);
    if (selected.contains(&eb) ||
        (head && tail && selected.contains(head) && selected.contains(tail)))
    {
      job.units.add(eb.name);
    }
  }
  if (job.units.is_empty()) {
    for (const EditBone *eb : selected) {
      r_control_only |= is_control(arm, *eb);
    }
    return false;
  }

  Set<const EditBone *> used, kept;
  for (const EditBone &eb : *arm.edbo) {
    if (eb.segments <= 1) {
      continue;
    }
    const auto [head, tail] = unit_controls(*job.ob, arm, eb);
    Set<const EditBone *> &set = job.units.contains(eb.name) ? used : kept;
    for (const EditBone *control : {head, tail}) {
      if (control) {
        set.add(control);
      }
    }
  }
  for (const EditBone *control : used) {
    /* Only controls are deleted: a hand-made bendy bone may use a deforming bone as handle. */
    if (!kept.contains(control) && (control->flag & BONE_NO_DEFORM) &&
        (in_controls_collection(*control) ||
         StringRef(control->name).find(".ctrl") != StringRef::not_found))
    {
      job.gone.add(control->name);
    }
  }
  /* Anchors ride on their bendy bone and go with it. Known by their constraint, so they are found
   * when their collection was renamed or deleted too. */
  for (const EditBone &eb : *arm.edbo) {
    if (!(eb.flag & BONE_NO_DEFORM)) {
      continue;
    }
    if (const bPoseChannel *pchan = BKE_pose_channel_find_name(job.ob->pose, eb.name)) {
      for (const bConstraint &con : pchan->constraints) {
        if (con.type != CONSTRAINT_TYPE_ARMATURE || !STREQ(con.name, FOLLOW_NAME)) {
          continue;
        }
        const bArmatureConstraint *data = static_cast<const bArmatureConstraint *>(con.data);
        const bConstraintTarget *ct = data->targets.first();
        if (ct && job.units.contains(ct->subtarget)) {
          job.gone.add(eb.name);
          job.anchors.add(eb.name, ct->subtarget);
        }
      }
    }
  }
  return true;
}

static void write_remove(Main &bmain, RemoveJob &job)
{
  bArmature &arm = *job.arm;
  Vector<EditBone *> units;
  for (EditBone &eb : *arm.edbo) {
    if (job.units.contains(eb.name)) {
      units.append(&eb);
    }
  }

  /* The parent that is left once the controls are gone. */
  const auto resolve_parent = [&](EditBone &eb) {
    EditBone *parent = eb.parent;
    if (parent) {
      if (const std::string *unit = job.anchors.lookup_ptr_as(StringRef(parent->name))) {
        return std::pair<EditBone *, bool>(ED_armature_ebone_find_name(arm.edbo, unit->c_str()),
                                           false);
      }
    }
    bool connected = eb.flag & BONE_CONNECTED;
    for (int guard = 0; parent && job.gone.contains(parent->name) && guard < 1000; guard++) {
      /* A plain bone that now ends at this head continues the chain. */
      for (EditBone *unit : units) {
        if (unit != &eb && same_place(unit->tail, eb.head, len_v3v3(unit->head, unit->tail))) {
          return std::pair<EditBone *, bool>(unit, true);
        }
      }
      connected = parent->flag & BONE_CONNECTED;
      parent = parent->parent;
    }
    return std::pair<EditBone *, bool>(parent, connected);
  };

  /* What hung on a control goes on with the bendy bone that ends there, else the one that starts
   * there. */
  const auto plain_at = [&](const float3 &point) {
    std::pair<EditBone *, float> best(units.first(), 0.0f);
    float best_distance = 1e30f;
    for (const float end : {1.0f, 0.0f}) {
      for (EditBone *unit : units) {
        const float distance = len_v3v3(end == 1.0f ? unit->tail : unit->head, point);
        if (distance < best_distance - 1e-4f * len_v3v3(unit->head, unit->tail)) {
          best = {unit, end};
          best_distance = distance;
        }
      }
    }
    return best;
  };
  for (EditBone &eb : *arm.edbo) {
    if (job.gone.contains(eb.name)) {
      auto [unit, end] = plain_at(float3(eb.head));
      if (const std::string *ridden = job.anchors.lookup_ptr_as(StringRef(eb.name))) {
        unit = ED_armature_ebone_find_name(arm.edbo, ridden->c_str());
        const float3 along = float3(unit->tail) - float3(unit->head);
        end = std::clamp(math::dot(float3(eb.head) - float3(unit->head), along) /
                             std::max(math::length_squared(along), 1e-18f),
                         0.0f,
                         1.0f);
      }
      job.targets.add(eb.name, {unit->name, end, false, false, rest_matrix(*unit)});
      job.old_rests.add(eb.name, rest_matrix(eb));
    }
  }
  Set<Object *> users;
  users.add_multiple(job.users);
  collect_children(
      bmain,
      arm,
      users,
      [&](const EditBone &bone, const float3 & /*point*/) -> EditBone * {
        if (const std::string *unit = job.anchors.lookup_ptr_as(StringRef(bone.name))) {
          return ED_armature_ebone_find_name(arm.edbo, unit->c_str());
        }
        return job.gone.contains(bone.name) ? plain_at(float3(bone.head)).first : nullptr;
      },
      job.children);

  Vector<std::pair<EditBone *, std::pair<EditBone *, bool>>> moves;
  for (EditBone &eb : *arm.edbo) {
    if (job.units.contains(eb.name) ||
        (!job.gone.contains(eb.name) && eb.parent && job.gone.contains(eb.parent->name)))
    {
      moves.append({&eb, resolve_parent(eb)});
    }
  }
  for (auto &[eb, target] : moves) {
    eb->flag &= ~BONE_CONNECTED;
    eb->parent = target.first;
    if (target.second && target.first &&
        same_place(target.first->tail, eb->head, len_v3v3(target.first->head, target.first->tail)))
    {
      eb->flag |= BONE_CONNECTED;
    }
  }

  for (EditBone *eb : units) {
    eb->segments = 1;
    eb->bbone_prev_type = eb->bbone_next_type = BBONE_HANDLE_AUTO;
    eb->bbone_prev = eb->bbone_next = nullptr;
    eb->ease1 = eb->ease2 = 1.0f;
    eb->bbone_mapping_mode = BBONE_MAPPING_STRAIGHT;
    eb->drawtype = ARM_DRAW_TYPE_ARMATURE_DEFINED;
    eb->xwidth = eb->zwidth = len_v3v3(eb->head, eb->tail) * 0.1f;
    for (const char *name : {COLLECTION_CONTROLS, COLLECTION_DEFORM}) {
      if (BoneCollection *collection = ANIM_armature_bonecoll_get_by_name(&arm, name)) {
        ANIM_armature_bonecoll_unassign_editbone(collection, eb);
      }
    }
  }

  Vector<EditBone *> gone;
  for (EditBone &eb : *arm.edbo) {
    if (job.gone.contains(eb.name)) {
      gone.append(&eb);
    }
    else {
      /* No handle may keep pointing at a removed control. */
      for (EditBone **handle : {&eb.bbone_prev, &eb.bbone_next}) {
        if (*handle && job.gone.contains((*handle)->name)) {
          *handle = nullptr;
        }
      }
    }
  }
  for (EditBone *eb : gone) {
    if (arm.act_edbone == eb) {
      arm.act_edbone = nullptr;
    }
    ED_armature_ebone_remove(&arm, eb);
  }

  if (!arm.act_edbone) {
    arm.act_edbone = units.last();
  }
  deselect_edit_bones(arm);
  for (EditBone *eb : units) {
    select_edit_bone(*eb);
    job.plain.append(eb->name);
  }
}

/** After the flush: constraints, names, empty collections. */
static void finish_remove(Main &bmain,
                          RemoveJob &job,
                          VectorSet<std::string> &r_constraints,
                          VectorSet<std::string> &r_modifiers,
                          VectorSet<std::string> &r_drivers,
                          VectorSet<std::string> &r_turned)
{
  bArmature &arm = *job.arm;
  apply_children(job.children);
  for (Object *user : job.users) {
    for (const std::string &name : job.units) {
      bPoseChannel *pchan = BKE_pose_channel_find_name(user->pose, name.c_str());
      if (!pchan) {
        continue;
      }
      for (bConstraint &con : pchan->constraints.items_mutable()) {
        if (con.type != CONSTRAINT_TYPE_STRETCHTO) {
          continue;
        }
        const bStretchToConstraint *data = static_cast<const bStretchToConstraint *>(con.data);
        if (STREQ(con.name, STRETCH_NAME) || job.gone.contains(data->subtarget)) {
          BKE_constraint_remove_ex(&pchan->constraints, user, &con);
        }
      }
    }
  }

  /* Before the rename below, which then takes the new names along. */
  Set<Object *> users;
  users.add_multiple(job.users);
  int redirected = 0;
  /* A plain bone is one straight line. What reads the exact place of a removed bone (a driver, UV
   * Warp, Warp) only goes on with one at the same place, else it is left and reported. */
  const auto target_of = [&](const StringRef bone, const float /*head_tail*/, const Need need) {
    const BoneTarget &target = job.targets.lookup_as(bone);
    if (need == Need::Matrix &&
        !compare_m4m4(job.old_rests.lookup_as(bone).ptr(), target.rest.ptr(), 1e-4f))
    {
      return BoneTarget{};
    }
    return target;
  };
  const auto none = [](const StringRef /*bone*/) { return std::string(); };
  redirect_constraints(bmain, users, job.old_rests, target_of, false, redirected, r_turned);
  redirect_modifiers(bmain, users, job.old_rests, target_of, false, redirected);
  redirect_drivers(bmain, users, arm, job.old_rests, target_of, none, none, false, redirected);
  find_references(bmain, users, job.gone, r_constraints, r_modifiers, r_drivers);

  /* Drop ".bendy" so the plain bones read like plain bones. The rename takes vertex groups,
   * keys and bone parented objects along. */
  const Vector<Object *> meshes = bound_meshes(bmain, job.users);
  /* An old vertex group that was kept for a Mask or the like has the plain name too. A bone of
   * that name would deform the mesh with it. */
  const auto is_taken = [&](const char *name) {
    return BKE_armature_find_bone_name(&arm, name) ||
           std::any_of(meshes.begin(), meshes.end(), [&](const Object *mesh) {
             return BKE_object_defgroup_find_name(mesh, name) != nullptr;
           });
  };
  Vector<std::string> names;
  for (const std::string &name : job.plain) {
    std::string base, side;
    qb::split_side(name, base, side);
    if (!StringRef(base).endswith(".bendy")) {
      names.append(name);
      continue;
    }
    base.resize(base.size() - strlen(".bendy"));
    char new_name[MAXBONENAME];
    STRNCPY_UTF8(new_name, (base + side).c_str());
    /* Keep the side at the end when numbering. */
    for (int i = 1; is_taken(new_name); i++) {
      SNPRINTF_UTF8(new_name, "%s.%03d%s", base.c_str(), i, side.c_str());
    }
    ED_armature_bone_rename(&bmain, &arm, name.c_str(), new_name);
    names.append(new_name);
  }
  job.plain = names;

  for (const char *name : {COLLECTION_CONTROLS, COLLECTION_DEFORM, COLLECTION_ANCHORS}) {
    BoneCollection *collection = ANIM_armature_bonecoll_get_by_name(&arm, name);
    if (collection && BLI_listbase_is_empty(&collection->bones) && collection->child_count == 0) {
      ANIM_armature_bonecoll_remove(&arm, collection);
    }
  }

  for (Object *user : job.users) {
    for (bPoseChannel &pchan : user->pose->chanbase) {
      animrig::bone_deselect(&pchan);
    }
    for (const std::string &name : job.plain) {
      if (bPoseChannel *pchan = BKE_pose_channel_find_name(user->pose, name.c_str())) {
        animrig::bone_select(pchan);
      }
    }
    BKE_pose_tag_recalc(&bmain, user->pose);
    DEG_id_tag_update(&user->id, ID_RECALC_GEOMETRY | ID_RECALC_TRANSFORM);
  }
  DEG_id_tag_update(&arm.id, ID_RECALC_SYNC_TO_EVAL | ID_RECALC_SELECT);
}

static wmOperatorStatus quick_bendy_remove_exec(bContext *C, wmOperator *op)
{
  Main *bmain = CTX_data_main(C);
  Object *active = CTX_data_active_object(C);
  const bool from_edit = active->mode & OB_MODE_EDIT;

  Vector<std::unique_ptr<RemoveJob>> jobs;
  for (Object *ob : armatures_in_mode(C, active)) {
    if (!armature_editable(*ob)) {
      continue;
    }
    std::unique_ptr<RemoveJob> job = std::make_unique<RemoveJob>();
    job->ob = ob;
    job->arm = id_cast<bArmature *>(ob->data);
    job->users = armature_users(*bmain, *job->arm);
    jobs.append(std::move(job));
  }

  bool control_only = false;
  Vector<RemoveJob *> work;
  for (std::unique_ptr<RemoveJob> &job : jobs) {
    Set<std::string> pose_selection;
    if (!from_edit) {
      pose_selection = read_pose_selection(*job->ob);
      ED_armature_to_edit(job->arm);
    }
    if (plan_remove(*job, from_edit ? nullptr : &pose_selection, control_only)) {
      work.append(job.get());
    }
  }
  if (work.is_empty()) {
    if (!from_edit) {
      for (std::unique_ptr<RemoveJob> &job : jobs) {
        ED_armature_edit_free(job->arm);
      }
    }
    BKE_report(
        op->reports,
        RPT_ERROR,
        control_only ?
            RPT_("Selection: cancelled - one control is not enough, select the bendy bone "
                 "or the controls at both its ends") :
            RPT_("Selection: cancelled - select a bendy bone, or the controls at both its ends"));
    return OPERATOR_CANCELLED;
  }

  /* Keys on controls that go away no longer move anything. */
  VectorSet<std::string> lost, posed;
  for (RemoveJob *job : work) {
    for (Object *user : job->users) {
      for (const std::string &name : job->gone) {
        const bPoseChannel *pchan = BKE_pose_channel_find_name(user->pose, name.c_str());
        if (pchan && !is_rest_pose(static_pose(*pchan))) {
          posed.add(name);
        }
      }
      if (animrig::Channelbag *channels = object_channelbag(*user)) {
        keyed_bones(channels->fcurves(), job->gone, lost);
      }
    }
    write_remove(*bmain, *job);
  }

  Vector<Object *> touched;
  for (std::unique_ptr<RemoveJob> &job : jobs) {
    touched.append(job->ob);
  }
  flush_and_pose_mode(C, touched, from_edit);

  int units = 0;
  VectorSet<std::string> constraints, modifiers, drivers, turned;
  for (RemoveJob *job : work) {
    units += int(job->units.size());
    finish_remove(*bmain, *job, constraints, modifiers, drivers, turned);
  }
  finish(C);

  Messages messages;
  if (!lost.is_empty()) {
    messages.warning(format(RPT_("Keys: no longer used - their controls were removed: %s"),
                            name_list(lost.as_span())));
  }
  if (!posed.is_empty()) {
    messages.warning(format(RPT_("Pose: cleared - the controls that held it were removed: %s"),
                            name_list(posed.as_span())));
  }
  if (!constraints.is_empty()) {
    messages.warning(
        format(RPT_("Constraints: not moved - they still use the removed controls: %s"),
               name_list(constraints.as_span())));
  }
  if (!turned.is_empty()) {
    messages.warning(format(RPT_("Constraints: check the rotation - the new bone points another "
                                 "way than the old one: %s"),
                            name_list(turned.as_span())));
  }
  if (!modifiers.is_empty()) {
    messages.warning(format(RPT_("Modifiers: not moved - they still use the removed controls: %s"),
                            name_list(modifiers.as_span())));
  }
  if (!drivers.is_empty()) {
    messages.warning(format(RPT_("Drivers: not moved - they still use the removed controls: %s"),
                            name_list(drivers.as_span())));
  }
  messages.flush(op->reports,
                 format(RPT_("Bones: converted %d bendy bone(s) into plain bones"), units));
  return OPERATOR_FINISHED;
}

void ARMATURE_OT_quick_bendy_remove(wmOperatorType *ot)
{
  ot->name = "Bendy to Plain Bones"; /* With "bendy" in it: found beside the others in search. */
  ot->idname = "ARMATURE_OT_quick_bendy_remove";
  ot->description =
      "Turn each selected bendy bone into one plain bone and remove its controls. The mesh stays "
      "attached. The bones the chain had before do not come back, use Undo for that";

  ot->exec = quick_bendy_remove_exec;
  ot->poll = quick_bendy_poll;

  ot->flag = OPTYPE_REGISTER | OPTYPE_UNDO;
}

/** \} */

}  // namespace blender
