# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - prototype: interface arrangement for the 3D -> 2D -> 3D paint-over loop (spike paint-01).
"""Where the controls live, besides the Image Editor tool shelf tab (toolshelf.py):

- Image Editor header, right side: a "Paint Over" popover (like the Overlays dropdown) showing where the
  active painting is shown and its few live settings.
- Image Editor sidebar (right): the painting's depth range and a depth value per layer.
- 3D View header and Compositor header, right side: a "Paint Over" button that takes the current camera
  view (3D) or the composite (Compositor) into the Image Editor, plus the same popover.

All four toggles act through ONE operator, ``bfa_paint.toggle_target`` (send or remove), so the popover,
the tool shelf and scripts share one code path. State is read from the data (camera background images,
compositor nodes, plane objects), nothing is stored in the UI.

Limits: the header draw functions are appended from Python (``*_HT_header.append``). BFA - prototype: the
built-in version would put these entries into space_image.py / space_view3d.py / space_node.py headers.
"""

import sys

import bpy
from bpy.props import EnumProperty, StringProperty
from bpy.types import Operator, Panel

from . import stack_min

TARGETS = (('CAMERA', "In Camera", "Show the painting in the camera view"),
           ('COMPOSITOR', "In Compositor", "Composite the painting over every render"),
           ('PLANES', "As Planes", "Layers as planes in front of the camera"),
           ('DEPTH', "By Depth", "Composite each layer at its depth, behind nearer objects"))


def _pkg():
    return sys.modules[__package__]


def target_state(flat, scene, target):
    """Is the painting currently shown in this target?"""
    pkg = _pkg()
    if target == 'CAMERA':
        return pkg.in_camera(flat, scene)
    if target == 'PLANES':
        return bool(pkg.find_planes(flat.name))
    if target == 'DEPTH':
        return pkg.sync.depth_comp_shown(flat, scene)
    # COMPOSITOR: the flat-over effect or splice, not the depth chain
    return pkg.in_compositor(flat, scene) and not pkg.sync.depth_comp_shown(flat, scene)


class BFA_OT_toggle_target(Operator):
    """Send the painting to a target, or take it away again when it is already there"""
    bl_idname = "bfa_paint.toggle_target"
    bl_label = "Show Painting"
    bl_options = {'REGISTER', 'UNDO'}

    target: EnumProperty(items=TARGETS, name="Target", options={'SKIP_SAVE'})
    image_name: StringProperty(default="", options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        pkg = _pkg()
        flat = pkg._flat_for_poll(context)
        if flat is None:
            cls.poll_message_set("Open a layered painting in the Image Editor first")
            return False
        if context.scene.camera is None:
            cls.poll_message_set("The scene has no camera")
            return False
        return True

    def execute(self, context):
        pkg = _pkg()
        flat = pkg._flat_from(context, self.image_name) or pkg._flat_for_poll(context)
        if flat is None:
            return {'CANCELLED'}
        scene, t = context.scene, self.target
        on = target_state(flat, scene, t)
        ops = bpy.ops.bfa_paint
        kw = {"image_name": flat.name}
        if t == 'CAMERA':
            (ops.show_in_camera_remove if on else ops.show_in_camera)(**kw)
        elif t == 'PLANES':
            (ops.camera_planes_remove if on else ops.layers_to_camera_planes)(**kw)
        elif t == 'DEPTH':
            if on:
                ops.composite_remove()
            else:
                ops.composite_over_render(by_depth=True, **kw)
        else:
            if on:
                ops.composite_remove()
            else:
                ops.composite_over_render(by_depth=False, **kw)
        return {'FINISHED'}


def draw_popover_body(layout, context):
    """The state toggles (checkbox icon left of the label) and the live settings."""
    pkg = _pkg()
    flat = pkg._flat_for_poll(context)
    if flat is None:
        layout.label(text="No layered painting open")
        return
    scene = context.scene
    col = layout.column(align=True)
    for key, label, desc in TARGETS:
        on = target_state(flat, scene, key)
        op = col.operator("bfa_paint.toggle_target", text=label, icon='CHECKBOX_HLT' if on else 'CHECKBOX_DEHLT')
        op.target = key
        op.image_name = flat.name
    from .toolshelf import _settings
    rows = _settings(flat, scene)
    if rows:
        layout.separator()
        col = layout.column(align=True)
        for label, owner, path in rows:
            col.prop(owner, path, text=label, slider=(label in ("Opacity", "Bias")))


def _popover_class(space_type):
    class P(Panel):
        bl_idname = "%s_PT_bfa_paint_over_popover" % space_type
        bl_label = "Paint Over"
        bl_space_type = space_type
        bl_region_type = 'HEADER'
        bl_ui_units_x = 12

        def draw(self, context):
            draw_popover_body(self.layout, context)
    P.__name__ = P.bl_idname
    return P


POPOVERS = {st: _popover_class(st) for st in ('IMAGE_EDITOR', 'VIEW_3D', 'NODE_EDITOR')}


# ---------------------------------------------------------------- sidebar: depth values

class IMAGE_PT_bfa_paint_over_depth(Panel):
    """Depth range of the painting and one depth per layer, shared by the planes and the depth composite."""
    bl_label = "Depth"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'UI'
    bl_category = "Paint Over"

    @classmethod
    def poll(cls, context):
        sd = context.space_data
        return sd is not None and sd.type == 'IMAGE_EDITOR' and stack_min.is_stack(sd.image)

    def draw(self, context):
        pkg = _pkg()
        flat = context.space_data.image
        layout = self.layout
        if pkg.sync.NEAR not in flat.keys():
            layout.label(text="Not set yet: Layers to Planes or By Depth creates it")
            return
        col = layout.column(align=True)
        col.prop(flat, '["bfa_near"]', text="Near")
        col.prop(flat, '["bfa_far"]', text="Far")
        col.prop(flat, '["bfa_bias"]', text="Bias", slider=True)
        layout.label(text="Depth per layer (0 = automatic)")
        col = layout.column(align=True)
        for i in reversed(range(stack_min.layer_count(flat))):
            L = stack_min.layer(flat, i)
            img = L["image"]
            if img is None or L["reference"]:
                continue
            if pkg.sync.LAYER_DEPTH in img.keys():
                col.prop(img, '["%s"]' % pkg.sync.LAYER_DEPTH, text=L["name"])
            else:
                col.label(text="%s: automatic" % L["name"])


# ---------------------------------------------------------------- header entries

def find_image_editor(context):
    """An Image Editor area to show a painting in: this screen's, else turn a Timeline / Dope Sheet into
    one, else None. BFA - prototype: the built-in version would use the workspace's paint editor."""
    screen = context.window.screen if context.window else None
    if screen is None:
        return None
    for a in screen.areas:
        if a.type == 'IMAGE_EDITOR':
            return a
    for a in screen.areas:
        if a.type in {'TIMELINE', 'DOPESHEET_EDITOR'}:
            a.type = 'IMAGE_EDITOR'
            return a
    return None


class BFA_OT_open_in_image_editor(Operator):
    """Make a painting from this editor's current picture and open it in the Image Editor"""
    bl_idname = "bfa_paint.paint_over_here"
    bl_label = "Paint Over"
    bl_description = ("Take what this editor shows (the camera view, or the composite) into a new layered painting "
                      "in the Image Editor")
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        if context.scene.camera is None and context.space_data.type == 'VIEW_3D':
            cls.poll_message_set("The scene has no camera")
            return False
        if context.space_data.type == 'NODE_EDITOR' and not _pkg().has_render(context.scene):
            cls.poll_message_set("Render the scene first (F12)")
            return False
        return True

    def execute(self, context):
        pkg = _pkg()
        area = find_image_editor(context)
        if area is None:
            self.report({'ERROR'}, "No Image Editor in this window")
            return {'CANCELLED'}
        if context.space_data.type == 'VIEW_3D':
            r = bpy.ops.bfa_paint.paint_over_viewport()
        else:
            r = bpy.ops.bfa_paint.paint_over_render(source='COMPOSITE')
        if 'FINISHED' not in r:
            return {'CANCELLED'}
        flat = stack_min.all_stacks()[-1]        # the one just made
        sd = area.spaces.active
        sd.image = flat
        try:
            sd.ui_mode = 'PAINT'
        except (AttributeError, TypeError):
            pass
        area.tag_redraw()
        return {'FINISHED'}


def _image_header(self, context):
    # BFA - prototype: becomes part of IMAGE_HT_header (right side, next to the overlay dropdowns).
    layout = self.layout
    if context.space_data.mode == 'UV':
        return
    layout.popover(panel="IMAGE_EDITOR_PT_bfa_paint_over_popover", text="Paint Over", icon='IMAGE_PLANE')


def _view3d_header(self, context):
    # BFA - prototype: becomes part of VIEW3D_HT_header next to the overlay and shading popovers.
    layout = self.layout
    row = layout.row(align=True)
    row.operator("bfa_paint.paint_over_here", text="", icon='RENDER_RESULT')
    row.popover(panel="VIEW_3D_PT_bfa_paint_over_popover", text="")


def _node_header(self, context):
    # BFA - prototype: becomes part of NODE_HT_header, compositor only, next to the viewer / overlay controls.
    if context.space_data.tree_type != 'CompositorNodeTree':
        return
    row = self.layout.row(align=True)
    row.operator("bfa_paint.paint_over_here", text="", icon='RENDER_RESULT')
    row.popover(panel="NODE_EDITOR_PT_bfa_paint_over_popover", text="")


HEADERS = ((lambda: bpy.types.IMAGE_HT_header, _image_header),
           (lambda: bpy.types.VIEW3D_HT_header, _view3d_header),
           (lambda: bpy.types.NODE_HT_header, _node_header))

classes = (BFA_OT_toggle_target, BFA_OT_open_in_image_editor, IMAGE_PT_bfa_paint_over_depth) + tuple(POPOVERS.values())


def register_headers():
    for get, fn in HEADERS:
        try:
            get().append(fn)
        except AttributeError:
            pass


def unregister_headers():
    for get, fn in HEADERS:
        try:
            get().remove(fn)
        except (AttributeError, ValueError):
            pass
