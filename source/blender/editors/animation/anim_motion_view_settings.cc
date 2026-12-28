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
 */

#include <algorithm>
#include <cmath>
#include <variant>

#include "DNA_ID.h"
#include "DNA_scene_types.h"

#include "BLI_listbase.hh"
#include "BLI_map.hh"

#include "BKE_idprop.hh"
#include "BKE_main.hh"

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
    {"max_objects", &Settings::max_objects, 1, 256},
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

}  // namespace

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
