# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike, not shippable. One source of truth for depth, and the sync that keeps
# planes and the depth composite following the painting.
"""Where the numbers live

- painting (flat Image):   ``["bfa_near"]``, ``["bfa_far"]``, ``["bfa_bias"]``   (direct custom properties,
                           so ``layout.prop(flat, '["bfa_near"]')`` draws them)
- layer image:             ``["bfa_depth"]``   0 = automatic from near / far / bias, else this distance

Both ways back to 3D read them: the camera planes (planes_gn / planes_drivers) and the depth composite
(compositor Z Combine chain, below). Nothing else stores a depth.

Staying up to date without a button
- A ``depsgraph_update_post`` handler compares a small signature of every painting that is shown as
  planes or as depth composite (layer list, visibility, opacity, depth, near/far/bias, camera, size) and
  calls ``refresh`` when it changed. Edits made in the UI tag the datablock, so the handler runs.
- A change made by a Python script to a custom property does not tag anything: call ``refresh`` or
  ``image.update_tag()`` afterwards (tests do).
- Layer pixels need no sync at all: planes and compositor read the layer image directly.
"""

import math
import sys

import bpy
from bpy.app.handlers import persistent

from . import stack_min, planes_drivers, planes_gn

NEAR, FAR, BIAS = "bfa_near", "bfa_far", "bfa_bias"
LAYER_DEPTH = "bfa_depth"
INCLUDE_REF = "bfa_planes_reference"
ZC_PREFIX = "BFA Depth "          # node names of the depth composite chain

_signatures = {}


def _pkg():
    return sys.modules[__package__]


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
    img = L["image"]
    return float(img.get(LAYER_DEPTH, 0.0)) if img is not None else 0.0


def set_layer_depth(L, depth):
    # BFA - prototype: the native layer item would own a ``depth`` field; until then it is a custom property of the layer image.
    img = L["image"]
    img[LAYER_DEPTH] = float(depth)
    img.id_properties_ui(LAYER_DEPTH).update(min=0.0, soft_max=1000.0,
                                             description="Distance from the camera, 0 = automatic from Near, Far and Bias")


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
    return ng is not None and any(n.name.startswith(ZC_PREFIX) for n in ng.nodes) \
        and ng.nodes.get(ZC_PREFIX + "Out") is not None and ng.nodes[ZC_PREFIX + "Out"].get("flat") == flat.name


def signature(flat, scene):
    near, far, bias = settings(flat)
    layers = []
    for i in range(stack_min.layer_count(flat)):
        L = stack_min.layer(flat, i)
        layers.append((i, L["image"].name if L["image"] else "", int(L["visible"]), int(L["reference"]),
                       round(float(L["opacity"]), 6), round(layer_override(L), 6)))
    cam = scene.camera
    return (near, far, bias, flat.get(INCLUDE_REF, 0), cam.name if cam else "", tuple(layers),
            scene.render.resolution_x, scene.render.resolution_y)


# ---------------------------------------------------------------- the sync

def _set_opacity(layers):
    for key, L in layers:
        mat = bpy.data.materials.get("%s.Plane" % L["image"].name)
        if mat is not None and mat.node_tree is not None:
            n = mat.node_tree.nodes.get("Opacity")
            if n is not None and abs(n.outputs[0].default_value - L["opacity"]) > 1e-9:
                n.outputs[0].default_value = float(L["opacity"])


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
            _set_opacity(layers)
            touched.append("planes updated")
    if depth_comp_shown(flat, scene):
        build_depth_comp(scene, flat)
        touched.append("depth composite updated")
    _signatures[flat.name] = signature(flat, scene)
    return touched


def ensure_layer_props(flat):
    """Give every layer image its depth property (0 = automatic) so the sidebar can draw it. Layers made by
    other code (the native layer operators later) do not know about depth."""
    for i in range(stack_min.layer_count(flat)):
        img = stack_min.layer(flat, i)["image"]
        if img is not None and LAYER_DEPTH not in img.keys():
            set_layer_depth(stack_min.layer(flat, i), 0.0)


@persistent
def _depsgraph_post(scene, depsgraph=None):
    # Runs after every dependency graph update: keep it cheap (one dict compare per active painting).
    for flat in stack_min.all_stacks():
        ensure_layer_props(flat)
        try:
            active = planes_shown(flat) or depth_comp_shown(flat, scene)
        except Exception:
            continue
        if not active:
            continue
        sig = signature(flat, scene)
        if _signatures.get(flat.name) != sig:
            _signatures[flat.name] = sig
            refresh(flat, scene)


# ---------------------------------------------------------------- depth composite

def _rlayers(ng):
    return next((n for n in ng.nodes if n.bl_idname == 'CompositorNodeRLayers'), None)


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
        ng.links.new(im.outputs["Image"], pk.inputs["Image"])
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
    marker = ng.nodes.new("NodeReroute")
    marker.name = ZC_PREFIX + "Out"
    marker["flat"] = flat.name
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
    src = ng.nodes.get(out.get("src_node", ""))
    src_idx = out.get("src_out", 0)
    targets = [l.to_socket for l in out.outputs[0].links]
    for n in [n for n in ng.nodes if n.name.startswith(ZC_PREFIX)]:
        ng.nodes.remove(n)
    if src is not None:
        for t in targets:
            ng.links.new(src.outputs[src_idx], t)
