/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edanimation
 *
 * BFA - Motion View: the edit core of path editing. BFA-only, see ED_anim_motion_path.hh. No
 * events and no UI here.
 *
 * How a drag works
 * ----------------
 * #edit_begin checks that the point can be edited, selects its key and keeps a copy of every curve
 * of the shown characters as they were before. #edit_update writes: on the first real change it
 * creates what is missing (curves, keys at the edited frame, without changing the motion), then
 * every update puts the curves back to that state and writes the new result on top. So a result
 * only depends on the current input, never on the way the mouse took. #edit_cancel puts back the
 * first copy, bit for bit, and the values of the channels that had no keys (#UnkeyedValue).
 *
 * The smooth brush is different: its result depends on the way the mouse took. The positions of
 * the keys are kept in the session and relaxed dab by dab, the curves are written from them in the
 * same way (start state, then every moved key on top). The model of a key is made from the pose
 * cached before the stroke and the values the curves had then, so it can be built at any time of
 * the stroke, also while the cache is refilling.
 *
 * The maths
 * ---------
 * The parents of a bone at a frame come from the immutable pose blocks of the motion cache, so no
 * frame has to be evaluated here. With them the point is a simple function of the channel values
 * at that frame (#Model): linear in the location, or the bone tip turned around the head. A model
 * that does not reproduce the cached point is not trusted: the bone is moved by something else
 * (constraint, driver) and the edit is refused.
 *
 * Over NLA strips (anim_motion_path_nla.cc) the curves and the pose differ. The model and every
 * solve work in pose values, reading and writing a curve goes through #NlaValues. Every frame
 * here is a scene frame, the frame on the curve comes from #KeyTime (NLA tweak mode).
 *
 * Motion View never changes a key the artist cannot see. An edit of the selection takes only the
 * selected keys a path shows (#ShownKeys), and the smooth brush only the frames a path shows, on
 * paths drawn in full and on the one the stroke starts on. Keep that when adding an edit: the
 * Action and the cache both hold more keys than the view draws. (A kept key beside a moved one
 * still gets the handle of the segment between them adjusted, as in every editor.)
 *
 * Invariants: see ED_anim_motion_path.hh. In addition: handles are never recalculated after a
 * handle drag, a timing edit or a cancel; after a value edit they are, and key times are then put
 * back.
 */

#include <algorithm>
#include <array>
#include <cmath>
#include <cstring>
#include <optional>
#include <string>

#include <fmt/format.h>

#include "MEM_guardedalloc.h"

#include "BLI_listbase.hh"
#include "BLI_map.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_matrix_c.hh"
#include "BLI_math_rotation_c.hh"
#include "BLI_math_vector.hh"
#include "BLI_math_vector_c.hh"
#include "BLI_string.hh"

#include "DNA_action_types.h"
#include "DNA_anim_types.h"
#include "DNA_armature_types.h"
#include "DNA_constraint_types.h"
#include "DNA_object_types.h"
#include "DNA_scene_types.h"

#include "BKE_action.hh"
#include "BKE_anim_data.hh"
#include "BKE_armature.hh"
#include "BKE_context.hh"
#include "BKE_fcurve.hh"
#include "BKE_layer.hh"
#include "BKE_lib_id.hh"
#include "BKE_library.hh"
#include "BKE_main.hh"
#include "BKE_nla.hh"
#include "BKE_object.hh"
#include "BKE_report.hh"

#include "BLT_translation.hh"

#include "ANIM_action.hh"
#include "ANIM_action_iterators.hh"
#include "ANIM_armature.hh"
#include "ANIM_fcurve.hh"

#include "DEG_depsgraph.hh"

#include "ED_select_utils.hh"

#include "WM_api.hh"
#include "WM_types.hh"

#include "anim_motion_path_intern.hh"

namespace blender::ed::motion_view {

namespace mc = motion_cache;

namespace {

constexpr float VALUE_EPSILON = 1e-6f;

/* -------------------------------------------------------------------- */
/** \name Columns: the curves of one bone or object
 * \{ */

bool object_editable_data(const Object &ob)
{
  return ID_IS_EDITABLE(&ob.id);
}

animrig::Action *object_action(const Object &ob, animrig::slot_handle_t &r_slot)
{
  AnimData *adt = BKE_animdata_from_id(&ob.id);
  if (!adt || !adt->action) {
    return nullptr;
  }
  r_slot = adt->slot_handle;
  return &adt->action->wrap();
}

/** `pose.bones["name"]`, empty for the object. */
std::string bone_prefix(const std::string &bone)
{
  if (bone.empty()) {
    return "";
  }
  return "pose.bones[\"" + BLI_str_escape(StringRef(bone)) + "\"]";
}

bool curve_in_column(const FCurve &fcu, const std::string &prefix)
{
  if (!fcu.rna_path_ptr) {
    return false;
  }
  const StringRef path = fcu.rna_path_ptr;
  return prefix.empty() ? !path.startswith("pose.bones[") : path.startswith(prefix);
}

Vector<FCurve *> column_curves(const Object &ob, const std::string &bone)
{
  Vector<FCurve *> result;
  animrig::slot_handle_t slot;
  animrig::Action *action = object_action(ob, slot);
  if (!action) {
    return result;
  }
  const std::string prefix = bone_prefix(bone);
  for (FCurve *fcu : animrig::fcurves_for_action_slot(*action, slot)) {
    if (fcu && curve_in_column(*fcu, prefix)) {
      result.append(fcu);
    }
  }
  return result;
}

/** The property of the column curve without the bone part: `location`, `rotation_euler`... */
StringRef curve_property(const FCurve &fcu, const std::string &bone)
{
  StringRef path = fcu.rna_path_ptr;
  if (bone.empty()) {
    return path;
  }
  const std::string prefix = bone_prefix(bone);
  return path.startswith(prefix) && path.size() > prefix.size() ?
             path.drop_prefix(prefix.size() + 1) :
             StringRef();
}

eRotationModes column_rotmode(Object &ob, const std::string &bone)
{
  if (bone.empty()) {
    return eRotationModes(ob.rotmode);
  }
  const bPoseChannel *pchan = BKE_pose_channel_find_name(ob.pose, bone.c_str());
  return pchan ? eRotationModes(pchan->rotmode) : ROT_MODE_QUAT;
}

const char *rotation_property(const eRotationModes mode)
{
  return mode == ROT_MODE_QUAT      ? "rotation_quaternion" :
         mode == ROT_MODE_AXISANGLE ? "rotation_axis_angle" :
                                      "rotation_euler";
}

int rotation_size(const eRotationModes mode)
{
  return ELEM(mode, ROT_MODE_QUAT, ROT_MODE_AXISANGLE) ? 4 : 3;
}

/** The channels that move the point. */
bool curve_is_driving(const FCurve &fcu,
                      const std::string &bone,
                      const PointMode mode,
                      const eRotationModes rotmode)
{
  return curve_property(fcu, bone) ==
         (mode == PointMode::Loc ? "location" : rotation_property(rotmode));
}

/** \param frame: a scene frame. */
int find_key(const FCurve &fcu, const KeyTime &time, const int frame)
{
  if (!fcu.bezt) {
    return -1;
  }
  for (const int i : IndexRange(fcu.totvert)) {
    if (std::abs(time.to_scene(fcu.bezt[i].vec[1][0]) - float(frame)) < 2e-3f) {
      return i;
    }
  }
  return -1;
}

/** True with the scene frame when the key is at a whole one that shows it. */
bool key_frame(const KeyTime &time, const float action_frame, int &r_frame)
{
  const float x = time.to_scene(action_frame);
  r_frame = int(std::round(x));
  return std::abs(x - std::round(x)) < 2e-3f && time.plays(x);
}

/** Whole scene frames that have a key in one of the curves, sorted. */
Vector<int> frames_of(const Span<FCurve *> curves, const KeyTime &time)
{
  Vector<int> frames;
  for (const FCurve *fcu : curves) {
    if (!fcu->bezt) {
      continue;
    }
    for (const int i : IndexRange(fcu->totvert)) {
      int frame;
      if (key_frame(time, fcu->bezt[i].vec[1][0], frame)) {
        frames.append(frame);
      }
    }
  }
  std::sort(frames.begin(), frames.end());
  frames.resize(std::unique(frames.begin(), frames.end()) - frames.begin());
  return frames;
}

bool key_selected(const BezTriple &bezt)
{
  return BEZT_ISSEL_ANY(&bezt);
}

void key_select_set(BezTriple &bezt, const bool select)
{
  if (select) {
    BEZT_SEL_ALL(&bezt);
  }
  else {
    BEZT_DESEL_ALL(&bezt);
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Channel values and the point model
 * \{ */

struct Channels {
  float3 loc = float3(0.0f);
  float quat[4] = {1.0f, 0.0f, 0.0f, 0.0f};
  float eul[3] = {0.0f, 0.0f, 0.0f};
  float axis[3] = {0.0f, 1.0f, 0.0f};
  float angle = 0.0f;
  float3 scale = float3(1.0f);
  eRotationModes rotmode = ROT_MODE_QUAT;

  float3x3 rotation() const
  {
    float3x3 result;
    float m[3][3];
    if (rotmode == ROT_MODE_QUAT) {
      float q[4];
      copy_qt_qt(q, quat);
      normalize_qt(q);
      quat_to_mat3(m, q);
    }
    else if (rotmode == ROT_MODE_AXISANGLE) {
      axis_angle_to_mat3(m, axis, angle);
    }
    else {
      eulO_to_mat3(m, eul, rotmode);
    }
    std::memcpy(result.ptr(), m, sizeof(m));
    return result;
  }
};

/** The values of the column at \a frame: the curves over the values the pose or object has. These
 * are the values of the keys; what the NLA stack makes of them is #channels_to_final. */
Channels channels_at(Object &ob,
                     const std::string &bone,
                     const Span<FCurve *> curves,
                     const float frame)
{
  const float curve_frame = key_time(ob).to_action(frame);
  Channels c;
  c.rotmode = column_rotmode(ob, bone);
  if (bone.empty()) {
    c.loc = float3(ob.loc);
    copy_qt_qt(c.quat, ob.quat);
    copy_v3_v3(c.eul, ob.rot);
    copy_v3_v3(c.axis, ob.rotAxis);
    c.angle = ob.rotAngle;
    c.scale = float3(ob.scale);
  }
  else if (const bPoseChannel *pchan = BKE_pose_channel_find_name(ob.pose, bone.c_str())) {
    c.loc = float3(pchan->loc);
    copy_qt_qt(c.quat, pchan->quat);
    copy_v3_v3(c.eul, pchan->eul);
    copy_v3_v3(c.axis, pchan->rotAxis);
    c.angle = pchan->rotAngle;
    c.scale = float3(pchan->scale);
  }
  for (const FCurve *fcu : curves) {
    const StringRef prop = curve_property(*fcu, bone);
    const int index = fcu->array_index;
    if (BKE_fcurve_is_empty(fcu) || index < 0 || index > 3) {
      continue;
    }
    float *target = nullptr;
    if (prop == "location" && index < 3) {
      target = &c.loc[index];
    }
    else if (prop == "scale" && index < 3) {
      target = &c.scale[index];
    }
    else if (prop == "rotation_quaternion") {
      target = &c.quat[index];
    }
    else if (prop == "rotation_euler" && index < 3) {
      target = &c.eul[index];
    }
    else if (prop == "rotation_axis_angle") {
      target = index == 0 ? &c.angle : &c.axis[index - 1];
    }
    if (target) {
      *target = evaluate_fcurve_only_curve(fcu, curve_frame);
    }
  }
  return c;
}

/** The value of one driving channel in \a c. */
float channel_value(const Channels &c, const PointMode mode, const int index)
{
  if (mode == PointMode::Loc) {
    return c.loc[index];
  }
  if (c.rotmode == ROT_MODE_QUAT) {
    return c.quat[index];
  }
  if (c.rotmode == ROT_MODE_AXISANGLE) {
    return index == 0 ? c.angle : c.axis[index - 1];
  }
  return c.eul[index];
}

/** Channel \a index of a transform property in \a c. */
float &channel_ref(Channels &c, const StringRef property, const int index)
{
  if (property == "location") {
    return c.loc[index];
  }
  if (property == "scale") {
    return c.scale[index];
  }
  if (property == "rotation_quaternion") {
    return c.quat[index];
  }
  if (property == "rotation_euler") {
    return c.eul[index];
  }
  return index == 0 ? c.angle : c.axis[index - 1];
}

/** The value of a key that changes nothing on top of the strips below. */
float neutral_value(const int blend_mode, const StringRef property, const int index)
{
  if (ELEM(blend_mode, NLASTRIP_MODE_ADD, NLASTRIP_MODE_SUBTRACT)) {
    return 0.0f;
  }
  if (blend_mode == NLASTRIP_MODE_MULTIPLY || property == "scale") {
    return 1.0f;
  }
  if (property == "rotation_quaternion") {
    return index == 0 ? 1.0f : 0.0f;
  }
  /* The default axis of an axis-angle rotation is Y. */
  return property == "rotation_axis_angle" && index == 2 ? 1.0f : 0.0f;
}

std::string property_path(const std::string &bone, const StringRef property)
{
  const std::string prefix = bone_prefix(bone);
  return prefix.empty() ? std::string(property) : prefix + "." + std::string(property);
}

/** Which channels of one property have a curve with keys. */
std::array<bool, 4> keyed_channels(const Span<FCurve *> curves,
                                   const std::string &bone,
                                   const StringRef property)
{
  std::array<bool, 4> keyed = {false, false, false, false};
  for (const FCurve *fcu : curves) {
    if (curve_property(*fcu, bone) == property && fcu->array_index >= 0 && fcu->array_index < 4 &&
        !BKE_fcurve_is_empty(fcu))
    {
      keyed[fcu->array_index] = true;
    }
  }
  return keyed;
}

/** True when a new quaternion channel has to hold the identity to change nothing: Combine mixes
 * the four as one rotation, and a channel without a curve counts as identity then. */
bool quaternion_combined(const Object &ob,
                         const StringRef property,
                         const std::array<bool, 4> &keyed)
{
  return property == "rotation_quaternion" && nla_blend_mode(ob) == NLASTRIP_MODE_COMBINE &&
         (keyed[0] || keyed[1] || keyed[2] || keyed[3]);
}

/**
 * Turn the key values \a c into pose values, with the NLA stack as it is at \a nla_frame. A
 * channel without keys keeps the value of the pose, unless it is one that the keys add to the
 * strips below: then it is what those strips give.
 *
 * False when the channels that move the point can't be solved.
 */
bool channels_to_final(NlaValues &nla,
                       Object &ob,
                       const std::string &bone,
                       const Span<FCurve *> curves,
                       const PointMode mode,
                       const float nla_frame,
                       Channels &c)
{
  if (!nla.mixes()) {
    return true;
  }
  const int blend = nla_blend_mode(ob);
  const char *driving = mode == PointMode::Loc ? "location" : rotation_property(c.rotmode);
  for (const char *property : {"location", rotation_property(c.rotmode), "scale"}) {
    const int size = StringRef(property).startswith("rotation_") ? rotation_size(c.rotmode) : 3;
    const std::string path = property_path(bone, property);
    const std::array<bool, 4> keyed = keyed_channels(curves, bone, property);
    const bool combined = quaternion_combined(ob, property, keyed);
    std::array<bool, 4> solved = {false, false, false, false};
    Vector<float, 4> values;
    bool any = false;
    for (const int i : IndexRange(size)) {
      const bool below = !keyed[i] && nla_additive(ob) && nla_below_has_channel(ob, path, i);
      solved[i] = keyed[i] || below || combined;
      any |= solved[i];
      values.append(keyed[i]  ? channel_ref(c, property, i) :
                    solved[i] ? neutral_value(blend, property, i) :
                                channel_ref(c, property, i));
    }
    if (!any) {
      continue;
    }
    if (!nla.to_final(nla_frame, path.c_str(), values, Span<bool>(solved.data(), size))) {
      /* A parented object is moved in the space its rotation and scale give (#model_build). */
      if (StringRef(property) == driving || (bone.empty() && ob.parent)) {
        return false;
      }
      continue;
    }
    for (const int i : IndexRange(size)) {
      if (solved[i]) {
        channel_ref(c, property, i) = values[i];
      }
    }
  }
  return true;
}

/**
 * Turn the pose values of the driving channels in \a c into the values the keys need at
 * \a frame. \a pose0 and \a keys0: a pose at this frame and the keys that give it. False when no
 * key can give the values.
 */
bool channels_to_keys(NlaValues &nla,
                      Object &ob,
                      const std::string &bone,
                      const PointMode mode,
                      const float frame,
                      const Channels &pose0,
                      const Channels &keys0,
                      Channels &c)
{
  if (!nla.mixes()) {
    return true;
  }
  const char *property = mode == PointMode::Loc ? "location" : rotation_property(c.rotmode);
  const int size = mode == PointMode::Loc ? 3 : rotation_size(c.rotmode);
  Vector<float, 4> values;
  for (const int i : IndexRange(size)) {
    values.append(channel_ref(c, property, i));
  }
  const std::string path = property_path(bone, property);
  if (size == 4 && c.rotmode == ROT_MODE_QUAT && nla_blend_mode(ob) == NLASTRIP_MODE_COMBINE) {
    if (!nla.quaternion_to_action(frame, path.c_str(), pose0.quat, keys0.quat, values)) {
      return false;
    }
  }
  else if (!nla.to_action(frame, path.c_str(), values)) {
    return false;
  }
  for (const int i : IndexRange(size)) {
    channel_ref(c, property, i) = values[i];
  }
  return true;
}

/** The point at one frame as a function of the channel values at that frame. */
struct Model {
  PointMode mode = PointMode::Loc;
  /** World point of the values at the start. */
  float3 point0 = float3(0.0f);
  float3 loc0 = float3(0.0f);
  /** #PointMode::Loc: location channels to world. */
  float3x3 A = float3x3::identity(), A_inv = float3x3::identity();
  /** #PointMode::Aim: bone space to world, the head, the bone length in bone space. */
  float3x3 M = float3x3::identity(), M_inv = float3x3::identity();
  float3 head = float3(0.0f);
  float length = 1.0f;
  /** The bone axis in its own space, against Y when the scale is negative. */
  float3 axis_y = float3(0.0f, 1.0f, 0.0f);

  float3 point(const Channels &c) const
  {
    if (mode == PointMode::Loc) {
      return point0 + A * (c.loc - loc0);
    }
    return head + M * (c.rotation() * axis_y) * length;
  }

  /** The channel values that bring the point to \a target, or as near as the bone allows. Values
   * stay compatible with \a old. */
  Channels solve(const Channels &old, const float3 &target) const
  {
    Channels result = old;
    if (mode == PointMode::Loc) {
      result.loc = loc0 + A_inv * (target - point0);
      return result;
    }
    const float3x3 R_old = old.rotation();
    const float3 v = M_inv * (target - head);
    if (math::length(v) < 1e-6f) {
      return result;
    }
    const float3 from = math::normalize(R_old * axis_y);
    const float3 to = math::normalize(v);
    float q_mat[3][3];
    rotation_between_vecs_to_mat3(q_mat, from, to);
    float3x3 turn;
    std::memcpy(turn.ptr(), q_mat, sizeof(q_mat));
    float3x3 R = turn * R_old;
    float m[3][3];
    std::memcpy(m, R.ptr(), sizeof(m));
    normalize_m3(m);
    if (old.rotmode == ROT_MODE_QUAT) {
      float q[4];
      mat3_normalized_to_quat(q, m);
      /* The same rotation has two quaternions, the one near the old values keeps curves smooth. */
      if (dot_qtqt(q, old.quat) < 0.0f) {
        mul_qt_fl(q, -1.0f);
      }
      copy_qt_qt(result.quat, q);
    }
    else if (old.rotmode == ROT_MODE_AXISANGLE) {
      float axis[3], angle;
      mat3_to_axis_angle(axis, &angle, m);
      if (dot_v3v3(axis, old.axis) < 0.0f) {
        negate_v3(axis);
        angle = -angle;
      }
      angle += std::round((old.angle - angle) / float(2.0 * M_PI)) * float(2.0 * M_PI);
      copy_v3_v3(result.axis, axis);
      result.angle = angle;
    }
    else {
      mat3_normalized_to_compatible_eulO(result.eul, old.eul, old.rotmode, m);
    }
    return result;
  }
};

bool invert(const float3x3 &mat, float3x3 &r_inverse)
{
  float m[3][3], inv[3][3];
  std::memcpy(m, mat.ptr(), sizeof(m));
  if (!invert_m3_m3(inv, m)) {
    return false;
  }
  std::memcpy(r_inverse.ptr(), inv, sizeof(inv));
  return true;
}

/** \a values0 are the channels at the frame of \a pose. */
bool model_build(Object &ob,
                 const std::string &bone,
                 const PointMode mode,
                 const mc::PoseFrame &pose,
                 const Span<std::string> bone_names,
                 const Channels &values0,
                 Model &r,
                 std::string &r_reason)
{
  const char *moved = TIP_("Moved by a constraint or driver");
  const char *flat = TIP_("A parent has a scale of zero");
  r.mode = mode;
  r.loc0 = values0.loc;
  const float3x3 obmat = float3x3(pose.object_to_world);

  if (bone.empty()) {
    r.point0 = pose.object_to_world.location();
    float3x3 parent = float3x3::identity();
    float static_rot[3][3], full_rot[3][3], static_inv[3][3], delta_rot[3][3];
    BKE_object_rot_to_mat3(&ob, static_rot, false);
    BKE_object_rot_to_mat3(&ob, full_rot, true);
    if (!invert_m3_m3(static_inv, static_rot)) {
      r_reason = flat;
      return false;
    }
    mul_m3_m3m3(delta_rot, full_rot, static_inv);
    const float3 dloc(ob.dloc), dscale(ob.dscale);
    if (ob.parent) {
      float3x3 delta;
      std::memcpy(delta.ptr(), delta_rot, sizeof(delta_rot));
      float3x3 basis = delta * values0.rotation();
      for (const int i : IndexRange(3)) {
        basis[i] *= values0.scale[i] * dscale[i];
      }
      float3x3 basis_inv;
      if (!invert(basis, basis_inv)) {
        r_reason = flat;
        return false;
      }
      parent = obmat * basis_inv;
    }
    else if (math::distance(values0.loc + dloc, r.point0) >
             1e-4f * std::max(1.0f, math::length(r.point0)))
    {
      r_reason = moved;
      return false;
    }
    r.A = parent;
    if (!invert(r.A, r.A_inv)) {
      r_reason = flat;
      return false;
    }
    return true;
  }

  const bPoseChannel *pchan = BKE_pose_channel_find_name(ob.pose, bone.c_str());
  const Bone *data_bone = pchan ? pchan->bone_get(ob) : nullptr;
  const int index = int(bone_names.first_index_try(bone));
  if (!data_bone || index < 0 || index >= pose.heads.size()) {
    r_reason = TIP_("The bone is not in the motion cache yet");
    return false;
  }
  BoneParentTransform bpt;
  if (data_bone->parent && pchan->parent) {
    const int parent_index = int(bone_names.first_index_try(pchan->parent->name));
    if (parent_index < 0) {
      r_reason = TIP_("The bone is not in the motion cache yet");
      return false;
    }
    float offs_bone[4][4];
    BKE_bone_offset_matrix_get(data_bone, offs_bone);
    BKE_bone_parent_transform_calc_from_matrices(data_bone->flag,
                                                 data_bone->inherit_scale_mode,
                                                 offs_bone,
                                                 data_bone->parent->arm_mat,
                                                 pose.pose_mats[parent_index].ptr(),
                                                 &bpt);
  }
  else {
    BKE_bone_parent_transform_calc_from_matrices(data_bone->flag,
                                                 data_bone->inherit_scale_mode,
                                                 data_bone->arm_mat,
                                                 nullptr,
                                                 nullptr,
                                                 &bpt);
  }
  float4x4 loc_mat, rotscale;
  std::memcpy(loc_mat.ptr(), bpt.loc_mat, sizeof(bpt.loc_mat));
  std::memcpy(rotscale.ptr(), bpt.rotscale_mat, sizeof(bpt.rotscale_mat));
  const float3 head = pose.heads[index];
  const float3 tail = pose.tails[index];
  const float tolerance = std::max(1e-4f, 1e-2f * math::distance(head, tail));

  if (mode == PointMode::Loc) {
    r.point0 = head;
    r.A = obmat * float3x3(loc_mat);
    if (!invert(r.A, r.A_inv)) {
      r_reason = flat;
      return false;
    }
    const float3 predicted = math::transform_point(pose.object_to_world,
                                                   math::transform_point(loc_mat, values0.loc));
    if (math::distance(predicted, head) > tolerance) {
      r_reason = moved;
      return false;
    }
    return true;
  }

  r.point0 = tail;
  r.head = head;
  r.M = obmat * float3x3(rotscale);
  if (!invert(r.M, r.M_inv)) {
    r_reason = flat;
    return false;
  }
  r.axis_y = float3(0.0f, values0.scale.y < 0.0f ? -1.0f : 1.0f, 0.0f);
  const float3 predicted = r.M * (values0.rotation() * r.axis_y);
  const float predicted_length = math::length(predicted);
  const float actual_length = math::distance(head, tail);
  if (predicted_length < 1e-9f || actual_length < 1e-9f) {
    r_reason = flat;
    return false;
  }
  /* About half a degree. */
  if (math::dot(predicted / predicted_length, (tail - head) / actual_length) < 0.99996f) {
    r_reason = moved;
    return false;
  }
  r.length = actual_length / predicted_length;
  return true;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name What can be edited
 * \{ */

bool constraint_active(const bConstraint &con)
{
  return !(con.flag & (CONSTRAINT_OFF | CONSTRAINT_DISABLE)) && con.enforce > 0.0f;
}

/** Constraints that leave the channels of this mode in charge of the point. */
bool constraint_harmless(const bConstraint &con, const PointMode mode)
{
  if (ELEM(con.type, CONSTRAINT_TYPE_SIZELIKE, CONSTRAINT_TYPE_SIZELIMIT, CONSTRAINT_TYPE_SAMEVOL))
  {
    return true;
  }
  if (mode == PointMode::Aim) {
    return ELEM(
        con.type, CONSTRAINT_TYPE_LOCLIKE, CONSTRAINT_TYPE_LOCLIMIT, CONSTRAINT_TYPE_DISTLIMIT);
  }
  return ELEM(con.type,
              CONSTRAINT_TYPE_TRACKTO,
              CONSTRAINT_TYPE_DAMPTRACK,
              CONSTRAINT_TYPE_LOCKTRACK,
              CONSTRAINT_TYPE_ROTLIKE,
              CONSTRAINT_TYPE_ROTLIMIT);
}

/** True when an IK or Spline IK chain of the armature moves the bone. */
bool bone_in_ik_chain(const Object &ob, const bPoseChannel &bone)
{
  for (const bPoseChannel &pchan : ob.pose->chanbase) {
    for (const bConstraint &con : pchan.constraints) {
      if (!constraint_active(con)) {
        continue;
      }
      const bPoseChannel *link = nullptr;
      int length = 0;
      if (con.type == CONSTRAINT_TYPE_KINEMATIC) {
        const bKinematicConstraint *data = static_cast<const bKinematicConstraint *>(con.data);
        link = (data->flag & CONSTRAINT_IK_TIP) ? &pchan : pchan.parent;
        length = data->rootbone;
      }
      else if (con.type == CONSTRAINT_TYPE_SPLINEIK) {
        const bSplineIKConstraint *data = static_cast<const bSplineIKConstraint *>(con.data);
        link = &pchan;
        length = data->chainlen;
      }
      for (int n = 0; link && (length == 0 || n < length); n++, link = link->parent) {
        if (link == &bone) {
          return true;
        }
      }
    }
  }
  return false;
}

/** A modifier that changes the curve between its keys. */
bool curve_has_shaping_modifier(const FCurve &fcu)
{
  for (const FModifier &fcm : fcu.modifiers) {
    if (!(fcm.flag & (FMODIFIER_FLAG_MUTED | FMODIFIER_FLAG_DISABLED)) &&
        fcm.type != FMODIFIER_TYPE_CYCLES)
    {
      return true;
    }
  }
  return false;
}

bool has_driver(const Object &ob, const std::string &bone, const PointMode mode)
{
  const AnimData *adt = BKE_animdata_from_id(&ob.id);
  if (!adt) {
    return false;
  }
  const char *prop = mode == PointMode::Loc ?
                         "location" :
                         rotation_property(column_rotmode(const_cast<Object &>(ob), bone));
  const std::string prefix = bone_prefix(bone);
  const std::string path = prefix.empty() ? std::string(prop) : prefix + "." + prop;
  for (const FCurve &fcu : adt->drivers) {
    if (fcu.rna_path_ptr && path == fcu.rna_path_ptr) {
      return true;
    }
  }
  return false;
}

bool channel_locked(const Object &ob, const std::string &bone, const PointMode mode)
{
  int flag = ob.protectflag;
  if (!bone.empty()) {
    const bPoseChannel *pchan = BKE_pose_channel_find_name(ob.pose, bone.c_str());
    flag = pchan ? pchan->protectflag : 0;
  }
  if (mode == PointMode::Loc) {
    return flag & OB_LOCK_LOC;
  }
  return (flag & OB_LOCK_ROT) || ((flag & OB_LOCK_ROT4D) && (flag & OB_LOCK_ROTW) &&
                                  column_rotmode(const_cast<Object &>(ob), bone) == ROT_MODE_QUAT);
}

/** True when a strip that plays has curves of the object or bone. An active action often has
 * tracks beside it, pushed down earlier, that have nothing to do with this path. */
bool nla_strips_move(const ListBaseT<NlaStrip> &strips, const std::string &prefix)
{
  for (const NlaStrip &strip : strips) {
    if (strip.flag & NLASTRIP_FLAG_MUTED) {
      continue;
    }
    if (nla_strips_move(strip.strips, prefix)) {
      return true;
    }
    bool found = false;
    if (strip.act) {
      animrig::foreach_fcurve_in_action_slot(
          strip.act->wrap(), strip.action_slot_handle, [&](const FCurve &fcu) {
            const StringRef path = fcu.rna_path_ptr ? fcu.rna_path_ptr : "";
            found |= prefix.empty() ? !path.startswith("pose.bones[") : path.startswith(prefix);
          });
    }
    if (found) {
      return true;
    }
  }
  return false;
}

/** Why a path without keys of its own moves. The note on such a path has to say what to edit
 * instead, "there are no keys" alone does not. */
const char *no_keys_reason(const Object &ob, const std::string &bone, const PointMode mode)
{
  const AnimData *adt = BKE_animdata_from_id(&ob.id);
  if (adt && !(adt->flag & ADT_NLA_EVAL_OFF)) {
    for (const NlaTrack &track : adt->nla_tracks) {
      /* Not the mute flag alone: a soloed track silences all others. */
      if (BKE_nlatrack_is_enabled(*adt, track) && nla_strips_move(track.strips, bone_prefix(bone)))
      {
        return TIP_("Moved by an NLA strip");
      }
    }
  }
  if (has_driver(ob, bone, mode)) {
    return TIP_("A transform channel has a driver");
  }
  const char *constrained = TIP_("Moved by a constraint or driver");
  const char *parented = TIP_("It follows its parent");
  auto any_active = [](const ListBaseT<bConstraint> &constraints) {
    for (const bConstraint &con : constraints) {
      if (constraint_active(con)) {
        return true;
      }
    }
    return false;
  };
  if (bone.empty()) {
    if (any_active(ob.constraints)) {
      return constrained;
    }
    if (ob.parent) {
      return parented;
    }
  }
  else if (const bPoseChannel *pchan = BKE_pose_channel_find_name(ob.pose, bone.c_str())) {
    if (bone_in_ik_chain(ob, *pchan)) {
      return TIP_("Moved by IK. Edit the IK control instead");
    }
    if (any_active(pchan->constraints)) {
      return constrained;
    }
    if (pchan->parent) {
      return parented;
    }
  }
  return TIP_("There are no keys to edit");
}

/** \} */

}  // namespace

bool bone_location_moves(Object &ob, const std::string &bone)
{
  for (const FCurve *fcu : column_curves(ob, bone)) {
    if (!fcu->bezt || fcu->totvert == 0 || curve_property(*fcu, bone) != "location") {
      continue;
    }
    float lo = fcu->bezt[0].vec[1][1], hi = lo;
    for (const int i : IndexRange(fcu->totvert)) {
      for (const int j : IndexRange(3)) {
        lo = std::min(lo, fcu->bezt[i].vec[j][1]);
        hi = std::max(hi, fcu->bezt[i].vec[j][1]);
      }
    }
    if (hi - lo > VALUE_EPSILON) {
      return true;
    }
  }
  return false;
}

PointMode column_point_mode(Object &ob, const std::string &bone)
{
  if (bone.empty()) {
    return PointMode::Loc;
  }
  const bPoseChannel *pchan = BKE_pose_channel_find_name(ob.pose, bone.c_str());
  const Bone *data_bone = pchan ? pchan->bone_get(ob) : nullptr;
  return (data_bone && !(data_bone->flag & BONE_CONNECTED) && bone_location_moves(ob, bone)) ?
             PointMode::Loc :
             PointMode::Aim;
}

Set<int> column_selected_frames(Object &ob, const std::string &bone)
{
  const PointMode mode = column_point_mode(ob, bone);
  const eRotationModes rotmode = column_rotmode(ob, bone);
  const KeyTime time = key_time(ob);
  Map<int, bool> driving, any;
  for (const FCurve *fcu : column_curves(ob, bone)) {
    if (!fcu->bezt) {
      continue;
    }
    const bool is_driving = curve_is_driving(*fcu, bone, mode, rotmode);
    for (const int i : IndexRange(fcu->totvert)) {
      int frame;
      if (!key_frame(time, fcu->bezt[i].vec[1][0], frame)) {
        continue;
      }
      const bool selected = key_selected(fcu->bezt[i]);
      any.lookup_or_add(frame, false) |= selected;
      if (is_driving) {
        driving.lookup_or_add(frame, false) |= selected;
      }
    }
  }
  Set<int> result;
  for (const auto &item : any.items()) {
    if (driving.lookup_default(item.key, item.value)) {
      result.add(item.key);
    }
  }
  return result;
}

uint64_t slot_selection_hash(const Object &ob)
{
  animrig::slot_handle_t slot;
  animrig::Action *action = object_action(ob, slot);
  uint64_t hash = 1469598103934665603ull;
  if (!action) {
    return hash;
  }
  for (const FCurve *fcu : animrig::fcurves_for_action_slot(*action, slot)) {
    if (!fcu->bezt) {
      continue;
    }
    for (const int i : IndexRange(fcu->totvert)) {
      const BezTriple &bezt = fcu->bezt[i];
      const uint64_t v = (bezt.f1 & SELECT) | (bezt.f2 & SELECT) << 1 | (bezt.f3 & SELECT) << 2;
      hash = (hash ^ v) * 1099511628211ull;
    }
  }
  return hash;
}

uint64_t object_lock_hash(const Object &ob)
{
  uint64_t hash = 1469598103934665603ull;
  auto mix = [&](const uint64_t v) { hash = (hash ^ v) * 1099511628211ull; };
  animrig::slot_handle_t slot;
  if (animrig::Action *action = object_action(ob, slot)) {
    for (const FCurve *fcu : animrig::fcurves_for_action_slot(*action, slot)) {
      mix(uint64_t(fcu->flag & (FCURVE_PROTECTED | FCURVE_MUTED)) << 32 |
          uint64_t(fcu->grp ? fcu->grp->flag & (AGRP_PROTECTED | AGRP_MUTED) : 0));
    }
  }
  if (const AnimData *adt = BKE_animdata_from_id(&ob.id)) {
    /* Everything #nla_refusal looks at. */
    mix(uint64_t(adt->flag));
    mix(uint64_t(adt->act_blendmode) << 2 | uint64_t(adt->act_influence < 1.0f) << 1 |
        uint64_t(adt->act_influence <= 0.0f));
    auto mix_strips = [&](const auto &self, const ListBaseT<NlaStrip> &strips) -> void {
      for (const NlaStrip &strip : strips) {
        /* Not the influence itself: the evaluation writes it, it changes with the frame. */
        mix(uint64_t(strip.flag & (NLASTRIP_FLAG_MUTED | NLASTRIP_FLAG_USR_INFLUENCE)) << 32 |
            uint64_t(strip.blendmode));
        mix(strip.act ? uint64_t(strip.act->id.session_uid) : 0);
        mix(uint64_t(strip.action_slot_handle));
        mix(uint64_t(strip.blendin != 0.0f) << 1 | uint64_t(strip.blendout != 0.0f));
        self(self, strip.strips);
      }
    };
    for (const NlaTrack &track : adt->nla_tracks) {
      mix(uint64_t(track.flag & (NLATRACK_MUTED | NLATRACK_SOLO | NLATRACK_DISABLED)));
      mix_strips(mix_strips, track.strips);
    }
  }
  mix(uint64_t(ob.protectflag));
  if (ob.pose) {
    for (const bPoseChannel &pchan : ob.pose->chanbase) {
      mix(uint64_t(pchan.protectflag));
    }
  }
  return hash;
}

bool column_editable(Object &ob, const std::string &bone, std::string &r_reason)
{
  const PointMode mode = column_point_mode(ob, bone);
  animrig::slot_handle_t slot;
  animrig::Action *action = object_action(ob, slot);
  auto refuse = [&](const char *reason) {
    r_reason = reason;
    return false;
  };
  if (!action) {
    return refuse(no_keys_reason(ob, bone, mode));
  }
  if (!object_editable_data(ob) || !ID_IS_EDITABLE(&action->id)) {
    return refuse(TIP_("The data is linked from another file"));
  }
  /* Only what rules out every frame. Whether the strips leave a way to a pose at one frame is
   * found when a drag starts there (#NlaValues). */
  if (const char *reason = nla_refusal(ob)) {
    return refuse(reason);
  }
  const Vector<FCurve *> curves = column_curves(ob, bone);
  if (frames_of(curves, key_time(ob)).is_empty()) {
    return refuse(no_keys_reason(ob, bone, mode));
  }
  const eRotationModes rotmode = column_rotmode(ob, bone);
  for (const FCurve *fcu : curves) {
    if (BKE_fcurve_is_protected(*fcu)) {
      return refuse(TIP_("A channel is locked"));
    }
    if (!curve_is_driving(*fcu, bone, mode, rotmode)) {
      continue;
    }
    if ((fcu->flag & FCURVE_MUTED) || (fcu->grp && (fcu->grp->flag & AGRP_MUTED))) {
      return refuse(TIP_("A channel is muted"));
    }
    if (fcu->fpt || curve_has_shaping_modifier(*fcu)) {
      return refuse(TIP_("A curve is baked or changed by modifiers"));
    }
  }
  if (channel_locked(ob, bone, mode)) {
    return refuse(TIP_("A transform channel is locked"));
  }
  if (has_driver(ob, bone, mode)) {
    return refuse(TIP_("A transform channel has a driver"));
  }
  const ListBaseT<bConstraint> *constraints = &ob.constraints;
  if (bone.empty()) {
    if (ob.parent && ELEM(ob.partype, PARBONE, PARVERT1, PARVERT3)) {
      return refuse(TIP_("Parented to a bone or vertex"));
    }
  }
  else {
    const bPoseChannel *pchan = BKE_pose_channel_find_name(ob.pose, bone.c_str());
    if (!pchan) {
      return refuse(TIP_("The bone is gone"));
    }
    if (bone_in_ik_chain(ob, *pchan)) {
      return refuse(TIP_("Moved by IK. Edit the IK control instead"));
    }
    constraints = &pchan->constraints;
  }
  for (const bConstraint &con : *constraints) {
    if (!constraint_active(con)) {
      continue;
    }
    /* A parented object is solved with the matrices of the frame, turned ones don't fit. */
    const bool turns_parented = bone.empty() && ob.parent &&
                                !ELEM(con.type,
                                      CONSTRAINT_TYPE_SIZELIKE,
                                      CONSTRAINT_TYPE_SIZELIMIT,
                                      CONSTRAINT_TYPE_SAMEVOL);
    if (!constraint_harmless(con, mode) || turns_parented) {
      return refuse(TIP_("Moved by a constraint or driver"));
    }
  }
  return true;
}

/* -------------------------------------------------------------------- */
/** \name Cached poses
 * \{ */

namespace {

mc::Handle cache_of(bContext *C, Object &ob)
{
  return mc::ensure(CTX_data_main(C), CTX_data_scene(C), CTX_data_view_layer(C), &ob);
}

/** The cached pose of a frame, evaluated now if it is not there. */
mc::PosePtr pose_at(const mc::Handle handle, const int frame)
{
  if (const mc::PosePtr pose = mc::frame_data(handle, frame).poses) {
    mc::sync(handle);
    if (const mc::PosePtr synced = mc::frame_data(handle, frame).poses) {
      return synced;
    }
  }
  int start, end;
  mc::get_range(handle, start, end);
  mc::set_range(handle, std::min(start, frame), std::max(end, frame));
  mc::set_center(handle, frame);
  for (int i = 0; i < 100 && !mc::frame_ready(handle, mc::Level::Poses, frame); i++) {
    const mc::FillResult result = mc::fill(handle, mc::Level::Poses, 8.0);
    if (result.not_cacheable || result.deferred) {
      break;
    }
  }
  return mc::frame_data(handle, frame).poses;
}

}  // namespace

namespace {

/** False when the key has no handle. \param curves: of the column. */
bool key_handles(Object &ob,
                 const std::string &bone,
                 const PointMode mode,
                 const eRotationModes rotmode,
                 const Span<FCurve *> curves,
                 const Span<std::string> bone_names,
                 const mc::PoseFrame &pose,
                 const int frame,
                 NlaValues &nla,
                 PathHandle &result)
{
  const Channels keys = channels_at(ob, bone, curves, float(frame));
  const KeyTime time = key_time(ob);
  Channels values = keys;
  if (!channels_to_final(nla, ob, bone, curves, mode, float(frame), values)) {
    return false;
  }
  Model model;
  std::string reason;
  if (!model_build(ob, bone, mode, pose, bone_names, values, model, reason)) {
    return false;
  }
  result.frame = frame;
  result.key = model.point(values);
  for (const int side : IndexRange(2)) {
    Channels handle_values = keys;
    /* A reversed strip plays the outgoing handle of the curve first. */
    const int curve_side = time.reversed ? 1 - side : side;
    bool found = false;
    for (const FCurve *fcu : curves) {
      if (!curve_is_driving(*fcu, bone, mode, rotmode)) {
        continue;
      }
      const int i = find_key(*fcu, time, frame);
      /* A handle shapes the curve only when the segment on its side is a Bezier one. */
      const int segment = curve_side == 0 ? i - 1 : i;
      if (i < 0 || segment < 0 || segment >= int(fcu->totvert) - 1 ||
          fcu->bezt[segment].ipo != BEZT_IPO_BEZ)
      {
        found = false;
        break;
      }
      const float value = fcu->bezt[i].vec[curve_side == 0 ? 0 : 2][1];
      const int index = fcu->array_index;
      if (mode == PointMode::Loc) {
        handle_values.loc[index] = value;
      }
      else if (rotmode == ROT_MODE_QUAT) {
        handle_values.quat[index] = value;
      }
      else if (rotmode == ROT_MODE_AXISANGLE) {
        (index == 0 ? handle_values.angle : handle_values.axis[index - 1]) = value;
      }
      else {
        handle_values.eul[index] = value;
      }
      result.type[side] = uint8_t(curve_side == 0 ? fcu->bezt[i].h1 : fcu->bezt[i].h2);
      result.selected[side] |= ((curve_side == 0 ? fcu->bezt[i].f1 : fcu->bezt[i].f3) & SELECT) !=
                               0;
      found = true;
    }
    found = found && channels_to_final(nla, ob, bone, curves, mode, float(frame), handle_values);
    result.has[side] = found;
    result.pos[side] = found ? model.point(handle_values) : result.key;
  }
  return result.has[0] || result.has[1];
}

}  // namespace

Vector<PathHandle> column_handles(Object &ob,
                                  const std::string &bone,
                                  const Span<int> frames,
                                  const mc::Handle cache,
                                  const Span<std::string> bone_names)
{
  const PointMode mode = column_point_mode(ob, bone);
  const eRotationModes rotmode = column_rotmode(ob, bone);
  const Vector<FCurve *> curves = column_curves(ob, bone);
  Vector<PathHandle> result;
  NlaValues nla(ob);
  for (const int frame : frames) {
    const mc::PosePtr pose = mc::frame_data(cache, frame).poses;
    PathHandle handle;
    if (pose &&
        key_handles(ob, bone, mode, rotmode, curves, bone_names, *pose, frame, nla, handle))
    {
      result.append(handle);
    }
  }
  return result;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Shown paths, selection and tags
 * \{ */

namespace {

struct Column {
  Object *ob = nullptr;
  std::string bone;
};

/** The bones and objects whose paths are shown for the selection. */
Vector<Column> selection_columns(bContext *C)
{
  Vector<Column> result;
  Main *bmain = CTX_data_main(C);
  Scene *scene = CTX_data_scene(C);
  ViewLayer *view_layer = CTX_data_view_layer(C);
  if (!scene || !view_layer) {
    return result;
  }
  BKE_view_layer_synced_ensure(*bmain, scene, view_layer);
  Object *active = BKE_view_layer_active_object_get(view_layer);
  Vector<Object *> posed;
  if (active) {
    posed = BKE_object_pose_array_get(*bmain, scene, view_layer, nullptr);
  }
  if (!posed.is_empty()) {
    for (Object *ob : posed) {
      if (ob->type != OB_ARMATURE || !ob->pose) {
        continue;
      }
      for (bPoseChannel &pchan : ob->pose->chanbase) {
        if (animrig::bone_is_selected(*ob, &pchan)) {
          result.append({ob, pchan.name});
        }
      }
    }
  }
  else if (!active || active->mode == OB_MODE_OBJECT) {
    for (Base &base : *BKE_view_layer_object_bases_get(view_layer)) {
      if (BASE_SELECTED(static_cast<const View3D *>(nullptr), &base)) {
        result.append({base.object, ""});
      }
    }
  }
  return result;
}

/** All shown paths, the selection's and the pinned ones: the same rule as the subjects of the
 * runtime. */
Vector<Column> shown_columns(bContext *C)
{
  Vector<Column> result = selection_columns(C);
  Main *bmain = CTX_data_main(C);
  Scene *scene = CTX_data_scene(C);
  ViewLayer *view_layer = CTX_data_view_layer(C);
  if (!scene || !view_layer) {
    return result;
  }
  BKE_view_layer_synced_ensure(*bmain, scene, view_layer);
  for (const Pin &pin : pins_resolved(*bmain, *scene)) {
    const Base *base = BKE_view_layer_base_find(view_layer, pin.ob);
    if (base && BASE_VISIBLE(static_cast<const View3D *>(nullptr), base) &&
        std::none_of(
            result.begin(),
            result.end(),
            [&](const Column &column) { return column.ob == pin.ob && column.bone == pin.bone; }))
    {
      result.append({pin.ob, pin.bone});
    }
  }
  return result;
}

Object *object_by_name(Main *bmain, const std::string &name)
{
  return id_cast<Object *>(BKE_libblock_find_name(bmain, ID_OB, name.c_str()));
}

/**
 * The selected keys that an edit of the selection may change. Motion View never changes a key the
 * artist cannot see: a selected key counts only where a path of its column is shown in this view
 * and its frame is inside the frames of that path. Max Frames and "Around Frame" cut a path to a
 * window, the keys outside stay selected in the Action but are not drawn. Selected keys of faint
 * paths are drawn as marks, they count. Every edit that works on the selection (drag, time slip,
 * delete, handle type) takes its keys from here.
 *
 * Without a snapshot nothing of Motion View is drawn at all (scripts in background mode, where it
 * does not run): the operators then work on the whole selection, as any operator does.
 */
class ShownKeys {
  std::shared_ptr<const Snapshot> snapshot_ = snapshot_get();
  /** Objects this view draws. Without a view (a script in background) nothing is hidden. */
  std::optional<Set<uint32_t>> visible_;

 public:
  ShownKeys(const bContext *C)
  {
    if (CTX_wm_window(C) && CTX_wm_view3d(C)) {
      visible_ = view_visible_objects(C);
    }
  }

  Set<int> selected(Object &ob, const std::string &bone) const
  {
    Set<int> result;
    const Set<int> selected = column_selected_frames(ob, bone);
    if (!snapshot_) {
      return selected;
    }
    if (selected.is_empty() || (visible_ && !visible_->contains(ob.id.session_uid))) {
      return result;
    }
    for (const std::shared_ptr<const PathData> &path : snapshot_->paths) {
      if (path->object_uid != ob.id.session_uid || path->bone != bone) {
        continue;
      }
      for (const int frame : selected) {
        if (frame >= path->frame_start && frame < path->frame_start + int(path->positions.size()))
        {
          result.add(frame);
        }
      }
    }
    return result;
  }
};

/** Set the flags of all keys of the column at the frames. Returns true when a flag changed. */
bool column_select_set(Object &ob,
                       const std::string &bone,
                       const Set<int> &frames,
                       const bool select)
{
  const PointMode mode = column_point_mode(ob, bone);
  const eRotationModes rotmode = column_rotmode(ob, bone);
  const KeyTime time = key_time(ob);
  bool changed = false;
  for (FCurve *fcu : column_curves(ob, bone)) {
    if (!choice::SELECT_WHOLE_COLUMN && !curve_is_driving(*fcu, bone, mode, rotmode)) {
      continue;
    }
    for (const int frame : frames) {
      const int i = find_key(*fcu, time, frame);
      if (i >= 0 && key_selected(fcu->bezt[i]) != select) {
        key_select_set(fcu->bezt[i], select);
        changed = true;
      }
      if (i >= 0 && select) {
        fcu->active_keyframe_index = i;
      }
    }
  }
  return changed;
}

/** Deselect every key of the assigned slots of the shown paths. */
bool deselect_shown(bContext *C)
{
  bool changed = false;
  Set<const Object *> done;
  for (const Column &column : shown_columns(C)) {
    if (!done.add(column.ob)) {
      continue;
    }
    animrig::slot_handle_t slot;
    animrig::Action *action = object_action(*column.ob, slot);
    if (!action || !ID_IS_EDITABLE(&action->id)) {
      continue;
    }
    for (FCurve *fcu : animrig::fcurves_for_action_slot(*action, slot)) {
      if (!fcu->bezt) {
        continue;
      }
      for (const int i : IndexRange(fcu->totvert)) {
        if (key_selected(fcu->bezt[i])) {
          key_select_set(fcu->bezt[i], false);
          changed = true;
        }
      }
    }
  }
  return changed;
}

/** The selected keys of the shown paths and of \a also. */
uint64_t shown_selection_hash(bContext *C, const Object &also)
{
  uint64_t hash = slot_selection_hash(also);
  Set<const Object *> done;
  for (const Column &column : shown_columns(C)) {
    if (done.add(column.ob)) {
      hash = hash * 1099511628211ull ^ slot_selection_hash(*column.ob);
    }
  }
  return hash;
}

void notify_selection(bContext *C)
{
  Main *bmain = CTX_data_main(C);
  Set<bAction *> done;
  for (const Column &column : shown_columns(C)) {
    const AnimData *adt = BKE_animdata_from_id(&column.ob->id);
    if (adt && adt->action && done.add(adt->action)) {
      /* The evaluated copy gets the flags, nothing is evaluated again. */
      DEG_id_tag_update_ex(bmain, &adt->action->id, ID_RECALC_SYNC_TO_EVAL);
    }
  }
  WM_event_add_notifier(C, NC_ANIMATION | ND_KEYFRAME | NA_SELECTED, nullptr);
}

/** After keys of \a ob changed between \a lo and \a hi: tell the depsgraph and the editors. The
 * object is only evaluated again when the current frame is in the changed span, else a pose that
 * has no key yet would be lost. */
void tag_keys(bContext *C, Object &ob, const float lo, const float hi)
{
  Main *bmain = CTX_data_main(C);
  const Scene *scene = CTX_data_scene(C);
  animrig::slot_handle_t slot_handle;
  animrig::Action *action = object_action(ob, slot_handle);
  if (action) {
    DEG_id_tag_update_ex(bmain, &action->id, ID_RECALC_SYNC_TO_EVAL);
  }
  /* A strip that plays the same Action, here or on another object, shows the key at other frames,
   * also at the current one. Its object has to be evaluated again, whatever the key's frame is. */
  auto in_strip = [&](const ID &id) {
    const AnimData *adt = BKE_animdata_from_id(&id);
    return action && adt && nla_plays_action(*adt, *action);
  };
  if (const animrig::Slot *slot = action ? action->slot_for_handle(slot_handle) : nullptr) {
    for (ID *user : slot->users(*bmain)) {
      if (in_strip(*user)) {
        DEG_id_tag_update_ex(bmain, user, ID_RECALC_ANIMATION);
      }
    }
  }
  /* A tweaked strip can show a key again outside of its frames, by repeat or hold. */
  if (key_time(ob).mapped || (float(scene->r.cfra) >= lo && float(scene->r.cfra) <= hi)) {
    DEG_id_tag_update_ex(bmain, &ob.id, ID_RECALC_ANIMATION);
    /* Others that use the same keys. */
    if (const animrig::Slot *slot = action ? action->slot_for_handle(slot_handle) : nullptr) {
      for (ID *user : slot->users(*bmain)) {
        if (user != &ob.id) {
          DEG_id_tag_update_ex(bmain, user, ID_RECALC_ANIMATION);
        }
      }
    }
  }
  WM_event_add_notifier(C, NC_ANIMATION | ND_KEYFRAME | NA_EDITED, nullptr);
  WM_event_add_notifier(C, NC_OBJECT | ND_TRANSFORM, &ob);
}

}  // namespace

Vector<std::pair<Object *, std::string>> selected_paths(bContext *C)
{
  Vector<std::pair<Object *, std::string>> result;
  for (const Column &column : selection_columns(C)) {
    result.append({column.ob, column.bone});
  }
  /* The Grease Pencil modes show the path of the active object, it is not editable there. */
  Object *active = CTX_data_active_object(C);
  if (result.is_empty() && active && active->type == OB_GREASE_PENCIL) {
    result.append({active, ""});
  }
  return result;
}

bool select_column(bContext *C, const KeyRef &ref, const bool toggle, const bool keep_selected)
{
  Object *ob = object_by_name(CTX_data_main(C), ref.object);
  if (!ob) {
    return false;
  }
  const bool selected = column_selected_frames(*ob, ref.bone).contains(ref.frame);
  if (keep_selected && selected) {
    return false;
  }
  bool changed = false;
  if (toggle) {
    changed = column_select_set(*ob, ref.bone, {ref.frame}, !selected);
  }
  else {
    /* Deselecting and selecting again is no change when this column is the whole selection
     * already, so compare what is selected before and after. */
    const uint64_t before = shown_selection_hash(C, *ob);
    deselect_shown(C);
    column_select_set(*ob, ref.bone, {ref.frame}, true);
    changed = before != shown_selection_hash(C, *ob);
  }
  if (changed) {
    notify_selection(C);
  }
  return changed;
}

bool select_all_columns(bContext *C, int action)
{
  const Vector<Column> columns = shown_columns(C);
  if (action == SEL_TOGGLE) {
    action = SEL_SELECT;
    for (const Column &column : columns) {
      if (!column_selected_frames(*column.ob, column.bone).is_empty()) {
        action = SEL_DESELECT;
      }
    }
  }
  bool changed = false;
  if (action == SEL_DESELECT) {
    changed = deselect_shown(C);
  }
  else {
    for (const Column &column : columns) {
      std::string reason;
      if (!column_editable(*column.ob, column.bone, reason)) {
        continue;
      }
      const Set<int> selected = column_selected_frames(*column.ob, column.bone);
      for (const int frame :
           frames_of(column_curves(*column.ob, column.bone), key_time(*column.ob)))
      {
        changed |= column_select_set(
            *column.ob, column.bone, {frame}, action == SEL_SELECT || !selected.contains(frame));
      }
    }
  }
  if (changed) {
    notify_selection(C);
  }
  return changed;
}

bool select_columns(bContext *C, const Vector<KeyRef> &refs, const int select_op)
{
  bool changed = false;
  if (select_op == SEL_OP_SET) {
    changed = deselect_shown(C);
  }
  for (const KeyRef &ref : refs) {
    if (Object *ob = object_by_name(CTX_data_main(C), ref.object)) {
      changed |= column_select_set(*ob, ref.bone, {ref.frame}, select_op != SEL_OP_SUB);
    }
  }
  if (changed) {
    notify_selection(C);
  }
  return changed;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Insert, delete, handle type
 * \{ */

namespace {

/** The key before the gap between two keys that \a x (a frame on the curve) is in, -1 before the
 * first and after the last key. */
int find_segment(const FCurve &fcu, const float x)
{
  for (int i = 0; i + 1 < int(fcu.totvert); i++) {
    if (fcu.bezt[i].vec[1][0] < x && x < fcu.bezt[i + 1].vec[1][0]) {
      return i;
    }
  }
  return -1;
}

/** False with the reason when no key can be added at \a frame without another motion. */
bool can_insert_key(const FCurve &fcu, const KeyTime &time, const int frame, std::string &r_reason)
{
  if (!fcu.bezt || fcu.totvert == 0 || find_key(fcu, time, frame) >= 0) {
    return true;
  }
  const int segment = find_segment(fcu, time.to_action(float(frame)));
  if (segment >= 0) {
    if (!ELEM(fcu.bezt[segment].ipo, BEZT_IPO_CONST, BEZT_IPO_LIN, BEZT_IPO_BEZ)) {
      r_reason = RPT_("A segment with easing can't take a key without changing its shape");
      return false;
    }
    return true;
  }
  /* A key outside the keys of a repeated curve makes the cycle longer. */
  for (const FModifier &fcm : fcu.modifiers) {
    if (fcm.type == FMODIFIER_TYPE_CYCLES &&
        !(fcm.flag & (FMODIFIER_FLAG_MUTED | FMODIFIER_FLAG_DISABLED)))
    {
      r_reason = RPT_("A curve is baked or changed by modifiers");
      return false;
    }
  }
  return true;
}

/**
 * An edit gives a transform channel without keys a curve with one value on every key
 * (#prepare_keys). The motion has to stay as it is, with NLA strips the value is not simply the
 * one of the pose. False with the reason when there is no such value.
 *
 * #model_build does not notice: at the current frame the value read from the bone or object is
 * the strip's own, so the point comes out right.
 *
 * \param values: the pose values at \a frame.
 */
bool channel_fill(NlaValues &nla,
                  Object &ob,
                  const std::string &bone,
                  const PointMode mode,
                  const int index,
                  const Channels &values,
                  const Span<FCurve *> curves,
                  const Span<int> key_frames,
                  const int frame,
                  float &r_value,
                  std::string &r_reason)
{
  const char *property = mode == PointMode::Loc ? "location" : rotation_property(values.rotmode);
  const int size = mode == PointMode::Loc ? 3 : rotation_size(values.rotmode);
  const std::string path = property_path(bone, property);
  if (nla_below_has_channel(ob, path, index)) {
    /* Keys that replace the strips below would freeze their motion between the keys. Keys that
     * add to them can add nothing. */
    if (!nla_additive(ob)) {
      r_reason = TIP_("An NLA strip below animates a channel that has no keys here");
      return false;
    }
    r_value = neutral_value(nla_blend_mode(ob), property, index);
    return true;
  }
  r_value = channel_value(values, mode, index);
  /* Once one Action or strip has a curve for the channel, the NLA evaluation sets it to its
   * default on the frames where nothing plays it. The value it has now would be lost there. */
  if (nla_has_stack(ob) && !nla_keys_play_everywhere(ob) &&
      std::abs(r_value - neutral_value(NLASTRIP_MODE_COMBINE, property, index)) > 1e-5f)
  {
    r_reason = TIP_("The NLA stack changes over time, key this channel first");
    return false;
  }
  if (!nla.mixes()) {
    return true;
  }
  if (quaternion_combined(ob, property, keyed_channels(curves, bone, property))) {
    r_value = neutral_value(NLASTRIP_MODE_COMBINE, property, index);
    return true;
  }
  Channels pose = values;
  Vector<int> frames = key_frames;
  frames.append_non_duplicates(frame);
  for (const int i : frames.index_range()) {
    Vector<float, 4> keys;
    for (const int k : IndexRange(size)) {
      keys.append(channel_ref(pose, property, k));
    }
    if (!nla.to_action(float(frames[i]), path.c_str(), keys)) {
      r_reason = TIP_("The NLA stack hides these keys at this frame");
      return false;
    }
    if (i == 0) {
      r_value = keys[index];
    }
    else if (std::abs(keys[index] - r_value) > 1e-4f) {
      r_reason = TIP_("The NLA stack changes over time, key this channel first");
      return false;
    }
  }
  return true;
}

/** False with the reason when the curves a move needs can't be created (#channel_fill). */
bool can_create_channels(Object &ob,
                         const std::string &bone,
                         const PointMode mode,
                         const Channels &values,
                         const int frame,
                         std::string &r_reason)
{
  if (!nla_has_stack(ob)) {
    return true;
  }
  NlaValues nla(ob);
  const Vector<FCurve *> curves = column_curves(ob, bone);
  const Vector<int> key_frames = frames_of(curves, key_time(ob));
  const std::array<bool, 4> keyed = keyed_channels(
      curves, bone, mode == PointMode::Loc ? "location" : rotation_property(values.rotmode));
  for (const int index : IndexRange(mode == PointMode::Loc ? 3 : rotation_size(values.rotmode))) {
    float value;
    if (!keyed[index] &&
        !channel_fill(
            nla, ob, bone, mode, index, values, curves, key_frames, frame, value, r_reason))
    {
      return false;
    }
  }
  return true;
}

/** A key on the curve at \a frame that leaves its shape as it is. */
bool insert_key_on_curve(FCurve &fcu, const KeyTime &time, const int frame, std::string &r_reason)
{
  if (find_key(fcu, time, frame) >= 0) {
    return false;
  }
  if (BKE_fcurve_is_protected(fcu) || fcu.fpt || !BKE_fcurve_are_keyframes_usable(fcu) ||
      !can_insert_key(fcu, time, frame, r_reason))
  {
    return false;
  }
  const float x = time.to_action(float(frame));
  const int segment = find_segment(fcu, x);
  /* Before the first or after the last key: that key gets a neighbour. */
  const bool outside = segment < 0 && fcu.totvert > 0;
  const bool after = outside && x > fcu.bezt[0].vec[1][0];
  const float value = evaluate_fcurve_only_curve(&fcu, x);
  const Vector<BezTriple> old(Span<BezTriple>(fcu.bezt, fcu.totvert));
  BezTriple prev = {}, next = {};
  float left[2] = {0.0f, 0.0f}, mid_l[2], mid[2], mid_r[2], right[2];
  bool split = false;
  if (segment >= 0) {
    prev = fcu.bezt[segment];
    next = fcu.bezt[segment + 1];
    if (prev.ipo == BEZT_IPO_BEZ) {
      float v1[2], v2[2], v3[2], v4[2];
      copy_v2_v2(v1, prev.vec[1]);
      copy_v2_v2(v2, prev.vec[2]);
      copy_v2_v2(v3, next.vec[0]);
      copy_v2_v2(v4, next.vec[1]);
      BKE_fcurve_correct_bezpart(v1, v2, v3, v4);
      /* The parameter of the frame: the time of a corrected segment only rises. */
      double lo = 0.0, hi = 1.0;
      for (int i = 0; i < 60; i++) {
        const double t = 0.5 * (lo + hi), s = 1.0 - t;
        const double time = s * s * s * v1[0] + 3.0 * s * s * t * v2[0] + 3.0 * s * t * t * v3[0] +
                            t * t * t * v4[0];
        (time < x ? lo : hi) = t;
      }
      const float t = float(0.5 * (lo + hi));
      /* De Casteljau: the two halves of the curve are the old curve. */
      float a[2], b[2], c[2];
      interp_v2_v2v2(a, v1, v2, t);
      interp_v2_v2v2(b, v2, v3, t);
      interp_v2_v2v2(c, v3, v4, t);
      copy_v2_v2(left, a);
      interp_v2_v2v2(mid_l, a, b, t);
      interp_v2_v2v2(mid_r, b, c, t);
      interp_v2_v2v2(mid, mid_l, mid_r, t);
      copy_v2_v2(right, c);
      split = true;
    }
  }

  const animrig::KeyframeSettings settings = animrig::get_keyframe_settings(true);
  if (animrig::insert_vert_fcurve(&fcu, {x, value}, settings, INSERTKEY_NOFLAGS) !=
      animrig::SingleKeyingResult::SUCCESS)
  {
    return false;
  }
  const int index = find_key(fcu, time, frame);
  if (index < 0) {
    return false;
  }
  /* The insertion recalculates the whole curve, and automatic handles look further than their
   * neighbours: put all old keys back. */
  for (const int i : old.index_range()) {
    fcu.bezt[i < index ? i : i + 1] = old[i];
  }
  if (outside) {
    /* The curve goes on in a straight line there (flat or with linear extrapolation): make the new
     * segment that line, and keep the end key from curving towards its new neighbour. */
    BezTriple &key = fcu.bezt[index];
    BezTriple &old_end = fcu.bezt[after ? index - 1 : index + 1];
    old_end.h1 = old_end.h2 = key.h1 = key.h2 = HD_FREE;
    float third[2];
    sub_v2_v2v2(third, key.vec[1], old_end.vec[1]);
    mul_v2_fl(third, 1.0f / 3.0f);
    /* The handles between the two keys, and the outer handle of the new one on the same line. */
    add_v2_v2v2(old_end.vec[after ? 2 : 0], old_end.vec[1], third);
    sub_v2_v2v2(key.vec[after ? 0 : 2], key.vec[1], third);
    add_v2_v2v2(key.vec[after ? 2 : 0], key.vec[1], third);
    (after ? old_end : key).ipo = BEZT_IPO_BEZ;
    return true;
  }
  if (segment < 0) {
    return true;
  }
  /* Freeze the automatic handles of the neighbours, which would else follow the new key and change
   * the shape. */
  BezTriple &p = fcu.bezt[index - 1];
  BezTriple &key = fcu.bezt[index];
  BezTriple &n = fcu.bezt[index + 1];
  for (BezTriple *bezt : {&p, &n}) {
    for (eBezTriple_Handle *handle : {&bezt->h1, &bezt->h2}) {
      if (ELEM(*handle, HD_AUTO, HD_AUTO_ANIM)) {
        *handle = HD_ALIGN;
      }
      else if (*handle == HD_VECT) {
        *handle = HD_FREE;
      }
    }
  }
  key.ipo = prev.ipo;
  if (split) {
    copy_v2_v2(p.vec[2], left);
    copy_v2_v2(key.vec[0], mid_l);
    copy_v2_v2(key.vec[1], mid);
    key.vec[1][0] = x;
    copy_v2_v2(key.vec[2], mid_r);
    copy_v2_v2(n.vec[0], right);
    key.h1 = key.h2 = HD_ALIGN;
  }
  return true;
}

Vector<KeyRef> selected_refs(bContext *C)
{
  Vector<KeyRef> refs;
  const ShownKeys shown(C);
  for (const Column &column : shown_columns(C)) {
    for (const int frame : shown.selected(*column.ob, column.bone)) {
      refs.append({column.ob->id.name + 2, column.bone, frame});
    }
  }
  return refs;
}

}  // namespace

bool insert_key_column(bContext *C, const KeyRef &ref, ReportList *reports)
{
  Object *ob = object_by_name(CTX_data_main(C), ref.object);
  std::string reason;
  if (!ob || !column_editable(*ob, ref.bone, reason)) {
    BKE_report(reports, RPT_ERROR, reason.empty() ? RPT_("Nothing to edit") : reason.c_str());
    return false;
  }
  const KeyTime time = key_time(*ob);
  if (!time.plays(float(ref.frame))) {
    BKE_report(reports, RPT_ERROR, RPT_("The tweaked strip does not play its keys at this frame"));
    return false;
  }
  if (!nla_action_extrapolates(*ob)) {
    /* A key outside of the keys would make the Action play there, over the strips. */
    const AnimData *adt = BKE_animdata_from_id(&ob->id);
    const float2 range = adt->action->wrap().get_frame_range_of_keys(true);
    const bool after = adt->act_extendmode == NLASTRIP_EXTEND_HOLD_FORWARD;
    if (float(ref.frame) < range.x || (!after && float(ref.frame) > range.y)) {
      BKE_report(
          reports,
          RPT_ERROR,
          RPT_("The Action does not play outside of its keys, set its extrapolation to Hold"));
      return false;
    }
  }
  Vector<FCurve *> added;
  for (FCurve *fcu : column_curves(*ob, ref.bone)) {
    if (insert_key_on_curve(*fcu, time, ref.frame, reason)) {
      added.append(fcu);
    }
  }
  if (added.is_empty()) {
    BKE_report(reports,
               RPT_ERROR,
               reason.empty() ? RPT_("There is a key at this frame already") : reason.c_str());
    return false;
  }
  deselect_shown(C);
  column_select_set(*ob, ref.bone, {ref.frame}, true);
  tag_keys(C, *ob, float(ref.frame), float(ref.frame));
  notify_selection(C);
  return true;
}

bool delete_key_columns(bContext *C, const KeyRef *ref, ReportList *reports)
{
  const Vector<KeyRef> refs = ref ? Vector<KeyRef>{*ref} : selected_refs(C);
  bool changed = false;
  Main *bmain = CTX_data_main(C);
  std::string refused;
  for (const KeyRef &key : refs) {
    Object *ob = object_by_name(bmain, key.object);
    std::string reason;
    if (!ob || !column_editable(*ob, key.bone, reason)) {
      refused = reason;
      continue;
    }
    animrig::slot_handle_t slot;
    animrig::Action *action = object_action(*ob, slot);
    bool deleted = false;
    const KeyTime time = key_time(*ob);
    for (FCurve *fcu : column_curves(*ob, key.bone)) {
      const int at = find_key(*fcu, time, key.frame);
      if (at >= 0 && animrig::fcurve_delete_keyframe_at_time(fcu, fcu->bezt[at].vec[1][0])) {
        deleted = true;
        if (BKE_fcurve_is_empty(fcu)) {
          animrig::action_fcurve_remove(*action, *fcu);
        }
      }
    }
    if (deleted) {
      changed = true;
      tag_keys(C, *ob, -FLT_MAX, FLT_MAX);
      DEG_id_tag_update_ex(bmain, &action->id, ID_RECALC_ANIMATION);
    }
  }
  if (!changed) {
    BKE_report(reports, RPT_ERROR, refused.empty() ? RPT_("No key is selected") : refused.c_str());
  }
  return changed;
}

bool set_handle_type_selected(bContext *C, const int handle_type, ReportList *reports)
{
  bool changed = false;
  for (const KeyRef &ref : selected_refs(C)) {
    Object *ob = object_by_name(CTX_data_main(C), ref.object);
    std::string reason;
    if (!ob || !column_editable(*ob, ref.bone, reason)) {
      continue;
    }
    const KeyTime time = key_time(*ob);
    for (FCurve *fcu : column_curves(*ob, ref.bone)) {
      const int i = find_key(*fcu, time, ref.frame);
      if (i < 0 || BKE_fcurve_is_protected(*fcu)) {
        continue;
      }
      fcu->bezt[i].h1 = fcu->bezt[i].h2 = eBezTriple_Handle(handle_type);
      BKE_fcurve_handles_recalc(*fcu);
      changed = true;
    }
    tag_keys(C, *ob, -FLT_MAX, FLT_MAX);
  }
  if (!changed) {
    BKE_report(reports, RPT_ERROR, RPT_("No key is selected"));
  }
  return changed;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Edit session
 * \{ */

namespace {

/** Which curve: the slot too, several objects can share one action and have the same paths. */
struct CurveId {
  uint32_t action_uid = 0;
  animrig::slot_handle_t slot = 0;
  std::string path;
  int index = 0;
};

/**
 * A channel that had no keys before the edit, and the value it had. The edit gives the channel a
 * curve, the animation system then writes that curve into the bone or object. Removing the curve
 * does not take the value back: nothing drives the channel any more, so it would keep the dragged
 * value, and every further cancel would add to it.
 */
struct UnkeyedValue {
  uint32_t object_uid = 0;
  std::string bone, property;
  int index = 0;
  float value = 0.0f;
};

/** One curve of the shown characters. */
struct CurveState {
  CurveId id;
  /** Before the edit, what a cancel restores. */
  Vector<BezTriple> orig;
  int orig_active = 0;
  /** With the selection of the edit and everything missing created: every update starts here. */
  Vector<BezTriple> start;
  int start_active = 0;
  /** Made by this edit, a cancel removes it. */
  bool created = false;
  /** Set when the curve had no keys (or did not exist): the values a cancel writes back. Several
   * objects when they share the Action slot, the new curve moves all of them. */
  Vector<UnkeyedValue> unkeyed;
};

/** One key that is moved. */
struct Target {
  uint32_t object_uid = 0;
  std::string object, bone;
  int frame = 0;
  PointMode mode = PointMode::Loc;
  eRotationModes rotmode = ROT_MODE_QUAT;
  bool pressed = false;
  /** The pressed point follows a parent that is moved too, its own keys stay. */
  bool follows = false;
  mc::PosePtr pose;
  Vector<std::string> bone_names;
  Model model;
  /** The pose values at the frame, and the values of the curves there. They differ over NLA
   * strips. */
  Channels values;
  Channels curve_values;
};

/* One key of a path for the smooth brush. */
struct SmoothKey {
  int frame = 0;
  /** World position before the stroke, and where the brush has brought it. */
  float3 start = float3(0.0f);
  float3 pos = float3(0.0f);
  /** False: the pose of the frame was not cached, the key stays. */
  bool have = false;
  /** The path shows the frame. The cache keeps more frames than the path shows (Max Frames, Around
   * Frame): a key out of sight only counts as a neighbour, the brush never changes it. */
  bool shown = false;
  /** From before the stroke, for the model. */
  mc::PosePtr pose;
  Channels values;
  /** Index into the targets once the key is edited, -1 before. */
  int target = -1;
  /** Never edited: refused, or the key of a shared curve that another path edits. */
  bool skip = false;
};

/** One shown path for the smooth brush. */
struct SmoothColumn {
  uint32_t object_uid = 0;
  std::string object, bone;
  PointMode mode = PointMode::Loc;
  bool editable = false;
  std::string reason;
  Vector<std::string> bone_names;
  /** All keys of the column, in time order, also those outside the path range. */
  Vector<SmoothKey> keys;
};

}  // namespace

class EditSession {
 public:
  EditKind kind = EditKind::Move;
  int side = 0;
  /** The first is the pressed one. */
  Vector<Target> targets;
  Vector<CurveState> curves;
  bool prepared = false;
  bool changed = false;
  bool limit = false;
  /** Selected keys that can't be edited, for the status bar. */
  int skipped = 0;
  /** Slip: the allowed range and what is applied. */
  int delta_min = 0, delta_max = 0, delta = 0;
  /** Slide: neighbouring keys and the cached points from #arc_start on. Spacing: the segment. */
  int frame_prev = 0, frame_next = 0;
  int arc_start = 0;
  Vector<float3> arc;
  float error = 0.0f;
  std::string note;
  EditFeedback feedback;
  /* Smooth brush. */
  Vector<SmoothColumn> smooth;
  /** Keys moved by dabs that are not written yet. */
  bool smooth_dirty = false;
  /** Something editable was under the brush, and why something else was not. */
  bool smooth_touched = false;
  std::string smooth_reason;
  /** The NLA contexts live as long as the edit (the drag, the brush stroke or one execution). */
  NlaDragCache nla_cache;
};

void EditSessionDeleter::operator()(EditSession *session) const
{
  MEM_delete(session);
}

namespace {

const EditFeedback *active_feedback = nullptr;

FCurve *curve_find(Main *bmain, const CurveId &id, animrig::Action **r_action = nullptr)
{
  bAction *dna_action = id_cast<bAction *>(
      BKE_libblock_find_session_uid(bmain, ID_AC, id.action_uid));
  if (!dna_action) {
    return nullptr;
  }
  animrig::Action &action = dna_action->wrap();
  if (r_action) {
    *r_action = &action;
  }
  for (FCurve *fcu : animrig::fcurves_for_action_slot(action, id.slot)) {
    if (fcu->array_index == id.index && fcu->rna_path_ptr && id.path == fcu->rna_path_ptr) {
      return fcu;
    }
  }
  return nullptr;
}

Vector<BezTriple> keys_of(const FCurve &fcu)
{
  return Vector<BezTriple>(Span<BezTriple>(fcu.bezt, fcu.bezt ? fcu.totvert : 0));
}

void keys_put(FCurve &fcu, const Span<BezTriple> keys, const int active)
{
  if (int(fcu.totvert) != keys.size()) {
    MEM_delete(fcu.bezt);
    fcu.bezt = MEM_new_array_uninitialized<BezTriple>(keys.size(), __func__);
    fcu.totvert = keys.size();
  }
  if (!keys.is_empty()) {
    std::memcpy(fcu.bezt, keys.data(), sizeof(BezTriple) * keys.size());
  }
  fcu.active_keyframe_index = active;
}

Object *target_object(Main *bmain, const Target &target)
{
  return id_cast<Object *>(BKE_libblock_find_session_uid(bmain, ID_OB, target.object_uid));
}

/** The curves of the shown characters as they are now. */
Vector<CurveState> snapshot_curves(bContext *C, const Object &pressed)
{
  Vector<CurveState> result;
  Set<const FCurve *> done;
  Vector<const Object *> objects = {&pressed};
  for (const Column &column : shown_columns(C)) {
    objects.append_non_duplicates(column.ob);
  }
  for (const Object *ob : objects) {
    animrig::slot_handle_t slot;
    animrig::Action *action = object_action(*ob, slot);
    if (!action || !ID_IS_EDITABLE(&action->id)) {
      continue;
    }
    for (FCurve *fcu : animrig::fcurves_for_action_slot(*action, slot)) {
      if (!fcu->rna_path_ptr || !done.add(fcu)) {
        continue;
      }
      CurveState state;
      state.id = {action->id.session_uid, slot, fcu->rna_path_ptr, fcu->array_index};
      state.orig = keys_of(*fcu);
      state.orig_active = fcu->active_keyframe_index;
      result.append(std::move(state));
    }
  }
  return result;
}

void store_start(Main *bmain, EditSession &session)
{
  for (CurveState &state : session.curves) {
    if (const FCurve *fcu = curve_find(bmain, state.id)) {
      state.start = keys_of(*fcu);
      state.start_active = fcu->active_keyframe_index;
    }
  }
}

void restore_start(Main *bmain, const EditSession &session)
{
  for (const CurveState &state : session.curves) {
    if (FCurve *fcu = curve_find(bmain, state.id)) {
      if (int(fcu->totvert) != state.start.size() ||
          std::memcmp(fcu->bezt, state.start.data(), sizeof(BezTriple) * state.start.size()) != 0)
      {
        keys_put(*fcu, state.start, state.start_active);
      }
    }
  }
}

/** \param ob: the owner of the curve. Other objects have curves with the same path. */
const Vector<BezTriple> *start_keys(const EditSession &session,
                                    const Object &ob,
                                    const FCurve &fcu)
{
  animrig::slot_handle_t slot;
  const animrig::Action *action = object_action(ob, slot);
  for (const CurveState &state : session.curves) {
    if (action && state.id.action_uid == action->id.session_uid && state.id.slot == slot &&
        state.id.index == fcu.array_index && state.id.path == fcu.rna_path_ptr)
    {
      return &state.start;
    }
  }
  return nullptr;
}

/** The note where the strips leave no key value for the pose at a frame. */
const char *no_way_back_reason(const Object &ob)
{
  return nla_blend_mode(ob) == NLASTRIP_MODE_MULTIPLY ?
             TIP_("A Multiply strip over zero leaves no key value for a new pose") :
             TIP_("The NLA stack hides these keys at this frame");
}

/**
 * The space a parented object moves in is taken from its matrix, rotation and scale at the frame
 * (#model_build), and nothing there can check it. A channel that only a strip animates was read at
 * the current frame: with it the object would go off the mouse. False with the reason then.
 */
bool parented_space_known(const Object &ob,
                          const std::string &bone,
                          const Span<FCurve *> curves,
                          const eRotationModes rotmode,
                          std::string &r_reason)
{
  if (!bone.empty() || !ob.parent || !nla_has_stack(ob)) {
    return true;
  }
  for (const char *property : {rotation_property(rotmode), "scale"}) {
    const std::array<bool, 4> keyed = keyed_channels(curves, bone, property);
    const int size = StringRef(property) == "scale" ? 3 : rotation_size(rotmode);
    for (const int i : IndexRange(size)) {
      if (keyed[i]) {
        continue;
      }
      if (!nla_additive(ob) && nla_below_has_channel(ob, property, i)) {
        r_reason = TIP_("An NLA strip below animates a channel that has no keys here");
        return false;
      }
      if (nla_above_has_channel(ob, property, i)) {
        r_reason = TIP_("An NLA strip above animates a channel that has no keys here");
        return false;
      }
    }
  }
  return true;
}

/**
 * With the values solved back through the stack, a model that does not give the pose of the frame
 * says nothing about a constraint or driver, those are refused before (#column_editable). The
 * stack gave no usable way back: a quaternion with partial influence is one such case. Name the
 * stack.
 */
void blame_the_stack(const NlaValues &nla, std::string &r_reason)
{
  if (nla.mixes() && r_reason == TIP_("Moved by a constraint or driver")) {
    r_reason = TIP_("The NLA stack hides these keys at this frame");
  }
}

bool build_target(bContext *C, Target &target, std::string &r_error)
{
  Object *ob = target_object(CTX_data_main(C), target);
  if (!ob || !column_editable(*ob, target.bone, r_error)) {
    return false;
  }
  /* A repeat or hold of the tweaked strip: whatever the checks below would find at such a frame,
   * this is why. */
  if (!key_time(*ob).plays(float(target.frame))) {
    r_error = TIP_("The tweaked strip does not play its keys at this frame");
    return false;
  }
  target.mode = column_point_mode(*ob, target.bone);
  target.rotmode = column_rotmode(*ob, target.bone);
  const mc::Handle cache = cache_of(C, *ob);
  target.pose = pose_at(cache, target.frame);
  if (!target.pose) {
    r_error = TIP_("This rig can't be cached, its points can't be edited");
    return false;
  }
  target.bone_names = mc::bone_names(cache);
  const Vector<FCurve *> curves = column_curves(*ob, target.bone);
  target.curve_values = channels_at(*ob, target.bone, curves, float(target.frame));
  target.values = target.curve_values;
  if (!parented_space_known(*ob, target.bone, curves, target.rotmode, r_error)) {
    return false;
  }
  NlaValues nla(*ob);
  if (!channels_to_final(
          nla, *ob, target.bone, curves, target.mode, float(target.frame), target.values))
  {
    r_error = no_way_back_reason(*ob);
    return false;
  }
  if (model_build(*ob,
                  target.bone,
                  target.mode,
                  *target.pose,
                  target.bone_names,
                  target.values,
                  target.model,
                  r_error))
  {
    return true;
  }
  blame_the_stack(nla, r_error);
  /* A channel without keys was read at the current frame, say so when a strip moves it. */
  const char *property = target.mode == PointMode::Loc ? "location" :
                                                         rotation_property(target.rotmode);
  const std::array<bool, 4> keyed = keyed_channels(curves, target.bone, property);
  for (const int i : IndexRange(target.mode == PointMode::Loc ? 3 : rotation_size(target.rotmode)))
  {
    if (!keyed[i] && nla_below_has_channel(*ob, property_path(target.bone, property), i)) {
      r_error = TIP_("An NLA strip below animates a channel that has no keys here");
    }
    /* The value of such a channel at another frame is unknown, the model can't be checked. */
    else if (!keyed[i] && nla_above_has_channel(*ob, property_path(target.bone, property), i)) {
      r_error = TIP_("An NLA strip above animates a channel that has no keys here");
    }
  }
  return false;
}

/** Both read the same curves: two objects can share an Action slot. */
bool same_curves(const Object &a, const Object &b)
{
  animrig::slot_handle_t slot_a, slot_b;
  const animrig::Action *action_a = object_action(a, slot_a);
  const animrig::Action *action_b = object_action(b, slot_b);
  return action_a && action_a == action_b && slot_a == slot_b;
}

/** True when the bone or object has the other one above it. */
bool is_below(const Object &ob,
              const std::string &bone,
              const Object &ancestor_ob,
              const std::string &ancestor)
{
  if (bone.empty()) {
    for (const Object *parent = ob.parent; parent; parent = parent->parent) {
      if (parent == &ancestor_ob) {
        return true;
      }
    }
    return false;
  }
  if (&ob != &ancestor_ob) {
    return false;
  }
  const bPoseChannel *pchan = BKE_pose_channel_find_name(ob.pose, bone.c_str());
  for (pchan = pchan ? pchan->parent : nullptr; pchan; pchan = pchan->parent) {
    if (ancestor == pchan->name) {
      return true;
    }
  }
  return false;
}

int driving_index_count(const Target &target)
{
  return target.mode == PointMode::Loc ? 3 : rotation_size(target.rotmode);
}

/**
 * False with the reason when the NLA stack leaves no key value for another pose than the current
 * one, Multiply over zero for example. An edit that writes poses asks before it writes anything,
 * else it would end up half applied.
 */
bool can_write_pose(Object &ob, const Target &target, std::string &r_reason)
{
  NlaValues nla(ob);
  if (!nla.mixes()) {
    return true;
  }
  /* A pose a little off the one there is: every channel that moves the point has to take it. */
  constexpr float probe = 0.1f;
  Channels moved = target.values;
  for (const int i : IndexRange(driving_index_count(target))) {
    if (target.mode == PointMode::Loc) {
      moved.loc[i] += probe;
    }
    else if (target.rotmode == ROT_MODE_QUAT) {
      moved.quat[i] += probe;
    }
    else if (target.rotmode == ROT_MODE_AXISANGLE) {
      (i == 0 ? moved.angle : moved.axis[i - 1]) += probe;
    }
    else {
      moved.eul[i] += probe;
    }
  }
  if (!channels_to_keys(nla,
                        ob,
                        target.bone,
                        target.mode,
                        float(target.frame),
                        target.values,
                        target.curve_values,
                        moved))
  {
    r_reason = no_way_back_reason(ob);
    return false;
  }
  if (nla_blend_mode(ob) == NLASTRIP_MODE_MULTIPLY) {
    /* Next to zero there is a key value, but a huge one: the point would land under the mouse and
     * the motion on both sides, where the strips below are not zero, would fly away. Refuse when
     * the keys have to change more than ten times as much as the pose. Compare with the keys for
     * the unchanged pose, not the curves: a channel without keys has no value of its own there. */
    Channels same = target.values;
    if (!channels_to_keys(nla,
                          ob,
                          target.bone,
                          target.mode,
                          float(target.frame),
                          target.values,
                          target.curve_values,
                          same))
    {
      r_reason = no_way_back_reason(ob);
      return false;
    }
    for (const int i : IndexRange(driving_index_count(target))) {
      const float change = channel_value(moved, target.mode, i) -
                           channel_value(same, target.mode, i);
      /* A little room for rounding, exactly ten times is still allowed. */
      if (std::abs(change) > 10.0f * probe * 1.001f) {
        r_reason = TIP_(
            "The Multiply strip would need much larger key changes than the pose change");
        return false;
      }
    }
  }
  return true;
}

/** The stored value of one transform channel of the bone or object, null when there is none. */
float *channel_pointer(Object &ob,
                       const std::string &bone,
                       const StringRef property,
                       const int index)
{
  bPoseChannel *pchan = nullptr;
  if (!bone.empty()) {
    pchan = ob.pose ? BKE_pose_channel_find_name(ob.pose, bone.c_str()) : nullptr;
    if (!pchan) {
      return nullptr;
    }
  }
  if (property == "location") {
    return &(pchan ? pchan->loc : ob.loc)[index];
  }
  if (property == "rotation_quaternion") {
    return &(pchan ? pchan->quat : ob.quat)[index];
  }
  if (property == "rotation_euler") {
    return &(pchan ? pchan->eul : ob.rot)[index];
  }
  if (property == "rotation_axis_angle") {
    /* The angle first, then the axis. */
    if (index == 0) {
      return pchan ? &pchan->rotAngle : &ob.rotAngle;
    }
    return &(pchan ? pchan->rotAxis : ob.rotAxis)[index - 1];
  }
  return nullptr;
}

/** The values of a channel without keys, before its curve gets any: see #UnkeyedValue. */
Vector<UnkeyedValue> unkeyed_values(Main &bmain,
                                    animrig::Action &action,
                                    const animrig::slot_handle_t slot_handle,
                                    const std::string &bone,
                                    const char *property,
                                    const int index)
{
  Vector<UnkeyedValue> result;
  const animrig::Slot *slot = action.slot_for_handle(slot_handle);
  if (!slot) {
    return result;
  }
  for (ID *user : slot->users(bmain)) {
    if (GS(user->name) != ID_OB) {
      continue;
    }
    Object &ob = *id_cast<Object *>(user);
    if (const float *value = channel_pointer(ob, bone, property, index)) {
      result.append({ob.id.session_uid, bone, property, index, *value});
    }
  }
  return result;
}

/** The Actions of the targets get new keys, the NLA contexts that read them can't be kept. */
void cache_edited_actions(Main &bmain, EditSession &session)
{
  for (const Target &target : session.targets) {
    Object *ob = target_object(&bmain, target);
    animrig::slot_handle_t slot;
    if (const animrig::Action *action = ob ? object_action(*ob, slot) : nullptr) {
      session.nla_cache.edits(action);
    }
  }
}

/** Write back the channels that had no keys, after their curves are removed again. */
void restore_unkeyed(bContext *C, const EditSession &session)
{
  Main *bmain = CTX_data_main(C);
  Set<Object *> objects;
  for (const CurveState &state : session.curves) {
    for (const UnkeyedValue &item : state.unkeyed) {
      Object *ob = id_cast<Object *>(BKE_libblock_find_session_uid(bmain, ID_OB, item.object_uid));
      float *value = ob ? channel_pointer(*ob, item.bone, item.property, item.index) : nullptr;
      if (value) {
        *value = item.value;
        objects.add(ob);
      }
    }
  }
  for (Object *ob : objects) {
    /* The evaluated copy holds the dragged value too and no curve overwrites it: copy again. The
     * animation tag then sets the keyed channels for the current frame on top. */
    DEG_id_tag_update_ex(bmain,
                         &ob->id,
                         ID_RECALC_SYNC_TO_EVAL | ID_RECALC_ANIMATION |
                             (ob->pose ? ID_RECALC_GEOMETRY : ID_RECALC_TRANSFORM));
    WM_event_add_notifier(C, NC_OBJECT | ND_TRANSFORM, ob);
  }
}

/** Create the driving curves and keys a value edit needs, without changing the motion. The curves
 * have to be in their start state. \a select: select the keys, as a drag does; the brush leaves
 * the selection alone. */
void prepare_keys(bContext *C, EditSession &session, const int first = 0, const bool select = true)
{
  Main *bmain = CTX_data_main(C);
  for (const Target &target : session.targets.as_span().drop_front(first)) {
    Object *ob = target_object(bmain, target);
    animrig::slot_handle_t slot;
    animrig::Action *action = ob ? object_action(*ob, slot) : nullptr;
    if (!action || target.follows) {
      continue;
    }
    const char *prop = target.mode == PointMode::Loc ? "location" :
                                                       rotation_property(target.rotmode);
    const std::string prefix = bone_prefix(target.bone);
    const std::string path = prefix.empty() ? std::string(prop) : prefix + "." + prop;
    const KeyTime time = key_time(*ob);
    const Vector<FCurve *> old_curves = column_curves(*ob, target.bone);
    const Vector<int> key_frames = frames_of(old_curves, time);
    const Set<int> selected = column_selected_frames(*ob, target.bone);
    /* The values of the new curves, all read before the first one exists. */
    NlaValues nla(*ob);
    std::array<float, 4> fill = {0.0f, 0.0f, 0.0f, 0.0f};
    for (const int index : IndexRange(driving_index_count(target))) {
      std::string reason;
      /* #can_create_channels has said yes. */
      channel_fill(nla,
                   *ob,
                   target.bone,
                   target.mode,
                   index,
                   target.values,
                   old_curves,
                   key_frames,
                   target.frame,
                   fill[index],
                   reason);
    }
    for (const int index : IndexRange(driving_index_count(target))) {
      FCurve *fcu = nullptr;
      for (FCurve *other : column_curves(*ob, target.bone)) {
        if (other->array_index == index && curve_property(*other, target.bone) == prop) {
          fcu = other;
        }
      }
      std::string reason;
      /* A curve without any key drives nothing either, it is filled like a missing one. */
      if (!fcu || BKE_fcurve_is_empty(fcu)) {
        /* Read before the curve exists. Nothing has written this channel yet. */
        Vector<UnkeyedValue> unkeyed = unkeyed_values(
            *bmain, *action, slot, target.bone, prop, index);
        const bool created = fcu == nullptr;
        const std::string group = target.bone.empty() ? "Object Transforms" : target.bone;
        fcu = &animrig::action_fcurve_ensure(
            bmain, *action, ob->id, {path.c_str(), index, PROP_FLOAT, PROP_NONE, group.c_str()});
        const animrig::KeyframeSettings settings = animrig::get_keyframe_settings(true);
        for (const int frame : key_frames) {
          animrig::insert_vert_fcurve(
              fcu, {time.to_action(float(frame)), fill[index]}, settings, INSERTKEY_NOFLAGS);
        }
        /* New keys come selected, the curve has to show the selection of its column. */
        for (BezTriple &bezt : MutableSpan(fcu->bezt, fcu->totvert)) {
          key_select_set(bezt, selected.contains(int(std::lround(time.to_scene(bezt.vec[1][0])))));
        }
        if (created) {
          CurveState state;
          state.id = {action->id.session_uid, slot, path, index};
          state.created = true;
          state.unkeyed = std::move(unkeyed);
          session.curves.append(std::move(state));
        }
        else {
          /* The curve was there, so the snapshot of the edit has it already. */
          for (CurveState &state : session.curves) {
            if (curve_find(bmain, state.id) == fcu && state.unkeyed.is_empty()) {
              state.unkeyed = std::move(unkeyed);
              break;
            }
          }
        }
      }
      const bool added = insert_key_on_curve(*fcu, time, target.frame, reason);
      if (const int i = find_key(*fcu, time, target.frame); i >= 0) {
        if (select) {
          key_select_set(fcu->bezt[i], true);
        }
        else if (added) {
          key_select_set(fcu->bezt[i], selected.contains(target.frame));
        }
      }
    }
  }
  store_start(bmain, session);
  session.prepared = true;
}

/** The curves the edit of this target writes, with the key index at its frame. */
Vector<std::pair<FCurve *, int>> driving_keys(const Span<FCurve *> curves,
                                              const KeyTime &time,
                                              const Target &target)
{
  Vector<std::pair<FCurve *, int>> result;
  for (FCurve *fcu : curves) {
    if (curve_is_driving(*fcu, target.bone, target.mode, target.rotmode) &&
        fcu->array_index < driving_index_count(target))
    {
      const int i = find_key(*fcu, time, target.frame);
      if (i >= 0) {
        result.append({fcu, i});
      }
    }
  }
  return result;
}

Vector<std::pair<FCurve *, int>> driving_keys(Object &ob, const Target &target)
{
  return driving_keys(column_curves(ob, target.bone), key_time(ob), target);
}

/** A curve with the keys an update moved: key index to value change. */
struct MovedKeys {
  const Object *ob = nullptr;
  Map<int, float> deltas;
  /** Keys that got new automatic handles (the smooth brush): their handles are not put back. */
  Set<int> automatic;
};

/** Recalculate automatic handles after a value edit. Key times never change, and handles that are
 * set by hand keep their shape: they only move with their key. Once per curve, after all of its
 * keys are written: the keys that did not move are put back from the start. */
void recalc_after_value(const EditSession &session, FCurve &fcu, const MovedKeys &moved)
{
  const Vector<BezTriple> *start = start_keys(session, *moved.ob, fcu);
  BKE_fcurve_handles_recalc(fcu);
  if (!start || start->size() != int(fcu.totvert)) {
    return;
  }
  for (const int i : IndexRange(fcu.totvert)) {
    BezTriple &bezt = fcu.bezt[i];
    const BezTriple &old = (*start)[i];
    if (moved.automatic.contains(i)) {
      bezt.vec[1][0] = old.vec[1][0];
    }
    else if (ELEM(old.h1, HD_FREE, HD_ALIGN) && ELEM(old.h2, HD_FREE, HD_ALIGN)) {
      for (const int j : IndexRange(3)) {
        bezt.vec[j][0] = old.vec[j][0];
        bezt.vec[j][1] = old.vec[j][1] + moved.deltas.lookup_default(i, 0.0f);
      }
    }
    else {
      for (const int j : IndexRange(3)) {
        bezt.vec[j][0] = old.vec[j][0];
      }
    }
  }
}

void write_key_values(EditSession &session,
                      Object &ob,
                      const Target &target,
                      const Channels &c,
                      const Span<std::pair<FCurve *, int>> keys,
                      NlaValues &nla,
                      Map<FCurve *, MovedKeys> &r_moved)
{
  Channels written = c;
  /* The start of the edit could be solved here, a pose out of reach leaves the key as it was. */
  if (!channels_to_keys(nla,
                        ob,
                        target.bone,
                        target.mode,
                        float(target.frame),
                        target.values,
                        target.curve_values,
                        written))
  {
    session.limit = true;
    return;
  }
  for (const auto &[fcu, i] : keys) {
    const float value = channel_value(written, target.mode, fcu->array_index);
    const float delta = value - fcu->bezt[i].vec[1][1];
    BKE_fcurve_keyframe_move_value_with_handles(&fcu->bezt[i], value);
    MovedKeys &moved = r_moved.lookup_or_add_default(fcu);
    moved.ob = &ob;
    moved.deltas.add(i, delta);
    session.changed |= std::abs(delta) > 0.0f;
  }
}

void recalc_moved(const EditSession &session, const Map<FCurve *, MovedKeys> &moved)
{
  for (const auto &item : moved.items()) {
    recalc_after_value(session, *item.key, item.value);
  }
}

/**
 * The span of frames whose motion a change of the key at \a frame reaches. The automatic handles
 * of the neighbour keys follow the value, so the motion changes up to two keys out: an object that
 * is not evaluated again there keeps showing the old pose. With Continuous Acceleration (the
 * handle smoothing of a curve) the handles are solved over the whole curve: all frames then.
 */
void reach_span(Object &ob, const std::string &bone, const int frame, float &r_lo, float &r_hi)
{
  r_lo = -FLT_MAX;
  r_hi = FLT_MAX;
  const KeyTime time = key_time(ob);
  const float x = time.to_action(float(frame));
  float lo = FLT_MAX, hi = -FLT_MAX;
  /* Per curve: the channels can be keyed on different frames, two keys out on one of them is
   * further than two keys out in all of them together. */
  for (const FCurve *fcu : column_curves(ob, bone)) {
    if (!fcu->bezt || fcu->totvert == 0) {
      continue;
    }
    if (fcu->auto_smoothing != FCURVE_SMOOTH_NONE) {
      return;
    }
    /* A repeated curve shows the key again in every cycle. */
    for (const FModifier &fcm : fcu->modifiers) {
      if (fcm.type == FMODIFIER_TYPE_CYCLES &&
          !(fcm.flag & (FMODIFIER_FLAG_MUTED | FMODIFIER_FLAG_DISABLED)))
      {
        return;
      }
    }
    const Span<BezTriple> keys(fcu->bezt, fcu->totvert);
    /* The keys are in ascending order. */
    const int i = int(std::lower_bound(keys.begin(),
                                       keys.end(),
                                       x - 1e-3f,
                                       [](const BezTriple &key, const float value) {
                                         return key.vec[1][0] < value;
                                       }) -
                      keys.begin());
    lo = std::min(lo, i >= 2 ? keys[i - 2].vec[1][0] : -FLT_MAX);
    hi = std::max(hi, i + 2 < int(keys.size()) ? keys[i + 2].vec[1][0] : FLT_MAX);
  }
  if (lo == -FLT_MAX && hi == FLT_MAX) {
    return;
  }
  /* A mapped strip is always evaluated again (#tag_keys), its frames need no conversion. */
  r_lo = lo;
  r_hi = hi;
}

void tag_targets(bContext *C, const EditSession &session)
{
  Main *bmain = CTX_data_main(C);
  for (const Target &target : session.targets) {
    if (Object *ob = target_object(bmain, target)) {
      float lo, hi;
      reach_span(*ob, target.bone, target.frame + session.delta, lo, hi);
      tag_keys(C, *ob, lo, hi);
    }
  }
}

/** Catmull-Rom through the cached points of the arc. */
float3 arc_point(const EditSession &session, const float frame)
{
  const int n = int(session.arc.size());
  const float x = std::clamp(frame - float(session.arc_start), 0.0f, float(n - 1));
  const int i = std::min(int(x), std::max(n - 2, 0));
  const float t = x - float(i);
  const float3 p1 = session.arc[i];
  const float3 p2 = session.arc[std::min(i + 1, n - 1)];
  const float3 p0 = session.arc[std::max(i - 1, 0)];
  const float3 p3 = session.arc[std::min(i + 2, n - 1)];
  return 0.5f * ((2.0f * p1) + (p2 - p0) * t + (2.0f * p0 - 5.0f * p1 + 4.0f * p2 - p3) * t * t +
                 (3.0f * p1 - p0 - 3.0f * p2 + p3) * t * t * t);
}

/** The frames between the keys around \a frame whose selection is not part of the edit. */
void neighbour_frames(
    const Vector<int> &keys, const Set<int> &moving, const int frame, int &r_prev, int &r_next)
{
  r_prev = frame;
  r_next = frame;
  for (int i = int(keys.size()) - 1; i >= 0; i--) {
    if (keys[i] < frame && !moving.contains(keys[i])) {
      r_prev = keys[i];
      break;
    }
  }
  for (const int key : keys) {
    if (key > frame && !moving.contains(key)) {
      r_next = key;
      break;
    }
  }
}

/**
 * The frames a slip moves on the column of \a column: those of its targets, collected when the
 * drag started (#ShownKeys). Not the selection of the column: a selected key outside the shown
 * frames stays, and is a neighbour like any key that stays.
 */
Set<int> slip_frames(const EditSession &session, const Target &column)
{
  Set<int> frames;
  for (const Target &target : session.targets) {
    if (target.object_uid == column.object_uid && target.bone == column.bone) {
      frames.add(target.frame);
    }
  }
  return frames;
}

/** The range of frames a slip can move the selected keys by, over all curves at once: a curve
 * that lags behind would pull the channels apart. */
bool slip_range(bContext *C, EditSession &session, std::string &r_error)
{
  Main *bmain = CTX_data_main(C);
  const Scene *scene = CTX_data_scene(C);
  int lo = scene->r.sfra - choice::SLIP_REACH;
  int hi = scene->r.efra + choice::SLIP_REACH;
  session.delta_min = INT_MIN / 2;
  session.delta_max = INT_MAX / 2;
  for (const Target &target : session.targets) {
    Object *ob = target_object(bmain, target);
    if (!ob) {
      continue;
    }
    const Set<int> selected = slip_frames(session, target);
    const KeyTime time = key_time(*ob);
    int first_shown = INT_MIN / 2, last_shown = INT_MAX / 2;
    if (time.mapped && !time.sync) {
      /* A key slipped out of the strip would not play any more. */
      float first, last;
      time.pass(first, last);
      first_shown = int(std::ceil(first - 1e-3f));
      last_shown = int(std::floor(last + 1e-3f));
    }
    else if (time.mapped && time.reversed) {
      /* The strip follows the Action from its first frame, reversed all keys would shift. */
      r_error = TIP_("A reversed strip with Sync Length shifts all keys, switch Sync Length off");
      return false;
    }
    for (const FCurve *fcu : column_curves(*ob, target.bone)) {
      if (BKE_fcurve_is_protected(*fcu) || fcu->fpt) {
        r_error = TIP_("A channel is locked");
        return false;
      }
      auto moving = [&](const int k) {
        int frame;
        return key_frame(time, fcu->bezt[k].vec[1][0], frame) && selected.contains(frame);
      };
      for (const int i : IndexRange(fcu->bezt ? fcu->totvert : 0)) {
        if (!moving(i)) {
          continue;
        }
        const int x = int(std::round(time.to_scene(fcu->bezt[i].vec[1][0])));
        session.delta_min = std::max(session.delta_min, std::max(lo, first_shown) - x);
        session.delta_max = std::min(session.delta_max, std::min(hi, last_shown) - x);
        /* The keys that stay, in scene frames: a reversed strip has them in the other order. */
        for (const int k : {i - 1, i + 1}) {
          if (k < 0 || k >= int(fcu->totvert) || moving(k)) {
            continue;
          }
          const float other = time.to_scene(fcu->bezt[k].vec[1][0]);
          if (other < float(x)) {
            session.delta_min = std::max(session.delta_min,
                                         int(std::floor(other + 1e-3f)) + 1 - x);
          }
          else {
            session.delta_max = std::min(session.delta_max, int(std::ceil(other - 1e-3f)) - 1 - x);
          }
        }
      }
    }
  }
  session.delta_min = std::min(session.delta_min, 0);
  session.delta_max = std::max(session.delta_max, 0);
  return true;
}

/** Move the selected keys of one curve by \a delta frames: times only, the segments to the keys
 * that stay are stretched, which keeps their values at the matching times. \a selected and
 * \a delta are in scene frames. */
void slip_curve(FCurve &fcu, const KeyTime &time, const Set<int> &selected, const int delta)
{
  const Vector<BezTriple> old = keys_of(fcu);
  const int n = int(old.size());
  auto moving = [&](const int i) {
    int frame;
    return key_frame(time, old[i].vec[1][0], frame) && selected.contains(frame);
  };
  const float curve_delta = time.mapped ?
                                float(delta) / (time.reversed ? -time.scale : time.scale) :
                                float(delta);
  for (const int i : IndexRange(n)) {
    if (moving(i)) {
      for (const int j : IndexRange(3)) {
        fcu.bezt[i].vec[j][0] += curve_delta;
      }
    }
  }
  for (const int i : IndexRange(std::max(n - 1, 0))) {
    if (moving(i) == moving(i + 1)) {
      continue;
    }
    /* A segment with one end that moves. Handles longer than the segment are cut by the
     * evaluation, cut them first, or the stretched segment would get another shape. */
    float v1[2], v2[2], v3[2], v4[2];
    copy_v2_v2(v1, old[i].vec[1]);
    copy_v2_v2(v2, old[i].vec[2]);
    copy_v2_v2(v3, old[i + 1].vec[0]);
    copy_v2_v2(v4, old[i + 1].vec[1]);
    if (old[i].ipo == BEZT_IPO_BEZ) {
      BKE_fcurve_correct_bezpart(v1, v2, v3, v4);
    }
    if (v4[0] - v1[0] < 1e-4f) {
      continue; /* Two keys on one time have no segment to stretch. */
    }
    const float t0 = fcu.bezt[i].vec[1][0], t1 = fcu.bezt[i + 1].vec[1][0];
    const float scale = (t1 - t0) / (v4[0] - v1[0]);
    fcu.bezt[i].vec[2][0] = t0 + (v2[0] - v1[0]) * scale;
    fcu.bezt[i].vec[2][1] = v2[1];
    fcu.bezt[i + 1].vec[0][0] = t1 + (v3[0] - v4[0]) * scale;
    fcu.bezt[i + 1].vec[0][1] = v3[1];
  }
  if (choice::TIMING_FREES_HANDLES) {
    for (const int i : IndexRange(n)) {
      if (moving(i) || (i > 0 && moving(i - 1)) || (i + 1 < n && moving(i + 1))) {
        fcu.bezt[i].h1 = fcu.bezt[i].h2 = HD_FREE;
      }
    }
  }
}

/** Time of a Bezier segment of length \a len with handle lengths \a a and \a b, from its start. */
double segment_time(const double u, const double len, const double a, const double b)
{
  const double s = 1.0 - u;
  return 3.0 * s * s * u * a + 3.0 * s * u * u * (len - b) + u * u * u * len;
}

/** Bunch or spread the segment around the pressed dot: the dot at frame \a dot gets the value the
 * curve had at \a aim. Only the two handle times change. All frames are frames on the curve. */
void spacing_curve(
    FCurve &fcu, const float t0, const float t1, const float dot, const float aim, bool &limit)
{
  int i = -1;
  for (int k = 0; k + 1 < int(fcu.totvert); k++) {
    if (std::abs(fcu.bezt[k].vec[1][0] - t0) < 1e-3f &&
        std::abs(fcu.bezt[k + 1].vec[1][0] - t1) < 1e-3f)
    {
      i = k;
    }
  }
  if (i < 0) {
    return;
  }
  BezTriple &k0 = fcu.bezt[i];
  BezTriple &k1 = fcu.bezt[i + 1];
  if (k0.ipo == BEZT_IPO_CONST) {
    return;
  }
  const double len = t1 - t0;
  if (k0.ipo != BEZT_IPO_BEZ) {
    /* A linear or eased segment has no handle times: make it the same straight Bezier. */
    const float third = float(len / 3.0);
    const float slope = (k1.vec[1][1] - k0.vec[1][1]) / 3.0f;
    k0.ipo = BEZT_IPO_BEZ;
    k0.vec[2][0] = float(t0) + third;
    k0.vec[2][1] = k0.vec[1][1] + slope;
    k1.vec[0][0] = float(t1) - third;
    k1.vec[0][1] = k1.vec[1][1] - slope;
  }
  float v1[2], v2[2], v3[2], v4[2];
  copy_v2_v2(v1, k0.vec[1]);
  copy_v2_v2(v2, k0.vec[2]);
  copy_v2_v2(v3, k1.vec[0]);
  copy_v2_v2(v4, k1.vec[1]);
  BKE_fcurve_correct_bezpart(v1, v2, v3, v4);
  const double least = 0.001 * len;
  const double a0 = std::max(double(v2[0] - v1[0]), least);
  const double b0 = std::max(double(v4[0] - v3[0]), least);
  /* The parameter of the aimed frame on the start curve. */
  double lo = 0.0, hi = 1.0;
  for (int step = 0; step < 60; step++) {
    const double u = 0.5 * (lo + hi);
    (segment_time(u, len, a0, b0) < double(aim - t0) ? lo : hi) = u;
  }
  const double u = 0.5 * (lo + hi);
  auto handles = [&](const double g, double &a, double &b) {
    a = std::clamp(a0 * std::exp(g), least, len);
    b = std::clamp(b0 * std::exp(-g), least, len);
  };
  /* The time at u only rises with g: a longer left handle and a shorter right one. */
  double g_lo = -20.0, g_hi = 20.0, a, b;
  for (int step = 0; step < 80; step++) {
    const double g = 0.5 * (g_lo + g_hi);
    handles(g, a, b);
    (segment_time(u, len, a, b) < double(dot - t0) ? g_lo : g_hi) = g;
  }
  handles(0.5 * (g_lo + g_hi), a, b);
  limit |= std::abs(segment_time(u, len, a, b) - double(dot - t0)) > 1e-3;
  k0.vec[2][0] = float(t0 + a);
  k0.vec[2][1] = v2[1];
  k1.vec[0][0] = float(t1 - b);
  k1.vec[0][1] = v3[1];
  if (choice::TIMING_FREES_HANDLES) {
    k0.h1 = k0.h2 = k1.h1 = k1.h2 = HD_FREE;
  }
}

}  // namespace

const EditFeedback *edit_feedback_get()
{
  return active_feedback;
}

EditSessionPtr edit_begin(
    bContext *C, const EditKind kind, const KeyRef &ref, const int side, std::string &r_error)
{
  Main *bmain = CTX_data_main(C);
  Object *ob = object_by_name(bmain, ref.object);
  if (!ob) {
    r_error = TIP_("Nothing to edit");
    return nullptr;
  }
  if (CTX_data_scene(C)->r.framelen != 1.0f) {
    r_error = TIP_("Not possible with time stretching");
    return nullptr;
  }
  EditSessionPtr session(MEM_new<EditSession>(__func__));
  session->kind = kind;
  session->side = side;

  Target pressed;
  pressed.object_uid = ob->id.session_uid;
  pressed.object = ref.object;
  pressed.bone = ref.bone;
  pressed.frame = ref.frame;
  pressed.pressed = true;
  if (!build_target(C, pressed, r_error)) {
    return nullptr;
  }
  Vector<int> keys = frames_of(column_curves(*ob, ref.bone), key_time(*ob));
  if (kind == EditKind::Spacing ? keys.contains(ref.frame) : !keys.contains(ref.frame)) {
    r_error = TIP_("Nothing to edit");
    return nullptr;
  }
  session->curves = snapshot_curves(C, *ob);
  session->targets.append(pressed);
  if (kind != EditKind::Spacing) {
    select_column(C, ref, false, true);
  }

  if (ELEM(kind, EditKind::Move, EditKind::Slip) && choice::MOVE_ACROSS_PATHS) {
    /* The other selected keys move along, those the artist sees (#ShownKeys). */
    const ShownKeys shown(C);
    for (const Column &column : shown_columns(C)) {
      for (const int frame : shown.selected(*column.ob, column.bone)) {
        Target other;
        other.object_uid = column.ob->id.session_uid;
        other.object = column.ob->id.name + 2;
        other.bone = column.bone;
        other.frame = frame;
        /* Also keys of a shared Action that are in the edit already: the pressed point has to land
         * under the mouse, and a second slip would move the keys twice. */
        if (std::any_of(session->targets.begin(),
                        session->targets.end(),
                        [&](const Target &target) {
                          return target.frame == frame && target.bone == column.bone &&
                                 same_curves(*target_object(bmain, target), *column.ob);
                        }))
        {
          continue;
        }
        std::string reason;
        if (kind == EditKind::Slip) {
          /* Times only, no model needed. */
          if (column_editable(*column.ob, column.bone, reason)) {
            session->targets.append(other);
          }
          else {
            session->skipped++;
          }
        }
        else if (build_target(C, other, reason)) {
          session->targets.append(other);
        }
        else {
          session->skipped++;
        }
      }
    }
  }
  if (kind == EditKind::Move) {
    /* A curve without a key at the frame gets one. Where that would change the motion the edit
     * can't be made: without that channel the point would go somewhere else. */
    auto can_prepare = [&](const Target &target, std::string &r_reason) {
      Object &owner = *target_object(bmain, target);
      const KeyTime time = key_time(owner);
      for (const FCurve *fcu : column_curves(owner, target.bone)) {
        if (curve_is_driving(*fcu, target.bone, target.mode, target.rotmode) &&
            !can_insert_key(*fcu, time, target.frame, r_reason))
        {
          return false;
        }
      }
      return can_write_pose(owner, target, r_reason) &&
             can_create_channels(
                 owner, target.bone, target.mode, target.values, target.frame, r_reason);
    };
    if (!can_prepare(session->targets.first(), r_error)) {
      edit_cancel(C, *session);
      return nullptr;
    }
    std::string reason;
    session->skipped += int(session->targets.remove_if(
        [&](const Target &target) { return !target.pressed && !can_prepare(target, reason); }));
    /* A bone or object follows its parent: of two selected keys on one chain at one frame only the
     * upper one is moved, or the lower one would move twice. */
    Vector<Target> roots;
    for (Target &target : session->targets) {
      const Object *owner = target_object(bmain, target);
      const bool covered = std::any_of(
          session->targets.begin(), session->targets.end(), [&](const Target &other) {
            return other.frame == target.frame && other.bone.empty() == target.bone.empty() &&
                   is_below(*owner, target.bone, *target_object(bmain, other), other.bone);
          });
      if (!covered || target.pressed) {
        target.follows = covered;
        roots.append(target);
      }
    }
    session->targets = std::move(roots);
  }

  const Vector<FCurve *> column = column_curves(*ob, ref.bone);
  const KeyTime time = key_time(*ob);
  keys = frames_of(column, time);
  if (kind == EditKind::Slip) {
    const Set<int> selected = slip_frames(*session, session->targets.first());
    neighbour_frames(keys, selected, ref.frame, session->frame_prev, session->frame_next);
    if (!slip_range(C, *session, r_error)) {
      edit_cancel(C, *session);
      return nullptr;
    }
  }
  else {
    neighbour_frames(keys, {}, ref.frame, session->frame_prev, session->frame_next);
  }

  if (ELEM(kind, EditKind::Slip, EditKind::Slide, EditKind::Spacing)) {
    if (kind != EditKind::Slip) {
      /* Every driving channel needs its own key at the ends it changes. */
      for (const FCurve *fcu : column) {
        const Target &target = session->targets.first();
        if (!curve_is_driving(*fcu, target.bone, target.mode, target.rotmode)) {
          continue;
        }
        if (kind == EditKind::Slide && find_key(*fcu, time, ref.frame) < 0) {
          r_error = TIP_("The channels are keyed on different frames");
        }
        else if (kind == EditKind::Spacing) {
          /* The segment starts at the later scene frame when the strip is reversed. */
          const int i = find_key(
              *fcu, time, time.reversed ? session->frame_next : session->frame_prev);
          if (i >= 0 && fcu->bezt[i].ipo == BEZT_IPO_CONST) {
            r_error = TIP_("A constant segment has no spacing");
          }
        }
      }
      if (kind == EditKind::Slide && session->frame_prev == session->frame_next) {
        r_error = TIP_("There is no arc to follow with a single key");
      }
      if (kind == EditKind::Spacing &&
          (session->frame_prev >= ref.frame || session->frame_next <= ref.frame))
      {
        r_error = TIP_("Spacing needs a key before and after");
      }
      if (!r_error.empty()) {
        edit_cancel(C, *session);
        return nullptr;
      }
    }
    const mc::Handle cache = cache_of(C, *ob);
    const Target &target = session->targets.first();
    const int bone_index = target.bone.empty() ?
                               -1 :
                               int(target.bone_names.as_span().first_index_try(target.bone));
    session->arc_start = session->frame_prev;
    for (int frame = session->frame_prev; frame <= session->frame_next; frame++) {
      const mc::PosePtr pose = pose_at(cache, frame);
      if (!pose) {
        break;
      }
      const float3 point = bone_index < 0 ?
                               pose->object_to_world.location() :
                               (target.mode == PointMode::Loc ? pose->heads[bone_index] :
                                                                pose->tails[bone_index]);
      session->arc.append(point);
    }
    if (session->arc.is_empty()) {
      session->arc.append(target.model.point0);
    }
    if (kind == EditKind::Spacing) {
      /* The dot slides on the arc the channels make with the parents of the dot's frame: with a
       * moving parent that is not the drawn path. */
      session->arc.clear();
      NlaValues nla(*ob);
      for (float frame = float(session->frame_prev); frame <= float(session->frame_next) + 1e-3f;
           frame += 0.25f)
      {
        Channels values = channels_at(*ob, target.bone, column, frame);
        channels_to_final(nla, *ob, target.bone, column, target.mode, float(target.frame), values);
        session->arc.append(target.model.point(values));
      }
    }
    session->feedback.guide = session->arc;

    /* A parent that moves, or channels keyed apart, make the path shift in the world. */
    bool parent_moves = false;
    for (const int frame : {session->frame_prev, session->frame_next}) {
      const mc::PosePtr pose = pose_at(cache, frame);
      if (!pose) {
        continue;
      }
      Model other;
      std::string reason;
      NlaValues nla(*ob);
      Channels values = channels_at(*ob, target.bone, column, float(frame));
      channels_to_final(nla, *ob, target.bone, column, target.mode, float(frame), values);
      if (model_build(
              *ob, target.bone, target.mode, *pose, target.bone_names, values, other, reason))
      {
        const float3x3 &a = target.mode == PointMode::Loc ? target.model.A : target.model.M;
        const float3x3 &b = target.mode == PointMode::Loc ? other.A : other.M;
        for (const int k : IndexRange(3)) {
          parent_moves |= math::distance(a[k], b[k]) > 1e-4f;
        }
        if (target.mode == PointMode::Aim) {
          parent_moves |= math::distance(other.head, target.model.head) > 1e-4f;
        }
      }
    }
    if (kind == EditKind::Slip && parent_moves) {
      session->note = TIP_("Parent moves: the path shifts slightly");
    }
  }

  if (ELEM(kind, EditKind::Slide, EditKind::Handle) &&
      !can_write_pose(*ob, session->targets.first(), r_error))
  {
    edit_cancel(C, *session);
    return nullptr;
  }

  if (kind == EditKind::Handle) {
    const Target &target = session->targets.first();
    bool have = false;
    for (const FCurve *fcu : column) {
      have |= curve_is_driving(*fcu, target.bone, target.mode, target.rotmode) &&
              find_key(*fcu, time, ref.frame) >= 0;
    }
    if (!have) {
      r_error = TIP_("Nothing to edit");
      edit_cancel(C, *session);
      return nullptr;
    }
  }

  store_start(bmain, *session);
  EditFeedback &feedback = session->feedback;
  feedback.kind = kind;
  feedback.frame = ref.frame;
  feedback.frame_prev = session->frame_prev;
  feedback.frame_next = session->frame_next;
  feedback.frame_first = float(session->frame_prev);
  feedback.frame_step = kind == EditKind::Spacing ? 0.25f : 1.0f;
  active_feedback = &session->feedback;
  return session;
}

void edit_update(bContext *C, EditSession &session, const EditInput &input)
{
  Main *bmain = CTX_data_main(C);
  Target &pressed = session.targets.first();
  Object *ob = target_object(bmain, pressed);
  if (!ob) {
    return;
  }
  /* A drag that has not moved anything yet writes nothing at all. */
  const bool nothing = (session.kind == EditKind::Move && math::length(input.delta) == 0.0f) ||
                       (session.kind == EditKind::Slip && input.frame_delta == 0) ||
                       (ELEM(session.kind, EditKind::Slide, EditKind::Spacing) &&
                        std::abs(input.frame_at - float(pressed.frame)) < 1e-4f);
  if (!session.changed && nothing) {
    return;
  }
  if (!session.prepared) {
    if (session.kind == EditKind::Move) {
      prepare_keys(C, session);
    }
    session.prepared = true;
  }
  restore_start(bmain, session);
  session.limit = false;
  session.delta = 0;
  cache_edited_actions(*bmain, session);

  switch (session.kind) {
    case EditKind::Move: {
      Map<FCurve *, MovedKeys> moved;
      Map<const Object *, std::unique_ptr<NlaValues>> nlas;
      for (const Target &target : session.targets) {
        Object *owner = target_object(bmain, target);
        if (owner && !target.follows) {
          std::unique_ptr<NlaValues> &nla = nlas.lookup_or_add_cb(
              owner, [&]() { return std::make_unique<NlaValues>(*owner); });
          write_key_values(session,
                           *owner,
                           target,
                           target.model.solve(target.values, target.model.point0 + input.delta),
                           driving_keys(*owner, target),
                           *nla,
                           moved);
        }
      }
      recalc_moved(session, moved);
      break;
    }
    case EditKind::Slip: {
      session.delta = std::clamp(input.frame_delta, session.delta_min, session.delta_max);
      session.limit = session.delta != input.frame_delta;
      if (session.delta == 0) {
        break;
      }
      /* The frames of a column are read before any of its keys moves. */
      Vector<std::pair<const Target *, Set<int>>> columns;
      for (const Target &target : session.targets) {
        Object *owner = target_object(bmain, target);
        const bool seen = std::any_of(columns.begin(), columns.end(), [&](const auto &item) {
          return item.first->object_uid == target.object_uid && item.first->bone == target.bone;
        });
        if (owner && !seen) {
          columns.append({&target, slip_frames(session, target)});
        }
      }
      for (const auto &[target, selected] : columns) {
        Object &owner = *target_object(bmain, *target);
        const KeyTime time = key_time(owner);
        for (FCurve *fcu : column_curves(owner, target->bone)) {
          if (fcu->bezt) {
            slip_curve(*fcu, time, selected, session.delta);
            session.changed = true;
          }
        }
      }
      break;
    }
    case EditKind::Slide: {
      const float g = std::clamp(
          input.frame_at, float(session.frame_prev), float(session.frame_next));
      const Vector<FCurve *> column = column_curves(*ob, pressed.bone);
      NlaValues nla(*ob);
      Channels along = channels_at(*ob, pressed.bone, column, g);
      channels_to_final(nla, *ob, pressed.bone, column, pressed.mode, float(pressed.frame), along);
      /* The parents at the key differ from those at g: aim from there onto the arc. */
      const float3 target = arc_point(session, g);
      const Channels solved = pressed.model.solve(along, target);
      session.error = math::distance(pressed.model.point(solved), target);
      Map<FCurve *, MovedKeys> moved;
      write_key_values(session, *ob, pressed, solved, driving_keys(*ob, pressed), nla, moved);
      recalc_moved(session, moved);
      break;
    }
    case EditKind::Handle: {
      const Vector<FCurve *> column = column_curves(*ob, pressed.bone);
      /* A reversed strip plays the outgoing handle of the curve first. */
      const int side = key_time(*ob).reversed ? 1 - session.side : session.side;
      const int vec = side == 0 ? 0 : 2;
      /* The handle as channel values, where it was and where it goes. */
      NlaValues nla(*ob);
      Channels old = pressed.curve_values;
      for (const auto &[fcu, i] : driving_keys(*ob, pressed)) {
        const float value = fcu->bezt[i].vec[vec][1];
        const int index = fcu->array_index;
        if (pressed.mode == PointMode::Loc) {
          old.loc[index] = value;
        }
        else if (pressed.rotmode == ROT_MODE_QUAT) {
          old.quat[index] = value;
        }
        else if (pressed.rotmode == ROT_MODE_AXISANGLE) {
          (index == 0 ? old.angle : old.axis[index - 1]) = value;
        }
        else {
          old.eul[index] = value;
        }
      }
      const Channels old_keys = old;
      if (!channels_to_final(
              nla, *ob, pressed.bone, column, pressed.mode, float(pressed.frame), old))
      {
        session.limit = true;
        break;
      }
      Channels moved = pressed.model.solve(old, input.position);
      if (!channels_to_keys(
              nla, *ob, pressed.bone, pressed.mode, float(pressed.frame), old, old_keys, moved))
      {
        session.limit = true;
        break;
      }
      for (const auto &[fcu, i] : driving_keys(*ob, pressed)) {
        BezTriple &key = fcu->bezt[i];
        eBezTriple_Handle &type = side == 0 ? key.h1 : key.h2;
        if (ELEM(key.h1, HD_AUTO, HD_AUTO_ANIM) || ELEM(key.h2, HD_AUTO, HD_AUTO_ANIM)) {
          key.h1 = key.h2 = HD_ALIGN;
        }
        if (type == HD_VECT) {
          type = HD_FREE;
        }
        key.vec[vec][1] = channel_value(moved, pressed.mode, fcu->array_index);
        const float dt = key.vec[vec][0] - key.vec[1][0];
        const int other = side == 0 ? 2 : 0;
        if (type == HD_ALIGN && (side == 0 ? key.h2 : key.h1) == HD_ALIGN && std::abs(dt) > 1e-6f)
        {
          const float slope = (key.vec[vec][1] - key.vec[1][1]) / dt;
          key.vec[other][1] = key.vec[1][1] + slope * (key.vec[other][0] - key.vec[1][0]);
        }
        session.changed = true;
      }
      break;
    }
    case EditKind::Spacing: {
      const float aim = std::clamp(
          input.frame_at, float(session.frame_prev), float(session.frame_next));
      const KeyTime time = key_time(*ob);
      float t0 = time.to_action(float(session.frame_prev));
      float t1 = time.to_action(float(session.frame_next));
      if (time.reversed) {
        std::swap(t0, t1);
      }
      for (FCurve *fcu : column_curves(*ob, pressed.bone)) {
        spacing_curve(*fcu,
                      t0,
                      t1,
                      time.to_action(float(pressed.frame)),
                      time.to_action(aim),
                      session.limit);
        session.changed = true;
      }
      break;
    }
    case EditKind::Smooth:
      break;
  }
  tag_targets(C, session);
}

EditSessionPtr smooth_begin(bContext *C, const KeyRef &start, std::string &r_error)
{
  Main *bmain = CTX_data_main(C);
  const std::shared_ptr<const Snapshot> snapshot = snapshot_get();
  if (!snapshot) {
    r_error = TIP_("Nothing to edit");
    return nullptr;
  }
  if (CTX_data_scene(C)->r.framelen != 1.0f) {
    r_error = TIP_("Not possible with time stretching");
    return nullptr;
  }
  EditSessionPtr session(MEM_new<EditSession>(__func__));
  session->kind = EditKind::Smooth;

  const Set<uint32_t> visible = view_visible_objects(C);
  Set<uint32_t> synced;
  Object *first = nullptr;
  for (const int p : snapshot->paths.index_range()) {
    const PathData &path = *snapshot->paths[p];
    if (!visible.contains(path.object_uid)) {
      continue;
    }
    KeyRef ref;
    pick_to_ref(*snapshot, {PickKind::Dot, p, 0}, ref);
    Object *ob = object_by_name(bmain, ref.object);
    if (!ob || ob->id.session_uid != path.object_uid) {
      continue;
    }
    first = first ? first : ob;
    /* Motion View never changes a key the artist cannot see: a faint path is brushed only when the
     * stroke starts on it. Decided once, a path the stroke passes over later stays out. */
    const bool full = snapshot->path_focus(p, CTX_wm_view3d(C)) >= 1.0f;
    if (!full && !(ref.object == start.object && ref.bone == start.bone)) {
      continue;
    }
    SmoothColumn column;
    column.object_uid = path.object_uid;
    column.object = ref.object;
    column.bone = path.bone;
    column.editable = column_editable(*ob, path.bone, column.reason);
    column.mode = column_point_mode(*ob, path.bone);
    const Vector<FCurve *> curves = column_curves(*ob, path.bone);
    mc::Handle cache;
    int bone_index = -1;
    if (column.editable) {
      cache = cache_of(C, *ob);
      if (synced.add(path.object_uid)) {
        mc::sync(cache);
      }
      column.bone_names = mc::bone_names(cache);
      bone_index = path.bone.empty() ? -1 :
                                       int(column.bone_names.as_span().first_index_try(path.bone));
    }
    for (const int frame : frames_of(curves, key_time(*ob))) {
      SmoothKey key;
      key.frame = frame;
      key.shown = frame >= path.frame_start &&
                  frame < path.frame_start + int(path.positions.size());
      if (column.editable) {
        /* Only what is cached: nothing is evaluated for a stroke. */
        key.pose = mc::frame_data(cache, frame).poses;
        if (key.pose &&
            (path.bone.empty() || (bone_index >= 0 && bone_index < key.pose->heads.size())))
        {
          key.have = true;
          key.start = bone_index < 0                ? key.pose->object_to_world.location() :
                      column.mode == PointMode::Loc ? key.pose->heads[bone_index] :
                                                      key.pose->tails[bone_index];
          key.values = channels_at(*ob, path.bone, curves, float(frame));
        }
      }
      else {
        /* Only to tell whether the brush was over the path. */
        const int i = frame - path.frame_start;
        if (i >= 0 && i < path.positions.size() && (path.flags[i] & (PATH_FRAME_CACHED))) {
          key.have = true;
          key.start = path.positions[i];
        }
      }
      key.pos = key.start;
      column.keys.append(std::move(key));
    }
    session->smooth.append(std::move(column));
  }
  if (!first) {
    r_error = TIP_("Nothing to edit");
    return nullptr;
  }
  session->curves = snapshot_curves(C, *first);
  store_start(bmain, *session);
  session->prepared = true;
  session->feedback.kind = EditKind::Smooth;
  active_feedback = &session->feedback;
  return session;
}

/**
 * Where the neighbouring keys put key \a i: the cubic through two keys on each side, in time. A
 * circle or an arc stays about as it is, a zigzag does not. At an end of the keys a quadratic
 * through three, else the line between the two. False without both direct neighbours.
 */
static bool smooth_estimate(const Span<SmoothKey> keys, const int i, float3 &r_estimate)
{
  if (i <= 0 || i >= keys.size() - 1 || !keys[i - 1].have || !keys[i + 1].have) {
    return false;
  }
  Vector<int, 4> nodes = {i - 1, i + 1};
  if (i >= 2 && keys[i - 2].have) {
    nodes.append(i - 2);
  }
  if (i + 2 < keys.size() && keys[i + 2].have) {
    nodes.append(i + 2);
  }
  float3 sum(0.0f);
  float reach = 0.0f;
  for (const int a : nodes) {
    float weight = 1.0f;
    for (const int b : nodes) {
      if (a != b) {
        weight *= float(keys[i].frame - keys[b].frame) / float(keys[a].frame - keys[b].frame);
      }
    }
    sum += keys[a].pos * weight;
    reach += std::abs(weight);
  }
  if (reach > 3.0f) {
    /* Very uneven key distances make the curve swing far out. */
    const float t = float(keys[i].frame - keys[i - 1].frame) /
                    float(keys[i + 1].frame - keys[i - 1].frame);
    sum = math::interpolate(keys[i - 1].pos, keys[i + 1].pos, t);
  }
  r_estimate = sum;
  return true;
}

bool smooth_dab(EditSession &session,
                const float strength,
                const FunctionRef<float(const float3 &)> weight,
                KeyRef &r_ref)
{
  bool moved = false;
  float best = 0.0f;
  for (SmoothColumn &column : session.smooth) {
    /* All new positions from the old ones, so the direction of the keys does not matter. */
    Vector<std::pair<int, float3>> changes;
    for (const int i : column.keys.index_range()) {
      const SmoothKey &key = column.keys[i];
      const float w = key.have && key.shown ? weight(key.pos) : 0.0f;
      if (w <= 0.0f) {
        continue;
      }
      if (!column.editable) {
        session.smooth_reason = column.reason;
        continue;
      }
      if (key.skip) {
        continue;
      }
      if (w > best) {
        best = w;
        r_ref = {column.object, column.bone, key.frame};
      }
      float3 estimate;
      if (!smooth_estimate(column.keys, i, estimate)) {
        /* An end of the path, it stays. */
        session.smooth_touched = true;
        continue;
      }
      const float3 step = (estimate - key.pos) * (strength * w * choice::SMOOTH_STEP);
      if (math::length_squared(step) > 0.0f) {
        changes.append({i, key.pos + step});
      }
    }
    for (const auto &[i, pos] : changes) {
      column.keys[i].pos = pos;
      moved = true;
    }
  }
  session.smooth_dirty |= moved;
  return moved;
}

/** The model of a key from before the stroke. False with the reason when it can't be edited. */
static bool smooth_target(Object &ob,
                          const SmoothColumn &column,
                          const SmoothKey &key,
                          Target &r_target,
                          std::string &r_reason)
{
  r_target.object_uid = column.object_uid;
  r_target.object = column.object;
  r_target.bone = column.bone;
  r_target.frame = key.frame;
  r_target.mode = column.mode;
  r_target.rotmode = column_rotmode(ob, column.bone);
  r_target.pose = key.pose;
  r_target.curve_values = key.values;
  r_target.values = key.values;
  if (!parented_space_known(
          ob, column.bone, column_curves(ob, column.bone), r_target.rotmode, r_reason))
  {
    return false;
  }
  NlaValues nla(ob);
  if (!channels_to_final(nla,
                         ob,
                         column.bone,
                         column_curves(ob, column.bone),
                         column.mode,
                         float(key.frame),
                         r_target.values))
  {
    r_reason = no_way_back_reason(ob);
    return false;
  }
  if (!model_build(ob,
                   column.bone,
                   column.mode,
                   *key.pose,
                   column.bone_names,
                   r_target.values,
                   r_target.model,
                   r_reason))
  {
    blame_the_stack(nla, r_reason);
    return false;
  }
  for (const FCurve *fcu : column_curves(ob, column.bone)) {
    if (curve_is_driving(*fcu, column.bone, r_target.mode, r_target.rotmode) &&
        !can_insert_key(*fcu, key_time(ob), key.frame, r_reason))
    {
      return false;
    }
  }
  return can_write_pose(ob, r_target, r_reason) &&
         can_create_channels(ob, column.bone, r_target.mode, r_target.values, key.frame, r_reason);
}

void smooth_apply(bContext *C, EditSession &session)
{
  if (!session.smooth_dirty) {
    return;
  }
  session.smooth_dirty = false;
  Main *bmain = CTX_data_main(C);
  restore_start(bmain, session);

  /* Keys the brush reached for the first time get their model and their curves. */
  const int first_new = int(session.targets.size());
  for (SmoothColumn &column : session.smooth) {
    Object *ob = object_by_name(bmain, column.object);
    for (SmoothKey &key : column.keys) {
      if (!ob || !column.editable || key.target >= 0 || key.skip || key.pos == key.start) {
        continue;
      }
      /* A shared Action gives several paths the same keys: they are edited once. */
      const bool shared = std::any_of(
          session.targets.begin(), session.targets.end(), [&](const Target &other) {
            return other.frame == key.frame && other.bone == column.bone &&
                   same_curves(*target_object(bmain, other), *ob);
          });
      Target target;
      std::string reason;
      if (shared || !smooth_target(*ob, column, key, target, reason)) {
        key.skip = true;
        key.pos = key.start;
        session.smooth_reason = shared ? session.smooth_reason : reason;
        continue;
      }
      key.target = int(session.targets.size());
      session.targets.append(std::move(target));
      session.smooth_touched = true;
    }
  }
  if (first_new < session.targets.size()) {
    cache_edited_actions(*bmain, session);
    prepare_keys(C, session, first_new, false);
  }

  /* The curves of each column, found once: a large rig has thousands of curves. */
  struct Changed {
    Object *ob;
    float lo, hi;
  };
  Map<uint32_t, Changed> changed;
  Map<FCurve *, MovedKeys> moved;
  for (SmoothColumn &column : session.smooth) {
    Object *ob = object_by_name(bmain, column.object);
    if (!ob || !column.editable) {
      continue;
    }
    Vector<FCurve *> curves;
    NlaValues nla(*ob);
    const KeyTime time = key_time(*ob);
    for (const int i : column.keys.index_range()) {
      SmoothKey &key = column.keys[i];
      if (key.target < 0 || key.pos == key.start) {
        continue;
      }
      const Target &target = session.targets[key.target];
      /* A bone or object follows its parent: of two moved keys on one chain at one frame only the
       * upper one is written, or the lower one would move twice. */
      const bool follows = std::any_of(
          session.targets.begin(), session.targets.end(), [&](const Target &other) {
            return &other != &target && other.frame == target.frame &&
                   other.bone.empty() == target.bone.empty() &&
                   is_below(*ob, target.bone, *target_object(bmain, other), other.bone);
          });
      if (follows) {
        key.pos = key.start;
        continue;
      }
      if (curves.is_empty()) {
        curves = column_curves(*ob, column.bone);
      }
      const Channels solved = target.model.solve(target.values,
                                                 target.model.point0 + (key.pos - key.start));
      /* A bone tip stays on its sphere around the head: go on from where it really is. */
      key.pos = key.start + (target.model.point(solved) - target.model.point0);
      const Vector<std::pair<FCurve *, int>> driving = driving_keys(curves, time, target);
      for (const auto &[fcu, index] : driving) {
        fcu->bezt[index].h1 = fcu->bezt[index].h2 = HD_AUTO_ANIM;
      }
      write_key_values(session, *ob, target, solved, driving, nla, moved);
      for (const auto &[fcu, index] : driving) {
        if (MovedKeys *item = moved.lookup_ptr(fcu)) {
          item->automatic.add(index);
        }
      }
      /* The object is evaluated again when the current frame is within the reach of the key. */
      float lo, hi;
      reach_span(*ob, column.bone, key.frame, lo, hi);
      Changed &item = changed.lookup_or_add(column.object_uid, {ob, lo, hi});
      item.lo = std::min(item.lo, lo);
      item.hi = std::max(item.hi, hi);
    }
  }
  recalc_moved(session, moved);
  for (const Changed &item : changed.values()) {
    tag_keys(C, *item.ob, item.lo, item.hi);
  }
}

std::string smooth_refusal(const EditSession &session)
{
  return session.smooth_touched ? std::string() : session.smooth_reason;
}

bool edit_finish(bContext *C, EditSession &session)
{
  active_feedback = nullptr;
  Main *bmain = CTX_data_main(C);
  bool changed = false;
  for (const CurveState &state : session.curves) {
    const FCurve *fcu = curve_find(bmain, state.id);
    if (!fcu) {
      continue;
    }
    changed |= state.created || int(fcu->totvert) != state.orig.size() ||
               std::memcmp(fcu->bezt, state.orig.data(), sizeof(BezTriple) * state.orig.size()) !=
                   0;
  }
  if (changed) {
    tag_targets(C, session);
    notify_selection(C);
  }
  return changed;
}

void edit_cancel(bContext *C, EditSession &session)
{
  active_feedback = nullptr;
  Main *bmain = CTX_data_main(C);
  bool keys_changed = false;
  for (const CurveState &state : session.curves) {
    animrig::Action *action = nullptr;
    FCurve *fcu = curve_find(bmain, state.id, &action);
    if (!fcu) {
      continue;
    }
    if (state.created) {
      animrig::action_fcurve_remove(*action, *fcu);
      keys_changed = true;
      continue;
    }
    keys_put(*fcu, state.orig, state.orig_active);
  }
  restore_unkeyed(C, session);
  session.delta = 0;
  if (session.changed || keys_changed) {
    tag_targets(C, session);
    for (const Target &target : session.targets) {
      /* Curves that are gone again are only noticed with the animation tag. */
      const Object *ob = target_object(bmain, target);
      const AnimData *adt = ob ? BKE_animdata_from_id(&ob->id) : nullptr;
      if (keys_changed && adt && adt->action) {
        DEG_id_tag_update_ex(bmain, &adt->action->id, ID_RECALC_ANIMATION);
      }
    }
  }
  notify_selection(C);
}

void edit_lock_set(EditSession &session,
                   const ARegion *region,
                   const float3 &origin,
                   const Span<float3> directions,
                   const Span<int> axes)
{
  session.feedback.lock_region = region;
  session.feedback.lock_origin = origin;
  session.feedback.lock_dirs = directions;
  session.feedback.lock_axis = axes;
}

bool edit_point_aims(const EditSession &session)
{
  return session.kind != EditKind::Smooth && session.targets.first().mode == PointMode::Aim;
}

int edit_frame(const EditSession &session)
{
  const int frame = session.targets.first().frame;
  return session.kind == EditKind::Slip ? frame + session.delta : frame;
}

std::string edit_status(const EditSession &session)
{
  if (session.kind == EditKind::Smooth) {
    std::string text = IFACE_("Smooth path");
    if (session.targets.size() > 0) {
      text += fmt::format(fmt::runtime(IFACE_(", {} keys")), session.targets.size());
    }
    return text;
  }
  std::string text;
  const Target &pressed = session.targets.first();
  switch (session.kind) {
    case EditKind::Move:
      text = IFACE_("Move key");
      break;
    case EditKind::Slip:
      text = fmt::format(fmt::runtime(IFACE_("Frame {}")), pressed.frame + session.delta);
      break;
    case EditKind::Slide:
      text = IFACE_("Slide along the path");
      if (session.error > 1e-3f) {
        text += fmt::format(fmt::runtime(IFACE_(", off the path by {:.3f} m")), session.error);
      }
      break;
    case EditKind::Handle:
      text = IFACE_("Move handle");
      break;
    case EditKind::Spacing:
      text = IFACE_("Change spacing");
      break;
    case EditKind::Smooth:
      break;
  }
  if (session.limit) {
    text += " " + std::string(IFACE_("(limit)"));
  }
  if (session.targets.size() > 1) {
    text += fmt::format(fmt::runtime(IFACE_(", {} keys")), session.targets.size());
  }
  if (session.skipped) {
    text += fmt::format(fmt::runtime(IFACE_(", {} can't be edited")), session.skipped);
  }
  if (!session.note.empty()) {
    text += ", " + std::string(IFACE_(session.note.c_str()));
  }
  return text;
}

/** \} */

}  // namespace blender::ed::motion_view
