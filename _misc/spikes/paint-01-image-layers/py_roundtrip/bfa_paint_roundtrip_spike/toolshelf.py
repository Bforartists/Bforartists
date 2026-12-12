# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - prototype: research spike, not shippable. Paint Over entries of the tool shelf tab "Layer" and of the menus.
"""The Paint Over buttons: the entry lists (``from_3d_entries``, ``to_3d_entries``) used by the header menu "Layer"
(ui.py), the tool shelf tab "Layer" and the popover, so all three show the same wording, icons and order, and the
two tool shelf panels "From 3D" and "Back to 3D". They go into the tab "Layer" of the layers add-on, below its panels
Layer, Transform and Snap, because the Paint Over operators are layer operations (header menu "Layer" has the same
groups, in the same order). Values and toggles live in the header popover and the sidebar panel (ui.py); there is no
slider here, they do not fit a narrow icon shelf.

Button helpers (OperatorEntry, draw_entries, 1 / 2 / 3 icons per row or text buttons) are bl_ui.bfa_image_layers_shelf.
Titles are plain text, every button has an icon.

Wording (one table for menu, shelf, popover and tooltips; the group label above says "From 3D" / "Back to 3D"):
  From 3D:     Pull Render, Pull Composite, Pull Viewport, Refresh Render
  Back to 3D:  Send to Camera / Remove from Camera, Send to Compositor / Remove from Compositor,
               Layers to Planes / Remove Planes
"""

import sys

import bpy
from bpy.types import Panel

from bl_ui import bfa_image_layers_shelf as shelf
from bl_ui.bfa_image_layers_shelf import OperatorEntry, Separator, draw_entries, tab_category_fix, tab_poll

from . import stack_min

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
    """BFA - paint layers (round 8): the From 3D / Back to 3D panels of the tab "Layer" show for a layered image only, so
    the tab disappears on a plain image. The pulls of a plain image are in the Paint Over popover and Image > From 3D."""
    return tab_poll(context) and stack_min.is_stack(getattr(context.space_data, "image", None))


def from_3d_entries():
    """The buttons that bring a picture from 3D into the Image Editor. Each adds the picture as a new layer on top of
    the shown layered image, or starts a new layered image when the shown image has no layers. Icons: RENDER_RESULT /
    NODE_COMPOSITING / VIEW3D are the editors the picture comes from."""
    return [
        OperatorEntry("bfa_paint.paint_over_render", text="Pull Render", icon='RENDER_RESULT'),
        OperatorEntry("bfa_paint.paint_over_render", text="Pull Composite", icon='NODE_COMPOSITING',
                      props={"source": 'COMPOSITE'}),
        OperatorEntry("bfa_paint.paint_over_viewport", text="Pull Viewport", icon='VIEW3D'),
        OperatorEntry("bfa_paint.refresh_render_layer", text="Refresh Render", icon='FILE_REFRESH'),
    ]


def to_3d_entries(context):
    """The send / remove buttons: one button per target that sends, and once sent takes the painting away again
    (drawn pressed). Used by the "Back to 3D" panel, the Layer menu and the Paint Over popover."""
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
        planes = OperatorEntry("bfa_paint.camera_planes_remove", text="Remove Planes", icon='IMAGE_LAYER_PLANES_REMOVE',
                               depress=True)
    else:
        planes = OperatorEntry("bfa_paint.layers_to_camera_planes", text="Layers to Planes", icon='IMAGE_LAYER_PLANES')
    return [cam, comp, planes]


class IMAGE_PT_bfa_paint_over_from3d(Panel):
    bl_label = "From 3D"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'TOOLS'
    bl_category = "Layer"
    bl_options = {'HIDE_BG'}

    @classmethod
    def poll(cls, context):
        return _tab_poll(context)

    def draw(self, context):
        entries = from_3d_entries()
        draw_entries(self.layout, context, entries[:3] + [Separator] + entries[3:])


class IMAGE_PT_bfa_paint_over_to3d(Panel):
    bl_label = "Back to 3D"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'TOOLS'
    bl_category = "Layer"
    bl_options = {'HIDE_BG'}

    @classmethod
    def poll(cls, context):
        return _tab_poll(context)

    def draw(self, context):
        draw_entries(self.layout, context, to_3d_entries(context))


classes = (
    IMAGE_PT_bfa_paint_over_from3d,
    IMAGE_PT_bfa_paint_over_to3d,
)
tab_category_fix(classes)
