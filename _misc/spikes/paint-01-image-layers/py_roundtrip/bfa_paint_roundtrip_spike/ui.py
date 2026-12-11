# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - prototype: interface arrangement for the 3D -> 2D -> 3D paint-over loop (spike paint-01).
"""Where the controls live, besides the Image Editor tool shelf tab (toolshelf.py):

- Image Editor header, menu row (next to Image / Brush): the "Paint Over" menu. It holds EVERY operator, in two
  groups (From 3D, Back to 3D), so everything is reachable with the sidebar and the tool shelf closed.
- Image Editor header, right side, with the overlay controls: an icon button (View Layer icon, a new icon with a
  brush is to be drawn) that switches the painting on and off everywhere it is shown in 3D, and the arrow next to
  it that opens the popover. The popover has state toggles and live settings only, no operator buttons that repeat
  the menu: Show in 3D (Camera, Compositor, Planes), then a section per target that is on (Camera: Opacity;
  Compositor: By Depth; Depth: Near, Far, Bias; Planes: Follow Camera, Shading) and a blend mode warning. On an image without layers the popover
  has one button, Convert to Layered Image.
- 3D View header, right side: a "Paint Over" button that takes the camera view into the Image Editor.
- The depth of each layer is NOT here: it is a row under Blend Mode and Opacity in the Layers panel
  (bfa_paint_layers_spike/ui.py), added through its ``extra_rows`` hook (see ``layers_panel_rows``).

All toggles act through ONE operator, ``bfa_paint.toggle_target`` (send or remove), so the popover, scripts and the
tests share one code path. State is read from the data (camera background images, compositor nodes, plane objects,
the painting's ``bfa_paint_over`` options), nothing is stored in the UI.

Limits: the header draw functions are appended from Python (``*_HT_header.append``), so the overlay-area controls
come after the Options popover, the right end of the header, and not inside the overlay row. BFA - prototype: the
built-in version puts them into ``space_image.py`` (see the markers below).
"""

import sys

import bpy
from bpy.props import EnumProperty, StringProperty
from bpy.types import Menu, Operator, Panel

from . import stack_min, toolshelf

TARGETS = (('CAMERA', "Camera", "Show the painting in the camera view"),
           ('COMPOSITOR', "Compositor", "Composite the painting over every render"),
           ('PLANES', "Planes", "Layers as planes in front of the camera"),
           ('DEPTH', "By Depth", "Composite each layer at its depth, behind nearer objects"))

# BFA - prototype: icon of the Paint Over header button and menu. The wanted icon is the View Layer icon with a paint
# brush; until it is drawn the View Layer icon stands in.
PAINT_OVER_ICON = 'RENDERLAYERS'


def _pkg():
    return sys.modules[__package__]


def target_state(flat, scene, target):
    """Is the painting currently shown in this target? While the master switch hides it, the compositor targets
    count as on when they were on before (the nodes are taken out, the kind is remembered on the painting)."""
    pkg = _pkg()
    if target == 'CAMERA':
        return pkg.in_camera(flat, scene)
    if target == 'PLANES':
        return bool(pkg.find_planes(flat.name))
    hidden = flat.get(pkg.sync.HIDDEN_COMP)
    if target == 'DEPTH':
        return pkg.sync.depth_comp_shown(flat, scene) or hidden == 'DEPTH'
    if target == 'COMPOSITOR':
        return pkg.in_compositor(flat, scene) or hidden is not None
    return False


def shown_anywhere(flat, scene):
    return any(target_state(flat, scene, t) for t in ('CAMERA', 'COMPOSITOR', 'PLANES'))


class BFA_OT_toggle_target(Operator):
    bl_idname = "bfa_paint.toggle_target"
    bl_label = "Show Painting"
    bl_description = ("Switch one place of the painting on or off: Camera, Compositor, Planes, or By Depth inside the "
                      "compositor. Same as the Send and Remove buttons, as a checkbox")
    bl_options = {'REGISTER', 'UNDO'}

    target: EnumProperty(items=TARGETS, name="Target", options={'HIDDEN', 'SKIP_SAVE'})
    image_name: StringProperty(default="", options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        pkg = _pkg()
        flat = pkg._flat_for_poll(context)
        if flat is None:
            pkg._poll_stack(cls, context)        # sets the message (image without layers / no image)
            return False
        return True

    def execute(self, context):
        pkg = _pkg()
        flat = pkg._target_flat(context, self.image_name)
        if flat is None:
            return {'CANCELLED'}
        scene, t = context.scene, self.target
        on = target_state(flat, scene, t)
        ops = bpy.ops.bfa_paint
        kw = {"image_name": flat.name}
        if not on and t in {'CAMERA', 'PLANES'} and scene.camera is None:
            self.report({'ERROR'}, "The scene has no camera")
            return {'CANCELLED'}
        if t == 'CAMERA':
            (ops.show_in_camera_remove if on else ops.show_in_camera)(**kw)
        elif t == 'PLANES':
            (ops.camera_planes_remove if on else ops.layers_to_camera_planes)(**kw)
        elif t == 'DEPTH':
            # By Depth is a mode of the compositor entry: turning it off keeps the painting over the whole picture
            ops.composite_over_render(by_depth=not on, **kw)
        else:
            if on:
                if flat.get(pkg.sync.HIDDEN_COMP) is not None and pkg.compositor_kind(flat, scene) is None:
                    del flat[pkg.sync.HIDDEN_COMP]       # hidden by the master switch: only forget it
                else:
                    ops.composite_remove()
            else:
                ops.composite_over_render(**kw)
        return {'FINISHED'}


class BFA_OT_toggle_visible_3d(Operator):
    bl_idname = "bfa_paint.toggle_visible_3d"
    bl_label = "Show Painting in 3D"
    bl_description = ("Show or hide the painting everywhere it is sent to 3D: camera, compositor and planes, with one "
                      "click. All settings stay, so switching it on brings back exactly what was there")
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        pkg = _pkg()
        flat = pkg._flat_for_poll(context)
        if flat is None:
            pkg._poll_stack(cls, context)
            return False
        if not shown_anywhere(flat, context.scene):
            cls.poll_message_set("The painting is not sent to 3D yet: use the Paint Over menu or the arrow")
            return False
        return True

    def execute(self, context):
        pkg = _pkg()
        flat = pkg._flat_for_poll(context)
        if flat is None:
            return {'CANCELLED'}
        pkg.set_visible_3d(flat, context.scene, not flat.bfa_paint_over.visible_in_3d)
        return {'FINISHED'}


class BFA_OT_camera_clear(Operator):
    bl_idname = "bfa_paint.camera_clear"
    bl_label = "Remove All Paintings from Cameras"
    bl_description = ("Take every painting away from every camera in this file, also paintings that are not open now. "
                      "Your own background images stay")
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        pkg = _pkg()
        if not pkg._native_idle(cls):
            return False
        if not any(pkg.in_camera(f) for f in stack_min.all_stacks()):
            cls.poll_message_set("No painting is shown in a camera")
            return False
        return True

    def execute(self, context):
        pkg = _pkg()
        for flat in stack_min.all_stacks():
            for cd in pkg.camera_holders(flat):
                pkg.sync.remove_camera_entry(cd, flat)
            flat.gl_free()
        pkg._redraw_3d()
        return {'FINISHED'}


def settings_rows(flat, scene):
    """[(label, owner, path)] the live values of what was sent: camera opacity."""
    out = []
    cam = scene.camera
    if cam is not None:
        for b in cam.data.background_images:
            if b.image == flat:
                out.append(("Opacity", b, "alpha"))
    return out


def _toggle(layout, flat, scene, target, text):
    """A checkbox row that is an operator button: checkbox icon LEFT of the label, no button background, like the
    checkboxes of the built-in overlay popovers."""
    on = target_state(flat, scene, target)
    row = layout.row()
    row.alignment = 'LEFT'
    op = row.operator("bfa_paint.toggle_target", text=text, icon='CHECKBOX_HLT' if on else 'CHECKBOX_DEHLT',
                      emboss=False)
    op.target = target
    op.image_name = flat.name
    return on


def draw_popover_body(layout, context):
    """State toggles (checkbox icon left of the label), live settings, blend mode warning. Section labels are
    plain text."""
    pkg = _pkg()
    flat = pkg._flat_for_poll(context)
    if flat is None:
        unlayered = pkg.editor_unlayered_image(context)
        if unlayered is None:
            layout.label(text="No image open")
            return
        layout.label(text="This image has no layers.")
        op = layout.operator("image.bfa_make_layered", text="Convert to Layered Image", icon=PAINT_OVER_ICON)
        op.image = unlayered.name
        return
    scene = context.scene
    sync = pkg.sync
    opt = flat.bfa_paint_over
    layout.active = bool(opt.visible_in_3d)       # greyed while the master switch hides everything
    col = layout.column()          # not aligned: rows 2 px apart like the checkbox rows of the built-in overlay popovers
    col.label(text="Show in 3D")
    for key, label, _desc in TARGETS[:3]:
        _toggle(col, flat, scene, key, label)

    in_cam, in_comp, in_planes = (target_state(flat, scene, k) for k in ('CAMERA', 'COMPOSITOR', 'PLANES'))
    depth_on = target_state(flat, scene, 'DEPTH')
    if in_cam:
        layout.separator()
        col = layout.column(align=True)
        col.label(text="Camera")
        col.use_property_split = True
        col.use_property_decorate = False
        for label, owner, path in settings_rows(flat, scene):
            col.prop(owner, path, text=label, slider=True)
    if in_comp:
        layout.separator()
        col = layout.column()
        col.label(text="Compositor")
        _toggle(col, flat, scene, 'DEPTH', "By Depth")
    if in_planes or depth_on:
        layout.separator()
        col = layout.column(align=True)
        col.label(text="Depth")
        col.use_property_split = True
        col.use_property_decorate = False
        col.prop(flat, '["bfa_near"]', text="Near")
        col.prop(flat, '["bfa_far"]', text="Far")
        col.prop(flat, '["bfa_bias"]', text="Bias", slider=True)
    if in_planes:
        layout.separator()
        col = layout.column(align=True)
        col.label(text="Planes")
        col.use_property_split = False
        col.prop(opt, "follow_camera")
        col.use_property_split = True
        col.use_property_decorate = False
        col.prop(opt, "shading", expand=True)
    if in_planes or depth_on:
        names = sync.blend_ignored(flat)
        if names:
            layout.separator()
            col = layout.column(align=True)
            col.label(text="Blend mode is ignored for:", icon='ERROR')
            for n in names:
                col.label(text=n)


def layers_panel_rows(layout, context, flat, layer_image):
    """Hook of the Layers panel (extra_rows): the depth of the active layer, under Blend Mode and Opacity.

    Shown only when the painting is sent as planes or depth composite: that is the only time the number does
    anything, an always-visible slider with no effect would be noise. It is the native layer property ``depth`` of
    ``Image.bfa_layers.active``, one undo step per edit. 0 means automatic from Near / Far / Bias (the header
    popover). A group has no depth (it gets no plane), so no row for it."""
    if layer_image is None or not (target_state(flat, context.scene, 'PLANES')
                                   or target_state(flat, context.scene, 'DEPTH')):
        return
    active = flat.bfa_layers.active
    if active is not None and not active.is_group:
        layout.prop(active, "depth", text="Depth")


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


# ---------------------------------------------------------------- the Paint Over menu

class IMAGE_MT_bfa_paint_over(Menu):
    """Every Paint Over operator, in two groups. Group titles are plain text; the entries carry icons."""
    bl_idname = "IMAGE_MT_bfa_paint_over"
    bl_label = "Paint Over"

    def draw(self, context):
        pkg = _pkg()
        layout = self.layout

        def entries(items):
            for e in items:
                op = layout.operator(e.operator, text=e.text, icon=e.icon, depress=e.depress)
                for k, v in (e.props or {}).items():
                    setattr(op, k, v)

        layout.label(text="From 3D")
        entries(toolshelf.from_3d_entries())
        layout.separator()
        layout.label(text="New Painting")
        entries(toolshelf.option_entries('new_painting'))
        layout.separator()
        layout.label(text="Into Current Painting")
        entries(toolshelf.option_entries('into_current'))
        layout.separator()
        layout.label(text="Back to 3D")
        entries(toolshelf.to_3d_entries(context))
        if any(pkg.in_camera(f) for f in stack_min.all_stacks()):
            layout.separator()
            layout.operator("bfa_paint.camera_clear", icon='X')


class IMAGE_MT_bfa_paint_over_options(Menu):
    """The dropdown arrow next to the From 3D buttons of the tool shelf: the Paint Over buttons with their
    options. Group titles are plain text; the entries carry icons."""
    bl_idname = "IMAGE_MT_bfa_paint_over_options"
    bl_label = "Paint Over Options"

    def draw(self, context):
        layout = self.layout
        for title, option in (("New Painting", 'new_painting'), ("Into Current Painting", 'into_current')):
            layout.label(text=title)
            for e in toolshelf.option_entries(option):
                op = layout.operator(e.operator, text=e.text, icon=e.icon)
                for k, v in (e.props or {}).items():
                    setattr(op, k, v)
            if option == 'new_painting':
                layout.separator()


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
    bl_idname = "bfa_paint.paint_over_here"
    bl_label = "Paint Over"
    bl_description = ("Take the camera view as it looks now into a new layered painting in the Image Editor, so you "
                      "can paint over it")
    bl_options = set()      # no UNDO and no REGISTER: paint_over_viewport's native operators push the undo steps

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
        if 'FINISHED' not in bpy.ops.bfa_paint.paint_over_viewport(new_painting=True):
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
    """Overlay area of the Image Editor header: the Show in 3D button and the Paint Over popover arrow.
    BFA - prototype: in ``space_image.py`` this goes into ``IMAGE_HT_header.draw``, directly after the overlay
    toggle and popover (``sub.popover(panel="IMAGE_PT_overlay", text="")``), as a row of its own:

        row = layout.row(align=True)
        row.operator("bfa_paint.toggle_visible_3d", text="", icon=..., depress=...)
        row.popover(panel="IMAGE_EDITOR_PT_bfa_paint_over_popover", text="")
    """
    sd = context.space_data
    if sd.mode == 'UV' or getattr(sd, "ui_mode", 'VIEW') == 'MASK':
        return
    pkg = _pkg()
    flat = pkg._flat_for_poll(context)
    row = self.layout.row(align=True)
    shown = flat is not None and flat.bfa_paint_over.visible_in_3d and shown_anywhere(flat, context.scene)
    row.operator("bfa_paint.toggle_visible_3d", text="", icon=PAINT_OVER_ICON, depress=bool(shown))
    row.popover(panel="IMAGE_EDITOR_PT_bfa_paint_over_popover", text="")


def _image_menus(self, context):
    """The Paint Over menu in the menu row, after Image and Brush. BFA - prototype: in ``space_image.py`` this is
    one line at the end of ``IMAGE_MT_editor_menus.draw``: ``layout.menu("IMAGE_MT_bfa_paint_over")``, drawn when
    ``sima.mode != 'UV'`` and not in mask editing."""
    sd = context.space_data
    if sd.mode == 'UV' or getattr(sd, "ui_mode", 'VIEW') == 'MASK':
        return
    self.layout.menu("IMAGE_MT_bfa_paint_over")


def _view3d_header(self, context):
    # BFA - prototype: becomes part of VIEW3D_HT_header next to the overlay and shading popovers.
    self.layout.operator("bfa_paint.paint_over_here", text="Paint Over", icon=PAINT_OVER_ICON)


HEADERS = ((lambda: bpy.types.IMAGE_HT_header, _image_header),
           (lambda: bpy.types.IMAGE_MT_editor_menus, _image_menus),
           (lambda: bpy.types.VIEW3D_HT_header, _view3d_header))

classes = (BFA_OT_toggle_target, BFA_OT_toggle_visible_3d, BFA_OT_camera_clear, BFA_OT_open_in_image_editor,
           POPOVER, IMAGE_MT_bfa_paint_over, IMAGE_MT_bfa_paint_over_options)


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
