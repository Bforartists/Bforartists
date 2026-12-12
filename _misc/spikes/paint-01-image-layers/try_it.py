# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Open the merged paint layers prototype by hand: a 3D scene with a camera next to the layered demo painting.

    bforartists.exe --python try_it.py        (try_it.bat in the worktree does exactly this)

Needs the prototype build (native stroke redirect, GPU stack drawing, image.bfa_* layer operators). Loads both
prototype add-ons from the source folders without installing them. Narrow area: the 3D View in camera view (a cube, a
sphere, a floor; F12 was already pressed for you). Wide area: the Image Editor in paint mode with the demo painting
"Matte_01" (seven layers and one group, "Landscape", made through the native operators; "Badge" is a small turned layer for the Transform Layer tool), the sidebar tab "Layers" and the tool shelf tab
"Layer" (click the tab strip at the left edge of the Image Editor once).

WHAT TO CLICK
 Layers (Image Editor sidebar > Layers, or the layer dropdown in the middle of the header)
   The list                    like the Grease Pencil layers: click selects, double click renames, the three icons at
                               the right are reference, visible and locked. The group "Landscape" holds Hills and Trees;
                               its arrow opens and closes it. Drag a row to reorder, drop it on a group to move it in
   + / - / group / arrows      new layer, delete, new group, move up and down; under them Duplicate and Merge Down; the
                               small dropdown has Move to Top / Bottom, Duplicate and Merge Down (like the Grease Pencil one).
                               Everything else (Transform, Snap, Add Image as Layer, the Paint Over operators) is in the header
                               menu "Layer" and the tool shelf tab "Layer"; Flatten to Image, Convert to Layered Image, Import /
                               Export OpenRaster and New Layered are in the Image menu
   Blend Mode, Opacity         per layer or group (a group's opacity multiplies into its layers). Under them a Depth row
                               shows up once the painting is sent As Planes or By Depth (0 = automatic)
   Paint with the brush        the active layer is the one highlighted in the list; Ctrl+Z undoes a stroke
   Transform Layer tool        tool bar > "Transform Layer" (View or Paint mode), click the layer "Badge" in the list: a cage
                               shows. Drag the centre handle to move, a corner to scale, the dot above it to rotate; Esc
                               cancels a drag, one Ctrl+Z undoes a whole drag. Apply Transform (tool settings, Layer menu > Transform,
                               sidebar Layers > Transform) bakes it so you can paint on the layer; Clear Transform undoes it
                               ROUND 2 (needs the round 2 build): the cage now scales non-uniformly: an edge handle scales one
                               axis, a corner both (Shift = keep the aspect). Fit to Canvas has a Stretch mode. Select "Badge",
                               drag its top edge and Send it As Planes: the plane's picture follows the move and the scale
                               at once, Apply is not needed (also By Depth in the compositor; Send to Camera and the plain
                               compositor effect follow through the picture). Add Image as Layer (or drop a picture of another
                               shape) keeps the picture's own aspect, centred, scaled down only when larger than the canvas.
                               The 2D cursor shows in View mode of a layered image; Layer menu > Snap > Layer to Cursor / Cursor to
                               Layer snap the layer to it. Tool bar > Move / Rotate / Scale / Transform (keys W / E / R)
                               work on the active layer like in the UV Editor: arrows, ring, scale boxes, X / Y constraint keys, typed
                               values (0.1 = a tenth of the canvas), Esc, one Ctrl+Z per transform; the header's pivot menu has "2D Cursor"
                               (place it with Alt+RMB in View mode, or Layer menu > Snap > Cursor to Layer). The tool settings show "Auto Apply":
                               when on, a finished transform is applied at once (resamples the pixels, crops what leaves the canvas, one
                               Ctrl+Z undoes it). The header's gizmo toggle hides the layer gizmos. The tools only exist while a layered image is shown.
                               The tool header row has the orientation dropdown: Local (default, the layer's own axes) or Global (the canvas axes);
                               it changes the Transform cage (rotated cage / box around the layer), the Move arrows, the Scale boxes and what X / Y
                               constrain to. The 2D cursor is drawn for a layered image (View and Paint mode) while Overlays are on; the sidebar View tab
                               has the 2D Cursor panel, Alt+RMB places it in View mode, the Layer menu > Snap has Layer to Cursor, Cursor to Layer, Cursor to Canvas Center.
 Layer menu and Paint Over (Image Editor header)
   Menu "Layer" (next to Image / Brush)                every layer operator and every Paint Over operator, in groups: New Layer,
                                                       New Group, Duplicate, Delete, Merge Down / Transform > / Snap > / Add
                                                       Image as Layer / From 3D / Back to 3D. Works with the sidebar and tool
                                                       shelf closed. The tool shelf tab "Layer" has the same groups as icon buttons
   Toggle + arrow next to the overlay controls         the toggle shows or hides the painting everywhere it is sent to 3D; with
                                                       nothing sent yet it sends Layers to Planes first (try it in camera view).
                                                       The arrow opens the popover: Back to 3D icon buttons (Camera, Compositor,
                                                       Planes: pressed = sent, click again = remove) and the settings of what is
                                                       sent. The sidebar tab Layers > Paint Over shows the same settings, always.
                                                       The Options dropdown stays the far right item of the header
 Loop 1, 3D -> 2D (pull)
   3D View header "Paint Over"                         the 3D View through the camera as a layer of the shown painting
   Layer menu / tool shelf Layer > From 3D             Pull Render (the F12 render), Pull Composite (render + compositor), Pull
                                                       Viewport (what the 3D View shows: its shading mode and settings, through the
                                                       camera). With a layered image shown the picture becomes a new locked layer on
                                                       top plus an empty Paint layer above it (one undo step); with any other image or
                                                       none a new layered image is made. Refresh Render (move the cube, F12, click:
                                                       new render in the topmost reference layer, your paint stays)
 Loop 2, 2D -> 3D (push)
   Header popover / Layer menu / tool shelf > Back to 3D  Send to Camera, Send to Compositor, Layers to Planes (Adjust Last
                                                       Operation: Near, Far, Bias, Follow Camera, Shading, Geometry Nodes or
                                                       Drivers), and their Remove forms (the pressed button). "Remove All Paintings
                                                       from Cameras" in the menu takes every painting off every camera. Solid 3D Views
                                                       switch to Color: Texture while planes exist, or the planes would show as grey
   Paint in the Image Editor and watch the 3D View     with Camera or Planes on, the stroke shows up by itself
                                                       (a fraction of a second, no button)
 Every button above is one undo step: Ctrl+Z / Ctrl+Shift+Z (the pulls and Refresh Render included).
Set BFA_SPIKE_ORA to a file path to only write the demo as OpenRaster (works headless with -b) and quit.
Set BFA_DEMO_BADGE=0 to leave the small turned layer "Badge" out.

The user's own add-ons and extensions are not part of this: the .bat starts with its own user resources folder
(BLENDER_USER_RESOURCES), so nothing of the user's config is loaded, changed or deleted.
Undo: the first undo step is "Demo scene" (the finished demo). Do not undo past it.
"""
import os
import sys
import warnings

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for sub in ("py_layers", "py_roundtrip"):
    # BFA_LAYERS_DIR: another copy of the Layers add-on folder (a git archive, while the add-on is being rewritten)
    path = os.environ.get("BFA_LAYERS_DIR", "") if sub == "py_layers" and os.environ.get("BFA_LAYERS_DIR") else os.path.join(HERE, sub)
    if path not in sys.path:
        sys.path.insert(0, path)

import bfa_paint_layers_spike as layers_addon
import bfa_paint_roundtrip_spike as roundtrip_addon
from bfa_paint_layers_spike import ops, ora, stack

for addon in (layers_addon, roundtrip_addon):
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()

W, H = 1920, 1080
S = H / 320.0  # The shapes were designed on a 480 x 320 canvas.
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)


def sky(a):
    t = (yy / H)[..., None]
    warm = np.array([0.95, 0.75, 0.55], np.float32)
    blue = np.array([0.25, 0.45, 0.85], np.float32)
    a[..., :3] = warm * (1 - t) + blue * t
    a[..., 3] = 1


def hills(a):
    a[yy < (90 + 30 * np.sin(xx / (40.0 * S))) * S] = (0.15, 0.45, 0.2, 1)


def sun(a):
    a[(xx - 1400) ** 2 + (yy - 220 * S) ** 2 < (38 * S) ** 2] = (1.0, 0.85, 0.2, 1)


def glow(a):
    d = np.sqrt((xx - 1400) ** 2 + (yy - 220 * S) ** 2)
    a[..., :3] = (1, 0.9, 0.5)
    a[..., 3] = np.clip(1 - d / (150 * S), 0, 1) * 0.9


def tree(a):
    trunk = (abs(xx - 480) < 7 * S) & (yy < 140 * S)
    crown = (xx - 480) ** 2 + (yy - 165 * S) ** 2 < (42 * S) ** 2
    a[trunk] = (0.35, 0.2, 0.1, 1)
    a[crown] = (0.05, 0.3, 0.1, 1)


def disc(a):
    r = np.sqrt((xx - W / 2) ** 2 + (yy - H / 2) ** 2)
    a[r < H * 0.45] = (0.9, 0.15, 0.1, 1)
    a[(r > H * 0.36) & (r < H * 0.4)] = (1, 1, 1, 1)
    a[(abs(xx - W / 2) < 14) & (r < H * 0.45)] = (1, 1, 1, 1)   # a stripe, so rotation and flips show


def pixels(fn):
    a = np.zeros((H, W, 4), np.float32)
    fn(a)
    return a


def build():
    """Sky is the picture itself, made layered (it becomes layer "Sky"); every other layer starts as a
    temporary image named like the layer and is copied in by the native operator."""
    flat = bpy.data.images.new("Matte_01", W, H, alpha=True)
    stack.set_pixels(flat, pixels(sky))
    bpy.ops.image.bfa_make_layered(image=flat.name)
    bpy.ops.image.bfa_layer_set(image=flat.name, index=0, name="Sky")
    for i, (name, fn, settings) in enumerate((("Sun", sun, {}), ("Glow", glow, {"blend": 1, "opacity": 0.7}),
                                              ("Hills", hills, {}), ("Trees", tree, {}))):
        tmp = bpy.data.images.new(name, W, H, alpha=True)
        stack.set_pixels(tmp, pixels(fn))
        bpy.ops.image.bfa_layer_new_from_image(image=flat.name, source=tmp.name)
        bpy.ops.image.bfa_layer_set(image=flat.name, index=i + 1, name=name, **settings)
        bpy.data.images.remove(tmp)
    # An empty layer on top to paint on (new layers start transparent and become the active layer).
    bpy.ops.image.bfa_layer_new(image=flat.name)
    bpy.ops.image.bfa_layer_set(image=flat.name, index=5, name="Paint")
    # The group "Landscape" with Hills and Trees in it (Trees stay in front of Hills): a group is made above the active
    # layer, then the layers are moved into it the way the drag and drop of the layer list does.
    bpy.ops.image.bfa_layer_set(image=flat.name, index=4, make_active=True)
    bpy.ops.image.bfa_layer_group_new(image=flat.name)                       # index 5, Paint moves to 6
    bpy.ops.image.bfa_layer_set(image=flat.name, index=5, name="Landscape")
    bpy.ops.image.bfa_layer_move_to(image=flat.name, index=3, target=5, location='INTO')    # Hills
    bpy.ops.image.bfa_layer_move_to(image=flat.name, index=3, target=5, location='INTO')    # Trees
    bpy.ops.image.bfa_layer_set(image=flat.name, index=6, make_active=True)  # Paint
    # A smaller, moved and turned layer for the Transform Layer tool to grab: "Badge" is a full canvas image of
    # a red disc with a white ring, shown at 35 % and turned. It is above Paint and not active (Paint stays the
    # layer you paint on); paint on it after Apply Transform.
    # BFA_DEMO_BADGE=0 leaves it out. The end to end tests (run_repro.sh) run with it: the numpy reference
    # of pcommon.py places scaled and turned layers.
    if os.environ.get("BFA_DEMO_BADGE", "1") != "0":
        badge = bpy.data.images.new("Badge", W, H, alpha=True)
        stack.set_pixels(badge, pixels(disc))
        bpy.ops.image.bfa_layer_new_from_image(image=flat.name, source=badge.name, name="Badge", make_active=False)
        bpy.data.images.remove(badge)
        bpy.ops.image.bfa_layer_set(image=flat.name, index=7, offset_x=-420.0, offset_y=-150.0, scale=0.35,
                                    rotation=0.35)
    bpy.ops.image.bfa_layers_refresh()
    return flat


flat = build()

ora_path = os.environ.get("BFA_SPIKE_ORA")
if ora_path:
    ora.export_ora(flat, ora_path)
    print("Wrote", ora_path)
    bpy.ops.wm.quit_blender()
elif not bpy.app.background:
    def scene():
        """A simple 3D scene with a camera at the demo's size, rendered once so Pull Render works."""
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        sc = bpy.context.scene
        sc.render.engine = 'BLENDER_EEVEE'
        sc.eevee.taa_render_samples = 16
        sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
        world = bpy.data.worlds.new("Demo World")
        world.color = (0.2, 0.2, 0.25)
        sc.world = world

        def material(name, color, strength):
            m = bpy.data.materials.new(name)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")       # BFA - prototype: use_nodes is deprecated in 5.4, the node tree is needed
                m.use_nodes = True
            nt = m.node_tree
            nt.nodes.clear()
            em = nt.nodes.new('ShaderNodeEmission')
            em.inputs[0].default_value = color
            em.inputs[1].default_value = strength
            out = nt.nodes.new('ShaderNodeOutputMaterial')
            nt.links.new(em.outputs[0], out.inputs[0])
            return m
        bpy.ops.mesh.primitive_cube_add(size=1.5, location=(-1.2, 0, 0))
        bpy.context.object.name = "Cube"
        bpy.context.object.data.materials.append(material("Bright", (1.0, 0.5, 0.2, 1.0), 5.0))
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, location=(1.3, 0, 0))
        bpy.context.object.name = "Ball"
        bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, -1.0))
        bpy.context.object.name = "Floor"
        sun = bpy.data.lights.new("Sun", 'SUN')
        sun.energy = 3.0
        so = bpy.data.objects.new("Sun", sun)
        so.rotation_euler = (0.8, 0.2, 0.5)
        sc.collection.objects.link(so)
        cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
        sc.collection.objects.link(cam)
        cam.location = (0, -7, 0.5)
        cam.rotation_euler = (1.5708, 0, 0)
        sc.camera = cam
        bpy.ops.render.render()

    def show():
        win = bpy.context.window_manager.windows[0]
        ws = next((w for n in ("Main", "Layout") for w in bpy.data.workspaces if w.name == n), None) or next(
            w for w in bpy.data.workspaces if any(a.type == 'VIEW_3D' for a in w.screens[0].areas))
        win.workspace = ws
        scene()
        v3 = max((a for a in win.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
        region = next(r for r in v3.regions if r.type == 'WINDOW')
        with bpy.context.temp_override(window=win, screen=win.screen, area=v3, region=region):
            bpy.ops.screen.area_split(direction='VERTICAL', factor=0.4)
        # The split gives two 3D Views: the wide one (60 %) becomes the Image Editor, because its sidebar and tool
        # shelf need the room; the narrow one shows the camera.
        views = sorted((a for a in win.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width)
        left, editor = views[0], views[-1]
        left.spaces.active.region_3d.view_perspective = 'CAMERA'
        left.spaces.active.shading.type = 'MATERIAL'
        editor.type = 'IMAGE_EDITOR'
        space = editor.spaces.active
        space.image = flat
        space.mode = 'PAINT'
        space.show_region_ui = True
        space.show_region_toolbar = True
        try:
            space.show_toolshelf_tabs = True
        except AttributeError:
            pass
        ops._last["flat"] = flat.name
        # The demo scene and painting were built outside undo. One undo step with everything in it, so that
        # Ctrl+Z walks back to the finished demo and no further than "Demo scene" removes nothing of it. (Undoing
        # past that step goes back to the empty startup file: Blender cannot clear its undo history from a script.)
        with bpy.context.temp_override(window=win):
            bpy.ops.ed.undo_push(message="Demo scene")
        return None

    bpy.app.timers.register(show, first_interval=0.5)
