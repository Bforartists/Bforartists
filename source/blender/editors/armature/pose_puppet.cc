/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * Puppet pose tool (BFA).
 *
 * Operator shell of the native Puppet tool of Pose Mode (issue #7367, slice 1). The operator
 * owns the tool settings (mode, fine, level, auto level, elastic, hands): the Tool Settings
 * header reads and writes them through `tool.operator_properties("pose.puppet")`, so they follow
 * the tool in every window.
 *
 * Slice 1 poses nothing: `invoke` passes the event on, so selection and navigation keep working.
 * Later slices attach at the marked hooks:
 * - slice 2: picking and highlight (what is under the pointer),
 * - slice 3: the C++ body solver, run from the modal part of this operator,
 * - slice 4: level and scale, slice 5: face, fingers and bend, slice 6: contacts.
 *
 * The behaviour reference is the prototype specification kept with the issue; this file must not
 * copy the prototype's window-manager properties or its modal-in-Python design.
 *
 * Rules for everyone who extends this file:
 * - Settings are per workspace, not global: they live in the `bToolRef` of the tool (as
 *   IDProperties saved in the .blend), so Layout and Animation keep their own Level and Elastic.
 *   The operator's own `op->ptr` is only a copy. A modal that changes a setting while it runs
 *   (Ctrl+wheel level, Full Body) must write it back with #pose_puppet_tool_settings_store.
 * - Property names and enum identifiers are stored in files. Never rename or drop one without
 *   versioning code, and never renumber the enum values below.
 * - Level and Auto are tied together by the update callbacks (see #pose_puppet_level_update):
 *   "Full Body" is not a setting, it is a level of 100.
 */

#include <cstdio>

#include "BKE_context.hh"
#include "BKE_report.hh"
#include "BKE_screen.hh"

#include "BLI_listbase.hh"
#include "BLI_utildefines.hh"
#include "BLT_translation.hh"

#include "DNA_screen_types.h"
#include "DNA_view3d_types.h"
#include "DNA_windowmanager_types.h"
#include "DNA_workspace_types.h"

#include "RNA_access.hh"
#include "RNA_builder.hh"

#include "WM_api.hh"
#include "WM_toolsystem.hh"
#include "WM_types.hh"

#include "ED_screen.hh"

#include "UI_resources.hh"

#include "armature_intern.hh"
#include "puppet_hud.hh"  /* BFA - Level pop-up (#7368) */
#include "puppet_pick.hh" /* BFA - Level step reads the hover (#7368) */
#include "puppet_scan.hh" /* BFA - Level rule and tool settings access (#7368) */

namespace blender {

/* -------------------------------------------------------------------- */
/** \name Puppet Operator
 * \{ */

/**
 * What a drag does. The header buttons set this, the gesture keymap overrides it per gesture.
 * The values are stored in .blend files (tool settings) and keymaps: never renumber them.
 */
enum ePuppetMode {
  PUPPET_MODE_MOVE = 0,
  PUPPET_MODE_ROTATE = 1,
  PUPPET_MODE_SCALE = 2,
  PUPPET_MODE_BEND = 3,
  PUPPET_MODE_TWIST = 4,
  PUPPET_MODE_SMOOTH = 5,
};

/** Who moves the hands: the puppet solver, or the rig's own hand controls (stored, never
 * renumber). */
enum ePuppetHands {
  PUPPET_HANDS_PUPPET = 0,
  PUPPET_HANDS_CONTROLS = 1,
};

static const EnumPropertyItem prop_puppet_mode_items[] = {
    {PUPPET_MODE_MOVE,
     "MOVE",
     ICON_TRANSFORM_MOVE,
     "Move",
     "Drag a part of the body and the rest follows"},
    {PUPPET_MODE_ROTATE,
     "ROTATE",
     ICON_TRANSFORM_ROTATE,
     "Rotate",
     "Turn the part under the pointer around its joint"},
    {PUPPET_MODE_SCALE,
     "SCALE",
     ICON_TRANSFORM_SCALE,
     "Scale",
     "Make the part under the pointer bigger or smaller"},
    {PUPPET_MODE_BEND, "BEND", ICON_BEND, "Bend", "Bend a bendy part, like a tail or a spine"},
    /* The yellow screw icon, the one the prototype used for Twist. */
    {PUPPET_MODE_TWIST, "TWIST", ICON_MOD_SCREW, "Twist", "Twist the part along its own length"},
    {PUPPET_MODE_SMOOTH,
     "SMOOTH",
     ICON_MOD_SMOOTH,
     "Smooth",
     "Paint over the pose to even out sudden changes between neighbouring parts"},
};

static const EnumPropertyItem prop_puppet_hands_items[] = {
    {PUPPET_HANDS_PUPPET,
     "PUPPET",
     0,
     "Puppet",
     "The puppet moves the hands and the arms follow, whatever controls the rig has"},
    {PUPPET_HANDS_CONTROLS,
     "CONTROLS",
     0,
     "Controls",
     "Dragging a hand moves the hand control of the rig, like grabbing it yourself"},
};

static bool pose_puppet_poll(bContext *C)
{
  /* Pose Mode only (not weight paint with a pose armature), on whichever armature is active. */
  return ED_operator_posemode_exclusive(C);
}

static wmOperatorStatus pose_puppet_invoke(bContext * /*C*/,
                                           wmOperator * /*op*/,
                                           const wmEvent * /*event*/)
{
  /* Slice 2a (#7368): hover and highlight are the gizmo `VIEW3D_GGT_puppet_preselect`
   * (`puppet_highlight.cc`), not this operator; `puppet_pick` there gives the section under the
   * pointer for the HOOKs below.
   * HOOK (slice 3): start the body solver and become modal here, reading `mode`, `fine`, `level`,
   * `auto_level`, `elastic` and `hands` from the operator properties. The modal ends on the
   * release of the button that started it (store `event->type` at invoke) and accepts a start
   * on a press as well as on a drag: Industry Compatible copies every drag item of this tool to
   * MIDDLEMOUSE PRESS (plain, Ctrl, Shift), see the keymap comments in
   * `keymap_data/industry_compatible_data.py`. On macOS the modal must read OSKEY, not Ctrl, when
   * it re-reads the modifiers mid-drag, as the Bforartists-macOS keymap uses Cmd.
   * HOOK (slice 3): the status bar line with every gesture ("Drag: move, Ctrl-drag: rotate ...")
   * is set while modal with `ED_workspace_status_text`. Outside the modal the status bar only
   * shows what Blender derives from the keymap (one slot per mouse button), with the name from
   * #pose_puppet_get_name.
   *
   * RULE (slice 2): pass through (return OPERATOR_PASS_THROUGH) when nothing is picked under the
   * pointer. Without it the gestures of this tool shadow the selection and 3D cursor bindings of
   * the 3D View keymap as soon as the operator acts: lasso select (Ctrl + right drag in
   * Bforartists, Ctrl + tool mouse drag in Blender), the 3D cursor drag (Alt + right drag in
   * Bforartists) and box/lasso select (plain and Shift drag). Starting these from empty space
   * must keep working.
   *
   * RULE (#7368, BFA): never act on #puppet_hover() while `preview_only` is set. That hover is
   * only kept for the highlight preview while the pointer is on the strip of the view under its
   * header, it is not the part under the pointer (Ctrl + wheel already ignores it). The press must
   * pick at its own position, or pass through when that is empty.
   *
   * Until then the event goes on, so click selection and view navigation behave as before. */
  return OPERATOR_PASS_THROUGH;
}

static wmOperatorStatus pose_puppet_exec(bContext * /*C*/, wmOperator * /*op*/)
{
  /* Nothing to pose yet (slice 1). */
  return OPERATOR_CANCELLED;
}

/**
 * Name for the status bar and keymap listings. A keymap item that sets `mode` (Ctrl + right drag
 * is Scale, Alt + right drag is Bend, ...) shows the label of the mode instead of "Puppet".
 * Items without `mode` (the plain drag follows the header) keep the operator name.
 */
static std::string pose_puppet_get_name(wmOperatorType * /*ot*/, PointerRNA *ptr)
{
  if (!RNA_struct_property_is_set(ptr, "mode")) {
    return "";
  }
  const int mode = RNA_enum_get(ptr, "mode");
  for (const EnumPropertyItem &item : prop_puppet_mode_items) {
    if (item.value == mode) {
      return CTX_IFACE_(BLT_I18NCONTEXT_OPERATOR_DEFAULT, item.name);
    }
  }
  return "";
}

/**
 * Level and Auto are tied (spec: "Full Body is always a level of 100", "moving the level below
 * 100 releases Full Body, Home and Auto go back to automatic"):
 * - setting the level by hand (slider, keymap, Python) switches Auto off,
 * - switching Auto on while the level is 100 (Full Body) puts the level back to its default, so
 *   Full Body does not stay lit with an automatic level.
 * Both run as RNA update callbacks, so they fire for edits through the UI, Python, and for
 * anything that writes a pointer to these operator properties: a Puppet keymap item edited in
 * Preferences > Keymap (editing its Level stores auto_level = false in the item), and operator
 * keyword arguments, which are assigned in the order given (`auto_level=True, level=30` ends with
 * Auto off, `level=30, auto_level=True` with Auto on). The solver writes the automatic level back
 * with plain `RNA_int_set`, which does not fire them.
 */
static void pose_puppet_level_update(Main * /*bmain*/, Scene * /*scene*/, PointerRNA *ptr)
{
  RNA_boolean_set(ptr, "auto_level", false);
  /* Part 2b-1 (#7368): the highlight depends on Level, so the 3D views draw again. */
  WM_main_add_notifier(NC_SPACE | ND_SPACE_VIEW3D, nullptr);
  /* BFA - the slider moved: show the Level pop-up in the 3D view, the tool settings can be hidden
   * (#7368). */
  puppet_hud_level_show_from_panel();
}

static void pose_puppet_auto_level_update(Main * /*bmain*/, Scene * /*scene*/, PointerRNA *ptr)
{
  if (RNA_boolean_get(ptr, "auto_level") && RNA_int_get(ptr, "level") >= 100) {
    PropertyRNA *prop = RNA_struct_find_property(ptr, "level");
    RNA_int_set(ptr, "level", RNA_property_int_get_default(ptr, prop));
  }
  /* Part 2b-1 (#7368): the highlight depends on Auto, so the 3D views draw again. */
  WM_main_add_notifier(NC_SPACE | ND_SPACE_VIEW3D, nullptr);
  puppet_hud_level_show_from_panel(); /* BFA - Level pop-up (#7368) */
}

static void pose_puppet_hands_update(Main * /*bmain*/, Scene * /*scene*/, PointerRNA * /*ptr*/)
{
  /* Part 2b-1 (#7368): who moves the hands changes what a finger lights (prefer body). */
  WM_main_add_notifier(NC_SPACE | ND_SPACE_VIEW3D, nullptr);
}

void POSE_OT_puppet(wmOperatorType *ot)
{
  /* Identifiers. */
  ot->name = "Puppet";
  ot->idname = "POSE_OT_puppet";
  ot->description =
      "Pose the whole body by dragging the part you want to move, and the rest of the body "
      "follows";

  /* Callbacks. */
  ot->invoke = pose_puppet_invoke;
  ot->exec = pose_puppet_exec;
  ot->poll = pose_puppet_poll;
  ot->get_name = pose_puppet_get_name;

  /* Flags. Not undoable and not blocking yet: it does not change the pose. */
  ot->flag = OPTYPE_REGISTER;

  /* Properties: these are the tool settings. */
  rna::StructBuilder srna = ot->srna;

  srna.add_enum("mode")
      .label("Mode")
      .description("What dragging does")
      .items(prop_puppet_mode_items)
      .default_value(PUPPET_MODE_MOVE);

  /* Own translation context: the plain "Fine" of Blender means thin, good or finished in several
   * languages, here it means precise (fine control). Python draws it without a text so this
   * context is the one used. */
  srna.add_bool("fine")
      .label("Fine")
      .translation_context(BLT_I18NCONTEXT_ID_ARMATURE)
      .description(
          "Move a quarter as far as the mouse does, for small precise changes (hold Shift "
          "to do the same)")
      .default_value(false);

  /* An integer percentage on purpose: a slider nudges a float by a fixed 0.01 on Ctrl+wheel (the
   * `step` of a float is ignored there, only number fields use it), so a float level moved by a
   * hundredth of a percent per notch and still switched Auto off. An integer moves one percent. */
  srna.add_int("level", PROP_PERCENTAGE)
      .label("Level")
      .description(
          "How much of the body takes part: low moves only the part you grab, high moves "
          "more of the body, 100% moves the whole body")
      .range(0, 100)
      .default_value(50)
      .update(pose_puppet_level_update);

  srna.add_bool("auto_level")
      .label("Auto")
      .description("Pick the level automatically from the part you grab")
      .default_value(true)
      .update(pose_puppet_auto_level_update);

  srna.add_float("elastic", PROP_FACTOR)
      .label("Elastic")
      .description("How much the rest of the body follows when you pull a hand or a foot")
      .range(0.0f, 1.0f)
      .default_value(0.4f);

  srna.add_enum("hands")
      .label("Hands")
      .description("Who moves the hands")
      .items(prop_puppet_hands_items)
      .default_value(PUPPET_HANDS_PUPPET)
      .update(pose_puppet_hands_update);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Tool Settings Access
 * \{ */

/** The settings of the Puppet tool of the active area, false when another tool is active. */
static bool puppet_tool_settings_get(const bContext *C,
                                     PointerRNA *r_ptr,
                                     const bool create = true)
{
  bToolRef *tref = WM_toolsystem_ref_from_context(C);
  if (tref == nullptr || !STREQ(tref->idname, "builtin.puppet")) {
    return false;
  }
  wmOperatorType *ot = WM_operatortype_find("POSE_OT_puppet", false);
  if (ot == nullptr) {
    return false;
  }
  if (!create) {
    /* BFA - drawing code: read what is stored, never create the stored group (#7368). Nothing
     * stored: false, the caller uses the defaults the struct holds (equal to the RNA defaults). */
    return WM_toolsystem_ref_properties_get_from_operator(tref, ot, r_ptr);
  }
  WM_toolsystem_ref_properties_ensure_from_operator(tref, ot, r_ptr);
  return true;
}

void pose_puppet_tool_settings_store(bContext *C, wmOperator *op)
{
  /* HOOK (slice 3 and 4): the modal calls this when a setting changed while it runs (Ctrl+wheel
   * level, automatic level picked from the grabbed part), then the header shows the new value.
   * `mode` is left out on purpose: a keymap item may override it for one gesture only. */
  PointerRNA tool_ptr;
  if (!puppet_tool_settings_get(C, &tool_ptr)) {
    return;
  }
  RNA_int_set(&tool_ptr, "level", RNA_int_get(op->ptr, "level"));
  RNA_boolean_set(&tool_ptr, "auto_level", RNA_boolean_get(op->ptr, "auto_level"));
  RNA_boolean_set(&tool_ptr, "fine", RNA_boolean_get(op->ptr, "fine"));
  RNA_float_set(&tool_ptr, "elastic", RNA_float_get(op->ptr, "elastic"));
  RNA_enum_set(&tool_ptr, "hands", RNA_enum_get(op->ptr, "hands"));
  WM_main_add_notifier(NC_SPACE | ND_SPACE_VIEW3D, nullptr);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Display Settings (part 2b-2, #7368)
 *
 * How the highlight looks (Soft or Crisp, Highlight opacity, ...) is stored as the properties of a
 * second, hidden operator type held in the tool of the workspace, next to `pose.puppet`: the same
 * mechanism as the tool settings (saved in the file, per workspace and mode, no DNA, no change to
 * the overlay data), and the Overlays popover draws them (`space_puppet.py`, #7368). It is a
 * property holder only: its poll never passes, so it cannot be run or appear in any menu. Why not
 * more properties on `pose.puppet`: keymap items and the operator the solver reads (slice 3) would
 * carry settings that are not theirs.
 * \{ */

enum ePuppetHighlightStyle {
  PUPPET_STYLE_SOFT = 0,
  PUPPET_STYLE_CRISP = 1,
};

static const EnumPropertyItem prop_puppet_style_items[] = {
    {PUPPET_STYLE_SOFT,
     "SOFT",
     0,
     "Soft",
     "A gradient: stronger where the control moves the skin more"},
    {PUPPET_STYLE_CRISP,
     "CRISP",
     0,
     "Crisp",
     "The same gradient with a firmer, rounded edge and an outline (set with Tightness)"},
};

/** The highlight is drawn in every 3D view, so a change redraws them all. */
static void pose_puppet_display_update(Main * /*bmain*/, Scene * /*scene*/, PointerRNA * /*ptr*/)
{
  WM_main_add_notifier(NC_SPACE | ND_SPACE_VIEW3D, nullptr);
}

static bool pose_puppet_display_poll(bContext * /*C*/)
{
  /* A property holder, never run. */
  return false;
}

void POSE_OT_puppet_display(wmOperatorType *ot)
{
  /* Identifiers. */
  ot->name = "Puppet Display";
  ot->idname = "POSE_OT_puppet_display";
  ot->description = "How the Puppet highlight looks (shown in the Overlays popover)";

  /* Callbacks. */
  ot->poll = pose_puppet_display_poll;

  /* Flags. Holds settings only. */
  ot->flag = OPTYPE_INTERNAL;

  /* Properties: the display settings. Names are the prototype's, the defaults are the shared
   * constants of #PuppetDisplay (puppet_scan.hh) so this and the draw code cannot drift apart.
   * They are stored in files: never rename or renumber. */
  rna::StructBuilder srna = ot->srna;

  srna.add_enum("highlight_style")
      .label("Highlight Style")
      .description("How the highlight of the part under the pointer looks")
      .items(prop_puppet_style_items)
      .default_value(PUPPET_DISPLAY_DEFAULT_CRISP ? PUPPET_STYLE_CRISP : PUPPET_STYLE_SOFT)
      .update(pose_puppet_display_update);

  srna.add_float("highlight_tightness", PROP_FACTOR)
      .label("Tightness")
      .description(
          "Crisp style: how firm the edge of the highlight is (0 = like Soft, 1 = an "
          "almost hard but smooth edge)")
      .range(0.0f, 1.0f)
      .default_value(PUPPET_DISPLAY_DEFAULT_TIGHTNESS)
      .update(pose_puppet_display_update);

  srna.add_float("highlight_opacity")
      .label("Highlight")
      .description("Strength of the highlight")
      .range(0.0f, 2.0f)
      .default_value(PUPPET_DISPLAY_DEFAULT_OPACITY)
      .update(pose_puppet_display_update);

  srna.add_bool("highlight_sections")
      .label("Highlight Sections")
      .description("Tint the part of the body under the pointer, fading at its borders")
      .default_value(PUPPET_DISPLAY_DEFAULT_SECTIONS)
      .update(pose_puppet_display_update);

  srna.add_float("tint_strength", PROP_FACTOR)
      .label("Tint Strength")
      .description("How strong the tint of a body part is drawn")
      .range(0.0f, 1.0f)
      .default_value(PUPPET_DISPLAY_DEFAULT_TINT_STRENGTH)
      .update(pose_puppet_display_update);

  srna.add_bool("level_popup")
      .label("Level Pop-up")
      .description(
          "Show a small panel with the Level in the 3D view for a moment when the Level changes "
          "(Ctrl + wheel, the slider, Auto, Full Body)")
      .default_value(PUPPET_DISPLAY_DEFAULT_LEVEL_POPUP)
      .update(pose_puppet_display_update);

  srna.add_bool("bone_colors")
      .label("Bone Colors")
      .description(
          "Light a control in its bone's own color instead of the blue to orange level "
          "color. Bones with the default color keep the level color")
      .default_value(PUPPET_DISPLAY_DEFAULT_BONE_COLORS)
      .update(pose_puppet_display_update);
}

bool puppet_tool_display_get(const bContext *C, PuppetDisplay &r_display)
{
  r_display = PuppetDisplay();
  bToolRef *tref = WM_toolsystem_ref_from_context(C);
  if (tref == nullptr || !STREQ(tref->idname, "builtin.puppet")) {
    return false;
  }
  wmOperatorType *ot = WM_operatortype_find("POSE_OT_puppet_display", false);
  if (ot == nullptr) {
    return false;
  }
  /* "get", not "ensure": drawing must not create the stored group (the file would differ after a
   * mere hover). Nothing stored means the defaults, which the struct holds. */
  PointerRNA ptr;
  if (!WM_toolsystem_ref_properties_get_from_operator(tref, ot, &ptr)) {
    return false;
  }
  r_display.crisp = RNA_enum_get(&ptr, "highlight_style") == PUPPET_STYLE_CRISP;
  r_display.tightness = RNA_float_get(&ptr, "highlight_tightness");
  r_display.opacity = RNA_float_get(&ptr, "highlight_opacity");
  r_display.highlight_sections = RNA_boolean_get(&ptr, "highlight_sections");
  r_display.tint_strength = RNA_float_get(&ptr, "tint_strength");
  r_display.bone_colors = RNA_boolean_get(&ptr, "bone_colors");
  /* A file saved before this setting existed has no stored value: RNA returns the default (on). */
  r_display.level_popup = RNA_boolean_get(&ptr, "level_popup");
  return true;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Level Access and Step (part 2b-1, #7368)
 * \{ */

bool puppet_tool_level_get(const bContext *C, PuppetLevel &r_level, const bool create)
{
  PointerRNA ptr;
  if (!puppet_tool_settings_get(C, &ptr, create)) {
    r_level = PuppetLevel();
    /* Not created and nothing stored for the Puppet tool: the defaults are the answer. */
    if (!create) {
      const bToolRef *tref = WM_toolsystem_ref_from_context(C);
      return tref != nullptr && STREQ(tref->idname, "builtin.puppet");
    }
    return false;
  }
  r_level.level = RNA_int_get(&ptr, "level");
  r_level.automatic = RNA_boolean_get(&ptr, "auto_level");
  r_level.hands_puppet = RNA_enum_get(&ptr, "hands") == PUPPET_HANDS_PUPPET;
  return true;
}

void puppet_tool_level_set(const bContext *C, const int level, const bool automatic)
{
  PointerRNA ptr;
  if (!puppet_tool_settings_get(C, &ptr)) {
    return;
  }
  /* Plain set, no update callback: the callbacks would switch Auto off. The caller says what Auto
   * is. */
  RNA_int_set(&ptr, "level", level);
  RNA_boolean_set(&ptr, "auto_level", automatic);
  /* The tool settings can show in several windows: redraw their tool headers, and only those. A
   * main notifier would redraw every 3D view, and this runs while the pointer moves (the automatic
   * level follows the part under it). */
  const wmWindowManager *wm = CTX_wm_manager(C);
  if (wm != nullptr) {
    for (const wmWindow &win : wm->windows) {
      const bScreen *screen = WM_window_get_active_screen(&win);
      if (screen == nullptr) {
        continue;
      }
      for (const ScrArea &area : screen->areabase) {
        if (area.spacetype != SPACE_VIEW3D) {
          continue;
        }
        for (const ARegion &region : area.regionbase) {
          if (region.regiontype == RGN_TYPE_TOOL_HEADER) {
            /* With the rebuild: the layout shows the new value. */
            ED_region_tag_redraw(const_cast<ARegion *>(&region));
          }
        }
      }
    }
  }
}

/**
 * Ctrl + wheel (spec section 4.1): one control broader (step 1) or smaller (step -1) than the
 * part under the pointer, stopping at the small end. Past the broadest control the next step up is
 * Full Body (a level of 100), and a step down from Full Body goes to the control below the top
 * (80 % when nothing is on offer under the pointer). The plain wheel is not touched: it stays view
 * navigation.
 */
static wmOperatorStatus pose_puppet_level_exec(bContext *C, wmOperator *op)
{
  const int step = RNA_int_get(op->ptr, "step") >= 0 ? 1 : -1;
  PuppetLevel level;
  if (!puppet_tool_level_get(C, level)) {
    return OPERATOR_PASS_THROUGH;
  }
  /* BFA - a hover that is only kept for the highlight preview (the pointer is on the strip of the
   * view under its header, not on the part) is not "under the pointer": the wheel goes on to the
   * view as it would without the tool (#7368). */
  if (puppet_hover().preview_only) {
    return OPERATOR_PASS_THROUGH;
  }
  /* What is on offer under the pointer: the last hover (the list is made by the highlight). */
  const PuppetPart &part = puppet_hover().part;
  const int count = part.count;
  const int pos = part.pos;
  int new_level = level.level;

  auto level_of = [&](const int p) {
    /* Anything below the top stays below 100: 100 is Full Body. */
    return std::min(int(std::lround(100.0f * puppet_level_share(p, count))), 99);
  };

  if (step > 0) {
    if (level.level >= 100) {
      /* BFA - the pop-up shows it is the top (#7368) */
      puppet_hud_level_show_at_pointer(C, count);
      return OPERATOR_FINISHED;
    }
    /* The body entry at the top of the list IS Full Body (prototype: its share is 1.0). */
    if (count == 0 || pos + 1 >= count - 1) {
      new_level = 100;
    }
    else {
      new_level = level_of(pos + 1);
    }
  }
  else {
    if (level.level >= 100) {
      new_level = count > 1 ? level_of(count - 2) : 80;
    }
    else if (count > 0) {
      new_level = level_of(std::max(pos - 1, 0));
    }
  }
  if (puppet_debug_enabled()) {
    std::printf("PUPPET_LEVEL|step=%d|from=%d|to=%d|count=%d|pos=%d\n",
                step,
                level.level,
                new_level,
                count,
                pos);
    std::fflush(stdout);
  }
  /* A step forgets the control that was chosen, or the "stay while within one step" rule of the
   * Level share would keep it (the prototype clears its choice the same way). */
  puppet_hover().part.control = -1;
  puppet_hover().part_key = 0;
  puppet_tool_level_set(C, new_level, false);
  /* The view under the pointer shows the new part. */
  puppet_hover_tag_redraw(C);
  /* BFA - and a small pop-up near the pointer shows the level, for a moment (#7368). */
  puppet_hud_level_show_at_pointer(C, count);
  return OPERATOR_FINISHED;
}

void POSE_OT_puppet_level(wmOperatorType *ot)
{
  /* Identifiers. */
  ot->name = "Puppet Level";
  ot->idname = "POSE_OT_puppet_level";
  ot->description =
      "Make the part under the pointer one step bigger or smaller. One step past the biggest part "
      "is Full Body";

  /* Callbacks. */
  ot->exec = pose_puppet_level_exec;
  ot->poll = pose_puppet_poll;

  /* Flags. A tool setting only: no undo step, no redo panel. */
  ot->flag = OPTYPE_INTERNAL;

  rna::StructBuilder srna = ot->srna;
  srna.add_int("step")
      .label("Step")
      .description("Bigger (1) or smaller (-1)")
      .range(-1, 1)
      .default_value(1);
}

/** Esc while "Building Puppet" runs (spec 3.1: "Esc leaves"). Passes through when no scan runs. */
static bool pose_puppet_scan_stop_poll(bContext *C)
{
  return pose_puppet_poll(C) && puppet_scan_running();
}

static wmOperatorStatus pose_puppet_scan_stop_exec(bContext * /*C*/, wmOperator * /*op*/)
{
  puppet_scan_stop();
  return OPERATOR_FINISHED;
}

void POSE_OT_puppet_scan_stop(wmOperatorType *ot)
{
  /* Identifiers. */
  ot->name = "Stop Building Puppet";
  ot->idname = "POSE_OT_puppet_scan_stop";
  ot->description =
      "Stop building the Puppet. It starts again when you choose the Puppet tool again";

  /* Callbacks. */
  ot->exec = pose_puppet_scan_stop_exec;
  ot->poll = pose_puppet_scan_stop_poll;

  /* Flags. No undo step, no redo panel. */
  ot->flag = OPTYPE_INTERNAL;
}

/**
 * "Rebuild Puppet": measure the controls of the rig again. The scan finds out by itself when the
 * rig changed (see #puppet_scan_fingerprint), but not every change can be seen cheaply, and a
 * table that looks wrong had no remedy short of reloading the file.
 */
static wmOperatorStatus pose_puppet_rebuild_exec(bContext *C, wmOperator *op)
{
  Object *ob_arm = puppet_active_pose_armature(C);
  View3D *v3d = CTX_wm_view3d(C);
  if (ob_arm == nullptr || v3d == nullptr) {
    return OPERATOR_CANCELLED;
  }
  puppet_scan_rebuild(C, ob_arm);
  /* Start the new scan now instead of waiting for the next mouse move over the body. */
  Depsgraph *depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
  const Vector<PuppetRigMesh> meshes = puppet_rig_meshes(depsgraph, v3d, ob_arm);
  if (meshes.is_empty()) {
    BKE_report(op->reports, RPT_INFO, "The rig has no mesh with an Armature modifier");
    return OPERATOR_CANCELLED;
  }
  if (const PuppetSkin *skin = puppet_skin_ensure(ob_arm, meshes)) {
    puppet_scan_ensure(C, ob_arm, meshes, *skin);
  }
  WM_main_add_notifier(NC_SPACE | ND_SPACE_VIEW3D, nullptr);
  return OPERATOR_FINISHED;
}

void POSE_OT_puppet_rebuild(wmOperatorType *ot)
{
  /* Identifiers. */
  ot->name = "Rebuild Puppet";
  ot->idname = "POSE_OT_puppet_rebuild";
  ot->description =
      "Measure the controls of the rig again. Use it when the highlight looks wrong after you "
      "changed the rig";

  /* Callbacks. */
  ot->exec = pose_puppet_rebuild_exec;
  ot->poll = pose_puppet_poll;

  /* Flags. No undo step, no redo panel: it changes nothing in the file. */
  ot->flag = OPTYPE_INTERNAL;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Full Body Operator
 * \{ */

static wmOperatorStatus pose_puppet_full_body_exec(bContext *C, wmOperator * /*op*/)
{
  /* Full Body is not stored: the header draws it from `level == 100`. Pressing it sets the level
   * to 100 and Auto off, pressing it again at 100 goes back to the automatic level. */
  PointerRNA ptr;
  if (!puppet_tool_settings_get(C, &ptr)) {
    return OPERATOR_CANCELLED;
  }
  if (RNA_int_get(&ptr, "level") >= 100) {
    PropertyRNA *prop = RNA_struct_find_property(&ptr, "level");
    RNA_int_set(&ptr, "level", RNA_property_int_get_default(&ptr, prop));
    RNA_boolean_set(&ptr, "auto_level", true);
  }
  else {
    RNA_int_set(&ptr, "level", 100);
    RNA_boolean_set(&ptr, "auto_level", false);
  }
  /* The tool settings can show in several windows: a main notifier reaches all of them (a
   * notifier with the current window only redraws that one). */
  WM_main_add_notifier(NC_SPACE | ND_SPACE_VIEW3D, nullptr);
  puppet_hud_level_show_from_panel(); /* BFA - Level pop-up (#7368) */
  return OPERATOR_FINISHED;
}

void POSE_OT_puppet_full_body(wmOperatorType *ot)
{
  /* Identifiers. */
  ot->name = "Full Body";
  ot->idname = "POSE_OT_puppet_full_body";
  ot->description =
      "Move the whole body with every drag (a level of 100%). Press again to go back to the "
      "automatic level";

  /* Callbacks. */
  ot->exec = pose_puppet_full_body_exec;
  ot->poll = pose_puppet_poll;

  /* Flags. A tool setting only: no undo step, no redo panel. Used from the tool header. */
  ot->flag = OPTYPE_INTERNAL;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Reset Operator
 * \{ */

static wmOperatorStatus pose_puppet_reset_exec(bContext * /*C*/, wmOperator *op)
{
  /* HOOK (slice 3): put the whole character back to its rest pose as one undo step. */
  BKE_report(op->reports, RPT_INFO, "Puppet Reset is not available yet");
  return OPERATOR_CANCELLED;
}

void POSE_OT_puppet_reset(wmOperatorType *ot)
{
  /* Identifiers. */
  ot->name = "Reset Puppet Pose";
  ot->idname = "POSE_OT_puppet_reset";
  ot->description = "Put the whole character back to its rest pose";

  /* Callbacks. */
  ot->exec = pose_puppet_reset_exec;
  ot->poll = pose_puppet_poll;

  /* Flags. */
  ot->flag = OPTYPE_REGISTER | OPTYPE_UNDO;
}

/** \} */

}  // namespace blender
