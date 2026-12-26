# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

# BFA - Motion View (live motion paths, path editing and onion skins): the header drop-down, the sidebar panels and
# the menu entries. BFA-only, kept apart so upstream files only gain a call. The settings are
# `Scene.bfa_motion_view`, saved in the file.

from bpy.types import Menu, Panel

from bl_ui.properties_animviz import MotionPathButtonsPanel


def is_supported(context):
    """Motion View draws in Object Mode, Pose Mode and weight painting with a posed armature."""
    ob = context.active_object
    # Grease Pencil objects have an onion skin drop-down of their own at the same place.
    if ob is not None and ob.type == 'GREASEPENCIL':
        return False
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
        layout.operator_menu_enum("anim.motion_path_handle_type", "type", text="Handle Type")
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
        _draw_path_select(layout)
        layout.separator()
        layout.operator_menu_enum("anim.motion_path_handle_type", "type", text="Handle Type")
        layout.operator("anim.motion_path_key_delete", icon='KEYFRAMES_REMOVE')


# For the Tool Shelf, which has no enum entries.
class VIEW3D_MT_motion_path_handle_type(Menu):
    """Set the handle type of the selected keys of the motion paths"""

    bl_label = "Handle Type"

    def draw(self, _context):
        self.layout.operator_enum("anim.motion_path_handle_type", "type")


def _draw_path_select(layout):
    layout.operator("anim.motion_path_select_box", icon='BORDER_RECT')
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


def _choice(col, data, prop, text):
    """A labelled drop-down, the label keeps its share of the row in a narrow sidebar."""
    split = col.row().split(factor=0.38)
    split.label(text=text)
    split.prop(data, prop, text="")


def _children(col):
    """An indented column for what belongs to the checkbox above."""
    row = col.row()
    row.separator(factor=2.0)
    return row.column()


def draw_paths_settings(col, settings, full):
    _switch(col, settings, "paths", "path_alpha")
    if not settings.paths:
        return
    sub = _children(col)
    _choice(sub, settings, "path_color", "Color By")
    # Without a label: its values tell what it is, and need the whole row in a narrow sidebar.
    sub.prop(settings, "path_range", text="")
    if settings.path_range == 'AROUND':
        sub.prop(settings, "path_before")
        sub.prop(settings, "path_after")
    if full:
        sub.prop(settings, "path_thickness")
        if settings.path_color != 'PLAIN':
            sub.prop(settings, "speed_scale")
    if full:
        sub.prop(settings, "dots")
        sub.prop(settings, "ticks")
    sub.prop(settings, "keyframes")
    _switch(sub, settings, "path_edit")
    if settings.path_edit:
        _children(sub).prop(settings, "path_handles")


def draw_onion_settings(col, settings, full):
    _switch(col, settings, "ghosts", "ghost_opacity")
    if not settings.ghosts:
        return
    sub = _children(col)
    if not settings.show_all:
        sub.prop(settings, "ghosts_before")
        sub.prop(settings, "ghosts_after")
    sub.prop(settings, "ghost_step")
    if full:
        _switch(sub, settings, "show_all")
        if settings.show_all:
            _children(sub).prop(settings, "show_all_max")
    else:
        sub.prop(settings, "show_all")
    sub.prop(settings, "heat_ghosts")
    sub.prop(settings, "ghosts_playback")
    if not full:
        return
    sub.prop(settings, "hover_ghost")
    if settings.hover_ghost:
        sub.prop(settings, "pick_radius")
    _switch(sub, settings, "ghost_fade", "ghost_falloff")
    _switch(sub, settings, "ghost_custom_colors")
    if settings.ghost_custom_colors:
        colors = _children(sub)
        colors.prop(settings, "ghost_color_before")
        colors.prop(settings, "ghost_color_after")
    _choice(sub, settings, "ghost_subdiv_cap", "Detail")


class VIEW3D_PT_bfa_motion_view_popover(Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'HEADER'
    bl_label = "Motion View"
    bl_ui_units_x = 13

    def draw(self, context):
        layout = self.layout
        settings = context.scene.bfa_motion_view

        layout.label(text="Motion View")
        col = layout.column()
        col.active = settings.enabled
        draw_paths_settings(col, settings, False)
        draw_onion_settings(col, settings, False)


class SidebarPanel:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Animation"

    @classmethod
    def poll(cls, context):
        return is_supported(context)


def _draw_notices(col, context, lines):
    """Why something has no ghost or path. A label does not wrap: a sidebar too narrow for the line
    gets the reason below the name."""
    # Roughly what fits, in characters of the default font.
    fit = (context.region.width / context.preferences.system.ui_scale - 70) / 6
    for line in lines:
        name, colon, reason = line.partition(": ")
        if len(line) <= fit or not colon:
            col.label(text=line, icon='INFO', translate=False)
        else:
            col.label(text=name + colon.rstrip(), icon='INFO', translate=False)
            col.label(text=reason, icon='BLANK1', translate=False)


class VIEW3D_PT_bfa_motion_view(SidebarPanel, Panel):
    bl_label = "Motion View"

    def draw_header(self, context):
        self.layout.prop(context.scene.bfa_motion_view, "enabled", text="")

    def draw(self, context):
        layout = self.layout
        settings = context.scene.bfa_motion_view

        notices = settings.notices
        if notices:
            _draw_notices(layout.column(align=True), context, notices.split("\n"))

        col = layout.column()
        col.active = settings.enabled
        draw_paths_settings(col, settings, True)
        draw_onion_settings(col, settings, True)


class VIEW3D_PT_bfa_motion_view_performance(SidebarPanel, Panel):
    bl_label = "Performance"
    bl_parent_id = "VIEW3D_PT_bfa_motion_view"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        settings = context.scene.bfa_motion_view
        col = self.layout.column()
        col.prop(settings, "max_objects")
        col.prop(settings, "mesh_budget_mb")
        col.prop(settings, "status_text")


class VIEW3D_PT_bfa_motion_view_legacy(SidebarPanel, MotionPathButtonsPanel, Panel):
    """Blender's own, baked motion paths, and the way from the live paths to them."""
    bl_label = "Legacy Motion Path"
    bl_parent_id = "VIEW3D_PT_bfa_motion_view"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        ob = context.active_object
        layout.operator("anim.bfa_motion_view_bake", icon='BAKE')
        if ob is None:
            return
        if context.pose_object:
            ob = context.pose_object
            bone = context.active_pose_bone
            self.draw_settings(
                context, ob.pose.animation_visualization, bone.motion_path if bone else None, bones=True)
        else:
            self.draw_settings(context, ob.animation_visualization, ob.motion_path)


classes = (
    VIEW3D_MT_motion_path_point,
    VIEW3D_MT_motion_path_keys,
    VIEW3D_MT_motion_path_handle_type,
    VIEW3D_PT_bfa_motion_view_popover,
    VIEW3D_PT_bfa_motion_view,
    VIEW3D_PT_bfa_motion_view_performance,
    VIEW3D_PT_bfa_motion_view_legacy,
)

if __name__ == "__main__":  # only for live edit.
    from bpy.utils import register_class
    for cls in classes:
        register_class(cls)
