# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

# BFA - Motion View (live motion paths, path editing and onion skins): the header drop-down, the sidebar panel and
# the menu entries. BFA-only, kept apart so upstream files only gain a call. The settings are
# `Scene.bfa_motion_view`, saved in the file.

from types import SimpleNamespace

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
    arrow.active = settings.enabled
    arrow.popover(panel="VIEW3D_PT_bfa_motion_view_popover", text="")


def draw_menu_entries(layout):
    layout.operator("anim.bfa_motion_view_run", text="Motion View", icon='ONIONSKIN_ON')
    layout.operator("anim.bfa_motion_view_bake", icon='BAKE')
    layout.menu("VIEW3D_MT_motion_path_keys")


# Right click on a path point. The path operators open it by this name.
class VIEW3D_MT_motion_path_point(Menu):
    bl_label = "Path Point"

    def draw(self, _context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'
        # The handle types are changed often and the menu is short: no sub-menu for them.
        layout.label(text="Handle Type")
        layout.operator_enum("anim.motion_path_handle_type", "type")
        layout.separator()
        layout.operator("anim.motion_path_key_insert", text="Insert Key Here", icon='KEYFRAMES_INSERT')
        layout.operator("anim.motion_path_key_delete", icon='KEYFRAMES_REMOVE')
        layout.separator()
        _draw_path_select(layout)


class VIEW3D_MT_motion_path_keys(Menu):
    bl_label = "Motion Path Keys"

    def draw(self, _context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'
        _draw_path_select(layout, smooth=True)
        layout.separator()
        layout.operator_menu_enum("anim.motion_path_handle_type", "type", text="Handle Type")
        layout.operator("anim.motion_path_key_insert", text="Insert Key at Current Frame",
                        icon='KEYFRAMES_INSERT').current_frame = True
        layout.operator("anim.motion_path_key_delete", icon='KEYFRAMES_REMOVE')


# For the Tool Shelf, which has no enum entries.
class VIEW3D_MT_motion_path_handle_type(Menu):
    """Set the handle type of the selected keys of the motion paths"""

    bl_label = "Handle Type"

    def draw(self, _context):
        self.layout.operator_enum("anim.motion_path_handle_type", "type")


def _draw_path_select(layout, smooth=False):
    layout.operator("anim.motion_path_select_box", icon='BORDER_RECT')
    if smooth:
        # The brush without its Shift-drag, it waits for strokes.
        layout.operator("anim.motion_path_smooth", text="Smooth Path Keys", icon='SMOOTH_KEYFRAMES')
    layout.operator("anim.motion_path_select_all", text="Select All", icon='SELECT_ALL').action = 'SELECT'
    layout.operator("anim.motion_path_select_all", text="Select None", icon='SELECT_NONE').action = 'DESELECT'


def _switch(col, data, prop, value=None):
    """A checkbox with its value to the right. Switched off, its children collapse and a triangle shows it."""
    # Room for the label in a narrow sidebar: a value gets less of the row than the checkbox.
    split = col.row().split(factor=0.65 if value else 0.85)
    split.row().prop(data, prop)
    row = split.row()
    if not getattr(data, prop):
        row.label(icon='DISCLOSURE_TRI_RIGHT')
    elif value:
        row.prop(data, value, text="", slider=True)
    else:
        row.label(icon='DISCLOSURE_TRI_DOWN')


def _fields(col):
    """A column of fields with their labels to the left, never inside them."""
    fields = col.column()
    fields.use_property_split = True
    fields.use_property_decorate = False
    return fields


def _pair(col, wide):
    """Two columns for what belongs together, one below the other where the labels would be cut off."""
    if not wide:
        return col, col
    split = col.split()
    return split.column(), split.column()


def _children(col):
    """An indented column for what belongs to the checkbox or label above."""
    row = col.row()
    row.separator(factor=2.0)
    return row.column()


def _group(col, text):
    """A plain label with its options indented below it."""
    col.label(text=text)
    return _children(col)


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
    group = _group(col, "Frames")
    _fields(group).prop(settings, "path_range")
    if settings.path_range == 'AROUND':
        left, right = _pair(group, wide)
        _fields(left).prop(settings, "path_before")
        _fields(right).prop(settings, "path_after")

    group = _group(col, "Display")
    fields = _fields(group)
    fields.prop(settings, "path_alpha", slider=True)
    fields.prop(settings, "path_thickness")
    left, right = _pair(group, wide)
    left.prop(settings, "dots")
    right.prop(settings, "ticks")
    left.prop(settings, "keyframes")

    group = _group(col, "Colors")
    fields = _fields(group)
    fields.prop(settings, "path_color")
    if settings.path_color != 'PLAIN':
        fields.prop(settings, "speed_scale")

    _switch(col, settings, "path_edit")
    if settings.path_edit:
        sub = _children(col)
        sub.prop(settings, "path_handles")
        brush = _group(sub, "Smooth Brush")
        fields = _fields(brush)
        fields.prop(settings, "smooth_radius", text="Radius")
        fields.prop(settings, "smooth_strength", slider=True)

    draw_rotation_settings(col, settings)


def draw_rotation_settings(col, settings):
    """How the bone or object is turned: a sub-option of the paths."""
    _switch(col, settings, "rotation_axes")
    if not settings.rotation_axes:
        return
    sub = _children(col)
    # A button row, lined up with the fields below.
    split = sub.row().split(factor=0.4)
    label = split.row()
    label.alignment = 'RIGHT'
    label.label(text="Axes")
    row = split.row(align=True)
    for axis in ("x", "y", "z"):
        row.prop(settings, "rotation_axis_" + axis, toggle=True)
    _fields(sub).prop(settings, "rotation_axes_size", text="Size")
    _switch(sub, settings, "axis_tracers")
    if settings.axis_tracers:
        fields = _fields(_children(sub))
        fields.prop(settings, "axis_tracers_size")
        fields.prop(settings, "tracer_color")
        fields.prop(settings, "tracer_range")
        if settings.tracer_range == 'AROUND':
            fields.prop(settings, "tracer_frames")


def draw_onion_settings(col, settings, wide):
    group = _group(col, "Frames")
    if not settings.show_all:
        left, right = _pair(group, wide)
        _fields(left).prop(settings, "ghosts_before")
        _fields(right).prop(settings, "ghosts_after")
    _fields(group).prop(settings, "ghost_step")
    _switch(group, settings, "show_all")
    if settings.show_all:
        _fields(_children(group)).prop(settings, "show_all_max")
    group.prop(settings, "ghosts_playback")

    group = _group(col, "Display")
    fields = _fields(group)
    fields.prop(settings, "ghost_opacity", slider=True)
    fields.prop(settings, "onion_fade")
    _switch(group, settings, "ghost_fade", "ghost_falloff")
    _switch(group, settings, "hover_ghost")
    if settings.hover_ghost:
        sub = _children(group)
        _fields(sub).prop(settings, "pick_radius")
        # Short labels, the checkbox above says what fades. One per row: side by side they are cut off.
        fields = _fields(sub)
        fields.prop(settings, "hover_fade_in", text="Fade In")
        fields.prop(settings, "hover_fade_out", text="Fade Out")

    group = _group(col, "Colors")
    group.prop(settings, "heat_ghosts")
    colors = group.column()
    # The heat map replaces the before and after colors.
    colors.active = not settings.heat_ghosts
    _switch(colors, settings, "ghost_custom_colors")
    if settings.ghost_custom_colors:
        fields = _fields(_children(colors))
        fields.prop(settings, "ghost_color_before")
        fields.prop(settings, "ghost_color_after")


def draw_performance_settings(col, settings):
    fields = _fields(col)
    fields.prop(settings, "ghost_shading")
    fields.prop(settings, "ghost_subdiv_cap")
    fields.prop(settings, "max_objects")
    fields.prop(settings, "mesh_budget_mb")
    col.prop(settings, "status_text")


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
    fit = (width - 70) / 6
    for line in lines:
        name, colon, reason = line.partition(": ")
        if len(line) <= fit or not colon:
            col.label(text=line, icon='INFO', translate=False)
        else:
            col.label(text=name + colon.rstrip(), icon='INFO', translate=False)
            col.label(text=reason, icon='BLANK1', translate=False)


def draw_all_settings(layout, context, width):
    """Every option of Motion View, the same in the header drop-down and in the sidebar."""
    settings = context.scene.bfa_motion_view

    notices = settings.notices
    if notices:
        _draw_notices(layout.column(align=True), width, notices.split("\n"))

    # The drop-down and a widened sidebar have room for two columns, a sidebar at its default width not.
    wide = width >= 240
    top = layout.column()
    top.active = settings.enabled
    col = _section(top, "paths", data=settings, prop="paths")
    if col:
        draw_paths_settings(col, settings, wide)
    col = _section(top, "onion", data=settings, prop="ghosts")
    if col:
        draw_onion_settings(col, settings, wide)
    col = _section(layout, "performance", default_closed=True, text="Performance")
    if col:
        draw_performance_settings(col, settings)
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
        draw_all_settings(self.layout, context, context.region.width / context.preferences.system.ui_scale)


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
