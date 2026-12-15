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
- sync.py           depth settings (one source of truth), painting options (Follow Camera, Shading), refresh of
                    planes and depth composite, depth composite
- planes_gn.py      camera planes as one Geometry Nodes object        planes_drivers.py  as driver-placed objects
- toolshelf.py      Image Editor tool shelf panels From 3D / Back to 3D (tab "Layer") and the entry lists
- ui.py             Image Editor: Paint Over entries of the "Layer" menu, the overlay-area toggle and popover (icon
                    buttons, state and live settings) and the sidebar panel (settings); 3D View header button; the
                    master "Show in 3D" and "Remove from all cameras" operators

Operators send the painting to a target (camera background, compositor, planes). They are pairs (send / remove)
so the tool shelf and the Paint Over menu show one button per target. Their options live in the operator (Adjust
Last Operation); anything that must stay editable afterwards lives on the painting (sync.py) and is drawn by the
header popover (ui.py). Internal arguments (the painting's name, the target) are hidden properties: only
artist-facing options show in the operator panels.

Pull Render / Pull Composite / Pull Viewport (bfa_paint.paint_over_render / paint_over_viewport) act on what the Image
Editor shows: a layered image gets the picture as a new locked reference layer on top plus an empty Paint layer above
it (one native call, one undo step); any other image, or none, gets a new layered image made from the picture. They
never replace existing pixels (Refresh Render does that, for the topmost reference layer). Reference layers are not part
of the flat, planes or compositor result, so a pulled picture that already contains the painting is never sent back
and cannot double it. Pull Viewport copies the shading of the 3D View (render_pixels.pick_view3d).
The Adjust Last Operation panel does not appear for them: they carry no UNDO flag of their own (the
native operators they call push the undo steps).

Every operator refuses (poll false, message "Finish the running stroke or tool first") while the native layer operators
refuse, i.e. while a stroke owns the undo step. The Layers panel's queued edit is committed before an operator calls a
native layer operator.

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

import json
import math
import os
import warnings

import bpy
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, PointerProperty, StringProperty
from mathutils import Matrix, Vector

from . import planes_drivers, planes_gn, render_pixels, stack_min, sync, toolshelf, ui

NODE_IMAGE = "BFA Paint Image"
NODE_OVER = "BFA Paint Over"
PLANE_PROP = planes_drivers.PLANE_PROP      # value: flat image name
PLANE_LAYER = planes_drivers.PLANE_LAYER


# ---------------------------------------------------------------- helpers

# Internal arguments (the painting's name, the target): never shown in Adjust Last Operation or remembered.
HIDDEN = {'HIDDEN', 'SKIP_SAVE'}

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


def _target_flat(context, image_name):
    """The painting an operator works on: the one named by a script, else the one of the Image Editor, else (a
    button in another editor, the 3D View) the last one. Never None-then-silent: an operator that finds nothing
    reports it."""
    return _flat_from(context, image_name) or _flat_for_poll(context)


def editor_unlayered_image(context):
    """The image without layers (not a layered image) the Image Editor shows, else None."""
    sd = getattr(context, "space_data", None)
    if sd is not None and sd.type == 'IMAGE_EDITOR' and sd.image is not None and not stack_min.is_stack(sd.image):
        return sd.image
    return None


def _redraw_3d(context=None):
    """Redraw every 3D View (a camera background or plane that was added or taken away shows at once)."""
    wm = bpy.context.window_manager
    for win in wm.windows:
        for area in win.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()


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
        if editor_unlayered_image(context) is not None:
            cls.poll_message_set("This image has no layers: use Convert to Layered Image first")
        else:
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


def _camera_target(context, image_name=""):
    """The painting a Remove from Camera button acts on: the named one, the one in the Image Editor, and from
    another editor (3D View header, a script without a name) the first painting that is in a camera."""
    flat = _flat_from(context, image_name)
    if flat is not None:
        return flat
    sd = getattr(context, "space_data", None)
    if sd is not None and sd.type == 'IMAGE_EDITOR':
        return None
    return next((f for f in stack_min.all_stacks() if in_camera(f)), None) or _flat_for_poll(context)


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
    """Index of the reference layer (the render copy), -1 if the painting has none (groups skipped)."""
    for i, v in stack_min.leaf_views(flat):
        if v["reference"]:
            return i
    return -1


def _render_notes(scene):
    """Remember where the reference layer came from, so Refresh Render can render the same scene again."""
    return {"bfa_scene": scene.name, "bfa_camera": scene.camera.name if scene.camera else "",
            "bfa_frame": scene.frame_current, "bfa_baked_view": render_pixels.view_description(scene)}


@persistent
def _render_post(scene, *args):
    # Remember which scene rendered last: Render Result is shared by all scenes.
    render_pixels.last_rendered_scene = scene.name
    # Stamp what the render contains: which paintings were shown as planes (visible) and which were in the
    # compositor at render time. Paint Over judges "does this picture already show the painting" from the
    # stamp, not from the scene as it is when the button is pressed (planes added or removed since the render
    # do not change what the render holds).
    try:
        stamp = {"planes": [], "compositor": []}
        for f in stack_min.all_stacks():
            if sync.options(f).visible_in_3d and find_planes(f.name):
                stamp["planes"].append(f.name)
            if compositor_kind(f, scene) is not None:
                stamp["compositor"].append(f.name)
        scene.bfa_paint_render_stamp = json.dumps(stamp)
    except Exception:           # the stamp is an aid: never let it break a render
        scene.bfa_paint_render_stamp = ""


def _baked_view_note(op, flat, scene):
    """BFA - paint layers (round 8): a pulled picture is display-referred (the view transform of the scene is baked in, see
    render_pixels.bake_display). Sending the painting back to 3D / the compositor runs it through the scene's view again:
    exact with a Standard view, a second transform with AgX, a look, exposure or curves. Said once per send, with the view
    that was baked in (``bfa_baked_view`` on the painting). Lost: the double transform happens silently."""
    baked = flat.get("bfa_baked_view", "")
    if baked and not render_pixels.view_is_neutral(scene):
        op.report({'WARNING'}, "This painting was made from a picture with the view '%s' baked in. The scene's view "
                               "('%s') is applied to it again when it is shown in 3D: set the view transform to Standard "
                               "for an exact result" % (baked, render_pixels.view_description(scene)))


def _render_stamp(scene):
    """The stamp written by _render_post for the last render of `scene`, None when there is none."""
    try:
        return json.loads(scene.bfa_paint_render_stamp) if scene.bfa_paint_render_stamp else None
    except ValueError:
        return None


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


def _editor_painting(context):
    """The layered painting the Image Editor of this context shows, else None (image without layers, no image, other editor)."""
    sd = getattr(context, "space_data", None)
    if sd is not None and sd.type == 'IMAGE_EDITOR' and stack_min.is_stack(sd.image):
        return sd.image
    return None


def _insert_picture(op, context, flat, arr, layer_name):
    """Pull a picture into the open painting: a new locked reference layer named ``layer_name`` on top of the stack,
    and an empty "Paint" layer above it that becomes active, ONE native call = ONE undo step. The picture is resampled
    to the painting's size and colour depth by the native operator (nearest). Reference layers are never part of the
    flat, the planes or the compositor result, so the picture is never sent back to 3D: pulling a render that
    already shows the painting cannot double it. Returns the report text."""
    scene = context.scene
    for k, v in _render_notes(scene).items():
        flat[k] = v
    stack_min.add_pull_layer(flat, arr, layer_name, render_pixels.tmp_dir())
    size_same = tuple(flat.size) == (arr.shape[1], arr.shape[0])
    text = "Added '%s' as a reference layer with an empty Paint layer above it" % layer_name
    if not size_same:
        text += (": the picture is %dx%d, the painting %dx%d, so it was resampled to the painting's size"
                 % (arr.shape[1], arr.shape[0], flat.size[0], flat.size[1]))
    return text


def source_contains_painting(flat, scene, source):
    """Does the picture that Paint Over would copy already show this painting? ``source`` is 'COMBINED' (the render
    before the compositor), 'COMPOSITE' (after it) or 'VIEWPORT' (the camera view snapshot).
    - planes (visible): in every one of them, they are scene geometry
    - compositor (effect, nodes, depth chain): only in the composite
    - camera background: only in the viewport snapshot
    A painting hidden with Show in 3D is in none of them."""
    if source in ('COMBINED', 'COMPOSITE') and render_pixels.last_rendered_scene == scene.name:
        stamp = _render_stamp(scene)
        if stamp is not None:
            # Judged from what the render held when it was made, not from the scene now.
            return flat.name in stamp["planes"] or (source == 'COMPOSITE' and flat.name in stamp["compositor"])
    if not sync.options(flat).visible_in_3d:
        return False
    if find_planes(flat.name):
        return True
    if source == 'COMPOSITE' and compositor_kind(flat, scene) is not None:
        return True
    if source == 'VIEWPORT' and in_camera(flat):
        return True
    return False


def _paint_over(op, context, arr, name_label, layer_name, source):
    """Shared by the pull operators (Render, Composite, Viewport): the picture goes into the layered image the Image
    Editor shows as a new layer on top (one undo step), or, when the editor shows no layered image (a plain image, no
    image, another editor), a new layered image is made from it and shown (one undo step).
    When the picture already shows the open painting (planes, compositor, camera background, see
    ``source_contains_painting``) a note says so: the layers below are covered by the opaque picture and the new
    reference layer is not sent back."""
    cur = _editor_painting(context)
    try:
        if cur is not None:
            contained = source_contains_painting(cur, context.scene, source)
            op.report({'INFO'}, _insert_picture(op, context, cur, arr, layer_name))
            if contained:
                op.report({'INFO'}, "The %s already shows this painting (sent to 3D): it covers the layers below and "
                                    "is not sent back" % layer_name.lower())
            return cur
        flat = _make_paint_over(context, arr, name_label)
    except RuntimeError as e:
        op.report({'ERROR'}, str(e).strip().splitlines()[-1])
        return None
    _show_in_editor(context, flat)
    op.report({'INFO'}, "Created the layered image %s" % flat.name)
    return flat


# ---------------------------------------------------------------- 1, 2, 3 pull

# BFA - paint layers (round 8): Pull Render and Pull Composite render the current frame first. A pull that works
# on an old Render Result gave the picture of an earlier state of the scene (or "Render the scene first"). The render
# is the normal modal render (progress, Esc cancels); the pull happens when it completes, through the render_complete
# handler below. State of that wait: which pull, where it was pressed. Cancel or a failed render leaves nothing.
_pending_pull = {}


def _pull_target_context(p):
    """Window / area / region the pending pull ``p`` was pressed in (the Image Editor), None when gone."""
    wm = bpy.context.window_manager
    for win in wm.windows:
        if win.as_pointer() != p.get("window"):
            continue
        for area in win.screen.areas:
            if area.as_pointer() == p.get("area"):
                region = next((r for r in area.regions if r.type == 'WINDOW'), None)
                return win, area, region
    return None


def _pull_after_render():
    """Timer callback (main loop, no render job running any more): the real pull, EXEC with use_existing."""
    p = dict(_pending_pull)
    _pending_pull.clear()
    if not p:
        return None
    try:
        # BFA - paint layers (fix round 8 item 9): the scene of the press may be gone (deleted, file loaded): nothing to pull.
        if bpy.data.scenes.get(p["scene"]) is None:
            return None
        tgt = _pull_target_context(p)
        if tgt is not None:
            win, area, region = tgt
            with bpy.context.temp_override(window=win, area=area, region=region, scene=bpy.data.scenes.get(p["scene"])):
                bpy.ops.bfa_paint.paint_over_render('EXEC_DEFAULT', source=p["source"], use_existing=True)
        else:
            bpy.ops.bfa_paint.paint_over_render('EXEC_DEFAULT', source=p["source"], use_existing=True)
    except Exception as e:
        print("Pull after render failed:", e)
    return None


@persistent
def _render_complete_pull(*args):
    if _pending_pull:
        bpy.app.timers.register(_pull_after_render, first_interval=0.0)


@persistent
def _load_pre_pull(*args):
    """A file load ends the render job: the waiting pull goes with it (the slot is emptied, the timer then finds nothing)."""
    _pending_pull.clear()


@persistent
def _render_cancel_pull(*args):
    _pending_pull.clear()       # Esc: nothing pulled, nothing created, the Render Result stays as the user left it


class BFA_OT_paint_over_render(bpy.types.Operator):
    bl_idname = "bfa_paint.paint_over_render"
    bl_label = "Pull Render"
    bl_description = ("Render the current frame, then copy the picture, as the scene shows it, into the Image Editor "
                      "to paint over it. Esc cancels the render and pulls nothing. With a layered image shown the "
                      "picture becomes a new locked layer on top, with an empty layer above it to paint on. With any "
                      "other image (or none) a new layered image is made from it. One undo step")
    # No REGISTER and no UNDO: the native operators it calls push the undo steps, and Adjust Last Operation
    # could undo one of them.
    bl_options = set()

    @classmethod
    def poll(cls, context):
        if not _native_idle(cls):
            return False
        if context.scene.camera is None and render_pixels.render_image(context.scene) is None:
            cls.poll_message_set("The scene has no camera")
            return False
        return True

    source: EnumProperty(
        name="Source", default='COMBINED', description="Which picture of the render to copy",
        options={'SKIP_SAVE'},      # never remembered: Paint Over Render after Paint Over Composite must copy the render
        items=(('COMBINED', "Render", "The render before the compositor (the view layer's Combined pass)"),
               ('COMPOSITE', "Composite", "The final composited picture. If this painting is already in the "
                                          "compositor its paint is in the picture too")))
    use_existing: BoolProperty(
        name="Use Existing Render", default=False, options={'SKIP_SAVE'},
        description="Copy the Render Result as it is, without rendering the current frame first")

    def invoke(self, context, event):
        if self.use_existing or bpy.app.background:
            return self.execute(context)
        if context.scene.camera is None:
            self.report({'ERROR'}, "The scene has no camera to render with")
            return {'CANCELLED'}
        win, area = context.window, context.area
        # BFA - paint layers (fix round 8 item 9): ONE pending slot, so a second press while a pull waits for its render is
        # REFUSED, it never touches the slot. Before, the second press cleared the slot, `render.render` refused to start a
        # second render (a job runs) and the failure branch below cleared the slot again: the first render completed and
        # pulled nothing. A slot with no render job behind it is stale (the render ended without a handler call) and is
        # replaced. Lost if reverted: a double click on Pull Render loses the pull.
        if _pending_pull and bpy.app.is_job_running('RENDER'):
            self.report({'INFO'}, "A render is already running for a pull, it will be pulled when it is done")
            return {'CANCELLED'}
        _pending_pull.clear()
        _pending_pull.update(source=self.source, scene=context.scene.name,
                             window=win.as_pointer() if win else 0, area=area.as_pointer() if area else 0)
        # The pull is started by the render_complete handler. A render that cannot start leaves no pending pull.
        try:
            res = bpy.ops.render.render('INVOKE_DEFAULT')
        except RuntimeError as e:
            _pending_pull.clear()
            self.report({'ERROR'}, str(e).strip().splitlines()[-1])
            return {'CANCELLED'}
        if 'RUNNING_MODAL' not in res and 'FINISHED' not in res:
            _pending_pull.clear()
            return {'CANCELLED'}
        return {'FINISHED'}

    def execute(self, context):
        if not self.use_existing:
            # EXEC (scripts, background mode): the render blocks until done.
            try:
                bpy.ops.render.render()
            except RuntimeError as e:
                self.report({'ERROR'}, str(e).strip().splitlines()[-1])
                return {'CANCELLED'}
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
        arr = render_pixels.bake_display(context.scene, arr)
        flat = _paint_over(self, context, arr, "Paint Over", "Render" if self.source == 'COMBINED' else "Composite",
                           self.source)
        return {'FINISHED'} if flat is not None else {'CANCELLED'}


class BFA_OT_paint_over_viewport(bpy.types.Operator):
    bl_idname = "bfa_paint.paint_over_viewport"
    bl_label = "Pull Viewport"
    bl_description = ("Take a snapshot of the 3D View through the camera, with its shading (Solid, Material Preview, "
                      "Rendered) and settings and no overlays, to paint over it. The 3D View in camera view is used, "
                      "else the largest. With a layered image shown the picture becomes a new locked layer on top, "
                      "with an empty layer above it to paint on. With any other image (or none) a new layered image "
                      "is made from it. One undo step")
    # No REGISTER and no UNDO: the native operators it calls push the undo steps, and Adjust Last Operation
    # could undo one of them.
    bl_options = set()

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
        arr = render_pixels.bake_display(context.scene, arr)
        flat = _paint_over(self, context, arr, "Paint Over View", "Viewport", 'VIEWPORT')
        return {'FINISHED'} if flat is not None else {'CANCELLED'}


class BFA_OT_refresh_render_layer(bpy.types.Operator):
    bl_idname = "bfa_paint.refresh_render_layer"
    bl_label = "Refresh Render"
    bl_description = ("Put the newest render (F12) into the painting's reference layer and keep your paint: use it "
                      "after you changed the scene and rendered again")
    # No REGISTER and no UNDO: the native operators it calls push the undo steps, and Adjust Last Operation
    # could undo one of them. The options are in the Paint Over menu and the dropdown of the tool shelf.
    bl_options = set()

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

    image_name: StringProperty(default="", options=HIDDEN)

    def execute(self, context):
        flat = _target_flat(context, self.image_name)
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
        arr = render_pixels.bake_display(scene, arr)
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
    bl_description = ("Put the painting into the compositor so every render (F12) and the viewport compositor show it "
                      "over the scene. By Depth puts each layer at its distance from the camera, behind nearer "
                      "objects. Your own compositor nodes are not changed unless you pick Compositor Nodes")
    bl_options = {'REGISTER', 'UNDO'}

    image_name: StringProperty(default="", options=HIDDEN)
    method: EnumProperty(
        name="Placed As", default='EFFECT', description="Where the painting goes when it is not placed by depth",
        options={'SKIP_SAVE'},
        items=(('EFFECT', "Compositor Effect", "Its own effect in Scene Properties > Compositor Effects, after the "
                                              "effects that are already there. Your compositor nodes stay as they are"),
               ('SPLICE', "Compositor Nodes", "Two nodes (Image, Alpha Over) in front of the Group Output of your "
                                              "compositor node tree, visible in the Compositor editor")))
    by_depth: BoolProperty(
        name="By Depth", default=True, options={'SKIP_SAVE'},      # always starts On, not as the last click left it
        description="Put each layer at its distance from the camera (Near, Far, Bias), behind nearer objects, "
                    "instead of over the whole picture. Uses the Depth pass of the render")

    @classmethod
    def poll(cls, context):
        return _poll_stack(cls, context)

    def execute(self, context):
        flat = _target_flat(context, self.image_name)
        if flat is None:
            self.report({'ERROR'}, "No layered image")
            return {'CANCELLED'}
        scene = context.scene
        _baked_view_note(self, flat, scene)
        stack_min.refresh()                 # the stored picture is what the compositor shows
        _comp_enter(scene)
        _ensure_visible(flat, scene)
        if self.by_depth:
            _fx_remove(scene)
            _unsplice(scene)
            err = sync.build_depth_comp(scene, flat)
            if err:
                self.report({'ERROR'}, err)
                return {'CANCELLED'}
            sync._signatures[flat.name] = sync.signature(flat, scene)
            self.report({'INFO'}, "Painting is in the compositor, each layer at its depth (Compositor editor, "
                                  "nodes 'BFA Depth ...')")
            return {'FINISHED'}
        sync.remove_depth_comp(scene)
        if self.method == 'EFFECT':
            _fx_add(scene, flat)
            self.report({'INFO'}, "Painting is in the compositor as the effect '%s' (Scene Properties > Compositor "
                                  "Effects), not in the node tree" % FX_NAME)
        else:
            err = _splice(scene, flat)
            if err:
                self.report({'ERROR'}, err)
                return {'CANCELLED'}
            self.report({'INFO'}, "Painting is in the compositor nodes in front of the Group Output")
        scene.render.use_compositing = True
        return {'FINISHED'}


class BFA_OT_composite_remove(bpy.types.Operator):
    bl_idname = "bfa_paint.composite_remove"
    bl_label = "Remove from Compositor"
    bl_description = ("Take the painting out of the compositor again and give back the links, Use Compositing and "
                      "the Z pass the way they were before")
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
    bl_description = ("Show the painting as a background image in front of the scene camera, so you see it in the "
                      "3D View through the camera. It follows the scene camera when you switch cameras")
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _poll_stack(cls, context, need_camera=True)

    image_name: StringProperty(default="", options=HIDDEN)
    opacity: FloatProperty(name="Opacity", default=1.0, min=0.0, max=1.0, subtype='FACTOR',
                           description="How strongly the painting covers the 3D View behind it")

    def execute(self, context):
        flat = _target_flat(context, self.image_name)
        cam = context.scene.camera
        if flat is None or cam is None:
            self.report({'ERROR'}, "Need a layered image and a scene camera")
            return {'CANCELLED'}
        stack_min.refresh()                 # the stored picture is what the camera shows
        _baked_view_note(self, flat, context.scene)
        _ensure_visible(flat, context.scene)
        cd = cam.data
        for old in camera_holders(flat):
            if old != cd:                   # the entry of an earlier scene camera: one entry only, on this camera
                sync.remove_camera_entry(old, flat)
        sync.enter_camera(cd)               # switches background images on, remembers the user's setting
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
        _redraw_3d()
        return {'FINISHED'}


class BFA_OT_show_in_camera_remove(bpy.types.Operator):
    bl_idname = "bfa_paint.show_in_camera_remove"
    bl_label = "Remove from Camera"
    bl_description = ("Take the painting away from every camera it was sent to. Your own background images and the "
                      "Background Images setting of the camera stay as they were")
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        if not _native_idle(cls):
            return False
        flat = _camera_target(context)
        if flat is None or not in_camera(flat, context.scene):
            cls.poll_message_set("The painting is not shown in the camera")
            return False
        return True

    image_name: StringProperty(default="", options=HIDDEN)

    def execute(self, context):
        flat = _camera_target(context, self.image_name)
        if flat is None:
            self.report({'ERROR'}, "No layered image")
            return {'CANCELLED'}
        for cd in camera_holders(flat):     # every camera that has the entry, not only the scene camera
            sync.remove_camera_entry(cd, flat)
        flat.gl_free()
        _redraw_3d()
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
    """Plane material of one layer. Surface = Mix(Transparent, Mix(Emission, Diffuse, Lit), alpha * opacity):
    the value node "Lit" is 0 for Flat shading (the colour as painted, emission) and 1 for Lit (a rough diffuse
    surface the scene lights shine on); "Opacity" is the layer opacity. Both written by sync._set_opacity."""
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
        diff = nt.nodes.new("ShaderNodeBsdfPrincipled")
        diff.inputs["Roughness"].default_value = 1.0
        diff.inputs["Specular IOR Level"].default_value = 0.0
        lit = nt.nodes.new("ShaderNodeValue")        # 0 Flat, 1 Lit, written by sync.py
        lit.name = "Lit"
        lit.outputs[0].default_value = 0.0
        shade = nt.nodes.new("ShaderNodeMixShader")
        shade.name = "Shading"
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
        nt.links.new(tex.outputs["Color"], diff.inputs["Base Color"])
        nt.links.new(lit.outputs[0], shade.inputs[0])
        nt.links.new(em.outputs[0], shade.inputs[1])
        nt.links.new(diff.outputs[0], shade.inputs[2])
        nt.links.new(mul.outputs[0], mix.inputs[0])
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(shade.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs[0])
        for i, n in enumerate((tex, em, diff, lit, shade, tr, mix, out, opa, mul)):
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
    """[(key, layer view)] of the layers that get a plane, top layer (nearest) first. Groups get no plane; a layer's
    visibility, opacity and reference flag are the effective ones (stack_min.leaf_views)."""
    views = [(i, v) for i, v in stack_min.leaf_views(flat) if v["visible"] and (include_reference or not v["reference"])]
    views.sort(key=lambda t: t[0], reverse=True)
    return [("L%03d" % i, v) for i, v in views]


def plane_layer_keys(flat_name):
    """[(layer key, image name)] the planes were built for, in build order (see sync.ordered)."""
    m = plane_method(flat_name)
    if m == 'NODES':
        ob = planes_gn.find_object(flat_name)
        return [tuple(x.split("|")) for x in ob.get("bfa_paint_keys", [])]
    out = [(o.get(PLANE_LAYER), o.get("bfa_paint_img", "")) for o in find_planes(flat_name)]
    return sorted(out, reverse=True)       # drivers: nearest (top layer) first


# The colour type each Solid 3D View had before Layers to Planes switched it to Texture. Only the views the operator
# switched are in it. Keyed by the space pointer: valid for the session, a file load clears it.
_solid_prev = {}


def _screen_view3d_shadings(screen):
    """[(key, shading)] of the 3D Views of ONE screen."""
    out = []
    for area in screen.areas:
        if area.type != 'VIEW_3D':
            continue
        for space in area.spaces:
            if space.type == 'VIEW_3D':
                out.append((space.as_pointer(), space.shading))
    return out


def planes_exist():
    """Any plane object of any painting (drivers planes, or the Geometry Nodes object) is in the file."""
    return any(o.get(PLANE_LAYER) is not None or o.get("bfa_paint_keys") is not None for o in bpy.data.objects)


def solid_views_show_planes(flat=None, screen=None):
    """BFA - paint layers: a 3D View in Solid mode with Color = Material (the default) draws the plane materials as flat
    grey rectangles (Solid ignores the alpha of the material, pixel test in FINDINGS.md): the planes hide the 3D scene
    and the viewport pull shows a grey wall. Color = Texture draws the picture with its alpha. It cannot be made right
    from the object or material side (Solid takes the colour from the material's viewport display colour, one flat
    colour), so Layers to Planes switches the Solid 3D Views of the screen where it ran (not other workspaces, not
    views in Material Preview / Rendered) and remembers their colour type. It is done ONCE: nothing forces it again, a
    view the user sets back by hand stays as set. ``solid_views_restore`` gives the colour types back. Returns the
    number of views switched."""
    screen = screen or bpy.context.screen
    n = 0
    if screen is not None:
        for key, sh in _screen_view3d_shadings(screen):
            if sh.type == 'SOLID' and sh.color_type != 'TEXTURE':
                _solid_prev.setdefault(key, sh.color_type)
                sh.color_type = 'TEXTURE'
                n += 1
    return n


def solid_views_restore(flat=None):
    """Puts back the colour type of the views Layers to Planes switched, once the LAST plane of any painting is gone
    (Remove Planes, or an undo that removes it). A view the user already changed by hand is left as it is."""
    if planes_exist() or not _solid_prev:
        return
    live = {}
    for screen in bpy.data.screens:
        live.update(dict(_screen_view3d_shadings(screen)))
    for key, old in list(_solid_prev.items()):
        sh = live.get(key)
        if sh is not None and sh.color_type == 'TEXTURE':
            sh.color_type = old
        del _solid_prev[key]


def remove_planes(flat_name):
    planes_drivers.remove(flat_name)
    planes_gn.remove(flat_name)
    flat = bpy.data.images.get(flat_name)
    if flat is not None:
        solid_views_restore(flat)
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
    if method == 'DRIVERS' and any(o.get(planes_drivers.PLANE_FROZEN, 0) for o in find_planes(flat.name)):
        remove_planes(flat.name)            # frozen planes have no drivers: start from new ones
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
    sync._set_opacity(layers, flat)
    if sync.apply_follow(flat, scene) and method == 'DRIVERS' and not sync.planes_follow(flat):
        planes_drivers.freeze(flat.name, sync.snapshot(flat), {k: d for (k, L), d in zip(layers, ds)},
                              sync.frozen_placement)
    sync._signatures[flat.name] = sync.signature(flat, scene)
    for ob in result:
        ob.update_tag()
    return result


class BFA_OT_layers_to_camera_planes(bpy.types.Operator):
    bl_idname = "bfa_paint.layers_to_camera_planes"
    bl_label = "Layers to Planes"
    bl_description = ("Make one plane in front of the camera for every visible layer, the top layer nearest, so the "
                      "painting has real depth in the 3D View and in renders. Near, Far, Bias, Follow Camera and "
                      "Shading stay editable afterwards in the Paint Over popover")
    bl_options = {'REGISTER', 'UNDO'}

    image_name: StringProperty(default="", options=HIDDEN)
    near: FloatProperty(name="Near", default=1.0, min=0.001, soft_max=100.0, unit='LENGTH',
                        description="Distance of the nearest plane from the camera")
    far: FloatProperty(name="Far", default=10.0, min=0.001, soft_max=1000.0, unit='LENGTH',
                       description="Distance of the farthest plane from the camera")
    bias: FloatProperty(name="Bias", default=0.0, min=-1.0, max=1.0, subtype='FACTOR',
                        description="Negative bunches the planes near the camera, positive near Far")
    include_reference: BoolProperty(name="Include Reference Layers", default=False,
                                    description="Also make planes of the reference layers (the render copies)")
    method: EnumProperty(name="Method", items=METHODS, default=DEFAULT_METHOD,
                         description="How the planes are built: one Geometry Nodes object, or one object per layer")
    follow_camera: BoolProperty(name="Follow Camera", default=True,
                                description="Planes move with the camera. Off keeps them where they are in the "
                                            "scene when the camera moves or another camera is used")
    shading: EnumProperty(name="Shading", default='FLAT', description="Whether scene lights change the planes",
                          items=(('FLAT', "Flat", "The painting exactly as painted, scene lights do not change it"),
                                 ('LIT', "Lit", "Scene lights and shadows light the planes")))

    @classmethod
    def poll(cls, context):
        return _poll_stack(cls, context, need_camera=True)

    def invoke(self, context, event):
        flat = _target_flat(context, self.image_name)
        if flat is not None:      # a re-run keeps the painting's depths and options
            if sync.NEAR in flat.keys():
                self.near, self.far, self.bias = sync.settings(flat)
            self.follow_camera = sync.planes_follow(flat)
            self.shading = sync.options(flat).shading
        return self.execute(context)

    def execute(self, context):
        flat = _target_flat(context, self.image_name)
        if flat is None or context.scene.camera is None:
            self.report({'ERROR'}, "Need a layered image and a scene camera")
            return {'CANCELLED'}
        if self.far < self.near:
            self.report({'ERROR'}, "Far must not be smaller than Near")
            return {'CANCELLED'}
        _baked_view_note(self, flat, context.scene)
        _ensure_visible(flat, context.scene)
        opt = sync.options(flat)
        opt.follow_camera, opt.shading = self.follow_camera, self.shading
        if sync.SNAPSHOT in flat:
            del flat[sync.SNAPSHOT]         # Follow Camera off freezes the camera as it is now, not as it was
        build_planes(context, flat, self.near, self.far, self.bias, self.include_reference, self.method)
        sync.refresh(flat, context.scene)
        if solid_views_show_planes(flat, context.screen):
            self.report({'INFO'}, "Solid 3D Views now use Color: Texture so the planes show their picture")
        return {'FINISHED'}


class BFA_OT_camera_planes_remove(bpy.types.Operator):
    bl_idname = "bfa_paint.camera_planes_remove"
    bl_label = "Remove Planes"
    bl_description = "Delete the planes made from this painting (the painting itself and its layers stay)"
    bl_options = {'REGISTER', 'UNDO'}

    image_name: StringProperty(default="", options=HIDDEN)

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
        flat = _target_flat(context, self.image_name)
        if flat is None:
            self.report({'ERROR'}, "No layered image")
            return {'CANCELLED'}
        remove_planes(flat.name)
        if sync.SNAPSHOT in flat:
            del flat[sync.SNAPSHOT]
        return {'FINISHED'}


# ---------------------------------------------------------------- master switch "Show in 3D"

def compositor_kind(flat, scene):
    """How the painting is in the compositor now: 'DEPTH', 'EFFECT', 'SPLICE', or None."""
    if sync.depth_comp_shown(flat, scene):
        return 'DEPTH'
    eff = _fx_find(scene)
    if eff is not None and eff.node_group is not None:
        n = eff.node_group.nodes.get(NODE_IMAGE)
        if n is not None and n.image == flat:
            return 'EFFECT'
    ng = scene.compositing_node_group
    n = ng.nodes.get(NODE_IMAGE) if ng is not None else None
    return 'SPLICE' if (n is not None and n.image == flat) else None


def set_visible_3d(flat, scene, on):
    """Hide or show the painting everywhere it was sent, keeping every setting. Camera entries and planes are only
    switched (show_background_image, hide_viewport / hide_render); the compositor has no cheap switch that is
    right for the depth chain, so it is taken out and put back from the remembered kind (sync.HIDDEN_COMP)."""
    opt = sync.options(flat)
    if bool(opt.visible_in_3d) == bool(on):
        return
    for cd in camera_holders(flat):
        for b in cd.background_images:
            if b.image == flat:
                b.show_background_image = on
    for ob in find_planes(flat.name):
        ob.hide_viewport = ob.hide_render = not on
    if not on:
        kind = compositor_kind(flat, scene)
        if kind is not None:
            flat[sync.HIDDEN_COMP] = kind
            sync.remove_depth_comp(scene)
            _fx_remove(scene)
            _unsplice(scene)
            _comp_leave(scene)
    else:
        kind = flat.get(sync.HIDDEN_COMP)
        if kind is not None:
            del flat[sync.HIDDEN_COMP]
            stack_min.refresh()
            _comp_enter(scene)
            if kind == 'DEPTH':
                sync.build_depth_comp(scene, flat)
                sync._signatures[flat.name] = sync.signature(flat, scene)
            elif kind == 'EFFECT':
                _fx_add(scene, flat)
            else:
                _splice(scene, flat)
            scene.render.use_compositing = True
    opt.visible_in_3d = bool(on)
    flat.gl_free()
    _redraw_3d()


def _ensure_visible(flat, scene):
    """Sending the painting anywhere shows it in 3D again when it was hidden with the master switch."""
    if not sync.options(flat).visible_in_3d:
        set_visible_3d(flat, scene, True)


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
    _pending_pull.clear()
    _solid_prev.clear()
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
    bpy.utils.register_class(sync.PaintOverOptions)
    bpy.types.Image.bfa_paint_over = PointerProperty(type=sync.PaintOverOptions)
    # Registered properties, not custom properties: they stay out of Scene / Camera > Custom Properties.
    bpy.types.Scene.bfa_paint_render_stamp = StringProperty(options={'HIDDEN'})
    # BFA - paint layers (round 14): the setting of the header pull buttons (their popover), tool state of the scene
    bpy.types.Scene.bfa_pull_use_existing = BoolProperty(
        name="Use Existing Render", default=False,
        description="Pull Render and Pull Composite copy the Render Result that exists, without rendering the current frame first. "
                    "Off: the current frame is rendered, then copied")
    bpy.types.Camera.bfa_paint_show_bg_prev = IntProperty(default=-1, options={'HIDDEN'})
    bpy.app.handlers.render_post.append(_render_post)
    bpy.app.handlers.render_complete.append(_render_complete_pull)
    bpy.app.handlers.render_cancel.append(_render_cancel_pull)
    bpy.app.handlers.load_pre.append(_load_pre_pull)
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
                 (bpy.app.handlers.render_complete, _render_complete_pull),
                 (bpy.app.handlers.render_cancel, _render_cancel_pull),
                 (bpy.app.handlers.load_pre, _load_pre_pull),
                 (bpy.app.handlers.load_post, _load_post),
                 (bpy.app.handlers.depsgraph_update_post, sync._depsgraph_post),
                 (bpy.app.handlers.undo_pre, sync._undo_pre), (bpy.app.handlers.redo_pre, sync._undo_pre),
                 (bpy.app.handlers.undo_post, sync._undo_post), (bpy.app.handlers.redo_post, sync._undo_post)):
        if f in h:
            h.remove(f)
    del bpy.types.Scene.bfa_paint_render_stamp
    del bpy.types.Scene.bfa_pull_use_existing
    del bpy.types.Camera.bfa_paint_show_bg_prev
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    del bpy.types.Image.bfa_paint_over
    bpy.utils.unregister_class(sync.PaintOverOptions)
