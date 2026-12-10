# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - prototype: interface arrangement for the 3D -> 2D -> 3D paint-over loop (spike paint-01).
"""Where the controls live (the minimal set), besides the Image Editor tool shelf tab (toolshelf.py):

- Image Editor header, right side: a "Paint Over" popover (like the Overlays dropdown) with the four state
  toggles (camera, compositor, planes, depth composite), the live values of what was sent (camera opacity,
  Near / Far / Bias) and a warning line when a layer's blend mode is lost on the way back to 3D.
- 3D View header, right side: a "Paint Over" button that takes the camera view into the Image Editor.
- The depth of each layer is NOT here: it is a row under Blend Mode and Opacity in the Layers panel
  (bfa_paint_layers_spike/ui.py), added through its ``extra_rows`` hook (see ``layers_panel_rows``).
- No Compositor header entry: the composite comes into the Image Editor with the tool shelf button
  "Paint Over Composite", which is as many clicks (one) and sits where the user already is.

All four toggles act through ONE operator, ``bfa_paint.toggle_target`` (send or remove), so the popover,
the tool shelf and scripts share one code path. State is read from the data (camera background images,
compositor nodes, plane objects), nothing is stored in the UI.

Limits: the header draw functions are appended from Python (``*_HT_header.append``). BFA - prototype: the
built-in version would put these entries into space_image.py / space_view3d.py headers.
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


def settings_rows(flat, scene):
    """[(label, owner, path)] the live values of what was sent: camera opacity, and the depth range."""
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


def draw_popover_body(layout, context):
    """The state toggles (checkbox icon left of the label), the live settings and the blend mode warning."""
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
    rows = settings_rows(flat, scene)
    if rows:
        layout.separator()
        col = layout.column(align=True)
        for label, owner, path in rows:
            col.prop(owner, path, text=label, slider=(label in ("Opacity", "Bias")))
    if target_state(flat, scene, 'PLANES') or target_state(flat, scene, 'DEPTH'):
        names = pkg.sync.blend_ignored(flat)
        if names:
            layout.separator()
            col = layout.column(align=True)
            col.label(text="Blend mode is ignored for:", icon='ERROR')
            for n in names:
                col.label(text=n)


def layers_panel_rows(layout, context, flat, layer_image):
    """Hook of the Layers panel (extra_rows): the depth of the active layer, under Blend Mode and Opacity.

    Shown only when the painting is sent as planes or depth composite: that is the only time the number does
    anything, an always-visible slider with no effect would be noise. It is the native layer key ``depth``: the
    Layers add-on's item for the layer mirrors it and an edit goes through ``image.bfa_layer_set(depth=...)``, one
    undo step per edit. 0 means automatic from Near / Far / Bias (the
    header popover)."""
    pkg = _pkg()
    if layer_image is None or not (target_state(flat, context.scene, 'PLANES')
                                   or target_state(flat, context.scene, 'DEPTH')):
        return
    wm = context.window_manager
    items = wm.bfa_pl_items
    if 0 <= wm.bfa_pl_index < len(items):
        layout.prop(items[wm.bfa_pl_index], "depth", text="Depth")


def _popover_class():
    class P(Panel):
        bl_idname = "IMAGE_EDITOR_PT_bfa_paint_over_popover"
        bl_label = "Paint Over"
        bl_space_type = 'IMAGE_EDITOR'
        bl_region_type = 'HEADER'
        bl_ui_units_x = 12

        def draw(self, context):
            draw_popover_body(self.layout, context)
    P.__name__ = P.bl_idname
    return P


POPOVER = _popover_class()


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
    """Make a painting from the camera view and open it in the Image Editor"""
    bl_idname = "bfa_paint.paint_over_here"
    bl_label = "Paint Over"
    bl_description = "Take the camera view into a new layered painting in the Image Editor"
    bl_options = {'REGISTER'}      # no UNDO: paint_over_viewport's native operators push the undo steps

    @classmethod
    def poll(cls, context):
        if context.scene.camera is None:
            cls.poll_message_set("The scene has no camera")
            return False
        return True

    def execute(self, context):
        area = find_image_editor(context)
        if area is None:
            self.report({'ERROR'}, "No Image Editor in this window")
            return {'CANCELLED'}
        before = {i.name for i in stack_min.all_stacks()}
        if 'FINISHED' not in bpy.ops.bfa_paint.paint_over_viewport():
            return {'CANCELLED'}
        flat = next(i for i in stack_min.all_stacks() if i.name not in before)      # the one just made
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
    self.layout.operator("bfa_paint.paint_over_here", text="Paint Over", icon='RENDER_RESULT')


HEADERS = ((lambda: bpy.types.IMAGE_HT_header, _image_header),
           (lambda: bpy.types.VIEW3D_HT_header, _view3d_header))

classes = (BFA_OT_toggle_target, BFA_OT_open_in_image_editor, POPOVER)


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
