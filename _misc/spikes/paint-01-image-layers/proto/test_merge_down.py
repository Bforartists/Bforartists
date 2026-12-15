# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Merge Down uses the code of the flatten, and refuses locked layers.
 * HDR float layers (values above 1) with Add / Multiply / Screen / Difference: the picture of the stack
   before and after the merge is identical (bit for bit for float, 2/255 for bytes), and the merged layer equals an independent numpy
   blend of the two layers.
 * a locked top or bottom layer refuses.
Run:  bforartists.exe -b --factory-startup --python test_merge_down.py   (env FLOAT=0|1)
"""
import bpy, numpy as np, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcommon
from pcommon import FLT, Test, pix, set_pix, reference_flat, ref_diff, describe, _blend

T = Test("merge_down")
W, H = 48, 40


def layer_image(flat, i):
    return flat["bfa_paint"]["layers"]["L%03d" % i]["image"]


def hdr(seed, hole=0.3):
    rng = np.random.default_rng(seed)
    a = ((rng.random((H, W, 1)) > hole) * rng.choice([0.5, 1.0], (H, W, 1))).astype(np.float32)
    c = (rng.random((H, W, 3)) * (3.0 if FLT else 1.0)).astype(np.float32)
    if not FLT:
        c = np.round(c * 255) / 255
        a = np.round(a * 255) / 255
    return np.concatenate([c * a if FLT else c, a], -1).astype(np.float32)


def stale():
    return 'FINISHED' in bpy.ops.image.bfa_layers_refresh(check_only=True)


for mode, name in ((1, "Add"), (3, "Multiply"), (13, "Screen"), (18, "Difference"), (0, "Mix")):
    for k in list(bpy.data.images):
        bpy.data.images.remove(k)
    flat = bpy.data.images.new("flat", W, H, alpha=True, float_buffer=FLT)
    set_pix(flat, hdr(1, 0.0))
    bpy.ops.image.bfa_make_layered(image="flat")
    bpy.ops.image.bfa_layer_new(image="flat")
    bpy.ops.image.bfa_layer_new(image="flat")
    set_pix(layer_image(flat, 1), hdr(2))
    set_pix(layer_image(flat, 2), hdr(3))
    bpy.ops.image.bfa_layer_set(image="flat", index=2, blend=mode, opacity=0.7)
    bpy.ops.image.bfa_layer_set(image="flat", index=1, opacity=0.9)
    # flatten of the whole stack with a Mix bottom: a plain Background below, so a non-Mix merge is refused
    # when visible layers exist below. Hide Background to allow it.
    bpy.ops.image.bfa_layer_set(image="flat", index=0, visible=False)
    bpy.ops.image.bfa_layers_refresh(force=True, image="flat")
    before = pix(flat).copy()
    top, low = pix(layer_image(flat, 2)).copy(), pix(layer_image(flat, 1)).copy()
    bpy.ops.image.bfa_layer_merge_down(image="flat", index=2)
    bpy.ops.image.bfa_layers_refresh(force=True, image="flat")
    after = pix(flat)
    T.check("%s: stack has two layers after the merge" % name, describe(flat)["layers"].__len__() == 2)
    same = bool((before == after).all()) if FLT else float(np.abs(before - after).max()) <= 2 / 255
    T.check("%s: picture before and after the merge is identical%s" % (name, "" if FLT else " (bytes: within 2/255, the merged layer is rounded)"), same,
            "%d px differ, max %.7f" % (int((before != after).any(axis=2).sum()), float(np.abs(before - after).max())))
    merged = pix(layer_image(flat, 1)).astype(np.float64)
    # independent blend of the two layers (bottom 0.9 mix over nothing, top with its mode and 0.7)
    def parts(px, op):
        a = px[..., 3:4].astype(np.float64)
        cs = np.where(a > 0, px[..., :3] / np.maximum(a, 1e-30), 0) if FLT else px[..., :3].astype(np.float64)
        return cs, a * op
    cl, al = parts(low, 0.9)
    ct, at = parts(top, 0.7)
    pl = cl * al
    pt = ct * at
    if mode == 0:
        p = pt + (1 - at) * pl
    else:
        cb = np.where(al > 0, pl / np.maximum(al, 1e-30), 0)
        B = _blend(mode, cb, ct)
        p = np.where(al > 0, (1 - at) * pl + (1 - al) * pt + at * al * B, pt + (1 - at) * pl)
    a_out = at + al - at * al
    if FLT:
        ref = np.concatenate([p, a_out], -1)
        tol = 2e-5 * max(1.0, float(np.abs(ref).max()))
    else:
        rgb = np.where(a_out > 0, p / np.maximum(a_out, 1e-30), 0)
        ref = np.concatenate([np.clip(rgb, 0, 1), np.clip(a_out, 0, 1)], -1)
        tol = 1.5 / 255
    err = float(np.abs(merged - ref).max())
    T.check("%s: merged layer equals the independent blend" % name, err <= tol, "max err %.2e (tol %.1e), values up to %.2f" % (err, tol, float(merged.max())))
    # undo-free checks of the flags
    d = describe(flat)
    T.check("%s: merged layer is Mix at opacity 1" % name, d["layers"][1][5] == 0 and abs(d["layers"][1][4] - 1.0) < 1e-6)

# locked refusal
for which, label in ((2, "top"), (1, "bottom")):
    for k in list(bpy.data.images):
        bpy.data.images.remove(k)
    flat = bpy.data.images.new("flat", W, H, alpha=True, float_buffer=FLT)
    set_pix(flat, hdr(1, 0.0))
    bpy.ops.image.bfa_make_layered(image="flat")
    bpy.ops.image.bfa_layer_new(image="flat")
    bpy.ops.image.bfa_layer_new(image="flat")
    bpy.ops.image.bfa_layer_set(image="flat", index=which, locked=True)
    n0 = len(bpy.data.images)
    before = describe(flat)
    try:
        bpy.ops.image.bfa_layer_merge_down(image="flat", index=2)
        refused = False
    except RuntimeError as e:
        refused = "locked" in str(e).lower()
    T.check("merge refuses when the %s layer is locked" % label, refused)
    T.check("... and changes nothing", describe(flat) == before and len(bpy.data.images) == n0)
T.done()
