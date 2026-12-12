# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - prototype: research spike, not shippable. Tool shelf tab "Paint Over" in the Image Editor.
"""Tool shelf tab "Paint Over": the operator buttons (From 3D, Back to 3D), the second place after the Image Editor
header menu "Paint Over" (ui.py), which draws the same entries (``from_3d_entries`` / ``to_3d_entries``). Values
and toggles live in the header popover (ui.py); there is no settings panel here, sliders do not fit a narrow icon
shelf.

Follows the Bforartists tool shelf standard (space_image_uv_toolbar_tabs.py):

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

# The camera icon of camera data in the Outliner (outliner_draw.cc: ID_CA -> ICON_OUTLINER_DATA_CAMERA).
CAMERA_ICON = 'OUTLINER_DATA_CAMERA'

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


def from_3d_entries():
    """The buttons that bring a picture from 3D into the Image Editor (tool shelf panel "From 3D" and the
    "From 3D" group of the Paint Over menu). Icons: RENDER_RESULT / NODE_COMPOSITING / VIEW3D are the editors the
    picture comes from."""
    return [
        OperatorEntry("bfa_paint.paint_over_render", text="Paint Over Render", icon='RENDER_RESULT'),
        OperatorEntry("bfa_paint.paint_over_render", text="Paint Over Composite", icon='NODE_COMPOSITING',
                      props={"source": 'COMPOSITE'}),
        OperatorEntry("bfa_paint.paint_over_viewport", text="Paint Over Viewport", icon='VIEW3D'),
        OperatorEntry("bfa_paint.refresh_render_layer", text="Refresh Render", icon='FILE_REFRESH'),
    ]


def option_entries(option):
    """The Paint Over buttons with one option set, for the dropdown next to the From 3D buttons and the
    Paint Over menu. ``option`` is 'new_painting' (always start another painting) or 'into_current' (put the
    picture into the open painting even when it already shows that painting). The operators carry no Adjust
    Last Operation panel (they must not carry UNDO), so these entries are where the options are chosen;
    Shift+click on the plain button is the shortcut for new_painting."""
    suffix = "New Painting" if option == 'new_painting' else "Into Current Painting"
    return [
        OperatorEntry("bfa_paint.paint_over_render", text="Paint Over Render (%s)" % suffix, icon='RENDER_RESULT',
                      props={option: True}),
        OperatorEntry("bfa_paint.paint_over_render", text="Paint Over Composite (%s)" % suffix,
                      icon='NODE_COMPOSITING', props={"source": 'COMPOSITE', option: True}),
        OperatorEntry("bfa_paint.paint_over_viewport", text="Paint Over Viewport (%s)" % suffix, icon='VIEW3D',
                      props={option: True}),
    ]


def to_3d_entries(context):
    """The send / remove buttons (tool shelf panel "Back to 3D" and the "Back to 3D" group of the menu): one
    button per target that sends, and once sent takes the painting away again (drawn pressed)."""
    pkg = _pkg()
    flat = _flat(context)
    scene = context.scene
    if flat is not None and pkg.in_camera(flat, scene):
        cam = OperatorEntry("bfa_paint.show_in_camera_remove", text="Remove from Camera", icon=CAMERA_ICON,
                            depress=True)
    else:
        cam = OperatorEntry("bfa_paint.show_in_camera", text="Send to Camera", icon=CAMERA_ICON)
    if flat is not None and pkg.in_compositor(flat, scene):
        comp = OperatorEntry("bfa_paint.composite_remove", text="Remove from Compositor", icon='NODE_COMPOSITING',
                             depress=True)
    else:
        comp = OperatorEntry("bfa_paint.composite_over_render", text="Send to Compositor", icon='NODE_COMPOSITING')
    if flat is not None and pkg.find_planes(flat.name):
        planes = OperatorEntry("bfa_paint.camera_planes_remove", text="Remove Planes", icon='IMAGE_PLANE',
                               depress=True)
    else:
        planes = OperatorEntry("bfa_paint.layers_to_camera_planes", text="Layers to Planes", icon='IMAGE_PLANE')
    return [cam, comp, planes]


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
        entries = from_3d_entries()
        draw_entries(self.layout, context, entries[:3] + [Separator] + entries[3:])
        # The small arrow: New Painting / Into Current Painting variants (no Adjust Last Operation panel).
        self.layout.menu("IMAGE_MT_bfa_paint_over_options", text="", icon='DOWNARROW_HLT')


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
        cam, comp, planes = to_3d_entries(context)
        draw_entries(self.layout, context, [cam, comp, Separator, planes])


def layer_transform_entries():
    """The native layer transform operators (image_bfa_layer_ops.cc) on the active layer: the third place after
    the layer menu and the sidebar Layers panel. No ``image`` property: the operators take the image of the
    editor. Icons are stand-ins from the existing set (listed in FINDINGS.md)."""
    return [
        OperatorEntry("image.bfa_layer_transform_apply", text="Apply Transform", icon='CHECKMARK'),
        OperatorEntry("image.bfa_layer_transform_clear", text="Clear Transform", icon='CLEAR'),
        Separator,
        OperatorEntry("image.bfa_layer_fit", text="Fit to Canvas", icon='ZOOM_ALL', props={"mode": 'FIT'}),
        OperatorEntry("image.bfa_layer_fit", text="Fill Canvas", icon='FULLSCREEN_ENTER', props={"mode": 'FILL'}),
        OperatorEntry("image.bfa_layer_fit", text="Center on Canvas", icon='ALIGN_CENTER', props={"mode": 'CENTER'}),
        OperatorEntry("image.bfa_layer_fit", text="Stretch to Canvas", icon='FULLSCREEN_EXIT', props={"mode": 'STRETCH'}),
        Separator,
        OperatorEntry("image.bfa_layer_to_cursor", text="Layer to Cursor", icon='PIVOT_CURSOR'),
        OperatorEntry("image.bfa_layer_cursor_to_layer", text="Cursor to Layer", icon='CURSOR'),
        OperatorEntry("image.bfa_cursor_to_canvas", text="Cursor to Canvas Center", icon='CURSORTOCENTER', props={"target": 'CENTER'}),
        OperatorEntry("image.bfa_cursor_to_canvas", text="Cursor to Origin", icon='ORIGIN_TO_CURSOR', props={"target": 'ORIGIN'}),
        Separator,
        OperatorEntry("image.bfa_layer_flip", text="Flip Horizontal", icon='FLIP_X', props={"direction": 'HORIZONTAL'}),
        OperatorEntry("image.bfa_layer_flip", text="Flip Vertical", icon='FLIP_Y', props={"direction": 'VERTICAL'}),
    ]


class IMAGE_PT_bfa_layer_transform_shelf(Panel):
    bl_label = "Layer Transform"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'TOOLS'
    bl_category = "Paint Over"
    bl_options = {'HIDE_BG'}

    @classmethod
    def poll(cls, context):
        # Hidden for a group row (the operators refuse it), like the sidebar sub-panel.
        flat = _flat(context)
        if not _tab_poll(context) or flat is None:
            return False
        act = flat.bfa_layers.active
        return act is not None and not act.is_group

    def draw(self, context):
        draw_entries(self.layout, context, layer_transform_entries())


classes = (
    IMAGE_PT_bfa_paint_over_from3d,
    IMAGE_PT_bfa_paint_over_to3d,
    IMAGE_PT_bfa_layer_transform_shelf,
)

# Vanilla Blender has no HIDE_BG panel option (the Bforartists tool shelf tabs): fall back to the sidebar
# so the add-on still loads and works there.
if 'HIDE_BG' not in bpy.types.Panel.bl_rna.properties['bl_options'].enum_items.keys():
    for _c in classes:
        _c.bl_region_type = 'UI'
        _c.bl_options = set()
