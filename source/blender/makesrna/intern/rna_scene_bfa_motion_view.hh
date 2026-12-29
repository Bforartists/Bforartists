/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup RNA
 *
 * BFA - Motion View: `Scene.bfa_motion_view`, the settings of the live motion paths and onion
 * skins. BFA-only, included by rna_scene.cc alone, so that upstream file only gains an include and
 * one call.
 *
 * The properties have no DNA member: their callbacks read and write a system property group of the
 * scene, see anim_motion_view_settings.cc. None of them tags the depsgraph (the evaluated scene
 * has no use for them) and none is animatable.
 */

#pragma once

#ifdef RNA_RUNTIME

#  include <algorithm>
#  include <cstring>
#  include <string>

#  include "BKE_context.hh"

#  include "RNA_access.hh"
#  include "RNA_prototypes.hh"

#  include "ED_anim_motion_path.hh"
#  include "ED_anim_motion_view.hh"

namespace blender {

static PointerRNA rna_Scene_bfa_motion_view_get(PointerRNA *ptr)
{
  return RNA_pointer_create_with_parent(*ptr, RNA_BFAMotionView, ptr->data);
}

static std::optional<std::string> rna_BFAMotionView_path(const PointerRNA * /*ptr*/)
{
  return "bfa_motion_view";
}

static void rna_BFAMotionView_update(bContext *C, PointerRNA *ptr)
{
  ed::motion_view::settings_changed(C, *id_cast<Scene *>(ptr->owner_id));
}

static ed::motion_view::Settings rna_BFAMotionView_read(PointerRNA *ptr)
{
  ed::motion_view::Settings settings;
  ed::motion_view::settings_read(*id_cast<Scene *>(ptr->owner_id), settings);
  return settings;
}

static bool rna_BFAMotionView_enabled_get(PointerRNA *ptr)
{
  return ed::motion_view::enabled_get(*id_cast<Scene *>(ptr->owner_id));
}

static void rna_BFAMotionView_enabled_set(PointerRNA *ptr, const bool value)
{
  ed::motion_view::enabled_store(*id_cast<Scene *>(ptr->owner_id), value);
}

#  define BFA_MV_VALUE(identifier, member, type) \
    static type rna_BFAMotionView_##identifier##_get(PointerRNA *ptr) \
    { \
      return rna_BFAMotionView_read(ptr).member; \
    } \
    static void rna_BFAMotionView_##identifier##_set(PointerRNA *ptr, const type value) \
    { \
      ed::motion_view::setting_store( \
          *id_cast<Scene *>(ptr->owner_id), #identifier, float(value)); \
    }

#  define BFA_MV_COLOR(identifier, member) \
    static void rna_BFAMotionView_##identifier##_get(PointerRNA *ptr, float *values) \
    { \
      const float3 color = rna_BFAMotionView_read(ptr).member; \
      std::copy_n(&color.x, 3, values); \
    } \
    static void rna_BFAMotionView_##identifier##_set(PointerRNA *ptr, const float *values) \
    { \
      ed::motion_view::setting_store_color( \
          *id_cast<Scene *>(ptr->owner_id), #identifier, float3(values)); \
    }

BFA_MV_VALUE(paths, paths, bool)
BFA_MV_VALUE(dots, dots, bool)
BFA_MV_VALUE(ticks, ticks, bool)
BFA_MV_VALUE(keyframes, keys, bool)
BFA_MV_VALUE(path_edit, path_edit, bool)
BFA_MV_VALUE(path_handles, path_handles, bool)
BFA_MV_VALUE(smooth_radius, smooth_radius, float)
BFA_MV_VALUE(smooth_strength, smooth_strength, float)
BFA_MV_VALUE(path_color, path_color, int)
BFA_MV_VALUE(path_range, path_range, int)
BFA_MV_VALUE(path_before, path_before, int)
BFA_MV_VALUE(path_after, path_after, int)
BFA_MV_VALUE(path_alpha, path_alpha, float)
BFA_MV_VALUE(path_thickness, path_thickness, float)
BFA_MV_VALUE(speed_scale, speed_scale, float)
BFA_MV_VALUE(focus_active, focus_active, bool)
BFA_MV_VALUE(focus_above, focus_above, int)
BFA_MV_VALUE(max_objects, max_objects, int)
BFA_MV_VALUE(max_frames, max_frames, int)
BFA_MV_VALUE(ghosts, ghosts, bool)
BFA_MV_VALUE(hover_ghost, hover_ghost, bool)
BFA_MV_VALUE(show_all, show_all, bool)
BFA_MV_VALUE(ghost_show_on, ghost_show_on, int)
BFA_MV_VALUE(ghost_objects, ghost_objects, int)
BFA_MV_VALUE(ghosts_before, ghosts_before, int)
BFA_MV_VALUE(ghosts_after, ghosts_after, int)
BFA_MV_VALUE(ghost_step, ghost_step, int)
BFA_MV_VALUE(show_all_max, show_all_max, int)
BFA_MV_VALUE(ghosts_playback, ghosts_playback, bool)
BFA_MV_VALUE(ghost_opacity, ghost_opacity, float)
BFA_MV_VALUE(ghost_fade, ghost_fade, bool)
BFA_MV_VALUE(ghost_falloff, ghost_falloff, float)
BFA_MV_VALUE(heat_ghosts, heat_ghosts, bool)
BFA_MV_VALUE(ghost_custom_colors, ghost_custom_colors, bool)
BFA_MV_COLOR(ghost_color_before, ghost_before)
BFA_MV_COLOR(ghost_color_after, ghost_after)
BFA_MV_VALUE(ghost_subdiv_cap, ghost_subdiv_cap, int)
BFA_MV_VALUE(ghost_shading, ghost_shading, int)
BFA_MV_VALUE(mesh_budget_mb, mesh_budget_mb, int)
BFA_MV_VALUE(status_text, status_text, bool)
BFA_MV_VALUE(pick_radius, pick_radius, float)
BFA_MV_VALUE(rotation_axes, rotation_axes, bool)
BFA_MV_VALUE(rotation_axes_size, rotation_axes_size, float)
BFA_MV_VALUE(rotation_axis_x, rotation_axis_x, bool)
BFA_MV_VALUE(rotation_axis_y, rotation_axis_y, bool)
BFA_MV_VALUE(rotation_axis_z, rotation_axis_z, bool)
BFA_MV_VALUE(tracer_color, tracer_color, int)
BFA_MV_VALUE(rotation_range, rotation_range, int)
BFA_MV_VALUE(rotation_frames, rotation_frames, int)
BFA_MV_VALUE(axis_tracers, axis_tracers, bool)
BFA_MV_VALUE(hover_fade_in, hover_fade_in, float)
BFA_MV_VALUE(hover_fade_out, hover_fade_out, float)
BFA_MV_VALUE(onion_fade, onion_fade, float)

#  undef BFA_MV_VALUE
#  undef BFA_MV_COLOR

static bool rna_BFAMotionView_point_pinned_get(PointerRNA * /*ptr*/)
{
  return ed::motion_view::menu_point_pinned();
}

static void rna_BFAMotionView_notices_get(PointerRNA *ptr, char *value)
{
  const std::string text = ed::motion_view::notices_get(*id_cast<Scene *>(ptr->owner_id));
  strcpy(value, text.c_str());
}

static int rna_BFAMotionView_notices_length(PointerRNA *ptr)
{
  return int(ed::motion_view::notices_get(*id_cast<Scene *>(ptr->owner_id)).size());
}

}  // namespace blender

#else

namespace blender {

/* The defaults repeat those of #ed::motion_view::Settings, the ranges those of its field table. */

#  define BFA_MV_PROP(builder, identifier, name, tooltip) \
    srna.builder(#identifier) \
        .funcs("rna_BFAMotionView_" #identifier "_get", "rna_BFAMotionView_" #identifier "_set") \
        .animatable(false) \
        .no_deg_update() \
        .context_update() \
        .label(name) \
        .description(tooltip) \
        .update(NC_SCENE, "rna_BFAMotionView_update")

#  define BFA_MV_BOOL(identifier, value, name, tooltip) \
    srna.add_bool(#identifier) \
        .funcs("rna_BFAMotionView_" #identifier "_get", "rna_BFAMotionView_" #identifier "_set") \
        .default_value(value) \
        .animatable(false) \
        .no_deg_update() \
        .context_update() \
        .label(name) \
        .description(tooltip) \
        .update(NC_SCENE, "rna_BFAMotionView_update")

#  define BFA_MV_INT(identifier, value, low, high, softhigh, name, tooltip) \
    srna.add_int(#identifier) \
        .funcs("rna_BFAMotionView_" #identifier "_get", "rna_BFAMotionView_" #identifier "_set") \
        .range(low, high) \
        .soft_range(low, softhigh) \
        .default_value(value) \
        .animatable(false) \
        .no_deg_update() \
        .context_update() \
        .label(name) \
        .description(tooltip) \
        .update(NC_SCENE, "rna_BFAMotionView_update")

#  define BFA_MV_FLOAT(identifier, subtype, value, low, high, softhigh, name, tooltip) \
    srna.add_float(#identifier, subtype) \
        .funcs("rna_BFAMotionView_" #identifier "_get", "rna_BFAMotionView_" #identifier "_set") \
        .range(low, high) \
        .soft_range(low, softhigh) \
        .step(1) \
        .precision(2) \
        .default_value(value) \
        .animatable(false) \
        .no_deg_update() \
        .context_update() \
        .label(name) \
        .description(tooltip) \
        .update(NC_SCENE, "rna_BFAMotionView_update")

#  define BFA_MV_COLOR_PROP(identifier, value, name, tooltip) \
    srna.add_float_array(#identifier, 3, PROP_COLOR_GAMMA) \
        .funcs("rna_BFAMotionView_" #identifier "_get", "rna_BFAMotionView_" #identifier "_set") \
        .range(0.0f, 1.0f) \
        .default_value(Span<float>(value, 3)) \
        .animatable(false) \
        .no_deg_update() \
        .context_update() \
        .label(name) \
        .description(tooltip) \
        .update(NC_SCENE, "rna_BFAMotionView_update")

static void rna_def_bfa_motion_view(BlenderRNA *brna, rna::StructBuilder &scene)
{
  static const EnumPropertyItem path_color_items[] = {
      {0, "SPEED", 0, "Speed", "Slow is cool, fast is warm"},
      {1, "EVENNESS", 0, "Evenness", "Smooth is green, jumpy is red"},
      {2, "PLAIN", 0, "Plain", "One color for the whole path"},
  };
  static const EnumPropertyItem show_on_items[] = {
      {0, "FRAMES", 0, "Frames", "Onion skins every few frames"},
      {1, "KEYFRAMES", 0, "Keyframes", "Onion skins at the keyframes"},
  };
  static const EnumPropertyItem objects_items[] = {
      {0, "ACTIVE", 0, "Active", "Only the active object or character"},
      {1, "SELECTED", 0, "Selected", "Every selected object or character, up to Max Objects"},
  };
  static const EnumPropertyItem path_range_items[] = {
      {0, "SCENE", 0, "Scene Range", "The whole playback range"},
      {1, "AROUND", 0, "Around Frame", "Only frames near the current frame"},
  };
  static const EnumPropertyItem tracer_color_items[] = {
      {0, "AXIS", 0, "Axis", "The X, Y and Z colors of the theme"},
      {1, "PATH", 0, "Path", "Colored like the motion paths, by the motion of each tracer"},
  };
  static const EnumPropertyItem rotation_range_items[] = {
      {0, "AROUND", 0, "Around Frame", "Fading out from the current and the hovered frame"},
      {1, "PATH", 0, "Whole Path", "Along the whole path"},
  };
  static const EnumPropertyItem subdiv_items[] = {
      {-1, "SCENE", 0, "As in Scene", "Use the viewport subdivision of the modifiers"},
      {0, "0", 0, "Off", "No Subdivision Surface or Multires levels"},
      {1, "1", 0, "1", ""},
      {2, "2", 0, "2", ""},
      {3, "3", 0, "3", ""},
  };
  static const EnumPropertyItem shading_items[] = {
      {0, "SMOOTH", 0, "Smooth", "Shade with the normals of the mesh"},
      {1, "FLAT", 0, "Flat", "Show the faces, uses less memory and fills the cache faster"},
  };
  const float before[3] = {0.25f, 0.55f, 1.0f};
  const float after[3] = {1.0f, 0.55f, 0.15f};

  rna::StructBuilder srna = rna::add_struct(brna, "BFAMotionView");
  srna.label("Motion View")
      .description("Settings of the live motion paths and onion skins")
      .path_func("rna_BFAMotionView_path")
      /* View settings are no undo steps, see anim_motion_view_settings.cc. */
      .undo(false);

  BFA_MV_BOOL(enabled,
              false,
              "Motion View",
              "Show live motion paths and onion skins of the selected bones or objects");

  BFA_MV_BOOL(paths,
              true,
              "Motion Paths",
              "Live motion paths of the selected bones or objects, updated as you edit");
  BFA_MV_PROP(add_enum, path_color, "Color By", "What the color of a path shows")
      .items(path_color_items)
      .default_value(0);
  BFA_MV_PROP(add_enum, path_range, "Range", "Which frames the paths cover")
      .items(path_range_items)
      .default_value(0);
  BFA_MV_INT(
      path_before, 24, 0, 10000, 250, "Before", "Frames of the path before the current frame");
  BFA_MV_INT(path_after, 24, 0, 10000, 250, "After", "Frames of the path after the current frame");
  BFA_MV_FLOAT(
      path_alpha, PROP_FACTOR, 1.0f, 0.05f, 1.0f, 1.0f, "Opacity", "Opacity of the paths");
  BFA_MV_FLOAT(path_thickness,
               PROP_NONE,
               2.0f,
               1.0f,
               10.0f,
               10.0f,
               "Thickness",
               "Thickness of the path line");
  BFA_MV_BOOL(dots, true, "Frame Dots", "A dot at every frame");
  BFA_MV_BOOL(ticks,
              true,
              "Spacing Ticks",
              "A short mark across the path at every frame, so the spacing reads as timing");
  BFA_MV_BOOL(keyframes, true, "Keyframes", "Points where the keyframes are");
  BFA_MV_BOOL(path_edit,
              true,
              "Edit Paths",
              "Click and drag the keyframe points of the paths to change the animation");
  BFA_MV_BOOL(path_handles, true, "Handles", "Tangent handles of the selected keyframe points");
  BFA_MV_FLOAT(smooth_radius,
               PROP_PIXEL,
               80.0f,
               5.0f,
               500.0f,
               200.0f,
               "Brush Radius",
               "Size of the smooth brush. The mouse wheel changes it while brushing");
  BFA_MV_FLOAT(smooth_strength,
               PROP_FACTOR,
               0.5f,
               0.0f,
               1.0f,
               1.0f,
               "Strength",
               "How much one pass of the smooth brush evens out the keys");
  BFA_MV_FLOAT(speed_scale,
               PROP_NONE,
               0.0f,
               0.0f,
               1000.0f,
               10.0f,
               "Speed Scale",
               "Distance per frame that gets the warmest color, 0 is automatic");

  BFA_MV_BOOL(ghosts, true, "Onion Skin", "See-through copies of the character at other frames");
  BFA_MV_PROP(add_enum,
              ghost_show_on,
              "Show On",
              "Where the onion skins are. With Keyframes, Before and After count keys")
      .items(show_on_items)
      .default_value(0);
  BFA_MV_PROP(add_enum, ghost_objects, "Objects", "Which objects get onion skins")
      .items(objects_items)
      .default_value(0);
  BFA_MV_INT(
      ghosts_before, 3, 0, 50, 12, "Before", "Number of onion skins before the current frame");
  BFA_MV_INT(ghosts_after, 3, 0, 50, 12, "After", "Number of onion skins after the current frame");
  BFA_MV_INT(ghost_step, 2, 1, 100, 24, "Frame Step", "Frames between two onion skins");
  BFA_MV_BOOL(show_all,
              false,
              "Show All",
              "Onion skins along the whole range instead of around one frame");
  BFA_MV_INT(show_all_max,
             40,
             2,
             200,
             100,
             "Limit",
             "Most onion skins shown at once. A longer range gets bigger steps");
  BFA_MV_BOOL(hover_ghost,
              true,
              "Show on Hover",
              "Show the onion skin of the frame under the mouse on a path");
  BFA_MV_FLOAT(ghost_opacity,
               PROP_FACTOR,
               0.45f,
               0.02f,
               1.0f,
               1.0f,
               "Opacity",
               "Opacity of the onion skins");
  BFA_MV_BOOL(
      ghost_fade, true, "Fade Far Frames", "Onion skins fade the further they are in time");
  BFA_MV_FLOAT(ghost_falloff,
               PROP_FACTOR,
               0.6f,
               0.0f,
               0.95f,
               0.95f,
               "Falloff",
               "How much weaker the farthest onion skin is");
  BFA_MV_BOOL(
      heat_ghosts, false, "Heat Map", "Tint onion skins with the path color of their frame");
  BFA_MV_BOOL(ghost_custom_colors,
              false,
              "Custom Colors",
              "Use your own colors instead of the frame colors of the theme");
  BFA_MV_COLOR_PROP(
      ghost_color_before, before, "Before", "Color of the onion skins before the current frame");
  BFA_MV_COLOR_PROP(
      ghost_color_after, after, "After", "Color of the onion skins after the current frame");
  BFA_MV_BOOL(ghosts_playback,
              false,
              "Show During Playback",
              "Keep the onion skins visible while the animation plays");
  BFA_MV_PROP(add_enum,
              ghost_subdiv_cap,
              "Subdivision",
              "Highest level of Subdivision Surface and Multires modifiers in the onion skins, "
              "lower is faster. The scene and its objects are not changed")
      .items(subdiv_items)
      .default_value(-1);
  BFA_MV_PROP(add_enum, ghost_shading, "Shading", "How the onion skins are shaded")
      .items(shading_items)
      .default_value(0);
  BFA_MV_INT(mesh_budget_mb,
             256,
             0,
             65536,
             4096,
             "Memory (MB)",
             "Memory for all onion skins together, 0 is no limit");
  BFA_MV_BOOL(focus_active,
              true,
              "Focus on Active",
              "With many paths, draw only the active and pinned ones in full and the others faint "
              "until the mouse is on them");
  BFA_MV_INT(focus_above,
             12,
             1,
             10000,
             100,
             "Above Paths",
             "With more paths than this, only the path of the active bone or object and pinned "
             "paths are drawn in full, faint ones keep the marks of selected keyframe points");
  BFA_MV_INT(max_objects, 32, 1, 256, 256, "Max Objects", "Most objects that get paths at once");
  BFA_MV_INT(max_frames,
             300,
             10,
             100000,
             2000,
             "Max Frames",
             "Most frames of a path shown at once. A longer range is shown around the current "
             "frame only");
  BFA_MV_BOOL(status_text,
              true,
              "Cache Status",
              "Show at the top left of the viewport how far the motion cache is filled and why "
              "something has no path or onion skin");
  BFA_MV_FLOAT(pick_radius,
               PROP_PIXEL,
               14.0f,
               4.0f,
               64.0f,
               64.0f,
               "Pick Radius",
               "How close the mouse must be to a path point to pick it");

  BFA_MV_BOOL(rotation_axes,
              false,
              "Rotation Axes",
              "Show how the bone or object is turned: axes at the keyframe points, at the "
              "current frame and at the frame under the mouse");
  BFA_MV_FLOAT(rotation_axes_size,
               PROP_PIXEL,
               20.0f,
               4.0f,
               128.0f,
               64.0f,
               "Axis Size",
               "Length of the rotation axes, the tracers run through their tips");
  BFA_MV_BOOL(rotation_axis_x, true, "X", "Show the X axis and its tracer");
  BFA_MV_BOOL(rotation_axis_y, true, "Y", "Show the Y axis and its tracer");
  BFA_MV_BOOL(rotation_axis_z, true, "Z", "Show the Z axis and its tracer");
  BFA_MV_BOOL(axis_tracers,
              false,
              "Tracers",
              "Paths of the tips of the axes of the bone or object, so that a turn shows as arcs");
  BFA_MV_PROP(add_enum, tracer_color, "Color", "How the axis tracers are colored")
      .items(tracer_color_items)
      .default_value(0);
  BFA_MV_PROP(add_enum, rotation_range, "Range", "Where the rotation axes and tracers are drawn")
      .items(rotation_range_items)
      .default_value(0);
  BFA_MV_INT(
      rotation_frames,
      8,
      1,
      500,
      60,
      "Frames",
      "Frames with rotation axes and tracers before and after the current and the hovered frame");
  BFA_MV_FLOAT(hover_fade_in,
               PROP_TIME_ABSOLUTE,
               0.35f,
               0.0f,
               2.0f,
               2.0f,
               "Hover Fade In",
               "Seconds the highlighted onion skin takes to appear");
  BFA_MV_FLOAT(hover_fade_out,
               PROP_TIME_ABSOLUTE,
               0.5f,
               0.0f,
               2.0f,
               2.0f,
               "Hover Fade Out",
               "Seconds the highlighted onion skin takes to go away");
  BFA_MV_FLOAT(onion_fade,
               PROP_TIME_ABSOLUTE,
               0.3f,
               0.0f,
               2.0f,
               2.0f,
               "Transition Time",
               "Seconds onion skins take to appear and go away");

  /* For the menu of a path point, which has the point only in C++. */
  srna.add_bool("point_pinned")
      .funcs("rna_BFAMotionView_point_pinned_get")
      .editable(false)
      .label("Path Pinned")
      .description("The path the point menu was opened on is pinned");

  srna.add_string("notices")
      .funcs("rna_BFAMotionView_notices_get", "rna_BFAMotionView_notices_length", nullptr)
      .editable(false)
      .label("Info");

  scene.add_pointer("bfa_motion_view")
      .struct_type("BFAMotionView")
      .funcs("rna_Scene_bfa_motion_view_get")
      .editable(false)
      .label("Motion View")
      .description("Settings of the live motion paths and onion skins");
}

#  undef BFA_MV_PROP
#  undef BFA_MV_COLOR_PROP
#  undef BFA_MV_BOOL
#  undef BFA_MV_INT
#  undef BFA_MV_FLOAT

}  // namespace blender

#endif
