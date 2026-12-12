# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike, not shippable. One source of truth for depth, and the sync that keeps
# planes and the depth composite following the painting.
"""Where the numbers live

- painting (flat Image):   ``["bfa_near"]``, ``["bfa_far"]``, ``["bfa_bias"]``   (direct custom properties,
                           so ``layout.prop(flat, '["bfa_near"]')`` draws them)
- layer (stack key):       ``depth``   0 = automatic from near / far / bias, else this distance. A native key of
                           the layer group, set with ``image.bfa_layer_set(depth=...)`` (one undo step) and
                           drawn under Blend Mode and Opacity in the Layers panel (ui.layers_panel_rows)
- painting options:        ``Image.bfa_paint_over`` (``PaintOverOptions`` below): follow_camera, shading, visible_in_3d.
                           A registered property group so the popover draws them as real checkboxes / an enum; an
                           edit tags the painting, so the handler below applies it (planes, materials, camera
                           entries) without a button.

Both ways back to 3D read them: the camera planes (planes_gn / planes_drivers) and the depth composite
(compositor Z Combine chain, below). Nothing else stores a depth.

Staying up to date without a button
- A ``depsgraph_update_post`` handler compares a small signature of every painting that is shown as
  planes or as depth composite (layer list, visibility, opacity, depth, near/far/bias, camera, size) and
  calls ``refresh`` when it changed. Edits made in the UI tag the datablock, so the handler runs.
  Which paintings are shown that way is kept in ``_active`` (names), maintained by build / remove and rebuilt by
  ``rescan`` after a file load or an undo. The handler never looks for the plane objects: finding an object by name
  is a linear search in this Blender (0.4 ms for 10000 objects), so a scene with thousands of objects would pay
  that on every update. It cannot use ``depsgraph.updates`` to skip work either: a painting that nothing in the
  scene uses is not in the dependency graph, so a layer change tags it without it appearing in the list.
- The same pass moves a painting's camera background entry to the scene camera after a camera switch
  (``follow_camera``).
- A change made by a Python script to a custom property does not tag anything: call ``refresh`` or
  ``image.update_tag()`` afterwards (tests do).
- Layer pixels need no sync at all: planes and compositor read the layer image directly.
"""

import math
import sys

import bpy
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, EnumProperty
from bpy.types import PropertyGroup

from . import stack_min, planes_drivers, planes_gn

NEAR, FAR, BIAS = "bfa_near", "bfa_far", "bfa_bias"
INCLUDE_REF = "bfa_planes_reference"
SNAPSHOT = "bfa_planes_snapshot"     # camera frame the planes were frozen at (Follow Camera off), see freeze_*
HIDDEN_COMP = "bfa_hidden_compositor"   # what the compositor held when Show in 3D went off: "EFFECT" | "SPLICE" | "DEPTH"
ZC_PREFIX = "BFA Depth "          # node names of the depth composite chain

_signatures = {}
_active = set()        # names of the paintings shown as planes or as depth composite, see the docstring


def _pkg():
    return sys.modules[__package__]


# ---------------------------------------------------------------- painting options (property group)

def _options_changed(self, context):
    """An edit in the popover: tag the painting so the depsgraph handler applies it (a custom property written by a
    script tags nothing, see the docstring)."""
    img = self.id_data
    if img is not None:
        img.update_tag()


class PaintOverOptions(PropertyGroup):
    """Live settings of a painting that were sent back to 3D. BFA - prototype: would become Image properties
    (DNA, ``Image.paint_over``) or stay a property group of the bfa_paint_over add-on."""

    visible_in_3d: BoolProperty(
        name="Show in 3D", default=True,      # no update: only the operator bfa_paint.toggle_visible_3d changes it
        description="Master switch of everywhere the painting is shown in 3D (camera, compositor, planes). "
                    "Off hides it without losing its settings")
    follow_camera: BoolProperty(
        name="Follow Camera", default=True, update=_options_changed,
        description="Planes move with the camera. Off keeps the planes where they are in the scene when the camera "
                    "moves or another camera becomes the scene camera")
    shading: EnumProperty(
        name="Shading", default='FLAT', update=_options_changed,
        items=(('FLAT', "Flat", "Show the painting exactly as painted, scene lights do not change it"),
               ('LIT', "Lit", "Scene lights and shadows light the planes (limited relighting): the layer colour "
                              "is the surface colour")))


def options(flat):
    """The PaintOverOptions of a painting (defaults when the add-on never wrote any)."""
    return flat.bfa_paint_over


def planes_follow(flat):
    return bool(options(flat).follow_camera)


def lit(flat):
    return options(flat).shading == 'LIT'


# ---------------------------------------------------------------- settings

def settings(flat):
    return (float(flat.get(NEAR, 1.0)), float(flat.get(FAR, 10.0)), float(flat.get(BIAS, 0.0)))


def set_settings(flat, near, far, bias):
    flat[NEAR], flat[FAR], flat[BIAS] = float(near), float(far), float(bias)
    for key, mn, mx, sm, desc in ((NEAR, 0.001, 10000.0, 100.0, "Distance of the nearest layer from the camera"),
                                  (FAR, 0.001, 10000.0, 1000.0, "Distance of the farthest layer from the camera"),
                                  (BIAS, -1.0, 1.0, 1.0, "Negative bunches layers near the camera, positive at Far")):
        flat.id_properties_ui(key).update(min=mn, max=mx, soft_max=sm, description=desc)
    flat.update_tag()


def bias_curve(u, bias, near, far):
    a = abs(bias) * math.log(far / near) if far > near > 0.0 else 0.0
    if abs(a) < 1e-9:
        return u

    def e(x):
        return math.expm1(a * x) / math.expm1(a)
    return e(u) if bias < 0 else 1.0 - e(1.0 - u)


def layer_override(L):
    """Depth of one layer, 0 = automatic: the stack key ``depth`` (absent = 0)."""
    return float(L.get("depth", 0.0))


def set_layer_depth(flat, index, depth):
    """Store a depth: ``image.bfa_layer_set(depth=...)``, one undo step."""
    bpy.ops.image.bfa_layer_set(image=flat.name, index=index, depth=float(depth))


def depth_layers(flat):
    """[(key, layer)] that take part, nearest (top layer) first."""
    return _pkg().visible_layers(flat, bool(flat.get(INCLUDE_REF, 0)))


def depths(flat, layers=None):
    layers = depth_layers(flat) if layers is None else layers
    near, far, bias = settings(flat)
    n = len(layers)
    out = []
    for k, (key, L) in enumerate(layers):
        ov = layer_override(L)
        u = k / (n - 1) if n > 1 else 0.0
        out.append(ov if ov > 0.0 else near + (far - near) * bias_curve(u, bias, near, far))
    return out


def blend_ignored(flat):
    """Names of the layers that take part in planes / depth composite but have a blend mode other than
    Normal: both ways back to 3D draw every layer as a plain "over", so these look different there than
    in the Image Editor. (A flattened single plane would keep the look but loses the depth per layer.)"""
    return [L["name"] for key, L in depth_layers(flat) if int(L.get("blend", 0)) != 0]


def ordered(flat, method):
    """(layers, depths) in the order the planes are built. One Geometry Nodes object is drawn in
    material-slot order, so it needs farthest first (painter's algorithm, EEVEE does not sort the
    faces of one object). Separate drivers objects are sorted by EEVEE: nearest first, stack order."""
    layers = depth_layers(flat)
    ds = depths(flat, layers)
    if method == 'NODES':
        order = sorted(range(len(layers)), key=lambda i: (-ds[i], i))     # equal depth: lower layer first
        layers, ds = [layers[i] for i in order], [ds[i] for i in order]
    return layers, ds


# ---------------------------------------------------------------- state

def planes_shown(flat):
    return bool(_pkg().find_planes(flat.name))


def depth_comp_shown(flat, scene):
    ng = scene.compositing_node_group
    out = ng.nodes.get(ZC_PREFIX + "Out") if ng is not None else None     # the marker node, a dict lookup
    return out is not None and out.get("flat") == flat.name


def signature(flat, scene):
    near, far, bias = settings(flat)
    layers = []
    for i in range(stack_min.layer_count(flat)):
        L = stack_min.layer(flat, i)
        img = L.get("image")
        layers.append((i, img.name if img else "", int(L.get("visible", 1)), int(L.get("reference", 0)),
                       round(float(L.get("opacity", 1.0)), 6), round(layer_override(L), 6),
                       int(L.get("group", 0)), int(L.get("level", 0)),
                       # the placement of the layer: planes and the depth composite follow a move before Apply
                       round(float(L.get("offset_x", 0.0)), 4), round(float(L.get("offset_y", 0.0)), 4),
                       round(float(L.get("scale", 1.0)), 6), round(float(L.get("scale_y", L.get("scale", 1.0))), 6),
                       round(float(L.get("rotation", 0.0)), 6)))
    cam = scene.camera
    opt = options(flat)
    return (near, far, bias, flat.get(INCLUDE_REF, 0), cam.name if cam else "", tuple(layers),
            scene.render.resolution_x, scene.render.resolution_y, opt.follow_camera, opt.shading)


# ---------------------------------------------------------------- the sync

MAP_PREFIX = "BFA Place "     # node names of the placement chain in a plane material


def has_placement(L, canvas, img):
    """Does the layer need a mapping at all: moved, scaled, rotated or another size than the canvas."""
    return (L["offset_x"] != 0.0 or L["offset_y"] != 0.0 or L["scale"] != 1.0 or L["scale_y"] != 1.0
            or L["rotation"] != 0.0 or tuple(img.size) != tuple(canvas))


def set_layer_mapping(mat, L, canvas):
    """Place the layer's image on its plane through the UV mapping of the material (the plane stays where it is, so
    the depth stays). Three Mapping nodes after the UV Map node, written from FORMAT.md v1.1 / v1.4 (scale in the
    layer's own axes, then rotation, then offset, all about the layer centre; canvas pixel p, layer size L, canvas C):
        1. uv * C - (L / 2 + offset)            canvas pixels, relative to the placed centre
        2. rotate by -rotation about Z          back into the layer's axes
        3. (q / (sx, sy)) / L + 0.5             layer uv (Mapping scale is per axis, location 0.5)
    Outside the layer the texture is clipped (transparent). Identity placement removes the chain and gives back the
    original settings (Closest, Extend)."""
    nt = mat.node_tree
    tex = nt.nodes.get("Image")
    if tex is None:
        return
    img = tex.image
    names = [MAP_PREFIX + s for s in ("UV", "1", "2", "3")]
    if img is None or not has_placement(L, canvas, img):
        for n in names:
            if n in nt.nodes:
                nt.nodes.remove(nt.nodes[n])
        if tex.extension != 'EXTEND':
            tex.extension = 'EXTEND'
        if tex.interpolation != 'Closest':
            tex.interpolation = 'Closest'
        return
    lw, lh = img.size
    cw, ch = canvas
    nodes = nt.nodes
    uvn = nodes.get(names[0]) or nodes.new("ShaderNodeUVMap")
    m = [nodes.get(n) or nodes.new("ShaderNodeMapping") for n in names[1:]]
    for n, nm in zip([uvn] + m, names):
        n.name = nm
        n.label = "Layer placement"
    for n in m:
        n.vector_type = 'POINT'
    uvn.location = (-900, 0)
    for i, n in enumerate(m):
        n.location = (-700 + 200 * i, 0)
    m[0].inputs["Location"].default_value = (-(lw / 2.0 + L["offset_x"]), -(lh / 2.0 + L["offset_y"]), 0.0)
    m[0].inputs["Rotation"].default_value = (0.0, 0.0, 0.0)
    m[0].inputs["Scale"].default_value = (cw, ch, 1.0)
    m[1].inputs["Location"].default_value = (0.0, 0.0, 0.0)
    m[1].inputs["Rotation"].default_value = (0.0, 0.0, -L["rotation"])
    m[1].inputs["Scale"].default_value = (1.0, 1.0, 1.0)
    m[2].inputs["Location"].default_value = (0.5, 0.5, 0.0)
    m[2].inputs["Rotation"].default_value = (0.0, 0.0, 0.0)
    m[2].inputs["Scale"].default_value = (1.0 / (L["scale"] * lw), 1.0 / (L["scale_y"] * lh), 1.0)
    for a, b in ((uvn.outputs[0], m[0].inputs["Vector"]), (m[0].outputs[0], m[1].inputs["Vector"]),
                 (m[1].outputs[0], m[2].inputs["Vector"]), (m[2].outputs[0], tex.inputs["Vector"])):
        if not (b.is_linked and b.links[0].from_socket == a):
            nt.links.new(a, b)
    tex.extension = 'CLIP'
    aligned = (L["scale"] == 1.0 and L["scale_y"] == 1.0 and L["rotation"] == 0.0 and
               L["offset_x"] == round(L["offset_x"]) and L["offset_y"] == round(L["offset_y"]))
    tex.interpolation = 'Closest' if aligned else 'Linear'


def _set_opacity(layers, flat=None):
    """Write the layer opacity and the painting's shading (Flat 0, Lit 1) into the plane materials."""
    shade = 1.0 if (flat is not None and lit(flat)) else 0.0
    for key, L in layers:
        mat = bpy.data.materials.get("%s.Plane" % L["image"].name)
        if mat is not None and mat.node_tree is not None:
            n = mat.node_tree.nodes.get("Opacity")
            if n is not None and abs(n.outputs[0].default_value - L["opacity"]) > 1e-9:
                n.outputs[0].default_value = float(L["opacity"])
            if flat is not None:
                set_layer_mapping(mat, L, tuple(flat.size))
            n = mat.node_tree.nodes.get("Lit")
            if flat is not None and n is not None and abs(n.outputs[0].default_value - shade) > 1e-9:
                n.outputs[0].default_value = shade


# ---------------------------------------------------------------- Follow Camera off: the frozen camera frame

def take_snapshot(flat, scene):
    """Remember where the camera is and what it sees, for planes that must stay where they are. Stored on the
    painting (so it survives a save and an undo); depths stay live, only the camera is frozen."""
    cam = scene.camera
    if cam is None:
        return None
    vf = cam.data.view_frame(scene=scene)
    xs, ys = [v.x for v in vf], [v.y for v in vf]
    snap = {"matrix": [float(x) for row in cam.matrix_world for x in row],
            "frame": [(max(xs) + min(xs)) / 2.0, (max(ys) + min(ys)) / 2.0, max(xs) - min(xs), max(ys) - min(ys),
                      -vf[0].z],
            "ortho": int(cam.data.type == 'ORTHO')}
    flat[SNAPSHOT] = snap
    return snap


def snapshot(flat):
    return flat.get(SNAPSHOT)


def frozen_placement(snap, distance):
    """(centre world, rotation euler, size xy) of a plane at this distance for the frozen camera. The camera's own
    scale is ignored, like the live planes do."""
    from mathutils import Matrix, Vector
    m = Matrix([list(snap["matrix"][i * 4:i * 4 + 4]) for i in range(4)])
    loc, rot, _scale = m.decompose()
    cx, cy, w, h, z = snap["frame"]
    k = 1.0 if snap["ortho"] else distance / z
    centre = loc + rot @ Vector((cx * k, cy * k, -distance))
    return tuple(centre), tuple(rot.to_euler()), (w * k, h * k)


def apply_follow(flat, scene):
    """Make the plane object(s) match the painting's Follow Camera option: take or drop the snapshot, write the
    live-or-frozen switch and the frozen values (Geometry Nodes planes). Returns True when drivers planes must be
    rebuilt (their placement is a driver or a fixed matrix, see planes_drivers)."""
    pkg = _pkg()
    follow = planes_follow(flat)
    if follow:
        if SNAPSHOT in flat:
            del flat[SNAPSHOT]
    elif snapshot(flat) is None:
        take_snapshot(flat, scene)
    method = pkg.plane_method(flat.name)
    if method is None:
        return False
    if method == 'NODES':
        ob = planes_gn.find_object(flat.name)
        layers, ds = ordered(flat, 'NODES')
        planes_gn.set_follow(ob, follow, None if follow else snapshot(flat), ds, frozen_placement)
        return False
    if method == 'DRIVERS':
        obs = pkg.find_planes(flat.name)
        frozen = any(o.get(planes_drivers.PLANE_FROZEN, 0) for o in obs)
        # Frozen planes are fixed matrices: any change (depth, camera option) rebuilds them; live planes are
        # rebuilt only when they were frozen before.
        return (not follow) or frozen
    return False


def refresh(flat, scene=None):
    """Bring planes and depth composite in line with the painting. Returns what was touched."""
    scene = scene or bpy.context.scene
    pkg = _pkg()
    touched = []
    if planes_shown(flat):
        method = pkg.plane_method(flat.name)
        layers, ds = ordered(flat, method)
        keys = [(k, L["image"].name) for k, L in layers]
        have = pkg.plane_layer_keys(flat.name)
        if keys != have:
            pkg.build_planes(bpy.context, flat, method=method)       # layers added / removed / reordered
            touched.append("planes rebuilt")
        else:
            if method == 'NODES':
                planes_gn.set_depths(planes_gn.find_object(flat.name), ds)
            else:
                planes_drivers.set_depths(flat.name, {k: d for (k, L), d in zip(layers, ds)})
            _set_opacity(layers, flat)
            if apply_follow(flat, scene):
                pkg.build_planes(bpy.context, flat, method=method)   # drivers planes: live <-> frozen is a rebuild
                touched.append("planes rebuilt (follow camera changed)")
            else:
                touched.append("planes updated")
    if depth_comp_shown(flat, scene):
        build_depth_comp(scene, flat)
        touched.append("depth composite updated")
    _signatures[flat.name] = signature(flat, scene)
    return touched


_undoing = {"on": False}


@persistent
def _undo_pre(*args):
    _undoing["on"] = True


@persistent
def _undo_post(*args):
    """The memfile undo of a native layer operator finishes in several stages (layer step, memfile step, pixel
    restore). Rebuilding planes / materials from a depsgraph handler in the middle of that corrupted the
    undo (BLI_assert in BLI_vector.hh, then a hang), so handlers wait until the undo is over and the refresh
    runs from a timer."""
    _undoing["on"] = False
    if not bpy.app.timers.is_registered(_after_undo):
        bpy.app.timers.register(_after_undo, first_interval=0.1)


def _after_undo():
    _signatures.clear()          # whatever the undo restored: compare against the data as it is now
    try:
        note_camera(bpy.context.scene)
        rescan(bpy.context.scene)
        import importlib
        importlib.import_module(__package__).solid_views_restore()    # the last plane gone by undo: the Solid views come back
        for name in list(_active):
            refresh(bpy.data.images[name], bpy.context.scene)
    except Exception as e:      # a timer must never raise
        print("bfa_paint_roundtrip_spike: refresh after undo:", e)
    return None


# On the camera data: show_background_images as the user had it, -1 = not remembered. A registered (RNA)
# property, not a custom property: Camera > Custom Properties only lists the latter to developers, so the
# bookkeeping does not show up as something an artist could edit. See register() in __init__.py.
SHOW_BG_PREV = "bfa_paint_show_bg_prev"


def holds_painting(cam_data):
    """Does this camera still show any painting (layered image) as a background image?"""
    return any(b.image is not None and stack_min.is_stack(b.image) for b in cam_data.background_images)


def enter_camera(cam_data):
    """Switch background images on for a painting and remember the user's setting once per camera, so the last
    removal can give it back (the user's own background images were hidden or shown before, and stay so)."""
    if cam_data.bfa_paint_show_bg_prev < 0 and not holds_painting(cam_data):
        cam_data.bfa_paint_show_bg_prev = int(cam_data.show_background_images)
    cam_data.show_background_images = True


def remove_camera_entry(cam_data, flat):
    """Remove the background image entries of this painting from a camera (other backgrounds stay). When the last
    painting leaves, ``show_background_images`` goes back to what it was before the first one came."""
    for b in list(cam_data.background_images):
        if b.image == flat:
            cam_data.background_images.remove(b)
    if cam_data.bfa_paint_show_bg_prev >= 0 and not holds_painting(cam_data):
        cam_data.show_background_images = bool(cam_data.bfa_paint_show_bg_prev)
        cam_data.property_unset(SHOW_BG_PREV)


_BG_PROPS = ("source", "display_depth", "frame_method", "alpha", "show_background_image", "show_on_foreground",
             "rotation", "scale", "offset", "use_flip_x", "use_flip_y")


def _push_undo(message):
    """One undo step of the state a handler just changed. Data changed by a handler or timer without it is
    invisible to memfile undo (an unchanged datablock is not read again, the change then survives an undo of an
    earlier step and the history no longer matches the data). Not called while an undo runs: a push there would
    cut the redo history."""
    try:
        win = bpy.context.window_manager.windows[0]
    except (IndexError, AttributeError):
        return
    try:
        with bpy.context.temp_override(window=win):
            bpy.ops.ed.undo_push(message=message)
    except RuntimeError:
        pass


_seen_camera = {}      # scene name -> name of the scene camera at the last look


def note_camera(scene):
    """Remember the scene camera without following it (after an undo, redo or load: that state is shown as it was)."""
    _seen_camera[scene.name] = scene.camera.name if scene.camera else None


def follow_camera(scene):
    """Send to Camera follows the scene camera: when the scene camera has changed since the last look, a painting
    whose entry sits on another camera gets it moved to the new scene camera (settings copied), as one undo step
    of its own after the switch. Only a change seen here triggers it, never the state after an undo or redo (see
    _push_undo): an undone state is shown as it was recorded."""
    cam = scene.camera
    if cam is None:
        return
    prev = _seen_camera.get(scene.name)
    _seen_camera[scene.name] = cam.name
    if prev is None or prev == cam.name:
        return
    moved = False
    for flat in stack_min.all_stacks():
        holders = [c for c in bpy.data.cameras if any(b.image == flat for b in c.background_images)]
        if not holders or cam.data in holders:
            continue
        src = next(b for b in holders[0].background_images if b.image == flat)
        enter_camera(cam.data)
        dst = cam.data.background_images.new()
        dst.image = flat
        for k in _BG_PROPS:
            try:
                setattr(dst, k, getattr(src, k))
            except (AttributeError, TypeError):
                pass
        for old in holders:
            remove_camera_entry(old, flat)
        flat.gl_free()      # (not flat.update(): it would mark the picture out of date, see Send to Camera)
        moved = True
    if moved:
        _push_undo("Camera Background Follows Scene Camera")


def rescan(scene=None):
    """Rebuild ``_active`` from the data (a loop over all objects: after a load, an undo and at registration only)
    and write the plane object names on paintings that have planes but no name list (files made before it existed)."""
    scene = scene or bpy.context.scene
    pkg = _pkg()
    _active.clear()
    for flat in stack_min.all_stacks():
        if pkg.PLANE_OBJECTS not in flat:
            pkg._store_plane_objects(flat)          # [] when it has no planes: later calls need no scan
        if planes_shown(flat) or depth_comp_shown(flat, scene):
            _active.add(flat.name)


def activate(flat_name, on=True):
    """Tell the handler that a painting is (not) shown as planes or depth composite any more."""
    if on:
        _active.add(flat_name)
    else:
        _active.discard(flat_name)


def _check_all(scene):
    follow_camera(scene)
    for name in list(_active):
        flat = bpy.data.images.get(name)
        if flat is None or not stack_min.is_stack(flat):
            _active.discard(name)
            continue
        sig = signature(flat, scene)
        if _signatures.get(name) != sig:
            _signatures[name] = sig
            refresh(flat, scene)


def _deferred_check():
    if not _undoing["on"]:
        try:
            _check_all(bpy.context.scene)
        except Exception as e:      # a timer must never raise
            print("bfa_paint_roundtrip_spike: sync:", e)
    return None


@persistent
def _depsgraph_post(scene, depsgraph=None):
    """Runs after every dependency graph update. In a window the work is deferred to a timer: rebuilding a
    Geometry Nodes tree inside this handler, while the depsgraph of the same update still builds its relations,
    ended in an assert in the node tree cache (BLI_vector.hh) and a hang. Without a window (tests) it runs here.
    The handler cannot look at ``depsgraph.updates`` to skip work: a painting that nothing in the scene uses is
    not in the dependency graph, so a layer change tags it without it showing up in the list. What keeps it cheap
    is that the plane objects are found by the names stored on the painting (no loop over all objects)."""
    if _undoing["on"]:
        return
    if bpy.app.background:
        _check_all(scene)
    elif not bpy.app.timers.is_registered(_deferred_check):
        bpy.app.timers.register(_deferred_check, first_interval=0.0)


# ---------------------------------------------------------------- depth composite

def _rlayers(ng):
    return next((n for n in ng.nodes if n.bl_idname == 'CompositorNodeRLayers'), None)


BAKE_SETTLE = 0.6          # seconds without another change before a scaled layer is baked again (a drag does not re-bake per step)
_last_bake = {}            # baked image name -> time of its last bake
_bake_timer = set()        # flat names with a re-bake waiting


def _bake_prefix(flat):
    return ".%s.placed." % flat.name


def _bake_sig(flat, L):
    return repr((tuple(flat.size), tuple(L["image"].size), round(L["offset_x"], 4), round(L["offset_y"], 4), round(L["scale"], 6),
                 round(L["scale_y"], 6), round(L["rotation"], 6)))


def _rebake(flat_name):
    _bake_timer.discard(flat_name)
    flat = bpy.data.images.get(flat_name)
    if flat is not None and stack_min.is_stack(flat):
        scene = bpy.context.scene
        if depth_comp_shown(flat, scene):
            refresh(flat, scene)
    return None


def _baked_placement(flat, key, L):
    """Temp image (canvas size) holding the layer as the editor shows it, for placements the compositor nodes cannot
    express without shifting the scene (any scale: the Scale node changes the domain). Made with the numpy placement
    of the Layers add-on (stack.place_on_canvas, 1 to 5 s at 4K); None when that add-on is not loaded.
    Named after the layer's IMAGE (the identity of the layer, not its index). A change within BAKE_SETTLE seconds
    of the last bake keeps showing the previous bake and schedules one bake when it has settled, so a drag does not
    bake per step. Images no layer uses any more are removed by build_depth_comp / remove_depth_comp."""
    import time
    try:
        from bfa_paint_layers_spike import stack
    except ImportError:
        return None
    w, h = flat.size
    src = L["image"]
    name = _bake_prefix(flat) + src.name
    sig = _bake_sig(flat, L)
    img = bpy.data.images.get(name)
    if img is not None and img.get("bfa_sig") == sig and tuple(img.size) == (w, h):
        return img
    now = time.time()
    if img is not None and now - _last_bake.get(name, 0.0) < BAKE_SETTLE:
        if flat.name not in _bake_timer:
            _bake_timer.add(flat.name)
            bpy.app.timers.register(lambda n=flat.name: _rebake(n), first_interval=BAKE_SETTLE)
        return img
    if img is None or tuple(img.size) != (w, h) or img.is_float != src.is_float:
        if img is not None:
            bpy.data.images.remove(img)
        img = bpy.data.images.new(name, w, h, alpha=True, float_buffer=src.is_float)
        if src.is_float:
            img.alpha_mode = 'PREMUL'
    layer = next(v for v in stack.layers(flat) if v.image == src)
    px = stack.place_on_canvas(flat, layer)
    img.pixels.foreach_set(px.ravel())
    img.update()
    img.use_fake_user = False
    img["bfa_sig"] = sig
    _last_bake[name] = time.time()
    return img


def remove_baked(flat, keep=()):
    """Remove the baked placements of this painting except those named in `keep`."""
    prefix = _bake_prefix(flat)
    for im in [i for i in bpy.data.images if i.name.startswith(prefix) and i.name not in keep]:
        _last_bake.pop(im.name, None)
        bpy.data.images.remove(im)


def build_depth_comp(scene, flat):
    """Z Combine chain in front of the Group Output: scene image + its Depth pass, then each layer
    as an image with a constant depth. The nearest wins per pixel, the layer's alpha blends it."""
    pkg = _pkg()
    ng = pkg._ensure_comp_tree(scene)
    out = pkg._group_output(ng)
    old = ng.nodes.get(ZC_PREFIX + "Out")
    scene.view_layers[0].use_pass_z = True
    names = [n.name for n in ng.nodes if n.name.startswith(ZC_PREFIX)]
    # find the original source socket before removing (kept as node reference named "Src")
    src_sock = None
    if old is not None and old.get("src_node"):
        sn = ng.nodes.get(old["src_node"])
        if sn is not None:
            src_sock = sn.outputs[old.get("src_out", 0)]
    if src_sock is None:
        sock = out.inputs[0]
        src_sock = sock.links[0].from_socket if sock.is_linked else None
    rl = _rlayers(ng)
    if rl is None:
        rl = ng.nodes.new("CompositorNodeRLayers")
        rl.location = (out.location.x - 1500, out.location.y)
    if src_sock is None:
        src_sock = rl.outputs["Image"]
    src_node, src_idx = src_sock.node, list(src_sock.node.outputs).index(src_sock)
    for n in names:
        ng.nodes.remove(ng.nodes[n])
    depth_out = rl.outputs.get("Depth")
    if depth_out is None:
        return "The Render Layers node has no Depth output (enable the Z pass)"
    layers = depth_layers(flat)
    ds = depths(flat, layers)
    used_baked = set()
    order = sorted(range(len(layers)), key=lambda i: -ds[i])       # far to near, near ones win ties
    cur_img, cur_z = src_sock, depth_out
    x = out.location.x - 300 * (len(layers) + 1)
    for rank, i in enumerate(order):
        key, L = layers[i]
        im = ng.nodes.new("CompositorNodeImage")
        im.name = ZC_PREFIX + "Img %d" % rank
        im.label = L["name"]
        im.image = L["image"]
        im.location = (x, out.location.y - 300 - 200 * rank)
        val = ng.nodes.new("ShaderNodeValue")
        val.name = ZC_PREFIX + "Val %d" % rank
        val.label = "Depth %s" % L["name"]
        # equal depths: the higher layer in the stack gets a hair nearer, like the plane order
        val.outputs[0].default_value = ds[i] - 1e-5 * (len(layers) - i)
        val.location = (x, out.location.y - 440 - 200 * rank)
        zc = ng.nodes.new("CompositorNodeZcombine")
        zc.name = ZC_PREFIX + "Z %d" % rank
        zc.location = (x + 220, out.location.y - 100 * rank)
        zc.inputs["Use Alpha"].default_value = True
        # Measured (r2): with the Depth pass the node's anti-alias option adds errors on scene edges, off matches planes.
        zc.inputs["Anti-Alias"].default_value = False
        # A = the layer (nearest wins), B = what we have so far
        # Z Combine with "Use Alpha" expects straight (unassociated) colour, the layer buffers are premultiplied
        # (see stack_min), so convert first, then scale the alpha by the layer opacity.
        pk = ng.nodes.new("CompositorNodePremulKey")
        pk.name = ZC_PREFIX + "Straight %d" % rank
        pk.inputs["Type"].default_value = "To Straight"
        pk.location = (x + 60, out.location.y - 300 - 200 * rank)
        # The layer's own placement (before Apply): Scale (per axis, about the layer centre), then Transform
        # (rotation about the centre, then the move of the centre onto its place on the canvas). The same order
        # as FORMAT.md v1.4. Nodes only exist for a layer that has a placement.
        img_out = im.outputs["Image"]
        if has_placement(L, tuple(flat.size), L["image"]):
            lw, lh = L["image"].size
            cw, ch = flat.size
            baked = _baked_placement(flat, key, L) if (L["scale"] != 1.0 or L["scale_y"] != 1.0) else None
            if baked is not None:
                # Scaled layer (any scale other than 1): the compositor Scale node changes the size (domain) of its image and the Z Combine
                # takes its output size from it, which shifts the whole scene picture (measured, x1_transform_3d.py).
                # So this layer is shown as a baked canvas size picture (a temp image, rebuilt with every change).
                im.image = baked
                used_baked.add(baked.name)
            else:
                tr = ng.nodes.new("CompositorNodeTransform")
                tr.name = ZC_PREFIX + "Place %d" % rank
                tr.inputs["X"].default_value = float(L["offset_x"] + lw / 2.0 - cw / 2.0)
                tr.inputs["Y"].default_value = float(L["offset_y"] + lh / 2.0 - ch / 2.0)
                tr.inputs["Angle"].default_value = float(L["rotation"])
                tr.inputs["Scale"].default_value = 1.0
                tr.location = (x + 30, out.location.y - 380 - 200 * rank)
                ng.links.new(img_out, tr.inputs["Image"])
                img_out = tr.outputs[0]
        ng.links.new(img_out, pk.inputs["Image"])
        src_in = pk.outputs[0]
        if abs(L["opacity"] - 1.0) > 1e-6:
            sa = ng.nodes.new("CompositorNodeSetAlpha")
            sa.name = ZC_PREFIX + "Opacity %d" % rank
            sa.inputs["Type"].default_value = "Apply Mask"
            sa.inputs["Alpha"].default_value = float(L["opacity"])
            ng.links.new(src_in, sa.inputs["Image"])
            sa.location = (x + 120, out.location.y - 300 - 200 * rank)
            src_in = sa.outputs[0]
        ng.links.new(src_in, zc.inputs["A"])
        ng.links.new(val.outputs[0], zc.inputs["Depth A"])
        ng.links.new(cur_img, zc.inputs["B"])
        ng.links.new(cur_z, zc.inputs["Depth B"])
        cur_img, cur_z = zc.outputs["Result"], zc.outputs["Depth"]
        x += 300
    remove_baked(flat, keep=used_baked)
    marker = ng.nodes.new("NodeReroute")
    marker.name = ZC_PREFIX + "Out"
    marker["flat"] = flat.name
    _active.add(flat.name)
    marker["src_node"] = src_node.name
    marker["src_out"] = src_idx
    marker.location = (out.location.x - 100, out.location.y)
    ng.links.new(cur_img, marker.inputs[0])
    ng.links.new(marker.outputs[0], out.inputs[0])
    scene.render.use_compositing = True
    return None


def remove_depth_comp(scene):
    ng = scene.compositing_node_group
    if ng is None:
        return
    out = ng.nodes.get(ZC_PREFIX + "Out")
    if out is None:
        return
    flat_name = out.get("flat", "")
    src = ng.nodes.get(out.get("src_node", ""))
    src_idx = out.get("src_out", 0)
    targets = [l.to_socket for l in out.outputs[0].links]
    for n in [n for n in ng.nodes if n.name.startswith(ZC_PREFIX)]:
        ng.nodes.remove(n)
    if src is not None:
        for t in targets:
            ng.links.new(src.outputs[src_idx], t)
    if flat_name:
        gone = bpy.data.images.get(flat_name)
        if gone is not None:
            remove_baked(gone)
    if flat_name and not _pkg().find_planes(flat_name):
        _active.discard(flat_name)
