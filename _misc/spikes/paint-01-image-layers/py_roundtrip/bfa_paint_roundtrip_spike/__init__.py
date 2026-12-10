# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - prototype: research spike paint-01, not shippable. Paint over a render and send the paint back.
"""3D -> 2D -> 3D paint-over loop: operators and the glue between the other modules.

Data model (see ../../FORMAT.md): a *painting* is a "flat" Image carrying the ID property group ``bfa_paint``
that lists one Image per layer. The flat holds the blended result of the visible, non-reference layers; the
reference layer (the render) is never part of it. The stack is created and changed ONLY by the native
``image.bfa_*`` operators (stack_min.py reads it), so the Layers panel and native undo see what Paint Over made.
The flat is refreshed lazily by native code: code that needs its pixels now calls ``stack_min.refresh()``.

Colour and alpha invariants (every pixel path here relies on them)
- Painting and layer buffers are float, scene-linear (Linear Rec.709), *premultiplied* alpha.
- Every compositing step therefore treats the flat as premultiplied: Alpha Over runs with "Straight Alpha"
  off, the Z Combine chain converts to straight first (sync.py), plane materials read the image as
  PREMUL so the Image Texture node returns straight colour.

Files
- stack_min.py      reads the layer stack, makes a painting and refreshes the flat through the native operators
- render_pixels.py  get the render / viewport pixels out of Blender (Render Result.pixels is empty)
- sync.py           depth settings (one source of truth), refresh of planes and depth composite, depth composite
- planes_gn.py      camera planes as one Geometry Nodes object        planes_drivers.py  as driver-placed objects
- toolshelf.py      Image Editor tool shelf tab                       ui.py  popovers, sidebar, 3D / compositor headers

Operators send the painting to a target (camera background, compositor, planes). They are pairs (send / remove)
so the tool shelf shows one button per target. Their options live in the operator (Adjust Last Operation);
anything that must stay editable afterwards lives on the painting (sync.py) and is drawn by toolshelf.py / ui.py.

Every operator refuses (poll false, message "Finish the running stroke or tool first") while the native layer operators
refuse, i.e. while a stroke owns the undo step. The Layers panel's queued edit is committed before an operator calls a
native layer operator (stack_min.commit_panel_edits).

Things this add-on changes outside its own datablocks are remembered and given back when the last target is removed:
render.use_compositing and the view layer's Z pass (scene["bfa_paint_compositor_prev"]), and the compositor tree
when the add-on created it.

Known limits: only view layer 0 is read for the render; Multiview is not handled; Render Result is global
before PR 167202 (a render of another scene is refused); camera planes ignore a layer's blend mode.
"""

bl_info = {
    "name": "Paint Over Round Trip (spike)",
    "author": "Bforartists",
    "version": (0, 1, 0),
    "blender": (5, 4, 0),
    "location": "Image Editor > Sidebar > Paint Over",
    "description": "Research spike: paint over a render, composite or project it back",
    "category": "Paint",
}

import math
import warnings

import bpy
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, EnumProperty, FloatProperty, StringProperty
from mathutils import Matrix, Vector

from . import planes_drivers, planes_gn, render_pixels, stack_min, sync, toolshelf, ui

NODE_IMAGE = "BFA Paint Image"
NODE_OVER = "BFA Paint Over"
PLANE_PROP = planes_drivers.PLANE_PROP      # value: flat image name
PLANE_LAYER = planes_drivers.PLANE_LAYER


# ---------------------------------------------------------------- helpers

def _flat_from(context, image_name):
    """The painting a script names (image_name) or the one open in the Image Editor; None if not a painting."""
    if image_name:
        img = bpy.data.images.get(image_name)
    else:
        sd = getattr(context, "space_data", None)
        img = getattr(sd, "image", None) if sd is not None and sd.type == 'IMAGE_EDITOR' else None
    return img if stack_min.is_stack(img) else None


def _show_in_editor(context, img):
    """Open the painting in the Image Editor the operator ran in, in paint mode (no-op from other editors)."""
    sd = getattr(context, "space_data", None)
    if sd is not None and sd.type == 'IMAGE_EDITOR':
        sd.image = img
        try:
            sd.ui_mode = 'PAINT'          # a new painting opens ready to paint
        except (AttributeError, TypeError):
            pass


def _flat_for_poll(context):
    """The painting a button acts on: the one in the Image Editor, else the only/last one."""
    sd = getattr(context, "space_data", None)
    if sd is not None and sd.type == 'IMAGE_EDITOR':
        return sd.image if stack_min.is_stack(sd.image) else None
    stacks = stack_min.all_stacks()
    return stacks[-1] if stacks else None


def _native_idle(cls):
    """False (with a tooltip) while a stroke or tool owns the undo step: the native layer operators this add-on
    calls refuse then, and a half-done Paint Over would leave data behind."""
    try:
        idle = bool(bpy.ops.image.bfa_layer_set.poll())
    except Exception:
        idle = True         # no image editor context to ask in: the operator itself reports a refusal
    if not idle:
        cls.poll_message_set("Finish the running stroke or tool first")
    return idle


def _poll_stack(cls, context, need_camera=False):
    """Shared poll: a painting must be open, optionally a scene camera. Sets the tooltip for the disabled button."""
    if not _native_idle(cls):
        return False
    flat = _flat_for_poll(context)
    if flat is None:
        cls.poll_message_set("Open a layered painting in the Image Editor first")
        return False
    if need_camera and context.scene.camera is None:
        cls.poll_message_set("The scene has no camera")
        return False
    return True


def _poll_scene(cls, scene):
    """Poll for a painting of another scene: that scene must have been rendered last."""
    if render_pixels.last_rendered_scene != scene.name or render_pixels.render_image(scene) is None:
        cls.poll_message_set("Render scene '%s' first (F12)" % scene.name)
        return False
    return True


def has_render(scene):
    """True when this scene's render is the current Render Result."""
    return render_pixels.render_image(scene) is not None and render_pixels.last_rendered_scene == scene.name


def _poll_render(cls, context):
    """Poll for 'copy the render': there must be a render of the current scene."""
    if not _native_idle(cls):
        return False
    scene = context.scene
    last = render_pixels.last_rendered_scene
    if last is None or render_pixels.render_image(scene) is None:
        cls.poll_message_set("Render the scene first (F12)")
        return False
    if last != scene.name:
        cls.poll_message_set("The last render was of scene '%s', not '%s'" % (last, scene.name))
        return False
    return True


def camera_holders(flat):
    """Camera datablocks that show the painting as a background image. Every camera is looked at, not only the
    scene camera: after a camera switch the entry may still sit on the old camera until sync.follow_camera moved
    it, and Remove must find it there too."""
    return [c for c in bpy.data.cameras if any(b.image == flat for b in c.background_images)]


def in_camera(flat, scene=None):
    """Is the painting a background image of any camera? (state of the Camera toggle)"""
    return bool(camera_holders(flat))


def in_compositor(flat, scene=None):
    """Is the painting in the compositor, as effect, spliced nodes or the depth chain? (state of the toggle)"""
    scene = scene or bpy.context.scene
    eff = _fx_find(scene)
    if eff is not None and eff.node_group is not None:
        n = eff.node_group.nodes.get(NODE_IMAGE)
        if n is not None and n.image == flat:
            return True
    ng = scene.compositing_node_group
    n = ng.nodes.get(NODE_IMAGE) if ng is not None else None
    return (n is not None and n.image == flat) or sync.depth_comp_shown(flat, scene)


def _reference_index(flat):
    """Index of the reference layer (the render copy), -1 if the painting has none."""
    for i in range(stack_min.layer_count(flat)):
        if stack_min.layer(flat, i)["reference"]:
            return i
    return -1


def _render_notes(scene):
    """Remember where the reference layer came from, so Refresh Render can render the same scene again."""
    return {"bfa_scene": scene.name, "bfa_camera": scene.camera.name if scene.camera else "",
            "bfa_frame": scene.frame_current}


@persistent
def _render_post(scene, *args):
    # Remember which scene rendered last: Render Result is shared by all scenes.
    render_pixels.last_rendered_scene = scene.name


def _render_scene_problem(scene):
    """Render Result is global (before PR 167202): refuse when another scene rendered last."""
    last = render_pixels.last_rendered_scene
    if last is not None and last != scene.name:
        return "The last render was of scene '%s', not '%s'" % (last, scene.name)
    return None


def _make_paint_over(context, arr, label):
    """New painting: the picture as a locked reference layer plus an empty active layer on top (native
    operators, see stack_min.new_painting). The scene / camera / frame notes go onto the flat first, so they
    belong to the first undo step."""
    scene = context.scene
    name = bpy.path.clean_name("%s %s f%d" % (label, scene.name, scene.frame_current))
    return stack_min.new_painting(name, arr, props=_render_notes(scene))     # raises RuntimeError, nothing left behind


# ---------------------------------------------------------------- 1, 2, 3 pull

class BFA_OT_paint_over_render(bpy.types.Operator):
    bl_idname = "bfa_paint.paint_over_render"
    bl_label = "Paint Over Render"
    bl_description = "Copy the current render into a new layered image with an empty Paint layer"
    bl_options = {'REGISTER'}      # no UNDO: the native operators it calls push the undo steps

    @classmethod
    def poll(cls, context):
        return _poll_render(cls, context)

    source: EnumProperty(
        name="Source", default='COMBINED',
        items=(('COMBINED', "Render", "The render before the compositor (the view layer's Combined pass)"),
               ('COMPOSITE', "Composite", "The final composited picture. If this painting is already in the "
                                          "compositor its paint is in the picture too")))

    def execute(self, context):
        problem = _render_scene_problem(context.scene)
        if problem:
            self.report({'ERROR'}, problem)
            return {'CANCELLED'}
        arr = render_pixels.render_pixels(context.scene, raw=self.source == 'COMBINED')
        if arr is None:
            self.report({'ERROR'}, "No render to copy")
            return {'CANCELLED'}
        if self.source == 'COMBINED' and render_pixels.last_source != 'COMBINED':
            self.report({'WARNING'}, "The Combined pass could not be read (%s): the composited picture was "
                                     "used" % render_pixels.problem.get("combined", "unknown reason"))
        try:
            flat = _make_paint_over(context, arr, "Paint Over")
        except RuntimeError as e:
            self.report({'ERROR'}, str(e).strip().splitlines()[-1])
            return {'CANCELLED'}
        _show_in_editor(context, flat)
        self.report({'INFO'}, "Created %s" % flat.name)
        return {'FINISHED'}


class BFA_OT_paint_over_viewport(bpy.types.Operator):
    bl_idname = "bfa_paint.paint_over_viewport"
    bl_label = "Paint Over Viewport"
    bl_description = "Same as Paint Over Render, from a viewport snapshot through the camera"
    bl_options = {'REGISTER'}      # no UNDO: the native operators it calls push the undo steps

    @classmethod
    def poll(cls, context):
        if not _native_idle(cls):
            return False
        if context.scene.camera is None:
            cls.poll_message_set("The scene has no camera")
            return False
        return True

    def execute(self, context):
        arr = render_pixels.viewport_pixels(context)
        if arr is None:
            self.report({'ERROR'}, "Viewport snapshot failed")
            return {'CANCELLED'}
        try:
            flat = _make_paint_over(context, arr, "Paint Over View")
        except RuntimeError as e:
            self.report({'ERROR'}, str(e).strip().splitlines()[-1])
            return {'CANCELLED'}
        _show_in_editor(context, flat)
        return {'FINISHED'}


class BFA_OT_refresh_render_layer(bpy.types.Operator):
    bl_idname = "bfa_paint.refresh_render_layer"
    bl_label = "Refresh Render"
    bl_description = "Replace the reference layer with the latest render, keep the paint"
    bl_options = {'REGISTER'}      # no UNDO: the native operators it calls push the undo steps

    @classmethod
    def poll(cls, context):
        if not _native_idle(cls):
            return False
        flat = _flat_for_poll(context)
        if flat is None:
            cls.poll_message_set("Open a layered painting in the Image Editor first")
            return False
        if _reference_index(flat) < 0:
            cls.poll_message_set("This painting has no reference layer")
            return False
        scene = bpy.data.scenes.get(flat.get("bfa_scene", "")) or context.scene
        return _poll_render(cls, context) if scene == context.scene else _poll_scene(cls, scene)

    image_name: StringProperty(default="", options={'SKIP_SAVE'})

    def execute(self, context):
        flat = _flat_from(context, self.image_name)
        if flat is None:
            self.report({'ERROR'}, "No layered image")
            return {'CANCELLED'}
        ri = _reference_index(flat)
        if ri < 0:
            self.report({'ERROR'}, "No reference layer")
            return {'CANCELLED'}
        scene = bpy.data.scenes.get(flat.get("bfa_scene", ""))
        if scene is None:
            self.report({'ERROR'}, "Scene '%s' of this painting does not exist" % flat.get("bfa_scene", ""))
            return {'CANCELLED'}
        problem = _render_scene_problem(scene)
        if problem:
            self.report({'ERROR'}, problem)
            return {'CANCELLED'}
        arr = render_pixels.render_pixels(scene)
        if arr is None:
            self.report({'ERROR'}, "No render to copy")
            return {'CANCELLED'}
        if render_pixels.last_source != 'COMBINED':
            self.report({'WARNING'}, "The Combined pass could not be read (%s): the composited picture was "
                                     "used" % render_pixels.problem.get("combined", "unknown reason"))
        L = stack_min.layer(flat, ri)
        if tuple(L["image"].size) != (arr.shape[1], arr.shape[0]):
            # BFA spike: v1 format wants same-size layers, resizing is out of scope
            self.report({'ERROR'}, "Render size changed (%dx%d), make a new Paint Over" %
                        (arr.shape[1], arr.shape[0]))
            return {'CANCELLED'}
        for k, v in _render_notes(scene).items():
            flat[k] = v
        try:
            stack_min.replace_layer(flat, ri, arr)       # only this layer is touched, paint layers stay
        except RuntimeError as e:
            self.report({'ERROR'}, str(e).strip().splitlines()[-1])
            return {'CANCELLED'}
        return {'FINISHED'}


# ---------------------------------------------------------------- 4 composite
#
# Two ways, chosen with `method`:
#  EFFECT  the painting is its own compositor effect ("BFA Paint Over", Scene.compositor_effects).
#          Does not touch the user's node tree. The effect gets the picture so far as its Image
#          input. The list has no reorder call, so it stacks after whatever effects exist now.
#  SPLICE  Image node + Alpha Over spliced in front of the Group Output of the old
#          Scene.compositing_node_group (deprecated in 5.4).

FX_NAME = "BFA Paint Over"


PREV_KEY = "bfa_paint_compositor_prev"


def _comp_enter(scene):
    """Remember what the compositor targets are about to change (use_compositing, the Z pass, a compositor
    tree that does not exist yet) before the first one is switched on. Later targets keep the first record."""
    if PREV_KEY in scene:
        return
    scene[PREV_KEY] = {"use_compositing": int(scene.render.use_compositing),
                       "use_pass_z": int(scene.view_layers[0].use_pass_z),
                       "had_tree": int(scene.compositing_node_group is not None)}


def _comp_in_use(scene):
    """Is anything of this add-on still in the compositor (effect, spliced nodes, depth chain)?"""
    if _fx_find(scene) is not None:
        return True
    ng = scene.compositing_node_group
    return ng is not None and any(n.name in (NODE_IMAGE, NODE_OVER) or n.name.startswith(sync.ZC_PREFIX)
                                  for n in ng.nodes)


def _comp_leave(scene):
    """After a remove: when no target is left, give back use_compositing, the Z pass and (when this add-on made
    it) the compositor tree."""
    prev = scene.get(PREV_KEY)
    if prev is None or _comp_in_use(scene):
        return
    scene.render.use_compositing = bool(prev["use_compositing"])
    scene.view_layers[0].use_pass_z = bool(prev["use_pass_z"])
    ng = scene.compositing_node_group
    if not prev["had_tree"] and ng is not None:
        scene.compositing_node_group = None
        if ng.users == 0:
            bpy.data.node_groups.remove(ng)
    del scene[PREV_KEY]


def _ensure_comp_tree(scene):
    ng = scene.compositing_node_group
    if ng is not None:
        return ng
    ng = bpy.data.node_groups.new("Compositing Nodetree", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    out = ng.nodes.new("NodeGroupOutput")
    out.location = (400, 0)
    rl = ng.nodes.new("CompositorNodeRLayers")
    rl.location = (-300, 0)
    ng.links.new(rl.outputs["Image"], out.inputs[0])
    scene.compositing_node_group = ng
    scene.render.use_compositing = True
    return ng


def _group_output(ng):
    for n in ng.nodes:
        if n.bl_idname == 'NodeGroupOutput':
            return n
    return None


def _splice(scene, flat):
    ng = _ensure_comp_tree(scene)
    out = _group_output(ng)
    if out is None:
        return "Compositor tree has no Group Output"
    img_node = ng.nodes.get(NODE_IMAGE)
    over = ng.nodes.get(NODE_OVER)
    if img_node is None:
        img_node = ng.nodes.new("CompositorNodeImage")
        img_node.name = NODE_IMAGE
        img_node.label = "Paint"
    img_node.image = flat
    if over is None:
        over = ng.nodes.new("CompositorNodeAlphaOver")
        over.name = NODE_OVER
        over.label = "Paint Over"
        sock = out.inputs[0]
        src = sock.links[0].from_socket if sock.is_linked else None
        if src is None:
            # Group Output is unlinked: feed the render through from the Render Layers node
            rl = next((n for n in ng.nodes if n.bl_idname == 'CompositorNodeRLayers'), None)
            if rl is None:
                rl = ng.nodes.new("CompositorNodeRLayers")
                rl.location = (out.location.x - 600, out.location.y)
            src = rl.outputs["Image"]
        ng.links.new(src, over.inputs["Background"])
        ng.links.new(over.outputs[0], sock)
        over.location = (out.location.x - 250, out.location.y)
        img_node.location = (over.location.x - 250, over.location.y - 250)
    ng.links.new(img_node.outputs["Image"], over.inputs["Foreground"])
    over.inputs["Straight Alpha"].default_value = False   # flat is premultiplied
    return None


def _unsplice(scene):
    ng = scene.compositing_node_group
    if ng is None:
        return
    over = ng.nodes.get(NODE_OVER)
    img_node = ng.nodes.get(NODE_IMAGE)
    if over is not None:
        bg = over.inputs["Background"]
        src = bg.links[0].from_socket if bg.is_linked else None
        # Relink whatever was actually connected to our output (a node added after ours stays
        # connected), not just the Group Output.
        targets = [l.to_socket for l in over.outputs[0].links]
        ng.nodes.remove(over)
        if src is not None:
            for t in targets:
                ng.links.new(src, t)
    if img_node is not None:
        ng.nodes.remove(img_node)


def _fx_find(scene):
    return next((e for e in scene.compositor_effects if e.name == FX_NAME), None)


def _fx_add(scene, flat):
    eff = _fx_find(scene)
    if eff is None:
        prev_active = scene.compositor_effects.active
        eff = scene.compositor_effects.new(FX_NAME)
        ng = bpy.data.node_groups.new(FX_NAME, "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out='INPUT', socket_type='NodeSocketColor')
        ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
        gi = ng.nodes.new("NodeGroupInput")
        go = ng.nodes.new("NodeGroupOutput")
        im = ng.nodes.new("CompositorNodeImage")
        im.name = NODE_IMAGE
        ao = ng.nodes.new("CompositorNodeAlphaOver")
        ao.name = NODE_OVER
        gi.location, im.location, ao.location, go.location = (-300, 0), (-300, -250), (0, 0), (300, 0)
        ng.links.new(gi.outputs[0], ao.inputs["Background"])
        ng.links.new(im.outputs["Image"], ao.inputs["Foreground"])
        ng.links.new(ao.outputs[0], go.inputs[0])
        ao.inputs["Straight Alpha"].default_value = False
        eff.node_group = ng
        if prev_active is not None:
            try:
                scene.compositor_effects.active = prev_active   # do not steal the user's active effect
            except Exception:
                pass
    eff.node_group.nodes[NODE_IMAGE].image = flat
    eff.enable_for_render = True
    scene.render.use_compositing = True


def _fx_remove(scene):
    eff = _fx_find(scene)
    if eff is None:
        return
    ng = eff.node_group
    scene.compositor_effects.remove(eff)
    if ng is not None and ng.users == 0:
        bpy.data.node_groups.remove(ng)


class BFA_OT_composite_over_render(bpy.types.Operator):
    bl_idname = "bfa_paint.composite_over_render"
    bl_label = "Send to Compositor"
    bl_description = "Composite the painting over every render (own compositor effect, your nodes stay untouched)"
    bl_options = {'REGISTER', 'UNDO'}

    image_name: StringProperty(default="", options={'SKIP_SAVE'})
    method: EnumProperty(
        name="Method", default='EFFECT',
        items=(('EFFECT', "Compositor Effect", "Own compositor effect, user's nodes untouched"),
               ('SPLICE', "Splice Nodes", "Nodes spliced in front of the Group Output")))
    by_depth: BoolProperty(
        name="By Depth", default=False,
        description="Put each layer at its depth in the scene (behind nearer objects) instead of over the whole picture")

    @classmethod
    def poll(cls, context):
        return _poll_stack(cls, context)

    def execute(self, context):
        flat = _flat_from(context, self.image_name)
        if flat is None:
            self.report({'ERROR'}, "No layered image")
            return {'CANCELLED'}
        scene = context.scene
        stack_min.refresh()                 # the stored picture is what the compositor shows
        _comp_enter(scene)
        if self.by_depth:
            _fx_remove(scene)
            _unsplice(scene)
            err = sync.build_depth_comp(scene, flat)
            if err:
                self.report({'ERROR'}, err)
                return {'CANCELLED'}
            sync._signatures[flat.name] = sync.signature(flat, scene)
            return {'FINISHED'}
        sync.remove_depth_comp(scene)
        if self.method == 'EFFECT':
            _fx_add(scene, flat)
        else:
            err = _splice(scene, flat)
            if err:
                self.report({'ERROR'}, err)
                return {'CANCELLED'}
        scene.render.use_compositing = True
        return {'FINISHED'}


class BFA_OT_composite_remove(bpy.types.Operator):
    bl_idname = "bfa_paint.composite_remove"
    bl_label = "Remove from Compositor"
    bl_description = "Remove the painting from the compositor and restore the previous links"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        if not _native_idle(cls):
            return False
        scene = context.scene
        ng = scene.compositing_node_group
        if (_fx_find(scene) is None and (ng is None or ng.nodes.get(NODE_OVER) is None)
                and (ng is None or ng.nodes.get(sync.ZC_PREFIX + "Out") is None)):
            cls.poll_message_set("The painting is not in the compositor")
            return False
        return True

    def execute(self, context):
        sync.remove_depth_comp(context.scene)
        _fx_remove(context.scene)
        _unsplice(context.scene)
        _comp_leave(context.scene)
        return {'FINISHED'}


# ---------------------------------------------------------------- 5 camera background

class BFA_OT_show_in_camera(bpy.types.Operator):
    bl_idname = "bfa_paint.show_in_camera"
    bl_label = "Send to Camera"
    bl_description = "Show the painting in front of the scene camera view"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _poll_stack(cls, context, need_camera=True)

    image_name: StringProperty(default="", options={'SKIP_SAVE'})
    opacity: FloatProperty(name="Opacity", default=1.0, min=0.0, max=1.0)

    def execute(self, context):
        flat = _flat_from(context, self.image_name)
        cam = context.scene.camera
        if flat is None or cam is None:
            self.report({'ERROR'}, "Need a layered image and a scene camera")
            return {'CANCELLED'}
        stack_min.refresh()                 # the stored picture is what the camera shows
        cd = cam.data
        for old in camera_holders(flat):
            if old != cd:                   # the entry of an earlier scene camera: one entry only, on this camera
                sync.remove_camera_entry(old, flat)
        cd.show_background_images = True
        bg = next((b for b in cd.background_images if b.image == flat), None)
        if bg is None:
            bg = cd.background_images.new()
        bg.source = 'IMAGE'
        bg.image = flat
        bg.display_depth = 'FRONT'
        bg.frame_method = 'FIT'
        bg.alpha = self.opacity
        bg.show_background_image = True
        # No flat.update() here: it replaces the flat's buffer id, which the native code reads as "somebody wrote
        # into the flat" and marks the picture out of date. The refresh above made the pixels current.
        flat.gl_free()      # drop the GPU texture so the 3D view re-uploads it
        for win in context.window_manager.windows:
            for area in win.screen.areas:
                if area.type == 'VIEW_3D':
                    area.tag_redraw()
        return {'FINISHED'}


class BFA_OT_show_in_camera_remove(bpy.types.Operator):
    bl_idname = "bfa_paint.show_in_camera_remove"
    bl_label = "Remove from Camera"
    bl_description = "Remove this painting from the camera background images"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        if not _native_idle(cls):
            return False
        flat = _flat_for_poll(context)
        if flat is None or not in_camera(flat, context.scene):
            cls.poll_message_set("The painting is not shown in the camera")
            return False
        return True

    image_name: StringProperty(default="", options={'SKIP_SAVE'})

    def execute(self, context):
        flat = _flat_from(context, self.image_name)
        if flat is None:
            return {'CANCELLED'}
        for cd in camera_holders(flat):     # every camera that has the entry, not only the scene camera
            sync.remove_camera_entry(cd, flat)
        return {'FINISHED'}


# ---------------------------------------------------------------- 6 camera planes

def bias_curve(u, bias, near, far):
    """Map u in 0..1 (0 = nearest plane) to 0..1 of the Near..Far range.

    Exponential curve, so neighbouring gaps keep a constant ratio:
        e(u, a) = (exp(a * u) - 1) / (exp(a) - 1),  a = |bias| * ln(far / near)
    bias < 0: f(u) = e(u, a). At bias -1 the distance is near * (far / near) ** u, geometric spacing
              bunched at the camera, each gap (far / near) ** (1 / (n - 1)) times the one before.
    bias = 0: a = 0, f(u) = u, even spacing.
    bias > 0: f(u) = 1 - e(1 - u, a), the mirror image, bunched at Far.
    In between, a scales linearly with |bias|.
    """
    a = abs(bias) * math.log(far / near) if far > near > 0.0 else 0.0
    if abs(a) < 1e-9:
        return u

    def e(x):
        return math.expm1(a * x) / math.expm1(a)
    return e(u) if bias < 0 else 1.0 - e(1.0 - u)


def camera_frame_at(scene, cam, distance):
    """(center_x, center_y, width, height) of the camera frame at distance, in camera space."""
    vf = cam.data.view_frame(scene=scene)
    xs = [v.x for v in vf]
    ys = [v.y for v in vf]
    cx, cy = (max(xs) + min(xs)) / 2.0, (max(ys) + min(ys)) / 2.0
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    if cam.data.type == 'ORTHO':
        return cx, cy, w, h
    k = distance / -vf[0].z
    return cx * k, cy * k, w * k, h * k


def _plane_mesh():
    me = bpy.data.meshes.get("BFA Paint Plane")
    if me is None:
        me = bpy.data.meshes.new("BFA Paint Plane")
        me.from_pydata([(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0)], [], [(0, 1, 2, 3)])
        uv = me.uv_layers.new(name="UVMap")
        for l, co in zip(me.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
            uv.data[l.index].uv = co
        me.materials.append(None)      # one slot, linked per object so planes share the mesh
    return me


def _plane_material(name, image):
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.name = "Image"
        tex.interpolation = 'Closest'
        tex.extension = 'EXTEND'
        em = nt.nodes.new("ShaderNodeEmission")
        opa = nt.nodes.new("ShaderNodeValue")        # layer opacity, written by sync.py
        opa.name = "Opacity"
        opa.outputs[0].default_value = 1.0
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = 'MULTIPLY'
        nt.links.new(tex.outputs["Alpha"], mul.inputs[0])
        nt.links.new(opa.outputs[0], mul.inputs[1])
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(tex.outputs["Color"], em.inputs["Color"])
        nt.links.new(mul.outputs[0], mix.inputs[0])
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs[0])
        for i, n in enumerate((tex, em, tr, mix, out, opa, mul)):
            n.location = (i * 220, 0)
        mat.surface_render_method = 'BLENDED'
        mat.use_backface_culling = False
    mat.node_tree.nodes["Image"].image = image
    return mat


# Geometry Nodes is the default: one object, follows the active camera (camera switches and camera markers
# included, tested in r1), draws every layer in one go. Drivers stay as an option in Adjust Last Operation.
METHODS = (('NODES', "Geometry Nodes", "One object with a Geometry Nodes modifier, follows the active camera"),
           ('DRIVERS', "Drivers", "One object per layer, parented to the camera and placed by drivers"))
DEFAULT_METHOD = 'NODES'


PLANE_OBJECTS = "bfa_plane_objects"     # on the painting: names of its plane objects, [] = none (authoritative)


def find_planes(flat_name):
    """The plane objects of a painting. The names are kept on the painting (a lookup by name is a linear search
    in this Blender, but a scan of every object is a lot worse); a stale list (renamed or deleted object) falls
    back to the scan. Read only, so it is safe in a poll or a draw."""
    flat = bpy.data.images.get(flat_name)
    names = flat.get(PLANE_OBJECTS) if flat is not None else None
    if names is None:
        return []           # never had planes (files that have planes without the list are given one by sync.rescan)
    obs = [bpy.data.objects.get(n) for n in names]
    if all(o is not None and o.get(PLANE_PROP) == flat_name for o in obs):
        return obs
    return scan_planes(flat_name)       # a plane object was renamed or deleted: look at every object


def scan_planes(flat_name):
    return [o for o in bpy.data.objects if o.get(PLANE_PROP) == flat_name]


def _store_plane_objects(flat):
    """Write the plane object names on the painting (after planes were built or removed, and by sync.rescan)."""
    flat[PLANE_OBJECTS] = [o.name for o in scan_planes(flat.name)]


def _purge_plane_materials(flat_name):
    """Plane materials (".<flat>.<layer>.Plane") that nothing uses any more: left by a removed layer or removed planes."""
    prefix = ".%s." % flat_name
    for m in [m for m in bpy.data.materials if m.users == 0 and m.name.startswith(prefix) and m.name.endswith(".Plane")]:
        bpy.data.materials.remove(m)


def plane_method(flat_name):
    for o in find_planes(flat_name):
        return o.get(planes_drivers.PLANE_METHOD, 'DRIVERS')
    return None


def visible_layers(flat, include_reference=False):
    """[(key, layer)] of the layers that get a plane, top layer (nearest) first."""
    idx = [i for i in range(stack_min.layer_count(flat))
           if stack_min.layer(flat, i)["visible"]
           and (include_reference or not stack_min.layer(flat, i)["reference"])]
    idx.sort(reverse=True)
    return [("L%03d" % i, stack_min.layer(flat, i)) for i in idx]


def plane_layer_keys(flat_name):
    """[(layer key, image name)] the planes were built for, in build order (see sync.ordered)."""
    m = plane_method(flat_name)
    if m == 'NODES':
        ob = planes_gn.find_object(flat_name)
        return [tuple(x.split("|")) for x in ob.get("bfa_paint_keys", [])]
    out = [(o.get(PLANE_LAYER), o.get("bfa_paint_img", "")) for o in find_planes(flat_name)]
    return sorted(out, reverse=True)       # drivers: nearest (top layer) first


def remove_planes(flat_name):
    planes_drivers.remove(flat_name)
    planes_gn.remove(flat_name)
    flat = bpy.data.images.get(flat_name)
    if flat is not None:
        _store_plane_objects(flat)
        if not sync.depth_comp_shown(flat, bpy.context.scene):
            sync.activate(flat_name, False)
    _purge_plane_materials(flat_name)


def build_planes(context, flat, near=None, far=None, bias=None, include_reference=None, method=None):
    """Make or update the planes of this painting. A re-run keeps one set, switching method swaps it.
    Depth comes from the painting (sync.settings and the layers' own depth), see sync.py."""
    scene = context.scene
    if near is not None:
        sync.set_settings(flat, near, far, bias)
    if include_reference is not None:
        flat[sync.INCLUDE_REF] = int(include_reference)
    method = method or plane_method(flat.name) or DEFAULT_METHOD
    layers, ds = sync.ordered(flat, method)
    n = len(layers)
    if plane_method(flat.name) not in (None, method):
        remove_planes(flat.name)
    if n == 0:
        remove_planes(flat.name)
        return []
    keys = ["%s|%s" % (k, L["image"].name) for k, L in layers]
    if method == 'NODES':
        ob = planes_gn.build(scene, flat, layers, ds, _plane_material)
        ob["bfa_paint_keys"] = keys
        result = [ob]
    else:
        existing = {o.get(PLANE_LAYER): o for o in find_planes(flat.name)}
        me = _plane_mesh()
        planes = [(k, L, d) for (k, L), d in zip(layers, ds)]
        result = planes_drivers.build(scene, flat, planes, me, _plane_material, existing)
        for ob, (k, L) in zip(result, layers):
            ob["bfa_paint_img"] = L["image"].name
        for ob in existing.values():               # layers that are gone or hidden now
            bpy.data.objects.remove(ob)
    _store_plane_objects(flat)
    _purge_plane_materials(flat.name)
    sync.activate(flat.name)
    sync._set_opacity(layers)
    sync._signatures[flat.name] = sync.signature(flat, scene)
    for ob in result:
        ob.update_tag()
    return result


class BFA_OT_layers_to_camera_planes(bpy.types.Operator):
    bl_idname = "bfa_paint.layers_to_camera_planes"
    bl_label = "Layers to Planes"
    bl_description = ("Make one plane per visible layer in front of the camera, top layer nearest. "
                      "Near, Far and Bias stay editable afterwards in the Settings panel")
    bl_options = {'REGISTER', 'UNDO'}

    image_name: StringProperty(default="", options={'SKIP_SAVE'})
    near: FloatProperty(name="Near", default=1.0, min=0.001, soft_max=100.0, unit='LENGTH')
    far: FloatProperty(name="Far", default=10.0, min=0.001, soft_max=1000.0, unit='LENGTH')
    bias: FloatProperty(name="Bias", default=0.0, min=-1.0, max=1.0)
    include_reference: BoolProperty(name="Include Reference Layers", default=False)
    method: EnumProperty(name="Method", items=METHODS, default=DEFAULT_METHOD)

    @classmethod
    def poll(cls, context):
        return _poll_stack(cls, context, need_camera=True)

    def invoke(self, context, event):
        flat = _flat_from(context, self.image_name)
        if flat is not None and sync.NEAR in flat.keys():      # a re-run keeps the painting's depths
            self.near, self.far, self.bias = sync.settings(flat)
        return self.execute(context)

    def execute(self, context):
        flat = _flat_from(context, self.image_name)
        if flat is None or context.scene.camera is None:
            self.report({'ERROR'}, "Need a layered image and a scene camera")
            return {'CANCELLED'}
        if self.far < self.near:
            self.report({'ERROR'}, "Far must not be smaller than Near")
            return {'CANCELLED'}
        build_planes(context, flat, self.near, self.far, self.bias, self.include_reference, self.method)
        sync.refresh(flat, context.scene)
        return {'FINISHED'}


class BFA_OT_camera_planes_remove(bpy.types.Operator):
    bl_idname = "bfa_paint.camera_planes_remove"
    bl_label = "Remove Planes"
    bl_description = "Delete the planes made from this layered image"
    bl_options = {'REGISTER', 'UNDO'}

    image_name: StringProperty(default="", options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        if not _native_idle(cls):
            return False
        flat = _flat_for_poll(context)
        if flat is None or not find_planes(flat.name):
            cls.poll_message_set("There are no planes for this painting")
            return False
        return True

    def execute(self, context):
        flat = _flat_from(context, self.image_name)
        if flat is None:
            return {'CANCELLED'}
        remove_planes(flat.name)
        return {'FINISHED'}


classes = (
    BFA_OT_paint_over_render, BFA_OT_paint_over_viewport, BFA_OT_refresh_render_layer,
    BFA_OT_composite_over_render, BFA_OT_composite_remove,
    BFA_OT_show_in_camera, BFA_OT_show_in_camera_remove,
    BFA_OT_layers_to_camera_planes, BFA_OT_camera_planes_remove,
) + toolshelf.classes + ui.classes


registered = False


@persistent
def _load_post(*args):
    render_pixels.last_rendered_scene = None      # Render Result is gone after a file load
    sync._signatures.clear()
    sync._seen_camera.clear()
    sync.rescan()                                 # which paintings are shown as planes or depth composite


def register():
    global registered
    # BFA - prototype: Scene.compositing_node_group is deprecated in 5.4 but is the only compositor tree the
    # viewport and render use here; the warning would print once per Python session, so it is silenced.
    warnings.filterwarnings("ignore", message=".*compositing_node_group.*", category=DeprecationWarning)
    registered = True
    for c in classes:
        bpy.utils.register_class(c)
    bpy.app.handlers.render_post.append(_render_post)
    bpy.app.handlers.load_post.append(_load_post)
    bpy.app.handlers.depsgraph_update_post.append(sync._depsgraph_post)
    for lst in (bpy.app.handlers.undo_pre, bpy.app.handlers.redo_pre):
        lst.append(sync._undo_pre)
    for lst in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
        lst.append(sync._undo_post)
    ui.register_headers()
    try:
        sync.rescan()
    except AttributeError:
        pass                # add-on enabled at startup: no scene in the restricted context, the load handler rescans
    try:
        from bfa_paint_layers_spike import ui as layers_ui
        if ui.layers_panel_rows not in layers_ui.extra_rows:
            layers_ui.extra_rows.append(ui.layers_panel_rows)      # the depth row of the Layers panel
    except ImportError:
        pass                                                       # no Layers add-on: no depth row, planes still work


def unregister():
    global registered
    registered = False
    try:
        from bfa_paint_layers_spike import ui as layers_ui
        if ui.layers_panel_rows in layers_ui.extra_rows:
            layers_ui.extra_rows.remove(ui.layers_panel_rows)
    except ImportError:
        pass
    ui.unregister_headers()
    for h, f in ((bpy.app.handlers.render_post, _render_post),
                 (bpy.app.handlers.load_post, _load_post),
                 (bpy.app.handlers.depsgraph_update_post, sync._depsgraph_post),
                 (bpy.app.handlers.undo_pre, sync._undo_pre), (bpy.app.handlers.redo_pre, sync._undo_pre),
                 (bpy.app.handlers.undo_post, sync._undo_post), (bpy.app.handlers.redo_post, sync._undo_post)):
        if f in h:
            h.remove(f)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
