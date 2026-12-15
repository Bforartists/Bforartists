# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 2, D: a layer transform (offset, non-uniform scale, rotation) shows on the planes (both methods), in the
# compositor By Depth, in the camera background / plain compositor effect (through the flat picture) and in the ORA
# export BEFORE Apply Transform is used.
#
# Method (no reference that reuses the code under test):
#  - planes / By Depth: render with the transformed layer, then Apply Transform (the native resample, another code
#    path than the material mapping / the compositor nodes), render again: the two renders must agree. A third render
#    with the transform CLEARED must differ a lot (the transform is not a no-op).
#  - flat picture (what the camera background and the compositor effect show): compared with a numpy placement written
#    here from FORMAT.md.
#  - ORA: the exported layer PNG compared with the same numpy placement.
# Run: bforartists -b --factory-startup --python x1_transform_3d.py
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "py_layers"))
import rcommon                                     # noqa: E402
from rcommon import *                              # noqa: E402,F401,F403

TF = dict(offset_x=30.0, offset_y=-14.0, scale=0.7, scale_y=1.2, rotation=0.45)


def place_ref(px, w, h, offset_x, offset_y, scale, scale_y, rotation):
    """FORMAT.md v1.1/v1.4 written out: bilinear on premultiplied float pixels, scale per axis, rotate, move."""
    lh, lw = px.shape[:2]
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float64)
    px_, py_ = xs + 0.5, ys + 0.5
    pcx, pcy = lw / 2 + offset_x, lh / 2 + offset_y
    c, s = np.cos(rotation), np.sin(rotation)
    lx = (c * (px_ - pcx) + s * (py_ - pcy)) / scale + lw / 2
    ly = (-s * (px_ - pcx) + c * (py_ - pcy)) / scale_y + lh / 2
    inside = (lx >= 0) & (ly >= 0) & (lx < lw) & (ly < lh)
    qx, qy = lx - 0.5, ly - 0.5
    x0, y0 = np.floor(qx).astype(int), np.floor(qy).astype(int)
    fx, fy = (qx - x0)[..., None], (qy - y0)[..., None]
    t = px.astype(np.float64)

    def tap(xx, yy):
        return t[np.clip(yy, 0, lh - 1), np.clip(xx, 0, lw - 1)]
    a = tap(x0, y0) + (tap(x0 + 1, y0) - tap(x0, y0)) * fx
    b = tap(x0, y0 + 1) + (tap(x0 + 1, y0 + 1) - tap(x0, y0 + 1)) * fx
    tt = a + (b - a) * fy
    return np.where(inside[..., None] & (tt[..., 3:4] > 0), tt, 0.0)


def scene_with_paint():
    reset()
    s = make_scene()
    s.render.filter_size = 0.01
    bpy.data.objects["Plane"].location.z = -2.0
    bpy.ops.render.render()
    bpy.ops.bfa_paint.paint_over_render()
    flat = [i for i in bpy.data.images if stack_min.is_stack(i)][0]
    w, h = flat.size
    patch = np.zeros((h, w, 4), np.float32)          # an asymmetric picture: a red bar, a green block, a blue corner
    patch[60:200, 80:400] = (0.0, 0.3, 0.3, 0.3)
    patch[100:230, 300:380] = (1.0, 0.0, 0.0, 1.0)
    patch[40:90, 100:160] = (0.0, 1.0, 0.0, 1.0)
    patch[200:260, 20:70] = (0.0, 0.0, 1.0, 1.0)
    tl.set_pixels(stack_min.layer(flat, 1)["image"], patch)
    tl.flatten(flat)
    spike.sync.set_settings(flat, 1.0, 10.0, 0.0)
    return s, flat, patch


def set_tf(flat, **kw):
    bpy.ops.image.bfa_layer_set(image=flat.name, index=1, **kw)
    tl.flatten(flat)


def cmp(label, a, b, tol_max, tol_mean):
    d = np.abs(a[..., :3] - b[..., :3])
    ok = d.max() <= tol_max and d.mean() <= tol_mean
    rep(label, ok, "max %.4f (tol %.4f), mean %.2e (tol %.1e)" % (d.max(), tol_max, d.mean(), tol_mean))
    return d.max()


s, flat, patch = scene_with_paint()
w, h = flat.size
L1 = stack_min.layer(flat, 1)
# the reference layer (index 0) is left out of planes / flat by default
set_tf(flat, **TF)
rep("stack carries the placement: version 3 and scale_y", flat["bfa_paint"]["version"] == 3 and
    abs(flat["bfa_paint"]["layers"]["L001"]["scale_y"] - 1.2) < 1e-6)

# ---- the flat (camera background, plain compositor effect, splice) against an independent numpy placement
ref = place_ref(patch, w, h, **TF)
fl = stack_min.get_pixels(flat)
cmp("flat picture (shown by Send to Camera and the compositor effect) = numpy placement", fl, ref, 2e-3, 1e-4)
fl_alpha = np.abs(fl[..., 3] - ref[..., 3]).max()
rep("flat alpha = numpy placement alpha", fl_alpha < 2e-3, "max %.4f" % fl_alpha)

# ---- the compositor effect (Send to Compositor, not by depth) shows the transformed layer: rendered for real, compared with
# "the flat over the scene render" (the flat is checked against the numpy placement above)
bg = render_file_array(s, "x1_bg")
bpy.ops.bfa_paint.composite_over_render(image_name=flat.name, by_depth=False)
fx = render_file_array(s, "x1_effect")
bpy.ops.bfa_paint.composite_remove()
exp = fl[..., :3] + bg[..., :3] * (1 - fl[..., 3:4])
cmp("compositor effect render with a transformed layer = flat over the scene render", fx, np.concatenate([exp, bg[..., 3:4]], -1), 2e-3, 1e-4)
# (the camera background shows the same flat; it is not rendered here: final renders do not draw camera backgrounds)

# ---- planes, both methods: transformed layer BEFORE Apply == picture after Apply; and != unplaced
results = {}
for method in ('NODES', 'DRIVERS'):
    bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=1, far=10, bias=0, method=method)
    before = render_file_array(s, "x1_%s_before" % method)
    mat = bpy.data.materials.get("%s.Plane" % stack_min.layer(flat, 1)["image"].name)
    rep("%s: plane material of the layer has the placement mapping" % method,
        mat is not None and any(n.name.startswith(spike.sync.MAP_PREFIX) for n in mat.node_tree.nodes))
    set_tf(flat, offset_x=0.0, offset_y=0.0, scale=1.0, scale_y=1.0, rotation=0.0)
    spike.sync.refresh(flat)
    unplaced = render_file_array(s, "x1_%s_unplaced" % method)
    set_tf(flat, **TF)
    spike.sync.refresh(flat)
    again = render_file_array(s, "x1_%s_again" % method)
    cmp("%s: render after setting the same transform again is unchanged (live update works)" % method, again, before, 1e-4, 1e-6)
    d_un = np.abs(before[..., :3] - unplaced[..., :3])
    rep("%s: the transform changes the render (not a no-op): max %.3f, mean %.2e" % (method, d_un.max(), d_un.mean()),
        d_un.max() > 0.3 and d_un.mean() > 5e-3)
    bpy.ops.image.bfa_layer_transform_apply(image=flat.name, index=1)
    spike.sync.refresh(flat)
    after = render_file_array(s, "x1_%s_after" % method)
    results[method] = (before, after)
    cmp("%s: planes before Apply == planes after Apply (material mapping vs native resample)" % method, before, after, 0.015, 1e-4)
    bpy.ops.bfa_paint.camera_planes_remove(image_name=flat.name)
    # restore the transformed, unapplied layer for the next method: Apply baked it, rebuild from the numpy reference
    tl.set_pixels(stack_min.layer(flat, 1)["image"], patch)
    bpy.ops.image.bfa_layer_set(image=flat.name, index=1, **TF)
    tl.flatten(flat)

# ---- compositor By Depth: (a) scaled layer -> baked image, (b) rotation + offset only -> Transform node, live
for tag, tfx in (("By Depth, scaled (non-uniform)", TF),
                 ("By Depth, rotation + offset only", dict(offset_x=30.0, offset_y=-14.0, scale=1.0, scale_y=1.0, rotation=0.45))):
    bpy.ops.image.bfa_layer_set(image=flat.name, index=1, **tfx)
    tl.flatten(flat)
    spike.sync.remove_baked(flat)
    ref = place_ref(patch, w, h, **tfx)
    bpy.ops.bfa_paint.composite_over_render(image_name=flat.name, by_depth=True)
    before = render_file_array(s, "x1_zc_before")
    nodes = [n.name for n in s.compositing_node_group.nodes]
    if tfx["scale"] != 1.0:
        rep("%s: shown as a baked canvas size image (the Scale node would shift the scene)" % tag,
            any(i.name.startswith(spike.sync._bake_prefix(flat)) for i in bpy.data.images) and not any("Place" in n for n in nodes))
    else:
        rep("%s: a Transform node places it, no baked image" % tag, any("Place" in n for n in nodes) and
            not any(i.name.startswith(spike.sync._bake_prefix(flat)) for i in bpy.data.images), str([n for n in nodes if "Depth" in n][:12]))
    bpy.ops.bfa_paint.composite_remove()
    bpy.ops.image.bfa_layer_transform_apply(image=flat.name, index=1)
    bpy.ops.bfa_paint.composite_over_render(image_name=flat.name, by_depth=True)
    after = render_file_array(s, "x1_zc_after")
    edge = np.zeros(ref.shape[:2], bool)
    for dy in range(-3, 4):
        for dx in range(-3, 4):
            edge |= np.abs(np.roll(np.roll(ref[..., :4], dy, 0), dx, 1) - ref[..., :4]).max(axis=2) > 0.02
    d = np.abs(before[..., :3] - after[..., :3]).max(axis=2)
    # The Transform node and the native Apply both resample once, but pixels on the outline of a shape can differ by a
    # coverage step (up to the brightness of the scene behind it): the strict comparison is made away from every colour
    # edge (3 px band), the outline pixels are reported.
    rep("%s: before Apply == after Apply away from edges (compositor vs native resample)" % tag, d[~edge].max() < 0.015,
        "max %.4f over %d px (tol 0.015); outline band %d px, mean diff there %.4f, whole picture mean %.5f" % (
            d[~edge].max(), int((~edge).sum()), int(edge.sum()), d[edge].mean(), d.mean()))
    bpy.ops.bfa_paint.composite_remove()
    tl.set_pixels(stack_min.layer(flat, 1)["image"], patch)
    bpy.ops.image.bfa_layer_set(image=flat.name, index=1, **TF)
    tl.flatten(flat)

ref = place_ref(patch, w, h, **TF)
# ---- the baked placements: cleaned up, and not re-baked per step of a drag
import time
from bfa_paint_layers_spike import stack as _stack
bpy.ops.image.bfa_layer_set(image=flat.name, index=1, **TF)
tl.flatten(flat)
bpy.ops.bfa_paint.composite_over_render(image_name=flat.name, by_depth=True)
calls = []
_orig = _stack.place_on_canvas
_stack.place_on_canvas = lambda *a, **k: (calls.append(time.time()), _orig(*a, **k))[1]
for k in range(5):                                           # five quick changes, like a drag
    bpy.ops.image.bfa_layer_set(image=flat.name, index=1, offset_x=30.0 + 3 * k)
    spike.sync.refresh(flat)
n_drag = len(calls)
rep("a drag (5 quick changes) bakes %d time(s), not 5" % n_drag, n_drag <= 1)
time.sleep(spike.sync.BAKE_SETTLE + 0.1)
spike.sync.refresh(flat)
Lv = dict(stack_min.leaf_views(flat))[1]
bimg = bpy.data.images.get(spike.sync._bake_prefix(flat) + Lv["image"].name)
rep("one more bake after the changes settled (%d bakes in total) and the baked image carries the LAST transform" % len(calls),
    len(calls) == n_drag + 1 and bimg is not None and bimg.get("bfa_sig") == spike.sync._bake_sig(flat, Lv))
_stack.place_on_canvas = _orig
bpy.ops.image.bfa_layer_set(image=flat.name, index=1, scale=1.0, scale_y=1.0)      # back to no scale: the baked image goes away
spike.sync.refresh(flat)
rep("scale back to 1: no baked image is left", not any(i.name.startswith(spike.sync._bake_prefix(flat)) for i in bpy.data.images))
bpy.ops.image.bfa_layer_set(image=flat.name, index=1, **TF)
tl.flatten(flat)
spike.sync.refresh(flat)
bpy.ops.bfa_paint.composite_remove()
rep("Remove from Compositor removes the baked images", not any(i.name.startswith(spike.sync._bake_prefix(flat)) for i in bpy.data.images))
# ---- ORA export bakes the placement
import bfa_paint_layers_spike as addon                                    # noqa: E402
try:
    addon.unregister()
except Exception:
    pass
addon.register()
from bfa_paint_layers_spike import ora                                    # noqa: E402
path = os.path.join(TMP, "x1_export.ora")
ora.export_ora(flat, path)
with zipfile.ZipFile(path) as z:
    names = [n for n in z.namelist() if n.startswith("data/")]
    data = z.read("data/layer1.png")
png = os.path.join(TMP, "x1_layer1.png")
open(png, "wb").write(data)
im = bpy.data.images.load(png)
im.alpha_mode = 'STRAIGHT'
got = stack_min.get_pixels(im).copy()
rep("ORA layer PNG has the canvas size", tuple(im.size) == (w, h), str(tuple(im.size)))
# PNG is straight sRGB 8 bit; the reference: place (float, linear premultiplied) -> straight -> sRGB
a = ref[..., 3:4]
straight = np.where(a > 0, ref[..., :3] / np.maximum(a, 1e-30), 0)
exp = np.concatenate([srgb_encode(straight), a], -1)
mask = (exp[..., 3] > 0.02) | (got[..., 3] > 0.02)
d = np.abs(got[..., :3] - exp[..., :3])[mask]
rep("ORA layer PNG = numpy placement (colours where alpha > 0.02; 8-bit PNG)", d.max() < 0.03 if d.size else False,
    "max %.4f over %d px" % (d.max() if d.size else -1, int(mask.sum())))
da = np.abs(got[..., 3] - exp[..., 3]).max()
rep("ORA layer PNG alpha = numpy placement alpha", da < 0.02, "max %.4f" % da)
rep("ORA export did not change the scene data (transform still stored)", abs(stack_min.layer(flat, 1).get("offset_x", 0) - 30.0) < 1e-6)
print("DONE")
