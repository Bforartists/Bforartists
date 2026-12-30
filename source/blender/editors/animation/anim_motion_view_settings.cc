/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edanimation
 *
 * BFA - Motion View: the settings stored in the file. BFA-only.
 *
 * They are a group on the system properties of the scene (#ID::system_properties, key
 * #SETTINGS_KEY), like the tear-off menus on their workspace. That needs no DNA change and no
 * versioning: Blender doesn't know the group, doesn't show it and keeps it when it saves. Only a
 * setting that was set is stored, all others follow the defaults of #Settings.
 *
 * Python and the UI see them as `Scene.bfa_motion_view` (rna_scene_bfa_motion_view.hh), whose
 * callbacks come here. A plain RNA struct was chosen over runtime properties on the window
 * manager: the value lives in one place, so saving, linking scenes and undo need no code of their
 * own.
 *
 * They are view settings: like the overlays and the tool settings they are no undo steps, and undo
 * leaves them alone. #settings_undo_pre and #settings_undo_post carry them over an undo, which
 * would else bring back the group as it was in the older scene.
 *
 * A file can hold anything: a value of another type is ignored and a number out of range is
 * clamped when read.
 *
 * Pinned paths
 * ------------
 * A second group (#PINS_KEY) on the scene, one child group per pin: the names of the object, its
 * library and the bone. It is not one of the settings above: pinning is an operator with an undo
 * step. The pins are on the scene, not on the pinned data, because library overrides drop custom
 * data of their objects and bones on every load.
 *
 * Names alone would lose a pin on a rename, so a pinned object and bone also get a random number
 * (#MARKER_KEY in their system properties) that the pin repeats:
 * - a local object or bone is only the pinned one with the number, a new one that takes a deleted
 *   one's name is not pinned;
 * - linked data does not save the number with this file and overrides lose it on load: the name
 *   counts alone there. The number is still put on them in memory (when pinning, and by
 *   #pins_refresh after loading): an override follows a rename with it, and Make Local copies it,
 *   which keeps the pin although the library it names is gone from the object.
 * A duplicate copies the number: the name decides, the duplicate is not pinned, and
 * #pins_drop_copies takes the number off it. Between a duplicate and a rename the oldest object
 * with the number wins. (Duplicating and deleting the pinned one with Motion View off, without
 * saving in between, hands the pin to the duplicate.)
 * A pinned bone that is not in its object any more (the armature was joined into another or the
 * bone separated from it) is looked for by its number in the other objects of the scene. Nothing
 * is rewritten then, so that undo needs nothing: #pins_refresh moves the pin to its new object
 * when the file is saved or loaded. The pin of an object's own path ends with the object.
 * A full copy of a scene copies its pins: they mean the objects of the copied scene.
 * Finding a bone outside its object means looking at every bone of every armature, too much for
 * every timer step while a pin stays unresolved (its bone deleted, kept for undo). The bones with
 * a number are therefore indexed once (#BoneMarkIndex) and the index is made again only when the
 * armatures change (#pose_signature), a number is set or taken off here, an entry no longer
 * matches its bone, or after undo and loading (#pins_index_clear).
 * Pins of deleted owners stay for undo, #pins_drop_dead removes them when the file is loaded.
 */

#include <algorithm>
#include <cmath>
#include <optional>
#include <variant>

#include <fmt/format.h>

#include "DNA_ID.h"
#include "DNA_action_types.h"
#include "DNA_object_types.h"
#include "DNA_scene_types.h"

#include "BLI_hash_c.hh"
#include "BLI_listbase.hh"
#include "BLI_map.hh"
#include "BLI_time.hh"

#include "BKE_action.hh"
#include "BKE_collection.hh"
#include "BKE_idprop.hh"
#include "BKE_lib_id.hh"
#include "BKE_library.hh"
#include "BKE_main.hh"

#include "RNA_access.hh"
#include "RNA_prototypes.hh"

#include "ED_anim_motion_view.hh"

namespace blender::ed::motion_view {

namespace idprop = bke::idprop;

namespace {

constexpr const char *SETTINGS_KEY = "bfa_motion_view";
/** The switch, not a member of #Settings: it decides whether there is a runtime at all. */
constexpr const char *ENABLED_KEY = "enabled";

struct Field {
  /** The RNA identifier, also the name of the stored property. */
  const char *name;
  std::variant<bool Settings::*, int Settings::*, float Settings::*, float3 Settings::*> member;
  /** The range of a number, the same as in RNA. */
  float min = 0.0f;
  float max = 1.0f;
  /** The name an earlier version stored it under, read when #name is not stored. */
  const char *old_name = nullptr;
};

const Field fields[] = {
    {"paths", &Settings::paths},
    {"dots", &Settings::dots},
    {"ticks", &Settings::ticks},
    {"keyframes", &Settings::keys},
    {"path_edit", &Settings::path_edit},
    {"path_handles", &Settings::path_handles},
    {"smooth_radius", &Settings::smooth_radius, 5.0f, 500.0f},
    {"smooth_strength", &Settings::smooth_strength, 0.0f, 1.0f},
    {"path_color", &Settings::path_color, PATH_COLOR_SPEED, PATH_COLOR_PLAIN},
    {"path_range", &Settings::path_range, PATH_RANGE_SCENE, PATH_RANGE_AROUND},
    {"path_before", &Settings::path_before, 0, 10000},
    {"path_after", &Settings::path_after, 0, 10000},
    {"path_alpha", &Settings::path_alpha, 0.05f, 1.0f},
    {"path_thickness", &Settings::path_thickness, 1.0f, 10.0f},
    {"speed_scale", &Settings::speed_scale, 0.0f, 1000.0f},
    {"focus_active", &Settings::focus_active},
    {"focus_above", &Settings::focus_above, 1, 10000},
    {"max_objects", &Settings::max_objects, 1, 256},
    {"max_frames", &Settings::max_frames, 10, 100000},
    {"rotation_axes", &Settings::rotation_axes},
    {"rotation_axis_x", &Settings::rotation_axis_x},
    {"rotation_axis_y", &Settings::rotation_axis_y},
    {"rotation_axis_z", &Settings::rotation_axis_z},
    {"rotation_axes_size", &Settings::rotation_axes_size, 4.0f, 128.0f},
    /* Range and frames were settings of the tracers alone before. */
    {"rotation_range",
     &Settings::rotation_range,
     ROTATION_RANGE_AROUND,
     ROTATION_RANGE_PATH,
     "tracer_range"},
    {"rotation_frames", &Settings::rotation_frames, 1, 500, "tracer_frames"},
    {"axis_tracers", &Settings::axis_tracers},
    {"tracer_color", &Settings::tracer_color, TRACER_COLOR_AXIS, TRACER_COLOR_PATH},
    {"hover_fade_in", &Settings::hover_fade_in, 0.0f, 2.0f},
    {"hover_fade_out", &Settings::hover_fade_out, 0.0f, 2.0f},
    {"onion_fade", &Settings::onion_fade, 0.0f, 2.0f},
    {"ghosts", &Settings::ghosts},
    {"hover_ghost", &Settings::hover_ghost},
    {"show_all", &Settings::show_all},
    {"ghost_show_on", &Settings::ghost_show_on, GHOST_ON_FRAMES, GHOST_ON_KEYFRAMES},
    {"ghost_objects", &Settings::ghost_objects, GHOST_OBJECTS_ACTIVE, GHOST_OBJECTS_SELECTED},
    {"ghosts_before", &Settings::ghosts_before, 0, 50},
    {"ghosts_after", &Settings::ghosts_after, 0, 50},
    {"ghost_step", &Settings::ghost_step, 1, 100},
    {"show_all_max", &Settings::show_all_max, 2, 200},
    {"ghosts_playback", &Settings::ghosts_playback},
    {"ghost_opacity", &Settings::ghost_opacity, 0.02f, 1.0f},
    {"ghost_fade", &Settings::ghost_fade},
    {"ghost_falloff", &Settings::ghost_falloff, 0.0f, 0.95f},
    {"heat_ghosts", &Settings::heat_ghosts},
    {"ghost_custom_colors", &Settings::ghost_custom_colors},
    {"ghost_color_before", &Settings::ghost_before},
    {"ghost_color_after", &Settings::ghost_after},
    {"ghost_subdiv_cap", &Settings::ghost_subdiv_cap, -1, 6},
    {"ghost_shading", &Settings::ghost_shading, GHOST_SHADING_SMOOTH, GHOST_SHADING_FLAT},
    {"mesh_budget_mb", &Settings::mesh_budget_mb, 0, 65536},
    {"status_text", &Settings::status_text},
    {"pick_radius", &Settings::pick_radius, 4.0f, 64.0f},
};

/* A group's lookups need its name map, and a duplicate name can hang a removal in a release build,
 * so this comes before any lookup on file data. */
bool group_is_sound(const IDProperty *prop)
{
  if (!prop || prop->type != IDP_GROUP) {
    return false;
  }
  if (prop->len == 0) {
    return BLI_listbase_is_empty(&prop->data.group);
  }
  return prop->data.children_map && prop->data.children_map->children.size() == prop->len;
}

const IDProperty *stored_group(const Scene &scene)
{
  const IDProperty *root = IDP_ID_system_properties_get(&const_cast<ID &>(scene.id));
  if (!group_is_sound(root)) {
    return nullptr;
  }
  const IDProperty *group = IDP_GetPropertyFromGroup(root, SETTINGS_KEY);
  return group_is_sound(group) ? group : nullptr;
}

/** Add or replace one stored property. */
void store(Scene &scene, std::unique_ptr<IDProperty, idprop::IDPropertyDeleter> value)
{
  IDProperty *root = IDP_ID_system_properties_ensure(&scene.id);
  if (!group_is_sound(root)) {
    return;
  }
  IDProperty *group = IDP_GetPropertyFromGroup(root, SETTINGS_KEY);
  if (group && !group_is_sound(group)) {
    IDP_FreeFromGroup(root, group);
    group = nullptr;
  }
  if (!group) {
    group = idprop::create_group(SETTINGS_KEY).release();
    IDP_AddToGroup(root, group);
  }
  if (IDProperty *old = IDP_GetPropertyFromGroup(group, value->name)) {
    /* A render or bake job may copy the scene right now: a plain number is changed in place, as
     * for any other setting of a scene, instead of being freed. */
    if (old->type == value->type && ELEM(old->type, IDP_BOOLEAN, IDP_INT, IDP_FLOAT)) {
      old->data.val = value->data.val;
      return;
    }
    IDP_FreeFromGroup(group, old);
  }
  IDP_AddToGroup(group, value.release());
}

std::optional<float> read_number(const IDProperty &prop)
{
  float value;
  switch (prop.type) {
    case IDP_BOOLEAN:
      value = IDP_bool_get(&prop) ? 1.0f : 0.0f;
      break;
    case IDP_INT:
      value = float(IDP_int_get(&prop));
      break;
    case IDP_FLOAT:
      value = IDP_float_get(&prop);
      break;
    case IDP_DOUBLE:
      value = float(IDP_double_get(&prop));
      break;
    default:
      return std::nullopt;
  }
  return std::isfinite(value) ? std::optional<float>(value) : std::nullopt;
}

/* -------------------------------------------------------------------- */
/* Pinned paths. */

constexpr const char *PINS_KEY = "bfa_motion_view_pins";
constexpr const char *MARKER_KEY = "bfa_motion_view_pin";

struct StoredPin {
  /** The child group of the pin. */
  IDProperty *prop = nullptr;
  std::string object, library, bone;
  int object_key = 0, bone_key = 0;
};

IDProperty *pins_group(const Scene &scene)
{
  IDProperty *root = IDP_ID_system_properties_get(&const_cast<ID &>(scene.id));
  if (!group_is_sound(root)) {
    return nullptr;
  }
  IDProperty *group = IDP_GetPropertyFromGroup(root, PINS_KEY);
  return group_is_sound(group) ? group : nullptr;
}

std::string read_string(const IDProperty &group, const char *name)
{
  const IDProperty *prop = IDP_GetPropertyFromGroup(&group, name);
  return prop && prop->type == IDP_STRING ? std::string(IDP_string_get(prop)) : std::string();
}

int read_key(const IDProperty *group, const char *name)
{
  if (!group_is_sound(group)) {
    return 0;
  }
  const IDProperty *prop = IDP_GetPropertyFromGroup(group, name);
  return prop && prop->type == IDP_INT ? IDP_int_get(prop) : 0;
}

Vector<StoredPin> pins_read(const Scene &scene)
{
  Vector<StoredPin> result;
  IDProperty *group = pins_group(scene);
  if (!group) {
    return result;
  }
  for (IDProperty &child : group->data.group) {
    if (!group_is_sound(&child)) {
      continue;
    }
    StoredPin pin = {&child,
                     read_string(child, "object"),
                     read_string(child, "library"),
                     read_string(child, "bone"),
                     read_key(&child, "object_key"),
                     read_key(&child, "bone_key")};
    if (!pin.object.empty()) {
      result.append(std::move(pin));
    }
  }
  return result;
}

/** Linked data is not saved by this file and overrides are made again from it on load: neither
 * keeps a number of ours, their names count without it. */
bool keeps_marker(const Object &ob)
{
  return !ID_IS_LINKED(&ob.id) && !ID_IS_OVERRIDE_LIBRARY(&ob.id);
}

int object_marker(const Object &ob)
{
  return read_key(IDP_ID_system_properties_get(&const_cast<ID &>(ob.id)), MARKER_KEY);
}

/**
 * Where the bones with a number are (#MarkedObjects::lookup_bones), kept from one timer step to
 * the next. Invariants: #valid is false after every number this module sets or takes off, and
 * #signature covers the object pointers in #bones, which are not followed before it was compared.
 * Bones are named, not pointed to, and checked against their number on every use.
 */
struct BoneMarkIndex {
  bool valid = false;
  uint64_t signature = 0;
  Map<int, Vector<std::pair<Object *, std::string>>> bones;
};

BoneMarkIndex &bone_index()
{
  static BoneMarkIndex index;
  return index;
}

/**
 * What tells that the bones of the file may be others: the objects with a pose (their address too,
 * undo and library reload can give an object with the same number another one), their pose and
 * its number of bones. Joining, separating, leaving Edit Mode after adding or removing bones,
 * appending and duplicating change one of these. One step per object, none per bone.
 */
uint64_t pose_signature(Main &bmain)
{
  uint64_t signature = 0;
  auto mix = [&](const uint64_t value) {
    signature ^= value + 0x9e3779b97f4a7c15ull + (signature << 6) + (signature >> 2);
  };
  for (Object &ob : bmain.objects) {
    if (ob.pose) {
      BKE_pose_channels_hash_ensure(ob.pose);
      mix(uint64_t(uintptr_t(&ob)));
      mix(ob.id.session_uid);
      mix(uint64_t(uintptr_t(ob.pose)));
      mix(uint64_t(ob.pose->runtime->chanhash.size()));
    }
  }
  return signature;
}

void marker_store(IDProperty *root, const int key)
{
  if (!group_is_sound(root) || read_key(root, MARKER_KEY) == key) {
    return;
  }
  if (IDProperty *old = IDP_GetPropertyFromGroup(root, MARKER_KEY)) {
    IDP_FreeFromGroup(root, old);
  }
  IDP_AddToGroup(root, idprop::create(MARKER_KEY, int32_t(key)).release());
  bone_index().valid = false;
}

void marker_remove(IDProperty *root)
{
  if (read_key(root, MARKER_KEY) != 0) {
    IDP_FreeFromGroup(root, IDP_GetPropertyFromGroup(root, MARKER_KEY));
    bone_index().valid = false;
  }
}

/* Linked data is marked too, in memory only (see the file header). */
void object_mark(Object &ob, const int key)
{
  if (key != 0) {
    marker_store(IDP_ID_system_properties_ensure(&ob.id), key);
  }
}

void bone_mark(Object &ob, bPoseChannel &pchan, const int key)
{
  if (key != 0) {
    PointerRNA ptr = RNA_pointer_create_discrete(&ob.id, RNA_PoseBone, &pchan);
    marker_store(RNA_struct_system_idprops(&ptr, true), key);
  }
}

int new_key()
{
  static uint32_t counter = 0;
  const uint32_t seed = uint32_t(uint64_t(BLI_time_now_seconds() * 1000.0));
  return int(BLI_hash_int_2d(seed, ++counter) & 0x7fffffff) | 1;
}

/** The pose channel of a marked bone and its object. */
struct MarkedBone {
  Object *ob = nullptr;
  bPoseChannel *pchan = nullptr;
};

/** The local objects that have a number, and the bones that have one, by number. Each gathered in
 * one pass and only when asked for: the pins are looked up with every timer step, a search through
 * all objects per pin is too much in a big file. */
class MarkedObjects {
  Main &bmain_;
  std::optional<Map<int, Vector<Object *>>> by_key_;
  /** #pose_signature of this instance, it is made once per instance. */
  std::optional<uint64_t> signature_;
  /** The result of the last #lookup_bones. */
  Vector<MarkedBone> found_bones_;

 public:
  MarkedObjects(Main &bmain) : bmain_(bmain) {}

  Span<Object *> lookup(const int key)
  {
    if (key == 0) {
      return {};
    }
    if (!by_key_) {
      by_key_.emplace();
      for (Object &ob : bmain_.objects) {
        if (const int ob_key = ID_IS_LINKED(&ob.id) ? 0 : object_marker(ob)) {
          by_key_->lookup_or_add_default(ob_key).append(&ob);
        }
      }
    }
    const Vector<Object *> *found = by_key_->lookup_ptr(key);
    return found ? found->as_span() : Span<Object *>();
  }

  /** Also the bones of linked objects, which join and separate do not change, but pins name.
   * Valid until the next call. */
  Span<MarkedBone> lookup_bones(const int key)
  {
    if (key == 0) {
      return {};
    }
    if (!signature_) {
      signature_ = pose_signature(bmain_);
    }
    BoneMarkIndex &index = bone_index();
    bool fresh = false;
    if (!index.valid || index.signature != *signature_) {
      index_build(*signature_);
      fresh = true;
    }
    if (!bones_check(key) && !fresh) {
      /* A bone was renamed or lost its number without a change of the armatures. */
      index_build(*signature_);
      bones_check(key);
    }
    return found_bones_;
  }

 private:
  void index_build(const uint64_t signature)
  {
    BoneMarkIndex &index = bone_index();
    index.bones.clear();
    for (Object &ob : bmain_.objects) {
      if (!ob.pose) {
        continue;
      }
      for (bPoseChannel &pchan : ob.pose->chanbase) {
        if (const int bone_key = read_key(pchan.system_properties, MARKER_KEY)) {
          index.bones.lookup_or_add_default(bone_key).append({&ob, pchan.name});
        }
      }
    }
    index.signature = signature;
    index.valid = true;
  }

  /** Fill #found_bones_ from the index, false when an entry is not that bone any more. */
  bool bones_check(const int key)
  {
    found_bones_.clear();
    const Vector<std::pair<Object *, std::string>> *entries = bone_index().bones.lookup_ptr(key);
    if (!entries) {
      return true;
    }
    for (const auto &[ob, name] : *entries) {
      bPoseChannel *pchan = BKE_pose_channel_find_name(ob->pose, name.c_str());
      if (!pchan || read_key(pchan->system_properties, MARKER_KEY) != key) {
        return false;
      }
      found_bones_.append({ob, pchan});
    }
    return true;
  }
};

bool in_scene(const Scene &scene, Object &ob)
{
  return BKE_collection_has_object_recursive(scene.master_collection, &ob);
}

Object *resolve_object(Main &bmain,
                       const Scene &scene,
                       MarkedObjects &marked,
                       const StoredPin &pin)
{
  /* The linked object of a pin goes before local ones with its number: those are duplicates of it,
   * unless it left the scene because Make Local or an override put one of them in its place. */
  Object *linked = pin.library.empty() ?
                       nullptr :
                       id_cast<Object *>(BKE_libblock_find_name_and_library(
                           &bmain, ID_OB, pin.object.c_str(), pin.library.c_str()));
  if (linked && in_scene(scene, *linked)) {
    return linked;
  }
  const Span<Object *> candidates = marked.lookup(pin.object_key);
  if (candidates.is_empty() ||
      (linked && std::none_of(candidates.begin(),
                              candidates.end(),
                              [&](Object *ob) { return in_scene(scene, *ob); })))
  {
    /* Linked data and overrides, which may have no number. The search by name walks the list of
     * objects, it is only done here. */
    Object *ob = pin.library.empty() ? id_cast<Object *>(BKE_libblock_find_name(
                                           &bmain, ID_OB, pin.object.c_str(), nullptr)) :
                                       linked;
    return ob && !keeps_marker(*ob) ? ob : nullptr;
  }
  if (candidates.size() == 1) {
    return candidates.first();
  }
  Object *by_name = nullptr;
  for (Object *ob : candidates) {
    if (pin.object == ob->id.name + 2) {
      by_name = ob;
    }
  }
  if (by_name && in_scene(scene, *by_name)) {
    return by_name;
  }
  /* Renamed, or this scene is a full copy of the one the path was pinned in: then its own copy of
   * the object is meant, not the one of the name. */
  Object *best = nullptr;
  bool best_here = false;
  for (Object *ob : candidates) {
    const bool here = in_scene(scene, *ob);
    if (!best || (here && !best_here) ||
        (here == best_here && ob->id.session_uid < best->id.session_uid))
    {
      best = ob;
      best_here = here;
    }
  }
  return by_name && !best_here ? by_name : best;
}

bPoseChannel *resolve_bone(Object &ob, const StoredPin &pin)
{
  if (!ob.pose) {
    return nullptr;
  }
  bPoseChannel *by_name = BKE_pose_channel_find_name(ob.pose, pin.bone.c_str());
  if (by_name &&
      (!keeps_marker(ob) || read_key(by_name->system_properties, MARKER_KEY) == pin.bone_key))
  {
    return by_name;
  }
  if (pin.bone_key != 0) {
    for (bPoseChannel &pchan : ob.pose->chanbase) {
      if (read_key(pchan.system_properties, MARKER_KEY) == pin.bone_key) {
        return &pchan;
      }
    }
  }
  return nullptr;
}

/** A pinned bone that left its object: the one with its number in another object of the scene.
 * Of several (a duplicate made while Motion View was off) the one in an object with the pinned
 * object's number, then the oldest. */
MarkedBone resolve_moved_bone(const Scene &scene, MarkedObjects &marked, const StoredPin &pin)
{
  MarkedBone best;
  bool best_named = false;
  for (const MarkedBone &bone : marked.lookup_bones(pin.bone_key)) {
    if (!in_scene(scene, *bone.ob)) {
      continue;
    }
    const bool named = object_marker(*bone.ob) == pin.object_key;
    if (!best.ob || (named && !best_named) ||
        (named == best_named && bone.ob->id.session_uid < best.ob->id.session_uid))
    {
      best = bone;
      best_named = named;
    }
  }
  return best;
}

/** The pinned object and, for a bone pin, its pose channel. False when one of them is gone. A bone
 * can be in another object than the pinned one after joining or separating armatures. */
bool resolve(Main &bmain,
             const Scene &scene,
             MarkedObjects &marked,
             const StoredPin &pin,
             Object *&r_ob,
             bPoseChannel *&r_pchan)
{
  r_ob = resolve_object(bmain, scene, marked, pin);
  r_pchan = r_ob && !pin.bone.empty() ? resolve_bone(*r_ob, pin) : nullptr;
  if (!pin.bone.empty() && !r_pchan) {
    const MarkedBone moved = resolve_moved_bone(scene, marked, pin);
    if (moved.ob) {
      r_ob = moved.ob;
      r_pchan = moved.pchan;
    }
  }
  return r_ob && (pin.bone.empty() || r_pchan);
}

/** Add or replace a text of a pin, leaving an equal one. */
void store_string(IDProperty &group, const char *name, const char *value)
{
  IDProperty *old = IDP_GetPropertyFromGroup(&group, name);
  if (old && old->type == IDP_STRING && STREQ(IDP_string_get(old), value)) {
    return;
  }
  if (old) {
    IDP_FreeFromGroup(&group, old);
  }
  IDP_AddToGroup(&group, idprop::create(name, StringRefNull(value)).release());
}

/** Add or replace a number of a pin, leaving an equal one. */
void store_key(IDProperty &group, const char *name, const int value)
{
  if (read_key(&group, name) == value) {
    return;
  }
  if (IDProperty *old = IDP_GetPropertyFromGroup(&group, name)) {
    IDP_FreeFromGroup(&group, old);
  }
  IDP_AddToGroup(&group, idprop::create(name, int32_t(value)).release());
}

}  // namespace

void pins_index_clear()
{
  bone_index().valid = false;
  bone_index().signature = 0;
  bone_index().bones = {};
}

Vector<Pin> pins_resolved(Main &bmain, const Scene &scene)
{
  Vector<Pin> result;
  MarkedObjects marked(bmain);
  for (const StoredPin &stored : pins_read(scene)) {
    Object *ob = nullptr;
    bPoseChannel *pchan = nullptr;
    if (!resolve(bmain, scene, marked, stored, ob, pchan)) {
      continue;
    }
    const std::string bone = pchan ? pchan->name : "";
    if (std::none_of(result.begin(),
                     result.end(),
                     [&](const Pin &pin) { return pin.ob == ob && pin.bone == bone; }))
    {
      result.append({ob, bone});
    }
  }
  return result;
}

bool pins_exist(const Scene &scene)
{
  return !pins_read(scene).is_empty();
}

bool pin_set(Main &bmain, Scene &scene, Object &ob, const std::string &bone, const bool pinned)
{
  bPoseChannel *pchan = nullptr;
  if (!bone.empty()) {
    pchan = ob.pose ? BKE_pose_channel_find_name(ob.pose, bone.c_str()) : nullptr;
    if (!pchan) {
      return false;
    }
  }
  Vector<IDProperty *> found;
  MarkedObjects marked(bmain);
  for (const StoredPin &stored : pins_read(scene)) {
    Object *pin_ob = nullptr;
    bPoseChannel *pin_pchan = nullptr;
    if (resolve(bmain, scene, marked, stored, pin_ob, pin_pchan) && pin_ob == &ob &&
        pin_pchan == pchan)
    {
      found.append(stored.prop);
    }
  }
  if (!pinned) {
    IDProperty *group = pins_group(scene);
    for (IDProperty *prop : found) {
      IDP_FreeFromGroup(group, prop);
    }
    return !found.is_empty();
  }
  if (!found.is_empty()) {
    return false;
  }
  IDProperty *root = IDP_ID_system_properties_ensure(&scene.id);
  if (!group_is_sound(root)) {
    return false;
  }
  IDProperty *group = IDP_GetPropertyFromGroup(root, PINS_KEY);
  if (group && !group_is_sound(group)) {
    IDP_FreeFromGroup(root, group);
    group = nullptr;
  }
  if (!group) {
    group = idprop::create_group(PINS_KEY).release();
    IDP_AddToGroup(root, group);
  }
  std::string name;
  for (int i = group->len; name.empty() || IDP_GetPropertyFromGroup(group, name); i++) {
    name = fmt::format("pin{}", i);
  }
  /* The number the owner has already stays: its other pins repeat it. */
  int object_key = object_marker(ob);
  if (object_key == 0) {
    object_key = new_key();
  }
  int bone_key = 0;
  if (pchan) {
    bone_key = read_key(pchan->system_properties, MARKER_KEY);
    bone_key = bone_key ? bone_key : new_key();
  }
  object_mark(ob, object_key);
  if (pchan) {
    bone_mark(ob, *pchan, bone_key);
  }

  IDProperty *pin = idprop::create_group(name).release();
  store_string(*pin, "object", ob.id.name + 2);
  store_string(*pin, "library", ob.id.lib ? ob.id.lib->id.name + 2 : "");
  store_string(*pin, "bone", bone.c_str());
  IDP_AddToGroup(pin, idprop::create("object_key", int32_t(object_key)).release());
  IDP_AddToGroup(pin, idprop::create("bone_key", int32_t(bone_key)).release());
  IDP_AddToGroup(group, pin);
  return true;
}

bool pins_clear(Scene &scene)
{
  IDProperty *root = IDP_ID_system_properties_get(&scene.id);
  if (!group_is_sound(root)) {
    return false;
  }
  IDProperty *group = IDP_GetPropertyFromGroup(root, PINS_KEY);
  if (!group) {
    return false;
  }
  IDP_FreeFromGroup(root, group);
  return true;
}

void pins_drop_copies(Main &bmain, const Scene &scene)
{
  MarkedObjects marked(bmain);
  for (const StoredPin &stored : pins_read(scene)) {
    Object *ob = nullptr;
    bPoseChannel *pchan = nullptr;
    if (!resolve(bmain, scene, marked, stored, ob, pchan)) {
      continue;
    }
    /* The pinned object, also when the bone moved to another one: that one is a copy of it after
     * separating, and must not keep its number. */
    Object *named = resolve_object(bmain, scene, marked, stored);
    for (Object *other : named ? marked.lookup(stored.object_key) : Span<Object *>()) {
      /* The number may be gone already, taken off for another bone of the same object. A full copy
       * of the scene has the same pins, its objects keep theirs. */
      if (other != named && object_marker(*other) == stored.object_key && in_scene(scene, *other))
      {
        marker_remove(IDP_ID_system_properties_get(&other->id));
      }
    }
    if (pchan && stored.bone_key != 0) {
      auto unmark = [&](Object &carrier, bPoseChannel &other) {
        if (&other != pchan && in_scene(scene, carrier) &&
            read_key(other.system_properties, MARKER_KEY) == stored.bone_key)
        {
          marker_remove(other.system_properties);
        }
      };
      if (ob != named) {
        /* The bone moved to another object. All bones were gathered to find it. */
        for (const MarkedBone &other : marked.lookup_bones(stored.bone_key)) {
          unmark(*other.ob, *other.pchan);
        }
      }
      else {
        /* A second bone with the number comes from a duplicate: of the bone in its own object, or
         * of the object, which copies the object's number too. Only those are searched, every
         * bone of every object costs about a millisecond per step in a crowd. */
        Vector<Object *> carriers(marked.lookup(stored.object_key));
        carriers.append_non_duplicates(ob);
        for (Object *carrier : carriers) {
          if (carrier->pose) {
            for (bPoseChannel &other : carrier->pose->chanbase) {
              unmark(*carrier, other);
            }
          }
        }
      }
    }
    /* Linked data may have been read again since it was marked (library reload). */
    if (ID_IS_LINKED(&ob->id) && ob == named) {
      object_mark(*ob, stored.object_key);
      if (pchan) {
        bone_mark(*ob, *pchan, stored.bone_key);
      }
    }
  }
}

void pins_refresh(Main &bmain)
{
  for (Scene &scene : bmain.scenes) {
    if (!ID_IS_EDITABLE(&scene.id)) {
      continue;
    }
    /* Also with Motion View off, when no step does it. */
    pins_drop_copies(bmain, scene);
    MarkedObjects marked(bmain);
    for (const StoredPin &stored : pins_read(scene)) {
      Object *ob = nullptr;
      bPoseChannel *pchan = nullptr;
      if (!resolve(bmain, scene, marked, stored, ob, pchan)) {
        continue;
      }
      /* The number the object has comes first, like in #pin_set: all pins of one object repeat it.
       * Pins of linked data made by an earlier version have no number yet, with a new one for each
       * only the last would fit the object, and the others would be lost with a library override.
       * A bone that moved to another object never takes the number of the object it left, which
       * may still have pins. */
      int object_key = object_marker(*ob);
      if (object_key == 0 && ob == resolve_object(bmain, scene, marked, stored)) {
        object_key = stored.object_key;
      }
      object_key = object_key ? object_key : new_key();
      int bone_key = stored.bone_key;
      if (pchan && bone_key == 0) {
        bone_key = read_key(pchan->system_properties, MARKER_KEY);
        bone_key = bone_key ? bone_key : new_key();
      }
      store_string(*stored.prop, "object", ob->id.name + 2);
      store_string(*stored.prop, "library", ob->id.lib ? ob->id.lib->id.name + 2 : "");
      store_key(*stored.prop, "object_key", object_key);
      object_mark(*ob, object_key);
      if (pchan) {
        store_string(*stored.prop, "bone", pchan->name);
        store_key(*stored.prop, "bone_key", bone_key);
        bone_mark(*ob, *pchan, bone_key);
      }
    }
  }
}

void pins_drop_dead(Main &bmain)
{
  for (Scene &scene : bmain.scenes) {
    if (!ID_IS_EDITABLE(&scene.id)) {
      continue;
    }
    MarkedObjects marked(bmain);
    for (const StoredPin &stored : pins_read(scene)) {
      if (!stored.library.empty()) {
        continue;
      }
      Object *ob = nullptr;
      bPoseChannel *pchan = nullptr;
      if (resolve(bmain, scene, marked, stored, ob, pchan)) {
        continue;
      }
      if (!ob || (!stored.bone.empty() && keeps_marker(*ob) && ob->pose)) {
        IDP_FreeFromGroup(pins_group(scene), stored.prop);
      }
    }
  }
}

bool enabled_get(const Scene &scene)
{
  const IDProperty *group = stored_group(scene);
  const IDProperty *prop = group ? IDP_GetPropertyFromGroup(group, ENABLED_KEY) : nullptr;
  return prop && read_number(*prop).value_or(0.0f) != 0.0f;
}

void enabled_store(Scene &scene, const bool value)
{
  /* Switching off what was never on leaves the scene as it is. */
  if (value != enabled_get(scene)) {
    store(scene, idprop::create_bool(ENABLED_KEY, value));
  }
}

void settings_read(const Scene &scene, Settings &r_settings)
{
  const Settings defaults;
  const IDProperty *group = stored_group(scene);
  for (const Field &field : fields) {
    const IDProperty *prop = group ? IDP_GetPropertyFromGroup(group, field.name) : nullptr;
    if (!prop && group && field.old_name) {
      prop = IDP_GetPropertyFromGroup(group, field.old_name);
    }
    const std::optional<float> number = prop ? read_number(*prop) : std::nullopt;
    if (const auto *member = std::get_if<bool Settings::*>(&field.member)) {
      r_settings.**member = number ? *number != 0.0f : defaults.**member;
    }
    else if (const auto *member = std::get_if<int Settings::*>(&field.member)) {
      r_settings.**member = number ? int(std::lround(std::clamp(*number, field.min, field.max))) :
                                     defaults.**member;
    }
    else if (const auto *member = std::get_if<float Settings::*>(&field.member)) {
      r_settings.**member = number ? std::clamp(*number, field.min, field.max) : defaults.**member;
    }
    else if (const auto *member = std::get_if<float3 Settings::*>(&field.member)) {
      float3 color = defaults.**member;
      if (prop && prop->type == IDP_ARRAY && prop->subtype == IDP_FLOAT && prop->len == 3) {
        const float *values = IDP_array_float_get(prop);
        for (int i = 0; i < 3; i++) {
          if (std::isfinite(values[i])) {
            color[i] = std::clamp(values[i], 0.0f, 1.0f);
          }
        }
      }
      r_settings.**member = color;
    }
  }
}

bool setting_store(Scene &scene, const StringRef name, const float value)
{
  if (name == ENABLED_KEY) {
    enabled_store(scene, value != 0.0f);
    return true;
  }
  for (const Field &field : fields) {
    if (name != field.name) {
      continue;
    }
    if (std::holds_alternative<bool Settings::*>(field.member)) {
      store(scene, idprop::create_bool(field.name, value != 0.0f));
    }
    else if (std::holds_alternative<int Settings::*>(field.member)) {
      store(scene,
            idprop::create(field.name,
                           int32_t(std::lround(std::clamp(value, field.min, field.max)))));
    }
    else if (std::holds_alternative<float Settings::*>(field.member)) {
      store(scene, idprop::create(field.name, std::clamp(value, field.min, field.max)));
    }
    else {
      return false;
    }
    return true;
  }
  return false;
}

bool setting_store_color(Scene &scene, const StringRef name, const float3 &value)
{
  for (const Field &field : fields) {
    if (name == field.name && std::holds_alternative<float3 Settings::*>(field.member)) {
      store(scene, idprop::create(field.name, Span<float>(&value.x, 3)));
      return true;
    }
  }
  return false;
}

/** The groups of all scenes by #ID::session_uid, null for a scene without one. Only filled between
 * the two callbacks of an undo. */
static Map<uint32_t, IDProperty *> &undo_kept()
{
  static Map<uint32_t, IDProperty *> kept;
  return kept;
}

void settings_undo_clear()
{
  for (IDProperty *group : undo_kept().values()) {
    if (group) {
      IDP_FreeProperty(group);
    }
  }
  undo_kept() = {};
}

void settings_undo_pre(Main &bmain)
{
  settings_undo_clear();
  for (Scene &scene : bmain.scenes) {
    if (!ID_IS_LINKED(&scene.id)) {
      const IDProperty *group = stored_group(scene);
      undo_kept().add(scene.id.session_uid, group ? IDP_CopyProperty(group) : nullptr);
    }
  }
}

void settings_undo_post(Main &bmain)
{
  for (Scene &scene : bmain.scenes) {
    IDProperty **kept = undo_kept().lookup_ptr(scene.id.session_uid);
    /* A scene that the undo brings back has the settings it was removed with. */
    if (!kept) {
      continue;
    }
    IDProperty *root = *kept ? IDP_ID_system_properties_ensure(&scene.id) :
                               IDP_ID_system_properties_get(&scene.id);
    if (!group_is_sound(root)) {
      continue;
    }
    if (IDProperty *old = IDP_GetPropertyFromGroup(root, SETTINGS_KEY)) {
      IDP_FreeFromGroup(root, old);
    }
    if (*kept) {
      IDP_AddToGroup(root, *kept);
      *kept = nullptr;
    }
  }
  settings_undo_clear();
}

}  // namespace blender::ed::motion_view
