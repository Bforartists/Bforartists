# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

# BFA - Motion View (live motion paths, path editing and onion skins): the header drop-down, the sidebar panel and
# the menu entries. BFA-only, kept apart so upstream files only gain a call. The settings are
# `Scene.bfa_motion_view`, saved in the file.

from types import SimpleNamespace

import blf
import bpy
from bpy.app.translations import pgettext_iface as iface_
from bpy.types import Menu, Panel

from bl_ui.properties_animviz import MotionPathButtonsPanel


def is_supported(context):
    """Motion View draws in Object Mode, Pose Mode, weight painting with a posed armature and the Grease
    Pencil modes."""
    ob = context.active_object
    # Grease Pencil objects have paths in all their modes, strokes keep their own onion skinning.
    if ob is not None and ob.type == 'GREASEPENCIL':
        return True
    mode = context.mode
    return mode in {'OBJECT', 'POSE'} or (mode == 'PAINT_WEIGHT' and context.pose_object is not None)


def draw_header_button(row, context):
    """The on/off button and drop-down, next to the Overlays button of the 3D View header."""
    if not is_supported(context):
        return
    settings = context.scene.bfa_motion_view
    sub = row.row(align=True)
    # Both switches hide it: Overlays, and the Motion Paths checkbox in the Overlays drop-down.
    overlay = context.space_data.overlay
    sub.active = overlay.show_overlays and overlay.show_motion_paths
    sub.prop(settings, "enabled", text="", icon='ONIONSKIN_ON', toggle=True)
    arrow = sub.row(align=True)
    # Not just greyed: the drop-down has no switch of its own, the button next to it is the one switch.
    arrow.enabled = settings.enabled
    arrow.popover(panel="VIEW3D_PT_bfa_motion_view_popover", text="")


class SwitchEntry:
    """The on/off switch as a Tool Shelf entry, pressed while Motion View is on. It has what
    `draw_entries()` asks of an entry, the shelf has none for a property."""

    poll = True

    def draw(self, layout, *, as_icon):
        settings = bpy.context.scene.bfa_motion_view
        args = {"text": ""} if as_icon else {}
        layout.prop(settings, "enabled", icon='ONIONSKIN_ON', toggle=True, **args)


def draw_menu_entries(layout):
    # BFA - No checkbox: menus have operators. The header button is the switch.
    layout.operator("anim.bfa_motion_view_run", text="Motion View", icon='ONIONSKIN_ON')
    layout.operator("anim.bfa_motion_view_bake", icon='BAKE')
    layout.menu("VIEW3D_MT_motion_path_keys")


# Right click on a path point. The path operators open it by this name.
class VIEW3D_MT_motion_path_point(Menu):
    bl_label = "Path Point"

    def draw(self, _context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'
        # The handle types are changed often and the menu is short: no sub-menu for them, their
        # icons say what they are.
        layout.operator_enum("anim.motion_path_handle_type", "type")
        layout.separator()
        layout.operator("anim.motion_path_key_insert", text="Insert Key Here", icon='KEYFRAMES_INSERT')
        layout.operator("anim.motion_path_key_delete", icon='KEYFRAMES_REMOVE')
        _draw_path_smooth(layout)
        layout.separator()
        _draw_path_select(layout)
        layout.separator()
        pinned = _context.scene.bfa_motion_view.point_pinned
        pin = layout.operator("anim.motion_path_pin", text="Unpin Path" if pinned else "Pin Path",
                              icon='UNPINNED' if pinned else 'PINNED')
        pin.action = 'UNPIN' if pinned else 'PIN'
        pin.point = True


class VIEW3D_MT_motion_path_keys(Menu):
    bl_label = "Motion Path Keys"

    def draw(self, _context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'
        _draw_path_select(layout)
        layout.separator()
        layout.operator_menu_enum("anim.motion_path_handle_type", "type", text="Handle Type")
        layout.operator("anim.motion_path_key_insert", text="Insert Key at Current Frame",
                        icon='KEYFRAMES_INSERT').current_frame = True
        layout.operator("anim.motion_path_key_delete", icon='KEYFRAMES_REMOVE')
        _draw_path_smooth(layout)
        layout.separator()
        layout.operator("anim.motion_path_pin", text="Pin Path", icon='PINNED').action = 'PIN'
        layout.operator("anim.motion_path_pin", text="Unpin Path", icon='UNPINNED').action = 'UNPIN'
        layout.operator("anim.motion_path_pin_clear", icon='CLEAR')


# For the Tool Shelf, which has no enum entries.
class VIEW3D_MT_motion_path_handle_type(Menu):
    """Set the handle type of the selected keys of the motion paths"""

    bl_label = "Handle Type"

    def draw(self, _context):
        self.layout.operator_enum("anim.motion_path_handle_type", "type")


def _draw_path_smooth(layout):
    # The brush without its Shift-drag, it waits for strokes.
    layout.operator("anim.motion_path_smooth", text="Smooth Path Keys", icon='SMOOTH_KEYFRAMES')


def _draw_path_select(layout):
    layout.operator("anim.motion_path_select_box", icon='BORDER_RECT')
    layout.operator("anim.motion_path_select_all", text="Select All", icon='SELECT_ALL').action = 'SELECT'
    layout.operator("anim.motion_path_select_all", text="Select None", icon='SELECT_NONE').action = 'DESELECT'


# Layout of the options, in pixels at UI scale 1. Blender's property split cuts labels and values off in
# a sidebar at its default width, and its value column moves with every indentation, so the rows are
# split here by the width of their texts.
_INDENT = 20  # One step of `_Options.children()`.
_GAP = 12  # Between a label and its field.
_CHECKBOX = 32  # The box and the margins around its text.
_SPACING = 8  # What a split takes between its two parts.
_NUMBER = 56  # A number, slider or color field.
_SHORT_NUMBER = 40  # A frame count of two digits, side by side in `_Options.pair()`.
_LINE = 0.5  # The fields start here, as a part of the whole width, whatever the indentation.


def _text_width(text):
    """The width of an already translated text in the font of the buttons."""
    blf.size(0, bpy.context.preferences.ui_styles[0].widget.points)
    return blf.dimensions(0, text)[0]


def _value_width(data, prop, number):
    """The width the field of a property needs to show its value, `number` wide for a number."""
    rna = data.bl_rna.properties[prop]
    if rna.type != 'ENUM':
        return number
    name = rna.enum_items[getattr(data, prop)].name
    # And the arrow of the drop-down.
    return _text_width(iface_(name, rna.translation_context)) + 32


# BFA - Options that depend on a checkbox or a choice are not drawn while they do not apply, they are never greyed
# out: Bforartists collapses them, which also keeps the panels short. The children of a switched off checkbox are
# hidden below it (`_Options.switch()`, `_section()`).
class _Options:
    """A column of options that knows its width, so that no label or value is cut off."""

    def __init__(self, layout, width, line, number=_NUMBER):
        self.layout = layout
        self.width = width
        # Where the fields start, from the left edge of this column.
        self.line = line
        self.number = number

    def children(self):
        """An indented column for what belongs to the checkbox or label above."""
        row = self.layout.row()
        row.separator(factor=2.0)
        return _Options(row.column(), self.width - _INDENT, self.line - _INDENT)

    def aligned(self, data, *props):
        """This column with the fields of `props` starting at one place, also where one of their labels is
        longer than the others: stacked numbers line up."""
        rna = (data.bl_rna.properties[prop] for prop in props)
        widest = max(_text_width(iface_(p.name, p.translation_context)) for p in rna)
        return _Options(self.layout, self.width, max(self.line, widest + _GAP), self.number)

    def section(self, idname, default_closed=False, data=None, prop=None, text=""):
        """A collapsible sub-section, see `_section()`. Its options are indented below the header."""
        body = _section(self.layout, idname, default_closed, data, prop, text)
        return None if body is None else _Options(body, self.width, self.line).children()

    def group(self, text):
        """A plain label with its options indented below it."""
        self.layout.label(text=text)
        return self.children()

    def pair(self, wide):
        """Two columns for what belongs together, one below the other where the labels would be cut off."""
        if not wide:
            return self, self
        split = self.layout.split()
        half = (self.width - _GAP) / 2
        return tuple(_Options(split.column(), half, 0, _SHORT_NUMBER) for _side in range(2))

    def value_row(self, label, need):
        """The layout for the field of an already translated `label`, the field being `need` wide: to
        the right of the label, or below it where both do not fit side by side."""
        taken = _text_width(label) + _GAP
        usable = self.width - _SPACING
        if usable - taken < need:
            column = self.layout.column(align=True)
            column.label(text=label, translate=False)
            return column.row()
        split = self.layout.row().split(factor=min(max(self.line, taken), usable - need) / usable)
        split.row().label(text=label, translate=False)
        return split.row()

    def field(self, data, prop, text=None, slider=False):
        """A field with its label to the left of it or above it, never inside."""
        rna = data.bl_rna.properties[prop]
        label = iface_(rna.name, rna.translation_context) if text is None else iface_(text)
        self.value_row(label, _value_width(data, prop, self.number)).prop(data, prop, text="", slider=slider)

    def switch(self, data, prop, value=None):
        """A checkbox with its value to the right, or below where there is no room. Switched off, its
        children collapse and a triangle shows it."""
        rna = data.bl_rna.properties[prop]
        on = getattr(data, prop)
        box = _text_width(iface_(rna.name, rna.translation_context)) + _CHECKBOX
        need = _value_width(data, value, self.number) if value and on else _INDENT
        usable = self.width - _SPACING
        if usable - box < need:
            self.layout.prop(data, prop)
            if value and on:
                self.children().layout.prop(data, value, text="", slider=True)
            return
        split = self.layout.row().split(factor=min(max(self.line, box), usable - need) / usable)
        split.row().prop(data, prop)
        row = split.row()
        if not on:
            row.label(icon='DISCLOSURE_TRI_RIGHT')
        elif value:
            row.prop(data, value, text="", slider=True)
        else:
            row.label(icon='DISCLOSURE_TRI_DOWN')


def _section(layout, idname, default_closed=False, data=None, prop=None, text=""):
    """A collapsible section, with its checkbox or its title in the header. Returns the column to draw
    in, None while it is closed or its checkbox is off."""
    header, body = layout.panel("bfa_motion_view_" + idname, default_closed=default_closed)
    if prop:
        header.prop(data, prop)
    else:
        header.label(text=text)
    if body is None or (prop and not getattr(data, prop)):
        return None
    return body.column()


def draw_paths_settings(col, settings, wide):
    display = col.section("paths_display", text="Display")
    if display:
        display.field(settings, "path_range")
        if settings.path_range == 'AROUND':
            left, right = display.pair(wide)
            left.field(settings, "path_before")
            right.field(settings, "path_after")
        stacked = display.aligned(settings, "path_alpha", "path_thickness")
        stacked.field(settings, "path_alpha", slider=True)
        stacked.field(settings, "path_thickness")
        left, right = display.pair(wide)
        left.layout.prop(settings, "dots")
        right.layout.prop(settings, "ticks")
        left.layout.prop(settings, "keyframes")
        display.switch(settings, "focus_active")
        if settings.focus_active:
            display.children().field(settings, "focus_above")

    colors = col.section("paths_colors", default_closed=True, text="Colors")
    if colors:
        colors.field(settings, "path_color")
        if settings.path_color != 'PLAIN':
            colors.field(settings, "speed_scale")

    edit = col.section("paths_edit", default_closed=True, data=settings, prop="path_edit")
    if edit:
        edit.layout.prop(settings, "path_handles")
        brush = edit.group("Smooth Brush")
        brush.field(settings, "smooth_radius", text="Radius")
        brush.field(settings, "smooth_strength", slider=True)

    rotation = col.section("paths_rotation", default_closed=True, data=settings, prop="rotation_axes")
    if rotation:
        draw_rotation_settings(rotation, settings)


def draw_rotation_settings(col, settings):
    """How the bone or object is turned: a sub-option of the paths. Size and range hold for the
    axes and their tracers alike."""
    # A button row, lined up with the fields below.
    row = col.value_row(iface_("Axes"), 3 * _INDENT).row(align=True)
    for axis in ("x", "y", "z"):
        row.prop(settings, "rotation_axis_" + axis, toggle=True)
    col.field(settings, "rotation_axes_size", text="Size")
    col.field(settings, "rotation_range")
    if settings.rotation_range == 'AROUND':
        col.field(settings, "rotation_frames")
    col.switch(settings, "axis_tracers")
    if settings.axis_tracers:
        col.children().field(settings, "tracer_color")


def draw_onion_settings(col, settings, wide):
    col.field(settings, "ghost_objects")
    frames = col.section("onion_frames", text="Frames")
    if frames:
        frames.field(settings, "ghost_show_on")
        frames.switch(settings, "show_all")
        if settings.show_all:
            frames.children().field(settings, "show_all_max")
        stacked = frames.aligned(settings, "ghosts_before", "ghosts_after", "ghost_step")
        # Show All has its own frames, before and after do not count then.
        if not settings.show_all:
            stacked.field(settings, "ghosts_before")
            stacked.field(settings, "ghosts_after")
        # Keyframes have their own spacing.
        if settings.ghost_show_on == 'FRAMES':
            stacked.field(settings, "ghost_step")
        frames.layout.prop(settings, "ghosts_playback")

    display = col.section("onion_display", default_closed=True, text="Display")
    if display:
        display.field(settings, "ghost_opacity", slider=True)
        display.field(settings, "onion_fade")
        display.switch(settings, "ghost_fade", "ghost_falloff")
        # It is shown for the point of a path under the mouse.
        if settings.paths:
            display.switch(settings, "hover_ghost")
            if settings.hover_ghost:
                sub = display.children()
                sub.field(settings, "pick_radius")
                # Short labels, the checkbox above says what fades. One per row: side by side they are cut off.
                sub.field(settings, "hover_fade_in", text="Fade In")
                sub.field(settings, "hover_fade_out", text="Fade Out")

    colors = col.section("onion_colors", default_closed=True, text="Colors")
    if colors:
        colors.layout.prop(settings, "heat_ghosts")
        # The heat map replaces the before and after colors.
        if not settings.heat_ghosts:
            colors.switch(settings, "ghost_custom_colors")
            if settings.ghost_custom_colors:
                fields = colors.children()
                fields.field(settings, "ghost_color_before")
                fields.field(settings, "ghost_color_after")


def draw_performance_settings(col, settings):
    if settings.ghosts:
        col.field(settings, "ghost_shading")
        col.field(settings, "ghost_subdiv_cap")
    col.field(settings, "max_objects")
    # About the paths only, onion skins keep the whole range.
    if settings.paths:
        col.field(settings, "max_frames")
    if settings.ghosts:
        col.field(settings, "mesh_budget_mb")
    col.layout.prop(settings, "status_text")


def draw_legacy_settings(layout, context):
    """Blender's own, baked motion paths, and the way from the live paths to them."""
    layout.operator("anim.bfa_motion_view_bake", icon='BAKE')
    ob = context.active_object
    if ob is None:
        return
    # Blender's panel code draws into `self.layout`, this is its place here.
    panel = SimpleNamespace(layout=layout.column(), bl_space_type='VIEW_3D')
    if context.pose_object:
        ob = context.pose_object
        bone = context.active_pose_bone
        MotionPathButtonsPanel.draw_settings(
            panel, context, ob.pose.animation_visualization, bone.motion_path if bone else None, bones=True)
    else:
        MotionPathButtonsPanel.draw_settings(panel, context, ob.animation_visualization, ob.motion_path)


def _draw_notices(col, width, lines):
    """Why something has no ghost or path. A label does not wrap: a panel too narrow for the line
    gets the reason below the name. The width is in pixels at UI scale 1."""
    # Roughly what fits, in characters of the default font.
    fit = (width - 20) / 6
    for line in lines:
        name, colon, reason = line.partition(": ")
        if len(line) <= fit or not colon:
            col.label(text=line, icon='INFO', translate=False)
        else:
            col.label(text=name + colon.rstrip(), icon='INFO', translate=False)
            col.label(text=reason, icon='BLANK1', translate=False)


def draw_all_settings(layout, context, width):
    """Every option of Motion View, the same in the header drop-down and in the sidebar, `width` being
    the width of its rows in pixels at UI scale 1."""
    settings = context.scene.bfa_motion_view

    notices = settings.notices
    if notices:
        _draw_notices(layout.column(align=True), width, notices.split("\n"))

    # The drop-down and a widened sidebar have room for two columns, a sidebar at its default width not.
    wide = width >= 200
    # Switched off there is nothing to set up, only Blender's own motion paths work without it.
    if settings.enabled:
        col = _section(layout, "paths", data=settings, prop="paths")
        if col:
            draw_paths_settings(_Options(col, width, width * _LINE), settings, wide)
        col = _section(layout, "onion", data=settings, prop="ghosts")
        if col:
            draw_onion_settings(_Options(col, width, width * _LINE), settings, wide)
        col = _section(layout, "performance", default_closed=True, text="Performance")
        if col:
            draw_performance_settings(_Options(col, width, width * _LINE), settings)
    col = _section(layout, "legacy", default_closed=True, text="Legacy Motion Path")
    if col:
        draw_legacy_settings(col, context)


class VIEW3D_PT_bfa_motion_view_popover(Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'HEADER'
    bl_label = "Motion View"
    bl_ui_units_x = 13

    def draw(self, context):
        self.layout.label(text="Motion View")
        # Its region is not the drop-down but what it was opened from.
        draw_all_settings(self.layout, context, self.bl_ui_units_x * 20)


class VIEW3D_PT_bfa_motion_view(Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Animation"
    bl_label = "Motion View"

    @classmethod
    def poll(cls, context):
        return is_supported(context)

    def draw_header(self, context):
        self.layout.prop(context.scene.bfa_motion_view, "enabled", text="")

    def draw(self, context):
        # Without the tabs, the scrollbar and the margins of the panel.
        width = context.region.width / context.preferences.system.ui_scale - 58
        draw_all_settings(self.layout, context, width)


classes = (
    VIEW3D_MT_motion_path_point,
    VIEW3D_MT_motion_path_keys,
    VIEW3D_MT_motion_path_handle_type,
    VIEW3D_PT_bfa_motion_view_popover,
    VIEW3D_PT_bfa_motion_view,
)

if __name__ == "__main__":  # only for live edit.
    from bpy.utils import register_class
    for cls in classes:
        register_class(cls)
