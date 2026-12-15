# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - prototype: interface arrangement for the 3D -> 2D -> 3D paint-over loop (spike paint-01).
"""Where the Paint Over controls live (the layer controls themselves are in bfa_paint_layers_spike/ui.py):

- Header menu "Layer" (the layers add-on's menu): after its layer, Transform, Snap and Add Image as Layer entries this
  add-on appends two groups through ``layer_menu_extra``: "From 3D" (Pull Render / Composite / Viewport, Refresh Render)
  and "Back to 3D" (Send to Camera / Compositor, Layers to Planes, and their Remove forms). Everything is reachable with
  the sidebar and the tool shelf closed. The tool shelf tab "Layer" has the same groups (toolshelf.py).
- Image Editor header, next to the overlay controls (hook slot ``header_overlay``, so Options stays the far right
  item): a toggle button that shows or hides the painting everywhere it is sent to 3D, and the arrow next to it that
  opens the popover. The toggle initialises: with nothing sent yet it sends Layers to Planes (the quickest way to see the
  painting in 3D), then it only shows / hides. The popover has the same icon buttons as the tool shelf for Send to
  Camera / Send to Compositor / Layers to Planes (pressed = sent, click again = remove) and below them, per target that
  is on, a plain section label with indented properties (Camera: Opacity; Compositor: By Depth; Depth: Near, Far, Bias;
  Planes: Follow Camera, Shading) and a blend mode warning. Sections of a target that is off are not drawn.
- Image Editor sidebar, tab "Layers", panel "Paint Over": the same properties, always shown (greyed while their target
  is off), no operator buttons: those are in the menu and the tool shelf. The header popover is the shorthand for it.
- 3D View header, right side: a "Paint Over" button that takes the camera view into the Image Editor.
- The depth of each layer is NOT here: it is a row under Blend Mode and Opacity in the Layers panel
  (bfa_paint_layers_spike/ui.py), added through its ``extra_rows`` hook (see ``layers_panel_rows``).

All toggles act through ONE operator, ``bfa_paint.toggle_target`` (send or remove), so the popover, scripts and the
tests share one code path. State is read from the data (camera background images, compositor nodes, plane objects,
the painting's ``bfa_paint_over`` options), nothing is stored in the UI.

Limits: the layers add-on must be loaded for the "Layer" menu, the header and the sidebar (the tool shelf panels work
without). BFA - prototype: the built-in version puts the same drawing into ``space_image.py``.
"""

import sys

import bpy
from bpy.props import EnumProperty, StringProperty
from bpy.types import Menu, Operator, Panel

from bl_ui import bfa_image_layers_hooks as hooks
from bl_ui.bfa_image_layers_shelf import draw_entries

from bl_ui.bfa_image_layers_shelf import OperatorEntry

from . import stack_min, toolshelf

TARGETS = (('CAMERA', "Camera", "Show the painting in the camera view"),
           ('COMPOSITOR', "Compositor", "Composite the painting over every render"),
           ('PLANES', "Planes", "Layers as planes in front of the camera"),
           ('DEPTH', "By Depth", "Composite each layer at its depth, behind nearer objects"))

# BFA - prototype: icon of the Paint Over header button and menu. The wanted icon is the View Layer icon with a paint
# brush; until it is drawn the View Layer icon stands in.
PAINT_OVER_ICON = 'IMAGE_LAYERED_PAINT'   # BFA - paint layers icon set: the double image stack plus a brush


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
    bl_description = ("Show or hide the painting everywhere it is sent to 3D (camera, compositor, planes) with one "
                      "click. All settings stay, so switching it on brings back exactly what was there. When nothing "
                      "was sent yet it sends the layers as planes in front of the camera first")
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        pkg = _pkg()
        flat = pkg._flat_for_poll(context)
        if flat is None:
            pkg._poll_stack(cls, context)
            return False
        if not shown_anywhere(flat, context.scene) and context.scene.camera is None:
            cls.poll_message_set("The scene has no camera to place the planes in front of")
            return False
        return True

    def execute(self, context):
        pkg = _pkg()
        flat = pkg._flat_for_poll(context)
        if flat is None:
            return {'CANCELLED'}
        scene = context.scene
        if not shown_anywhere(flat, scene):
            # Nothing sent yet: initialise with Layers to Planes (shows the layers in the 3D View at once)
            return bpy.ops.bfa_paint.layers_to_camera_planes('EXEC_DEFAULT', True, image_name=flat.name)
        pkg.set_visible_3d(flat, scene, not flat.bfa_paint_over.visible_in_3d)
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


def _indented(layout, text, active=True):
    """Plain section label, then a column indented under it (the BFA label + indent layout, see
    properties_strip.py indented_layout). Returns the column."""
    col = layout.column()
    col.active = active
    col.label(text=text)
    row = col.row()
    row.separator()
    sub = row.column(align=True)
    return sub


def draw_send_buttons(layout, context):
    """The three send buttons as the tool shelf's icon buttons: Camera, Compositor, Planes. Pressed = sent, a click
    on a pressed one removes it again."""
    layout.label(text="Back to 3D")
    row = layout.row(align=True)
    row.alignment = 'LEFT'
    row.scale_x = row.scale_y = 2
    for e in toolshelf.to_3d_entries(context):
        e.draw(row, as_icon=True)


def draw_settings(layout, context, flat, always=False):
    """The live properties of what was sent: per target a plain label and indented rows. ``always`` False (popover):
    a target that is off draws nothing; True (sidebar): every section is drawn and greyed while its target is off.
    A warning names the layers whose blend mode is lost on the way."""
    pkg = _pkg()
    scene = context.scene
    sync = pkg.sync
    opt = flat.bfa_paint_over
    in_cam, in_comp, in_planes = (target_state(flat, scene, k) for k in ('CAMERA', 'COMPOSITOR', 'PLANES'))
    depth_on = target_state(flat, scene, 'DEPTH')
    layout.active = bool(opt.visible_in_3d)       # greyed while the master switch hides everything

    if in_cam or always:
        col = _indented(layout, "Camera", in_cam)
        col.use_property_split = True
        col.use_property_decorate = False
        rows = settings_rows(flat, scene)
        for label, owner, path in rows:
            col.prop(owner, path, text=label, slider=True)
        if not rows:
            col.label(text="Not sent")
    if in_comp or always:
        col = _indented(layout, "Compositor", in_comp)
        col.use_property_split = False
        if in_comp:
            _toggle(col, flat, scene, 'DEPTH', "By Depth")
        else:
            col.label(text="Not sent")
    if in_planes or depth_on or always:
        on = in_planes or depth_on
        col = _indented(layout, "Depth", on)
        col.use_property_split = True
        col.use_property_decorate = False
        # The depth values are custom properties that only exist once the painting was sent (sync.set_settings):
        # before that there is nothing to draw, and UILayout.prop would report "property not found" on every redraw.
        if all(k in flat.keys() for k in (sync.NEAR, sync.FAR, sync.BIAS)):
            col.prop(flat, '["bfa_near"]', text="Near")
            col.prop(flat, '["bfa_far"]', text="Far")
            col.prop(flat, '["bfa_bias"]', text="Bias", slider=True)
        else:
            col.label(text="Not sent")
    if in_planes or always:
        col = _indented(layout, "Planes", in_planes)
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


def draw_popover_body(layout, context):
    """Header popover: the send buttons, then the settings of what is sent. An image without layers has one button."""
    pkg = _pkg()
    flat = pkg._flat_for_poll(context)
    if flat is None:
        # BFA - paint layers (round 8): the home of the pulls for a plain image or no image (the tool shelf tab and the
        # Layer menu are hidden then): a pull makes a new layered image from the picture. Lost: no way to start a
        # painting from a render without first making a layered image.
        # BFA - round 14: the pulls are buttons of the header now (slot header_overlay), not listed here any more
        unlayered = pkg.editor_unlayered_image(context)
        if unlayered is not None:
            layout.separator()
            layout.label(text="This image has no layers.")
            op = layout.operator("image.bfa_make_layered", text="Convert to Layered Image", icon='IMAGE_LAYER_CONVERT')
            op.image = unlayered.name
        return
    draw_send_buttons(layout, context)
    layout.separator()
    draw_settings(layout, context, flat, always=False)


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


class IMAGE_PT_bfa_paint_over_settings(Panel):
    """Sidebar panel "Paint Over" (tab Layers): the properties of what was sent to 3D, always shown, no buttons."""
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'UI'
    bl_category = "Layers"
    bl_label = "Paint Over"

    @classmethod
    def poll(cls, context):
        return _pkg()._flat_for_poll(context) is not None and context.space_data.mode != 'UV'

    def draw(self, context):
        draw_settings(self.layout, context, _pkg()._flat_for_poll(context), always=True)


# ---------------------------------------------------------------- the Paint Over entries of the Layer menu

def _menu_entries(layout, items):
    for e in items:
        e.draw(layout, as_icon=False)


def layer_menu_paint_over(layout, context):
    """Appended to the "Layer" menu (layers add-on, ``layer_menu_extra``): the group labels are plain text, the
    entries carry icons, the wording is the one table of toolshelf.py."""
    pkg = _pkg()
    layout.label(text="From 3D")
    _menu_entries(layout, toolshelf.from_3d_entries())
    layout.separator()
    layout.label(text="Back to 3D")
    _menu_entries(layout, toolshelf.to_3d_entries(context))
    if any(pkg.in_camera(f) for f in stack_min.all_stacks()):
        layout.separator()
        layout.operator("bfa_paint.camera_clear", icon='X')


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
    bl_description = ("Take the 3D View as it looks now, through the camera, into the Image Editor to paint over it: "
                      "a new layer on top of the layered image shown there, or a new layered image")
    bl_options = set()      # no UNDO and no REGISTER: the pull operators' native operators push the undo steps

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
        sd = area.spaces.active
        region = next((r for r in area.regions if r.type == 'WINDOW'), None)
        # Pull in the context of the Image Editor, so it adds a layer to the image shown there
        with context.temp_override(window=context.window, area=area, region=region, space_data=sd):
            if 'FINISHED' not in bpy.ops.bfa_paint.paint_over_viewport():
                return {'CANCELLED'}
        try:
            sd.ui_mode = 'PAINT'
        except (AttributeError, TypeError):
            pass
        area.tag_redraw()
        return {'FINISHED'}


class IMAGE_PT_bfa_pull_settings(Panel):
    """Round 14: the settings of the header pull buttons, nothing else (no operator buttons: the three buttons are right next to it).
    A plain label as the title, the checkbox left of its label."""
    bl_idname = "IMAGE_PT_bfa_pull_settings"
    bl_label = "Pull Settings"
    bl_space_type = 'IMAGE_EDITOR'
    bl_region_type = 'HEADER'
    bl_ui_units_x = 12

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = False
        layout.label(text="Pull Settings")
        layout.prop(context.scene, "bfa_pull_use_existing", text="Use Existing Render")


def pull_button_entries(context):
    """The three pull buttons of the header (icons as in the shelf, menus and the Layer menu): Pull Render, Pull Composite, Pull
    Viewport. Use Existing Render of the settings popover is passed to the two that render."""
    use = bool(getattr(context.scene, "bfa_pull_use_existing", False))
    return [
        OperatorEntry("bfa_paint.paint_over_render", text="Pull Render", icon='RENDER_RESULT', props={"use_existing": use}),
        OperatorEntry("bfa_paint.paint_over_render", text="Pull Composite", icon='NODE_COMPOSITING',
                      props={"source": 'COMPOSITE', "use_existing": use}),
        OperatorEntry("bfa_paint.paint_over_viewport", text="Pull Viewport", icon='VIEW3D'),
    ]


def _slot_header_pulls(layout, context):
    """Round 14: the three pulls as ONE joined icon button group, then the arrow of their settings popover. View and Paint mode of the
    Image Editor, with any image or none (a pull makes a layered image from the picture); not in UV and Mask mode. Hook slot
    ``header_pulls`` (right before the Paint Over toggle)."""
    sd = context.space_data
    if sd.mode == 'UV' or getattr(sd, "ui_mode", 'VIEW') == 'MASK':
        return
    row = layout.row(align=True)
    for e in pull_button_entries(context):
        e.draw(row, as_icon=True)
    row.popover(panel="IMAGE_PT_bfa_pull_settings", text="")


def _slot_header_overlay(layout, context):
    """The toggle and popover arrow next to the overlay controls of the Image Editor header (hook slot
    ``header_overlay``; the built-in version draws this in ``IMAGE_HT_header.draw`` after the overlay popover)."""
    sd = context.space_data
    if sd.mode == 'UV' or getattr(sd, "ui_mode", 'VIEW') == 'MASK':
        return
    pkg = _pkg()
    flat = pkg._flat_for_poll(context)
    row = layout.row(align=True)
    shown = flat is not None and flat.bfa_paint_over.visible_in_3d and shown_anywhere(flat, context.scene)
    row.operator("bfa_paint.toggle_visible_3d", text="", icon=PAINT_OVER_ICON, depress=bool(shown))
    row.popover(panel="IMAGE_EDITOR_PT_bfa_paint_over_popover", text="")


def _view3d_header(self, context):
    # BFA - prototype: becomes part of VIEW3D_HT_header next to the overlay and shading popovers.
    self.layout.operator("bfa_paint.paint_over_here", text="Paint Over", icon=PAINT_OVER_ICON)


classes = (IMAGE_PT_bfa_pull_settings, BFA_OT_toggle_target, BFA_OT_toggle_visible_3d, BFA_OT_camera_clear, BFA_OT_open_in_image_editor,
           POPOVER, IMAGE_PT_bfa_paint_over_settings)


def _layers_ui():
    try:
        from bfa_paint_layers_spike import ui as layers_ui
        return layers_ui
    except ImportError:
        return None


class IMAGE_MT_bfa_from_3d(Menu):
    """Image > From 3D: the pulls, for every image. With a layered image shown the picture becomes a new layer; with a
    plain image or none a new layered image is made (round 8: the plain image has no Layer menu or tab any more)."""
    bl_label = "From 3D"
    bl_idname = "IMAGE_MT_bfa_from_3d"

    def draw(self, context):
        _menu_entries(self.layout, toolshelf.from_3d_entries()[:3])
        if stack_min.is_stack(getattr(context.space_data, "image", None)):
            _menu_entries(self.layout, toolshelf.from_3d_entries()[3:])


def _slot_image_from_3d(layout, context):
    layout.menu("IMAGE_MT_bfa_from_3d")


def register_headers():
    bpy.utils.register_class(IMAGE_MT_bfa_from_3d)
    hooks.add("image_open_end", _slot_image_from_3d)
    hooks.add("header_overlay", _slot_header_overlay)
    hooks.add("header_pulls", _slot_header_pulls)
    lu = _layers_ui()
    if lu is not None and layer_menu_paint_over not in lu.layer_menu_extra:
        lu.layer_menu_extra.append(layer_menu_paint_over)
    try:
        bpy.types.VIEW3D_HT_header.append(_view3d_header)
    except AttributeError:
        pass


def unregister_headers():
    hooks.remove("image_open_end", _slot_image_from_3d)
    bpy.utils.unregister_class(IMAGE_MT_bfa_from_3d)
    hooks.remove("header_overlay", _slot_header_overlay)
    hooks.remove("header_pulls", _slot_header_pulls)
    lu = _layers_ui()
    if lu is not None and layer_menu_paint_over in lu.layer_menu_extra:
        lu.layer_menu_extra.remove(layer_menu_paint_over)
    try:
        bpy.types.VIEW3D_HT_header.remove(_view3d_header)
    except (AttributeError, ValueError):
        pass
