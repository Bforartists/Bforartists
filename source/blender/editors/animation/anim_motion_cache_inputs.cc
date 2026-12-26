/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edanimation
 *
 * BFA - Motion View: the evaluation inputs of the motion cache. BFA-only.
 *
 * The evaluation-input snapshot of the subject. When the subject object or its armature data is
 * tagged, the cache has to decide whether frames are wrong. Animation data (keys) is judged by the
 * action diff. Everything else the evaluation of the subject reads is hashed here: the unkeyed
 * transform channels, custom properties, constraints, IK and B-Bone settings, rest data and
 * parenting of the bones, the object transform and parent, the armature settings that change
 * evaluation. A tag with an unchanged hash invalidates nothing (bone selection, mode switches,
 * bone visibility, material edits). A changed hash invalidates all frames.
 *
 * Rule for keyed channels (the Auto Key / modal transform question): the cache holds the
 * ANIMATION, not the live pose. A channel written by the assigned action (or a driver) is
 * overwritten at every evaluated frame, so its value in the original data is not an input of any
 * cached frame and is left out of the hash. While a keyed bone is dragged the original value moves
 * but no cached frame is wrong for the animation; the moment the key is written the action diff
 * invalidates exactly the keyed span. The set of keyed channels comes from the action and slot
 * that are really assigned (muted, disabled, invalid and empty curves do not count; a curve in a
 * muted group still counts as not keyed although the layered evaluation ignores group mutes, which
 * can only cause a needless invalidation). An NLA disables the exclusion. The blend mode and the
 * action influence do not (see #eval_inputs_refresh_keyed).
 *
 * What is hashed, and what is skipped on purpose:
 * - Object: transforms and deltas (unkeyed channels only), rotation mode, parent, parent type,
 *   parent sub-target, parent inverse, track target, data pointer (armature swap), custom
 *   properties, constraints, modifier settings. Skipped: selection, visibility flags, display
 *   options, runtime matrices, the pose's cached matrices.
 * - Pose: IK solver and iTaSC settings, and per pose bone the unkeyed channels, B-Bone and IK
 *   values, custom properties, constraints. Skipped: lock flags (`protectflag`, only transform
 *   operators read them), selection and draw flags, custom shape settings, cached matrices,
 *   color.
 * - Bones (rest data): name, parent, roll, head, tail, matrices, evaluation flags, inheritance,
 *   envelope and deform values, B-Bone settings, custom properties. Skipped: selection, hide,
 *   active and draw flags, collection membership and visibility (checked by test: no pose effect).
 * - Armature data: rest position flag, deform flags, custom properties. Skipped: display options.
 * Constraint data is hashed as raw bytes of the constraint's own struct (target and sub-target
 * included). Runtime pointers inside a constraint struct can only cause a false "changed", never a
 * missed change. Data outside that struct is hashed explicitly: the target list of the Armature
 * constraint and the point array of Spline IK. A new constraint type with data behind a
 * pointer must be added there.
 *
 * Properties that drivers read from the subject or its armature data (object color, a bone's
 * custom shape scale, any path) are hashed by value as well, unless animation or a driver writes
 * them. Matrices are left out: they are results of the last evaluation at the user's frame.
 *
 * Custom properties are keyed per array element. A curve without keys does not count as keyed:
 * the evaluation skips it.
 *
 * Invariants: reads original data only, never writes it. Main thread only.
 */

#include <algorithm>
#include <cstring>

#include "BLI_listbase.hh"

#include "DNA_action_types.h"
#include "DNA_anim_types.h"
#include "DNA_armature_types.h"
#include "DNA_constraint_types.h"
#include "DNA_modifier_types.h"
#include "DNA_object_types.h"

#include "BKE_anim_data.hh"
#include "BKE_armature.hh"
#include "BKE_constraint.h"
#include "BKE_fcurve.hh"
#include "BKE_modifier.hh"

#include "ANIM_action.hh"
#include "ANIM_action_iterators.hh"

#include "RNA_access.hh"
#include "RNA_path.hh"

#include "anim_motion_cache_intern.hh"

namespace blender::ed::motion_cache {

/* -------------------------------------------------------------------- */
/** \name Hash helper
 * \{ */

uint64_t hash_bytes(uint64_t h, const void *data, const size_t size)
{
  const uint8_t *p = static_cast<const uint8_t *>(data);
  const size_t words = size / 8;
  for (size_t i = 0; i < words; i++) {
    uint64_t w;
    memcpy(&w, p + i * 8, 8);
    h = (h ^ w) * 1099511628211ull;
    h ^= h >> 29;
  }
  for (size_t i = words * 8; i < size; i++) {
    h = (h ^ p[i]) * 1099511628211ull;
  }
  return h;
}

static uint64_t hash_str(uint64_t h, const char *s)
{
  return hash_bytes(h, s, strlen(s) + 1);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Keyed channels
 * \{ */

/** Channels with a fixed bit in OwnerKeyed::bits: the RNA name and the element count. */
struct ChanDef {
  const char *name;
  int count;
};

enum {
  CH_LOC,
  CH_SCALE,
  CH_EUL,
  CH_QUAT,
  CH_AXISANGLE,
  CH_DLOC,
  CH_DSCALE,
  CH_DEUL,
  CH_DQUAT,
  CH_BB_CURVEINX,
  CH_BB_CURVEINY,
  CH_BB_CUREVOUTX,
  CH_BB_CURVEOUTY,
  CH_BB_ROLLIN,
  CH_BB_ROLLOUT,
  CH_BB_EASEIN,
  CH_BB_EASEOUT,
  CH_BB_SCALEIN,
  CH_BB_SCALEOUT,
  CH_IK_STRETCH,
  CH_ROTMODE,
  CH_NUM,
};

static const ChanDef chan_defs[CH_NUM] = {
    {"location", 3},
    {"scale", 3},
    {"rotation_euler", 3},
    {"rotation_quaternion", 4},
    {"rotation_axis_angle", 4},
    {"delta_location", 3},
    {"delta_scale", 3},
    {"delta_rotation_euler", 3},
    {"delta_rotation_quaternion", 4},
    {"bbone_curveinx", 1},
    {"bbone_curveiny", 1},
    {"bbone_curveoutx", 1},
    {"bbone_curveouty", 1},
    {"bbone_rollin", 1},
    {"bbone_rollout", 1},
    {"bbone_easein", 1},
    {"bbone_easeout", 1},
    {"bbone_scalein", 3},
    {"bbone_scaleout", 3},
    {"ik_stretch", 1},
    {"rotation_mode", 1},
};

static constexpr int chan_counts[CH_NUM] = {3, 3, 3, 4, 4, 3, 3, 3, 4, 1, 1,
                                            1, 1, 1, 1, 1, 1, 3, 3, 1, 1};

static constexpr int chan_shift(const int def)
{
  int s = 0;
  for (int i = 0; i < def; i++) {
    s += chan_counts[i];
  }
  return s;
}

/** Split an RNA path of an object's animation into the owner ("" or bone name) and the rest. */
static bool split_path(const char *path, std::string &r_owner, const char *&r_rest)
{
  static const char prefix[] = "pose.bones[\"";
  r_owner.clear();
  r_rest = path;
  if (strncmp(path, prefix, sizeof(prefix) - 1) != 0) {
    return true;
  }
  const char *p = path + sizeof(prefix) - 1;
  while (*p && !(*p == '"' && p[1] == ']')) {
    if (*p == '\\' && p[1]) {
      p++; /* Escaped character in the name. */
    }
    r_owner += *p;
    p++;
  }
  if (!*p) {
    return false;
  }
  p += 2;
  if (*p == '.') {
    p++;
  }
  r_rest = p;
  return true;
}

static void add_keyed_curve(EvalInputs &in, const FCurve &fcu)
{
  const StringRefNull path = fcu.rna_path();
  if (path.is_empty()) {
    return;
  }
  std::string owner;
  const char *rest = nullptr;
  if (!split_path(path.c_str(), owner, rest)) {
    return;
  }
  OwnerKeyed &ok = in.keyed.lookup_or_add_default(owner);
  for (int d = 0; d < CH_NUM; d++) {
    if (strcmp(rest, chan_defs[d].name) == 0) {
      const int idx = fcu.array_index;
      if (idx >= 0 && idx < chan_defs[d].count) {
        ok.bits |= uint64_t(1) << (chan_shift(d) + idx);
      }
      return;
    }
  }
  /* A custom property counts as keyed per array element (`["name"]#index`): with only element 0
   * keyed, an edit of element 1 is an input. A constraint influence is a single value. */
  if (strncmp(rest, "[\"", 2) == 0) {
    ok.other.add(std::string(rest) + "#" + std::to_string(fcu.array_index));
  }
  else if (strncmp(rest, "constraints[\"", 13) == 0 && strstr(rest, ".influence")) {
    ok.other.add(rest);
  }
}

static bool curve_applies(const FCurve &fcu)
{
  /* FCURVE_DISABLED (1 << 10) is only visible with DNA_DEPRECATED_ALLOW: invalid path flag. */
  constexpr int fcurve_disabled = 1 << 10;
  if (int(fcu.flag) & (FCURVE_MUTED | fcurve_disabled)) {
    return false;
  }
  if (fcu.grp && (fcu.grp->flag & AGRP_MUTED)) {
    return false;
  }
  return true;
}

/** Collect what animation and drivers write on an ID, for #EvalInputs::animated. */
static void add_animated(const ID &id, Set<std::string> &r_paths)
{
  const AnimData *adt = BKE_animdata_from_id(&id);
  if (!adt) {
    return;
  }
  auto add = [&](const FCurve &fcu) {
    r_paths.add(std::string(fcu.rna_path().c_str()) + "#" + std::to_string(fcu.array_index));
  };
  if (adt->action) {
    animrig::foreach_fcurve_in_action_slot(
        adt->action->wrap(), adt->slot_handle, [&](FCurve &fcu) {
          if (curve_applies(fcu) && !BKE_fcurve_is_empty(&fcu)) {
            add(fcu);
          }
        });
  }
  for (const FCurve &fcu : adt->drivers) {
    if (fcu.driver && !(fcu.driver->flag & DRIVER_FLAG_INVALID) && curve_applies(fcu)) {
      add(fcu);
    }
  }
}

void eval_inputs_refresh_keyed(const Object &ob, EvalInputs &in)
{
  in.keyed.clear();
  in.use_keyed = true;
  in.animated[0].clear();
  in.animated[1].clear();
  add_animated(ob.id, in.animated[0]);
  if (ob.type == OB_ARMATURE && ob.data) {
    add_animated(*ob.data, in.animated[1]);
  }
  const AnimData *adt = BKE_animdata_from_id(&ob.id);
  if (!adt) {
    return;
  }
  /* An NLA may mix the original value into the result: then the original value is an input and
   * nothing may be left out. The blend mode and a partial influence do not matter: the action is
   * blended with the property default, not with the original value (checked by the keyed pose
   * cases of the matrix: Combine, Add, influence 0.5 change no frame when the original moves). */
  if (!BLI_listbase_is_empty(&adt->nla_tracks)) {
    in.use_keyed = false;
    return;
  }
  if (adt->action) {
    animrig::foreach_fcurve_in_action_slot(
        adt->action->wrap(), adt->slot_handle, [&](FCurve &fcu) {
          /* A curve without keys (and without generating modifiers) is skipped by the
           * evaluation, so the original value is used: it is an input. */
          if (curve_applies(fcu) && !BKE_fcurve_is_empty(&fcu)) {
            add_keyed_curve(in, fcu);
          }
        });
  }
  for (const FCurve &fcu : adt->drivers) {
    if (fcu.driver && !(fcu.driver->flag & DRIVER_FLAG_INVALID) && curve_applies(fcu)) {
      add_keyed_curve(in, fcu);
    }
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Hashing
 * \{ */

namespace {

struct Hasher {
  uint64_t h = 14695981039346656037ull;
  const OwnerKeyed *keyed = nullptr; /* Of the owner being hashed, or nullptr. */
  /* Values are collected here and hashed in blocks: one hash call per few hundred bytes instead
   * of one per float (which costs more than 1 ms on 700 bones, mostly call overhead). */
  uint8_t buf[2048];
  size_t n = 0;

  void flush()
  {
    if (n) {
      h = hash_bytes(h, buf, n);
      n = 0;
    }
  }
  uint64_t finish()
  {
    flush();
    return h;
  }
  void bytes(const void *d, const size_t size)
  {
    if (size > sizeof(buf)) {
      flush();
      h = hash_bytes(h, d, size);
      return;
    }
    if (n + size > sizeof(buf)) {
      flush();
    }
    memcpy(buf + n, d, size);
    n += size;
  }
  template<typename T> void value(const T &v)
  {
    bytes(&v, sizeof(T));
  }
  void str(const char *s)
  {
    bytes(s, strlen(s) + 1);
  }
  /** Hash the channel unless it is keyed. */
  void chan(const int def, const float *v, const int count)
  {
    const int shift = chan_shift(def);
    for (int i = 0; i < count; i++) {
      if (keyed && (keyed->bits >> (shift + i)) & 1) {
        continue;
      }
      value(v[i]);
    }
  }
  void chan_int(const int def, const int v)
  {
    if (keyed && (keyed->bits >> chan_shift(def)) & 1) {
      return;
    }
    value(v);
  }
};

}  // namespace

static void hash_idprops(Hasher &H, const IDProperty *group)
{
  if (!group) {
    return;
  }
  if (group->type != IDP_GROUP) {
    H.value(int(group->type));
    return;
  }
  for (const IDProperty &prop : group->data.group) {
    /* Keyed per element, see add_keyed_curve(). */
    std::string key;
    auto elem_keyed = [&](const int index) {
      return !key.empty() && H.keyed->other.contains(key + "#" + std::to_string(index));
    };
    if (H.keyed && !H.keyed->other.is_empty()) {
      key = std::string("[\"") + prop.name + "\"]";
      if (prop.type != IDP_ARRAY && elem_keyed(0)) {
        continue;
      }
    }
    H.str(prop.name);
    H.value(int(prop.type));
    H.value(int(prop.subtype));
    switch (prop.type) {
      case IDP_STRING:
        if (prop.data.pointer) {
          H.str(static_cast<const char *>(prop.data.pointer));
        }
        break;
      case IDP_ARRAY: {
        const int elem = (prop.subtype == IDP_DOUBLE) ? 8 : (prop.subtype == IDP_BOOLEAN ? 1 : 4);
        H.value(prop.len);
        if (prop.data.pointer && prop.len > 0) {
          if (key.empty()) {
            H.bytes(prop.data.pointer, size_t(prop.len) * elem);
          }
          else {
            for (int i = 0; i < prop.len; i++) {
              if (!elem_keyed(i)) {
                H.bytes(static_cast<const char *>(prop.data.pointer) + size_t(i) * elem, elem);
              }
            }
          }
        }
        break;
      }
      case IDP_GROUP:
        hash_idprops(H, &prop);
        break;
      case IDP_ID:
        H.value(uintptr_t(prop.data.pointer));
        break;
      case IDP_IDPARRAY: {
        const IDProperty *arr = static_cast<const IDProperty *>(prop.data.pointer);
        for (int i = 0; arr && i < prop.len; i++) {
          hash_idprops(H, &arr[i]);
        }
        break;
      }
      default: /* Int, float, double, boolean. */
        H.value(prop.data.val);
        H.value(prop.data.val2);
        break;
    }
  }
}

static void hash_constraints(Hasher &H, const ListBaseT<bConstraint> &list)
{
  constexpr int keep_flags = CONSTRAINT_SPACEONCE | CONSTRAINT_OWN_IPO | CONSTRAINT_OFF |
                             CONSTRAINT_BBONE_SHAPE | CONSTRAINT_BBONE_SHAPE_FULL;
  for (const bConstraint &con : list) {
    H.value(int(con.type));
    H.value(int(con.flag) & keep_flags);
    H.value(int(con.ownspace));
    H.value(int(con.tarspace));
    H.value(uintptr_t(con.space_object));
    H.str(con.space_subtarget);
    H.str(con.name);
    H.value(con.headtail);
    bool influence_keyed = false;
    if (H.keyed && !H.keyed->other.is_empty()) {
      influence_keyed = H.keyed->other.contains(std::string("constraints[\"") + con.name +
                                                "\"].influence");
    }
    if (!influence_keyed) {
      H.value(con.enforce);
    }
    /* lin_error and rot_error are results of the solver, not inputs. */
    if (con.data) {
      const bConstraintTypeInfo *cti = BKE_constraint_typeinfo_get(
          const_cast<bConstraint *>(&con));
      if (cti && cti->size > 0) {
        H.bytes(con.data, size_t(cti->size));
      }
      /* Data that lives outside the constraint's own struct (only its list pointers are part of
       * it): the target list of the Armature constraint and the bound points of Spline IK. */
      if (con.type == CONSTRAINT_TYPE_ARMATURE) {
        const bArmatureConstraint *data = static_cast<const bArmatureConstraint *>(con.data);
        for (const bConstraintTarget &ct : data->targets) {
          H.value(uintptr_t(ct.tar));
          H.str(ct.subtarget);
          H.value(int(ct.space));
          H.value(int(ct.type));
          H.value(ct.rotOrder);
          H.value(ct.weight);
        }
      }
      else if (con.type == CONSTRAINT_TYPE_SPLINEIK) {
        const bSplineIKConstraint *data = static_cast<const bSplineIKConstraint *>(con.data);
        if (data->points && data->numpoints > 0) {
          H.bytes(data->points, sizeof(float) * size_t(data->numpoints));
        }
      }
    }
  }
}

static void hash_bone_rest(Hasher &H, const Bone &bone)
{
  /* The deprecated flags (BONE_NO_SCALE, BONE_HINGE_CHILD_TRANSFORM, ...) are not read by the
   * evaluation any more (inherit_scale_mode and bbone_flag replaced them). */
  constexpr int keep_flags = BONE_CONNECTED | BONE_HINGE | BONE_MULT_VG_ENV | BONE_NO_DEFORM |
                             BONE_NO_CYCLICOFFSET | BONE_NO_LOCAL_LOCATION |
                             BONE_RELATIVE_PARENTING;
  H.str(bone.name);
  H.str(bone.parent ? bone.parent->name : "");
  H.value(bone.roll);
  H.bytes(bone.head, sizeof(bone.head));
  H.bytes(bone.tail, sizeof(bone.tail));
  H.bytes(bone.bone_mat, sizeof(bone.bone_mat));
  H.value(int(bone.flag) & keep_flags);
  H.value(int(bone.inherit_scale_mode));
  H.bytes(bone.arm_head, sizeof(bone.arm_head));
  H.bytes(bone.arm_tail, sizeof(bone.arm_tail));
  H.bytes(bone.arm_mat, sizeof(bone.arm_mat));
  H.value(bone.arm_roll);
  H.value(bone.dist);
  H.value(bone.weight);
  H.value(bone.rad_head);
  H.value(bone.rad_tail);
  H.value(bone.roll1);
  H.value(bone.roll2);
  H.value(bone.curve_in_x);
  H.value(bone.curve_in_z);
  H.value(bone.curve_out_x);
  H.value(bone.curve_out_z);
  H.value(bone.ease1);
  H.value(bone.ease2);
  H.bytes(bone.scale_in, sizeof(bone.scale_in));
  H.bytes(bone.scale_out, sizeof(bone.scale_out));
  H.bytes(bone.size, sizeof(bone.size));
  H.value(bone.segments);
  H.value(int(bone.bbone_mapping_mode));
  H.value(int(bone.bbone_prev_type));
  H.value(int(bone.bbone_next_type));
  H.value(int(bone.bbone_flag));
  H.value(int(bone.bbone_prev_flag));
  H.value(int(bone.bbone_next_flag));
  H.str(bone.bbone_prev ? bone.bbone_prev->name : "");
  H.str(bone.bbone_next ? bone.bbone_next->name : "");
  const OwnerKeyed *saved = H.keyed;
  H.keyed = nullptr; /* Bone custom properties are not animated through the pose bone path. */
  hash_idprops(H, bone.prop);
  H.keyed = saved;
}

/* In armature edit mode the evaluation reads the EDIT bones (the original bones are only updated
 * when edit mode ends), so an undo step or an edit inside edit mode changes frames while the
 * original bones stay as they were. Hashed only while edit mode is active. */
static void hash_edit_bones(Hasher &H, const ListBaseT<EditBone> &edbo)
{
  constexpr int keep_flags = BONE_CONNECTED | BONE_HINGE | BONE_MULT_VG_ENV | BONE_NO_DEFORM |
                             BONE_NO_CYCLICOFFSET | BONE_NO_LOCAL_LOCATION |
                             BONE_RELATIVE_PARENTING;
  H.str("edit");
  for (const EditBone &eb : edbo) {
    H.str(eb.name);
    H.str(eb.parent ? eb.parent->name : "");
    H.value(eb.roll);
    H.bytes(eb.head, sizeof(eb.head));
    H.bytes(eb.tail, sizeof(eb.tail));
    H.value(int(eb.flag) & keep_flags);
    H.value(int(eb.inherit_scale_mode));
    H.value(eb.dist);
    H.value(eb.weight);
    H.value(eb.xwidth);
    H.value(eb.zwidth);
    H.value(eb.rad_head);
    H.value(eb.rad_tail);
    H.value(eb.segments);
    H.value(eb.roll1);
    H.value(eb.roll2);
    H.value(eb.curve_in_x);
    H.value(eb.curve_in_z);
    H.value(eb.curve_out_x);
    H.value(eb.curve_out_z);
    H.value(eb.ease1);
    H.value(eb.ease2);
    H.bytes(eb.scale_in, sizeof(eb.scale_in));
    H.bytes(eb.scale_out, sizeof(eb.scale_out));
    H.value(int(eb.bbone_mapping_mode));
    H.value(int(eb.bbone_prev_type));
    H.value(int(eb.bbone_next_type));
    H.value(int(eb.bbone_flag));
    H.value(int(eb.bbone_prev_flag));
    H.value(int(eb.bbone_next_flag));
  }
}

static void hash_bone_tree(Hasher &H, const ListBaseT<Bone> &bones)
{
  for (const Bone &bone : bones) {
    hash_bone_rest(H, bone);
    hash_bone_tree(H, bone.childbase);
  }
}

static void hash_pose_channel(Hasher &H, const bPoseChannel &pchan, const EvalInputs &in)
{
  H.keyed = in.use_keyed ? in.keyed.lookup_ptr_as(StringRef(pchan.name)) : nullptr;
  H.str(pchan.name);
  H.chan_int(CH_ROTMODE, int(pchan.rotmode));
  H.chan(CH_LOC, pchan.loc, 3);
  H.chan(CH_SCALE, pchan.scale, 3);
  H.chan(CH_EUL, pchan.eul, 3);
  H.chan(CH_QUAT, pchan.quat, 4);
  const float axis_angle[4] = {
      pchan.rotAngle, pchan.rotAxis[0], pchan.rotAxis[1], pchan.rotAxis[2]};
  H.chan(CH_AXISANGLE, axis_angle, 4);
  H.chan(CH_BB_CURVEINX, &pchan.curve_in_x, 1);
  H.chan(CH_BB_CURVEINY, &pchan.curve_in_z, 1);
  H.chan(CH_BB_CUREVOUTX, &pchan.curve_out_x, 1);
  H.chan(CH_BB_CURVEOUTY, &pchan.curve_out_z, 1);
  H.chan(CH_BB_ROLLIN, &pchan.roll1, 1);
  H.chan(CH_BB_ROLLOUT, &pchan.roll2, 1);
  H.chan(CH_BB_EASEIN, &pchan.ease1, 1);
  H.chan(CH_BB_EASEOUT, &pchan.ease2, 1);
  H.chan(CH_BB_SCALEIN, pchan.scale_in, 3);
  H.chan(CH_BB_SCALEOUT, pchan.scale_out, 3);
  H.chan(CH_IK_STRETCH, &pchan.ikstretch, 1);
  H.value(int(pchan.ikflag));
  H.value(pchan.ikrotweight);
  H.value(pchan.iklinweight);
  H.bytes(pchan.limitmin, sizeof(pchan.limitmin));
  H.bytes(pchan.limitmax, sizeof(pchan.limitmax));
  H.bytes(pchan.stiffness, sizeof(pchan.stiffness));
  hash_idprops(H, pchan.prop);
  hash_constraints(H, pchan.constraints);
  H.keyed = nullptr;
}

/** Hash the current value of one property a driver reads, see #EvalInputs::driver_reads. */
static void hash_driver_read(Hasher &H,
                             const ID &id,
                             const std::string &path,
                             const Set<std::string> &animated)
{
  PointerRNA id_ptr = RNA_id_pointer_create(const_cast<ID *>(&id));
  PointerRNA ptr;
  PropertyRNA *prop = nullptr;
  int index = -1;
  if (!RNA_path_resolve_full(&id_ptr, path.c_str(), &ptr, &prop, &index) || !prop) {
    return;
  }
  /* Read-only values and matrices are derived from the last evaluation, not inputs. */
  if (!(RNA_property_flag(prop) & PROP_EDITABLE) || RNA_property_subtype(prop) == PROP_MATRIX) {
    return;
  }
  const PropertyType type = RNA_property_type(prop);
  if (!ELEM(type, PROP_BOOLEAN, PROP_INT, PROP_FLOAT, PROP_ENUM)) {
    return;
  }
  const bool is_array = RNA_property_array_check(prop);
  const int length = is_array ? RNA_property_array_length(&ptr, prop) : 1;
  if (length > 32 || index >= length) {
    return;
  }
  /* Curves name the property without the element, the driver path may end in `[index]`. */
  std::string base = path;
  if (is_array && index >= 0 && !base.empty() && base.back() == ']') {
    base.erase(base.rfind('['));
  }
  H.str(path.c_str());
  for (int i = (is_array && index >= 0) ? index : 0; i < length; i++) {
    if (!animated.contains(base + "#" + std::to_string(i))) {
      switch (type) {
        case PROP_BOOLEAN:
          H.value(int(is_array ? RNA_property_boolean_get_index(&ptr, prop, i) :
                                 RNA_property_boolean_get(&ptr, prop)));
          break;
        case PROP_INT:
          H.value(is_array ? RNA_property_int_get_index(&ptr, prop, i) :
                             RNA_property_int_get(&ptr, prop));
          break;
        case PROP_FLOAT:
          H.value(is_array ? RNA_property_float_get_index(&ptr, prop, i) :
                             RNA_property_float_get(&ptr, prop));
          break;
        default:
          H.value(RNA_property_enum_get(&ptr, prop));
          break;
      }
    }
    if (index >= 0) {
      break;
    }
  }
}

uint64_t eval_inputs_hash(const Object &ob, const EvalInputs &in)
{
  Hasher H;
  /* Object. */
  H.keyed = in.use_keyed ? in.keyed.lookup_ptr(std::string()) : nullptr;
  H.value(int(ob.type));
  H.chan_int(CH_ROTMODE, int(ob.rotmode));
  H.chan(CH_LOC, ob.loc, 3);
  H.chan(CH_SCALE, ob.scale, 3);
  H.chan(CH_EUL, ob.rot, 3);
  H.chan(CH_QUAT, ob.quat, 4);
  const float axis_angle[4] = {ob.rotAngle, ob.rotAxis[0], ob.rotAxis[1], ob.rotAxis[2]};
  H.chan(CH_AXISANGLE, axis_angle, 4);
  H.chan(CH_DLOC, ob.dloc, 3);
  H.chan(CH_DSCALE, ob.dscale, 3);
  H.chan(CH_DEUL, ob.drot, 3);
  H.chan(CH_DQUAT, ob.dquat, 4);
  H.value(uintptr_t(ob.parent));
  H.value(int(ob.partype));
  H.value(ob.par1);
  H.value(ob.par2);
  H.value(ob.par3);
  H.str(ob.parsubstr);
  H.value(ob.parent_bone_head_tail_factor);
  H.bytes(ob.parentinv, sizeof(ob.parentinv));
  H.value(uintptr_t(ob.track));
  H.value(int(ob.trackflag));
  H.value(int(ob.upflag));
  H.value(uintptr_t(ob.data));
  hash_idprops(H, ob.id.properties);
  hash_constraints(H, ob.constraints);
  H.keyed = nullptr;
  for (const ModifierData &md : ob.modifiers) {
    const ModifierTypeInfo *mti = BKE_modifier_get_info(ModifierType(md.type));
    H.value(int(md.type));
    H.value(int(md.mode));
    H.str(md.name);
    if (mti && mti->struct_size > sizeof(ModifierData)) {
      H.bytes(reinterpret_cast<const char *>(&md) + sizeof(ModifierData),
              size_t(mti->struct_size) - sizeof(ModifierData));
    }
  }

  /* Pose. */
  if (ob.pose) {
    H.value(int(ob.pose->iksolver));
    if (ob.pose->ikparam) {
      H.bytes(ob.pose->ikparam, sizeof(bItasc));
    }
    for (const bPoseChannel &pchan : ob.pose->chanbase) {
      hash_pose_channel(H, pchan, in);
    }
  }

  /* Armature data (rest bones and settings). */
  if (ob.type == OB_ARMATURE && ob.data) {
    const bArmature &arm = *reinterpret_cast<const bArmature *>(ob.data);
    H.value(int(arm.flag) & ARM_RESTPOS);
    H.value(int(arm.deformflag));
    hash_idprops(H, arm.id.properties);
    hash_bone_tree(H, arm.bonebase);
    if (arm.edbo) {
      hash_edit_bones(H, *arm.edbo);
    }
  }

  /* What drivers read by path. Sorted: the order of a set is not stable between two builds. */
  const ID *ids[2] = {&ob.id, ob.type == OB_ARMATURE ? ob.data : nullptr};
  for (int i = 0; i < 2; i++) {
    if (!ids[i] || in.driver_reads[i].is_empty()) {
      continue;
    }
    Vector<std::string> paths;
    for (const std::string &path : in.driver_reads[i]) {
      paths.append(path);
    }
    std::sort(paths.begin(), paths.end());
    for (const std::string &path : paths) {
      hash_driver_read(H, *ids[i], path, in.animated[i]);
    }
  }
  return H.finish();
}

/** \} */

}  // namespace blender::ed::motion_cache
