# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later

# BFA - UI of the native Puppet pose tool of Pose Mode (#7367): the tool settings in the header,
# the "Puppet Options" popover and the right click menu of the tool.
#
# The settings are the properties of the operator `pose.puppet`. They are read and written through
# `tool.operator_properties("pose.puppet")`, so they belong to the tool and show in the header of
# every window. This file is new on purpose: Blender's own files only get the few lines that hook
# it in (the tool list, the keymap, the module list and the header).
#
# The settings belong to the tool of the workspace, not to the window manager: Layout and Animation keep
# their own values. Level and Auto are tied by the operator (changing the level switches Auto off, Auto
# on returns a Full Body level to its default). Full Body is not a setting: it is the level at 100, drawn
# from it and set by the operator `pose.puppet_full_body`.

from bpy.types import Panel
from bl_ui.space_toolsystem_common import ToolDef


def puppet_tool_active(context):
    """True while the Puppet tool is the active tool of this area (a plain idname check, it creates nothing)."""
    from bl_ui.space_toolsystem_common import ToolSelectPanelHelper

    tool = ToolSelectPanelHelper.tool_active_from_context(context)
    return tool is not None and tool.idname == "builtin.puppet"


def puppet_props(context):
    """The settings of the Puppet tool, or None when another tool is active."""
    from bl_ui.space_toolsystem_common import ToolSelectPanelHelper

    if not puppet_tool_active(context):
        return None
    return ToolSelectPanelHelper.tool_active_from_context(context).operator_properties("pose.puppet")


def draw_tool_settings(_context, layout, tool):
    """Header of the Puppet tool: modes, level, reset, elastic. The options popover is drawn by
    `draw_header_options` at the far right, next to the other Pose Mode options."""
    props = tool.operator_properties("pose.puppet")

    # Move, Rotate, Scale: icons only.
    row = layout.row(align=True)
    row.prop_enum(props, "mode", 'MOVE', text="", icon='TRANSFORM_MOVE')
    row.prop_enum(props, "mode", 'ROTATE', text="", icon='TRANSFORM_ROTATE')
    row.prop_enum(props, "mode", 'SCALE', text="", icon='TRANSFORM_SCALE')

    # Bend, Twist, Smooth and Fine: icon and text.
    row = layout.row(align=True)
    row.prop_enum(props, "mode", 'BEND', icon='BEND')
    row.prop_enum(props, "mode", 'TWIST', icon='MOD_SCREW')
    row.prop_enum(props, "mode", 'SMOOTH', icon='MOD_SMOOTH')
    layout.prop(props, "fine", icon='ZOOM_IN', toggle=True)

    layout.separator()

    # Level slider with Auto and Full Body.
    row = layout.row(align=True)
    sub = row.row(align=True)
    sub.ui_units_x = 10
    sub.prop(props, "level", slider=True)
    row.prop(props, "auto_level", text="", icon='AUTO', toggle=True)
    # Full Body is a level of 100: lit from the level, pressing it sets 100 (and Auto off) or goes back to Auto.
    row.operator("pose.puppet_full_body", text="", icon='ARMATURE_DATA', depress=props.level >= 100)

    layout.operator("pose.puppet_reset", text="", icon='FILE_REFRESH')

    layout.separator()

    sub = layout.row()
    sub.ui_units_x = 7
    sub.prop(props, "elastic", slider=True)


def _sidebar_row(layout, label):
    """One row of the sidebar panel: the label left aligned in the left column (labels float left in
    Bforartists), a row for the controls in the right one. Every row of the panel is built here, so the controls start at the same x. The property split
    of Blender is not used: it takes a whole line for a control without a label (the Level slider with its two
    buttons) and wraps a row of buttons."""
    split = layout.split(factor=0.38, align=True)
    left = split.row()
    left.alignment = 'LEFT'
    left.label(text=label)
    return split.row(align=True)


def draw_sidebar_settings(layout, tool):
    """The same settings in the sidebar (Tool tab) and the Properties editor: one labelled row each, label on
    the left and control on the right. The header keeps its compact one-line layout (`draw_tool_settings`)."""
    props = tool.operator_properties("pose.puppet")
    layout.use_property_split = False
    layout.use_property_decorate = False

    # Mode: the six modes as two rows of three icon buttons, so they are not squashed in a narrow sidebar
    # (the tooltips name them). Same order as the header.
    col = _sidebar_row(layout, "Mode").column(align=True)
    for modes in (('MOVE', 'ROTATE', 'SCALE'), ('BEND', 'TWIST', 'SMOOTH')):
        row = col.row(align=True)
        for mode in modes:
            row.prop_enum(props, "mode", mode, text="")

    # Fine: a checkbox, floated left of its text like the other checkboxes of Bforartists.
    row = _sidebar_row(layout, "")
    row.prop(props, "fine")

    # Level: the slider with Auto and Full Body at its right end (the same buttons as the header).
    row = _sidebar_row(layout, "Level")
    row.prop(props, "level", text="", slider=True)
    row.prop(props, "auto_level", text="", icon='AUTO', toggle=True)
    row.operator("pose.puppet_full_body", text="", icon='ARMATURE_DATA', depress=props.level >= 100)

    row = _sidebar_row(layout, "Elastic")
    row.prop(props, "elastic", text="", slider=True)

    # Reset: a labelled button, the same width as the controls above it.
    row = _sidebar_row(layout, "")
    row.operator("pose.puppet_reset", text="Reset Pose", icon='FILE_REFRESH')


def draw_header_options(context, layout):
    """The "Puppet Options" popover, at the far right of the tool header. Returns True when it was drawn
    (the Puppet tool is active), then the caller leaves out Blender's "Pose Options"."""
    if not puppet_tool_active(context):
        return False
    layout.popover("VIEW3D_PT_puppet_options", text="Puppet Options")
    return True


def puppet_display_props(context):
    """The display settings of the Puppet tool (the properties of the hidden operator `pose.puppet_display`, stored with
    the tool of the workspace like the tool settings), or None when another tool is active."""
    from bl_ui.space_toolsystem_common import ToolSelectPanelHelper

    if not puppet_tool_active(context):
        return None
    return ToolSelectPanelHelper.tool_active_from_context(context).operator_properties("pose.puppet_display")


def draw_overlay_options(context, layout, display_all=True):
    """The "Puppet" block at the end of the Bones section of the Overlays popover (hooked in `VIEW3D_PT_overlay_bones`):
    how the highlight of the Puppet tool looks. Only while the Puppet tool is active. Same look as the rest of that
    section: two columns, checkboxes float left of their text, labels on the left and values on the right, children
    indented and hidden under an off parent, greyed with the overlays."""
    props = puppet_display_props(context)
    if props is None:
        return

    col = layout.column()
    col.active = display_all
    col.separator()
    col.label(text="Puppet")

    def value_row(label, indent=0):
        # A label on the left, the value on the right (an indent of 1 is the size of the checkbox's).
        split = col.split(factor=0.5)
        left = split.row(align=True)
        for _ in range(2 + 2 * indent):
            left.separator()
        left.alignment = 'LEFT'
        left.label(text=label)
        return split.row(align=True)

    def check_row(prop, indent=0):
        # The checkbox floats left of its text; the right column (returned) holds the disclosure triangle of a collapsed parent.
        split = col.split(factor=0.5)
        row = split.row(align=True)
        for _ in range(2 + 2 * indent):
            row.separator()
        row.prop(props, prop)
        return split.row(align=True)

    value_row("Highlight").prop(props, "highlight_opacity", text="", slider=True)

    value_row("Style").prop(props, "highlight_style", expand=True)
    if props.highlight_style == 'CRISP':
        value_row("Tightness", indent=1).prop(props, "highlight_tightness", text="", slider=True)

    # BFA - same as the Show Bone X-Ray row of the same popover (#7368): the slider of the child sits in the right column
    # of the parent's own row while the checkbox is on, the disclosure triangle while it is off
    right = check_row("highlight_sections")
    if props.highlight_sections:
        right.prop(props, "tint_strength", text="", slider=True)
    else:
        right.label(icon='DISCLOSURE_TRI_RIGHT')

    check_row("bone_colors")

    # BFA - the Level pop-up: a small panel in the view when Level changes, for when the tool settings are hidden (#7368)
    check_row("level_popup")

    # HOOK (part 2b-4): Hide Rig Bones, Show Control and Nearby Controls with Radius go here.


class VIEW3D_PT_puppet_options(Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'HEADER'
    bl_label = "Puppet Options"
    bl_ui_units_x = 12

    def draw(self, context):
        layout = self.layout
        props = puppet_props(context)
        if props is None:
            layout.label(text="Choose the Puppet tool first")
            return

        layout.label(text="Body")
        layout.prop(props, "hands")

        # BFA - measure the controls of the rig again (#7368). The scan finds out by itself when the rig
        # changed, but not every change can be seen cheaply: this is the way out when the highlight looks wrong.
        layout.separator()
        layout.operator("pose.puppet_rebuild", icon='MOD_BUILD')


class VIEW3D_PT_puppet_context_menu(Panel):
    # A popup panel (`wm.call_panel`), not a Menu: in a menu the properties are drawn as menu entries, in a panel the
    # sliders are real sliders with the bar, as in the brush context menus of Sculpt and Paint modes.
    # Only for popover, these are dummy values.
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'WINDOW'
    bl_label = "Puppet"

    def draw(self, context):
        layout = self.layout
        props = puppet_props(context)
        if props is None:
            return

        layout.prop(props, "level", slider=True)
        layout.prop(props, "elastic", slider=True)

        layout.separator()

        # HOOK (slice 6): Pin Joint, Clear All Pins and the contact entries go here, each group between separators.

        layout.operator("pose.puppet_reset", text="Reset Pose", icon='FILE_REFRESH')
        # BFA - measure the controls of the rig again (#7368), the same entry as in the Puppet Options popover.
        layout.operator("pose.puppet_rebuild", icon='MOD_BUILD')


# The tool button of Pose Mode. Hooked into the tool list of `space_toolsystem_toolbar.py` with one line.
# The icon is `ops.pose.puppet` (release/datafiles/icons), the picture of the Pose Position button of the armature.
@ToolDef.from_fn
def puppet_tool():
    def draw_settings(context, layout, tool):
        if context.region.type == 'TOOL_HEADER':
            draw_tool_settings(context, layout, tool)
        else:
            draw_sidebar_settings(layout, tool)

    return dict(
        idname="builtin.puppet",
        label="Puppet",
        icon="ops.pose.puppet",
        widget="VIEW3D_GGT_puppet_preselect",  # BFA - hover highlight of the part under the mouse (#7368)
        keymap="3D View Tool: Pose, Puppet",
        draw_settings=draw_settings,
    )


classes = (
    VIEW3D_PT_puppet_options,
    VIEW3D_PT_puppet_context_menu,
)
