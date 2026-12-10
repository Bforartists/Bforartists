# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - prototype: research spike, not shippable. Tool shelf tab "Paint Over" in the Image Editor.
"""Follows the Bforartists tool shelf standard (space_image_uv_toolbar_tabs.py):

- region 'TOOLS', ``bl_category`` makes the tab, panels with HIDE_BG,
- buttons are entries drawn by draw_entries(): text buttons (scale_y 2) when the shelf is wide,
  an icon-only grid of 1, 2 or 3 buttons per row when it is narrow,
- the panel only shows when the shelf tabs are on (``space.show_toolshelf_tabs``).

The entry classes and the column helper are a copy of bl_ui.space_toolsystem_common (so the add-on
does not import a BFA-only module). The only addition is ``poll_name``: with it the button is
drawn greyed out (and shows the poll message as tooltip) instead of being left out.
Titles are plain text, every button has an icon.
"""

import dataclasses
import sys

import bpy
from bpy.types import Panel

# BFA - prototype: set by tests to draw a fixed column count (1..4) instead of measuring the region width.
FORCE_COLUMNS = None


def toolsystem_column_count(region, layout=None):
    # BFA - prototype: the built-in version imports this from bl_ui.space_toolsystem_common.
    """Copy of bl_ui.space_toolsystem_common.toolsystem_column_count (BFA)."""
    if FORCE_COLUMNS is not None:
        return FORCE_COLUMNS
    tear_off_width = getattr(layout, "tear_off_width", 0.0) if layout is not None else 0.0
    if tear_off_width > 0.0:
        width_scale = tear_off_width
        tabs_offset = 0.0
    else:
        system = bpy.context.preferences.system
        view2d = region.view2d
        view2d_scale = (view2d.region_to_view(1.0, 0.0)[0] - view2d.region_to_view(0.0, 0.0)[0])
        width_scale = region.width * view2d_scale / system.ui_scale
        show_tabs = getattr(bpy.context.space_data, 'show_toolshelf_tabs', True)
        tabs_offset = 0.0 if show_tabs else 20.0
    if width_scale > (200.0 - tabs_offset):
        return 4
    if width_scale > (160.0 - tabs_offset):
        return 3
    if width_scale > (120.0 - tabs_offset):
        return 2
    return 1


Separator = object()


@dataclasses.dataclass(slots=True)
class OperatorEntry:
    operator: str
    text: str = None
    icon: str = 'NONE'
    props: dict = None
    depress: bool = False      # a toggle that is on: drawn pressed, so an icon-only button still shows its state

    def draw(self, layout, *, as_icon):
        if as_icon:
            op = layout.operator(self.operator, text="", icon=self.icon, depress=self.depress)
        else:
            op = layout.operator(self.operator, text=self.text, icon=self.icon, depress=self.depress)
        for key, value in (self.props or {}).items():
            setattr(op, key, value)


def draw_entries(layout, context, entries):
    column_count = toolsystem_column_count(context.region, layout)
    if column_count == 4:
        col = layout.column(align=True)
        col.scale_y = 2
        for entry in entries:
            if entry is Separator:
                col.separator(factor=0.5)
            else:
                entry.draw(col, as_icon=False)
        return
    index = 0
    col = layout.column(align=True)
    row = None
    for entry in entries:
        if entry is Separator:
            col = layout.column(align=True)
            row = col.row(align=True)
            row.scale_x = 2
            row.scale_y = 2
            row.alignment = 'LEFT'
            index = 0
            continue
        if index == 0:
            row = col.row(align=True)
            row.scale_x = 2
            row.scale_y = 2
            row.alignment = 'LEFT'
        entry.draw(row, as_icon=True)
        index = (index + 1) % column_count


# ------------------------------------------------------------------ state

def _pkg():
    return sys.modules[__package__]


def _flat(context):
    sd = context.space_data
    img = getattr(sd, "image", None)
    return img if _pkg().stack_min.is_stack(img) else None


def _tab_poll(context):
    sd = context.space_data
    if sd is None or sd.type != 'IMAGE_EDITOR':
        return False
    return (getattr(sd, "show_toolshelf_tabs", True) and sd.mode != 'UV'
            and getattr(sd, "ui_mode", 'VIEW') != 'MASK')


class IMAGE_PT_bfa_paint_over_from3d(Panel):
    bl_label = "From 3D"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'TOOLS'
    bl_category = "Paint Over"
    bl_options = {'HIDE_BG'}

    @classmethod
    def poll(cls, context):
        return _tab_poll(context)

    def draw(self, context):
        entries = [
            OperatorEntry("bfa_paint.paint_over_render", text="Paint Over Render", icon='RENDER_RESULT'),
            OperatorEntry("bfa_paint.paint_over_viewport", text="Paint Over Viewport", icon='VIEW3D'),
            Separator,
            OperatorEntry("bfa_paint.refresh_render_layer", text="Refresh Render", icon='FILE_REFRESH'),
        ]
        draw_entries(self.layout, context, entries)


class IMAGE_PT_bfa_paint_over_to3d(Panel):
    bl_label = "Back to 3D"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'TOOLS'
    bl_category = "Paint Over"
    bl_options = {'HIDE_BG'}

    @classmethod
    def poll(cls, context):
        return _tab_poll(context)

    def draw(self, context):
        pkg = _pkg()
        flat = _flat(context)
        scene = context.scene
        # One button per target: it sends, and once sent it takes the painting away again.
        if flat is not None and pkg.in_camera(flat, scene):
            cam = OperatorEntry("bfa_paint.show_in_camera_remove", text="Remove from Camera", icon='VIEW_CAMERA',
                                depress=True)
        else:
            cam = OperatorEntry("bfa_paint.show_in_camera", text="Send to Camera", icon='VIEW_CAMERA')
        if flat is not None and pkg.in_compositor(flat, scene):
            comp = OperatorEntry("bfa_paint.composite_remove", text="Remove from Compositor", icon='NODE_COMPOSITING',
                                 depress=True)
        else:
            comp = OperatorEntry("bfa_paint.composite_over_render", text="Send to Compositor",
                                 icon='NODE_COMPOSITING')
        if flat is not None and pkg.find_planes(flat.name):
            planes = OperatorEntry("bfa_paint.camera_planes_remove", text="Remove Planes", icon='IMAGE_PLANE',
                                   depress=True)
        else:
            planes = OperatorEntry("bfa_paint.layers_to_camera_planes", text="Layers to Planes",
                                   icon='IMAGE_PLANE')
        draw_entries(self.layout, context, [cam, comp, Separator, planes])


class IMAGE_PT_bfa_paint_over_settings(Panel):
    """Live settings of what was sent. Nothing here until something was sent."""
    bl_label = "Settings"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'TOOLS'
    bl_category = "Paint Over"
    bl_options = {'HIDE_BG'}

    @classmethod
    def poll(cls, context):
        if not _tab_poll(context):
            return False
        # Sliders do not fit the icon-only shelf (labels are cut): narrow shelf -> use the header popover or sidebar.
        if toolsystem_column_count(context.region) != 4:
            return False
        flat = _flat(context)
        return flat is not None and bool(_settings(flat, context.scene))

    def draw(self, context):
        layout = self.layout
        for label, owner, path in _settings(_flat(context), context.scene):
            layout.prop(owner, path, text=label, slider=(label in ("Opacity", "Bias")))


def _settings(flat, scene):
    pkg = _pkg()
    out = []
    cam = scene.camera
    if cam is not None:
        for b in cam.data.background_images:
            if b.image == flat:
                out.append(("Opacity", b, "alpha"))
    if pkg.find_planes(flat.name) or pkg.sync.depth_comp_shown(flat, scene):
        out.extend((("Near", flat, '["bfa_near"]'), ("Far", flat, '["bfa_far"]'),
                    ("Bias", flat, '["bfa_bias"]')))
    return out


classes = (
    IMAGE_PT_bfa_paint_over_from3d,
    IMAGE_PT_bfa_paint_over_to3d,
    IMAGE_PT_bfa_paint_over_settings,
)

# Vanilla Blender has no HIDE_BG panel option (the Bforartists tool shelf tabs): fall back to the sidebar
# so the add-on still loads and works there.
if 'HIDE_BG' not in bpy.types.Panel.bl_rna.properties['bl_options'].enum_items.keys():
    for _c in classes:
        _c.bl_region_type = 'UI'
        _c.bl_options = set()
