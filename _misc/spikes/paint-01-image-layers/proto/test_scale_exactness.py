# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Round 8, point 1: is a scale of a ROTATED layer exact? Layer rotated 30 degrees, scaled with transform.resize in Local and
Global orientation, pivot = layer centre and 2D cursor, uniform / X / Y. The expected result is computed from the layer's own
axes: a uniform scale f gives scale * f and the centre moves to p + f * (c - p); a constrained scale along the layer axis u
gives scale_u * f and the centre moves to c + (f - 1) * ((c - p) . u) * u. The table is printed (lines starting TABLE) and every row is a
check. Windowed. FLOAT=0|1 as the other proto tests.   bforartists.exe --factory-startup --enable-event-simulate --python test_scale_exactness.py"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("scale_exactness")
CW, CH = 256, 192
TW, TH = 128, 96
ROT = math.radians(30.0)


def make(tag):
    flat = make_img(tag, CW, CH)
    set_pix(flat, np.zeros((CH, CW, 4), np.float32))
    base = make_img(".%s.base" % tag, CW, CH)
    top = make_img(".%s.top" % tag, TW, TH)
    b = np.ones((CH, CW, 4), np.float32) * 0.5
    set_pix(base, b)
    t = np.ones((TH, TW, 4), np.float32) * 0.8
    if FLT:
        flat.alpha_mode = base.alpha_mode = top.alpha_mode = 'PREMUL'
    set_pix(top, t)
    g = {"image": top, "name": "top", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0,
         "offset_x": 70.0, "offset_y": 50.0, "scale": 1.0, "rotation": ROT}
    flat["bfa_paint"] = {"version": 1, "active": 1, "count": 2, "layers": {
        "L000": {"image": base, "name": "base", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0}, "L001": g}}
    flat.use_fake_user = True
    op("bfa_layers_flatten", tag)
    S["space"].image = flat
    return flat


def mask_iou(tag, f, kind, p, s0):
    """BFA - round 14: Global X / Y on the rotated layer is applied to the pixels. The opaque part of the baked layer against the numpy
    parallelogram diag(g) * M0 about the pivot p (M0 = R(30 deg) * diag(sx, sy), the layer centre c0 goes to p + g (c0 - p))."""
    g = np.array([f if kind == 'X' else 1.0, f if kind == 'Y' else 1.0])
    M0 = np.array([[math.cos(ROT), -math.sin(ROT)], [math.sin(ROT), math.cos(ROT)]]) @ np.diag([s0["sx"], s0["sy"]])
    M1 = np.diag(g) @ M0
    c1 = np.array(p) + g * (np.array(s0["c"]) - np.array(p))
    lb = bpy.data.images[tag].bfa_layers.layers[1]
    # fix round 9 item 5: the baked layer is the box image of its parallelogram at its offset: put it on a canvas sized plane first
    got = place(pix(lb.image), int(round(lb.offset[0])), int(round(lb.offset[1])), CW, CH)[..., 3] > 0.5
    ys, xs = np.mgrid[0:CH, 0:CW]
    q = np.linalg.inv(M1) @ np.stack([xs.ravel() + 0.5 - c1[0], ys.ravel() + 0.5 - c1[1]], 0)
    exp = ((np.abs(q[0]) <= TW / 2) & (np.abs(q[1]) <= TH / 2)).reshape(CH, CW)
    return float((got & exp).sum()) / max(1.0, float((got | exp).sum()))


def state(tag):
    l = bpy.data.images[tag].bfa_layers.layers[1]
    sx, sy = l.scale[0], l.scale[1]
    cx, cy = l.offset[0] + TW / 2.0, l.offset[1] + TH / 2.0       # centre of the unscaled layer = offset + size / 2
    return dict(sx=sx, sy=sy, r=l.rotation, off=(l.offset[0], l.offset[1]), c=(cx, cy))


def gen():
    import bfa_paint_layers_spike as addon
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    sp = setup_editor('VIEW', ui=False)
    yield 0.5
    f = 1.5
    u = (math.cos(ROT), math.sin(ROT))       # the layer's X axis in canvas pixels
    v = (-math.sin(ROT), math.cos(ROT))
    rows = []
    for pivot in ('CENTER', 'CURSOR'):
        for orient in ('LOCAL', 'GLOBAL'):
            for kind in ('uniform', 'X', 'Y'):
                tag = "e_%s_%s_%s" % (pivot, orient, kind)
                make(tag)
                sp.pivot_point = 'BOUNDING_BOX_CENTER' if pivot == 'CENTER' else 'CURSOR'
                sp.cursor_location = (60.0 / CW, 40.0 / CH)
                bpy.context.scene.bfa_layer_orientation = orient
                undo_push(tag + " start")
                yield 0.2
                s0 = state(tag)
                # the centre of the PLACED layer is where the pivot acts; the stored offset is the top-left of the unscaled layer
                if kind == 'uniform':
                    val, axis = (f, f, f), (False, False, False)
                elif kind == 'X':
                    val, axis = (f, 1.0, 1.0), (True, False, False)
                else:
                    val, axis = (1.0, f, 1.0), (False, True, False)
                with ctx():
                    try:
                        bpy.ops.transform.resize('EXEC_DEFAULT', True, value=val, constraint_axis=axis, orient_type=orient)
                    except RuntimeError as e:
                        T.check(tag + " runs", False, str(e).strip().splitlines()[-1])
                        continue
                yield 0.3
                s1 = state(tag)
                p = (60.0, 40.0) if pivot == 'CURSOR' else s0["c"]
                cvec = (s0["c"][0] - p[0], s0["c"][1] - p[1])
                if kind == 'uniform':
                    exp_s = (s0["sx"] * f, s0["sy"] * f)
                    exp_c = (p[0] + f * cvec[0], p[1] + f * cvec[1])
                else:
                    ax = u if kind == 'X' else v
                    d = cvec[0] * ax[0] + cvec[1] * ax[1]
                    exp_s = (s0["sx"] * (f if kind == 'X' else 1.0), s0["sy"] * (f if kind == 'Y' else 1.0))
                    exp_c = (s0["c"][0] + (f - 1.0) * d * ax[0], s0["c"][1] + (f - 1.0) * d * ax[1])
                ds = max(abs(s1["sx"] - exp_s[0]), abs(s1["sy"] - exp_s[1]))
                dc = math.hypot(s1["c"][0] - exp_c[0], s1["c"][1] - exp_c[1])
                dr = abs(s1["r"] - s0["r"])
                ok = ds < 1e-3 and dc < 0.05 and dr < 1e-4
                if orient == 'GLOBAL' and kind != 'uniform':
                    # round 14: along the canvas axes a rotated layer becomes a parallelogram: applied to the pixels, plain placement
                    iou_ = mask_iou(tag, f, kind, p, s0)
                    ok = abs(s1["sx"] - 1.0) < 1e-6 and abs(s1["sy"] - 1.0) < 1e-6 and abs(s1["r"]) < 1e-6 and iou_ > 0.985
                    ds, dc, dr = 1.0 - iou_, 0.0, 0.0
                    T.log("INFO GLOBAL %s %s: applied, IoU of the baked picture with diag(g) * M %.4f" % (pivot, kind, iou_))
                rows.append((pivot, orient, kind, ds, dc, dr, ok))
                print("TABLE | pivot %-6s | %-6s | %-7s | scale err %.5f | centre err %.4f px | rotation err %.5f | %s" %
                      (pivot, orient, kind, ds, dc, dr, "EXACT" if ok else "NOT EXACT: got scale (%.4f,%.4f) want (%.4f,%.4f), centre (%.2f,%.2f) want (%.2f,%.2f)" %
                       (s1["sx"], s1["sy"], exp_s[0], exp_s[1], s1["c"][0], s1["c"][1], exp_c[0], exp_c[1])))
                T.check("%s pivot, %s, %s scale of a layer rotated 30 degrees is exact%s" % (pivot, orient, kind, " (Global X / Y: applied, 1 - IoU in the first number)" if orient == 'GLOBAL' and kind != 'uniform' else ""), ok,
                        "scale err %.5f centre err %.4f rot err %.5f" % (ds, dc, dr))
                undo(); yield 0.3


run_gen(T, gen)
