# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Round 12, C1: Scale (S, S X, S Y) of a layer rotated 30 degrees driven by REAL mouse events: the transform is started, a constraint
key is pressed (X / Y), the mouse is moved away from the pivot and Enter confirms. The result (scale, rotation, centre of the placed
layer) is compared with the exact value computed from the factor the operator ended with (`operators[-1].properties.value`), in
the layer's OWN axes for Local (the same maths as test_scale_exactness.py: uniform f: scale * f, centre p + f (c - p); constrained
along the layer axis u: scale_u * f, centre c + (f - 1) ((c - p) . u) u); for GLOBAL (round 14) the factor acts along the CANVAS axes:
uniform is as above, S X / S Y of the rotated layer is a parallelogram that is baked into the box of its bounding rectangle (fix round 9),
checked against the numpy mask. During the constrained drag a
screenshot of the Image Editor is taken (tmp_ui\\shots\\scale_constraint_line.png, Local; ..._global.png). The Image Editor draws NO
coloured constraint line (that is 3D View only); the screenshot shows the title "Scale: f along local X", a white dashed helper line from
the pivot to the mouse with a double arrow, and the layer stretched live: the long axis of the stretched layer is fitted and compared
with the layer's own axis (30 degrees, Local) or the parallelogram mask (Global).
Not covered here: the side handles of the cage (test_global_scale_mouse.py, part B and C), the Scale tool's own gizmo handles
(test_layer_transform_tools.py) and the corner handle (test_layer_gizmo.py).
    bforartists.exe --factory-startup --enable-event-simulate --python test_layer_scale_mouse.py   (env FLOAT=0|1)"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("layer_scale_mouse")
SHOTS = r"D:\bfa_wt\paint-spike\tmp_ui\shots"
os.makedirs(SHOTS, exist_ok=True)
CW, CH = 256, 192
TW, TH = 128, 96
ROT = math.radians(30.0)


def make(tag):
    flat = make_img(tag, CW, CH)
    set_pix(flat, np.zeros((CH, CW, 4), np.float32))
    base = make_img(".%s.base" % tag, CW, CH)
    top = make_img(".%s.top" % tag, TW, TH)
    set_pix(base, np.ones((CH, CW, 4), np.float32) * 0.15)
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


def state(tag):
    l = bpy.data.images[tag].bfa_layers.layers[1]
    return dict(sx=l.scale[0], sy=l.scale[1], r=l.rotation, c=(l.offset[0] + TW / 2.0, l.offset[1] + TH / 2.0))


def zoom_of():
    z = S["space"].zoom
    return float(z[0]) if hasattr(z, "__len__") else float(z)


def to_window(px, py):
    z, r = zoom_of(), S["region"]
    return r.x + r.width / 2 + 0.5 + z * (px - 0.5 - CW / 2), r.y + r.height / 2 + 0.5 + z * (py - 0.5 - CH / 2)


def ev(t, val, x, y, **kw):
    S["win"].event_simulate(type=t, value=val, x=int(round(x)), y=int(round(y)), **kw)


def shot_area(name):
    path = os.path.join(SHOTS, name + ".png")
    with ctx():
        bpy.ops.screen.screenshot_area(filepath=path)
    im = bpy.data.images.load(path)
    p = pix(im)[..., :3].copy()
    bpy.data.images.remove(im)
    return p


def strip_angle(after):
    """Angle (degrees, counter-clockwise, y up) of the long axis of the scaled layer as drawn: the bright pixels (the layer is 0.8 grey on a 0.15
    grey picture) of the screenshot, fitted with their principal axis."""
    z = zoom_of()
    x0, y0 = to_window(0, 0)
    ax, ay = S["area"].x, S["area"].y
    ix0, iy0 = int(round(x0 - 0.5 * z - ax)), int(round(y0 - 0.5 * z - ay))     # lower left corner of the canvas in the screenshot
    cw_, ch_ = int(round(CW * z)), int(round(CH * z))
    after = after[iy0 + 1:iy0 + ch_ - 1, ix0 + 1:ix0 + cw_ - 1]        # only the canvas: the dashed helper line and the title are outside or thin
    m = after.mean(axis=2) > 0.55
    ys, xs = np.nonzero(m)
    if len(xs) < 200:
        return None, int(len(xs))
    pts = np.stack([xs - xs.mean(), ys - ys.mean()], 1).astype(np.float64)
    w, v = np.linalg.eigh(pts.T @ pts / len(pts))
    d = v[:, 1]
    return math.degrees(math.atan2(d[1], d[0])) % 180.0, int(len(xs))


def gen():
    import bfa_paint_layers_spike as addon
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    sp = setup_editor('VIEW', ui=False)
    yield 0.5
    u = (math.cos(ROT), math.sin(ROT))
    v = (-math.sin(ROT), math.cos(ROT))
    win = S["win"]
    shots_done = set()
    pending_shot = None
    for orient in ('LOCAL', 'GLOBAL'):
        for kind in ('uniform', 'X', 'Y'):
            tag = "m_%s_%s" % (orient, kind)
            make(tag)
            sp.pivot_point = 'BOUNDING_BOX_CENTER'
            bpy.context.scene.bfa_layer_orientation = orient
            undo_push(tag + " start")
            yield 0.4
            s0 = state(tag)
            pw = to_window(*s0["c"])
            m0 = (pw[0] + 70, pw[1] + 25)
            m1 = (pw[0] + 70 + 90, pw[1] + 25 + 30)
            ev('MOUSEMOVE', 'NOTHING', *m0)
            yield 0.3
            before = shot_area("tmp_before")
            with ctx():
                bpy.ops.transform.resize('INVOKE_DEFAULT')       # what the S key starts, at the mouse position
            yield 0.3
            if kind != 'uniform':
                ev(kind, 'PRESS', *m0)
                ev(kind, 'RELEASE', *m0)
                yield 0.3
            for i in range(1, 9):
                ev('MOUSEMOVE', 'NOTHING', m0[0] + (m1[0] - m0[0]) * i / 8, m0[1] + (m1[1] - m0[1]) * i / 8)
                yield 0.08
            yield 0.3
            if kind == 'X' and orient not in shots_done:
                name = "scale_constraint_line" + ("" if orient == 'LOCAL' else "_global")
                pending_shot = (name, shot_area(name))
                shots_done.add(orient)
            ev('RET', 'PRESS', m1[0], m1[1])
            ev('RET', 'RELEASE', m1[0], m1[1])
            yield 0.5
            s1 = state(tag)
            last = bpy.context.window_manager.operators[-1]
            fv = tuple(last.properties.value)
            f = fv[0] if kind in ('uniform', 'X') else fv[1]
            T.log("INFO %s %s: factor value %s, state before %s after %s" % (orient, kind, tuple(round(x, 4) for x in fv), s0, s1))
            if pending_shot is not None:
                name, after = pending_shot
                pending_shot = None
                ang, n = strip_angle(after)
                if orient == 'GLOBAL':
                    # round 14: Global X: the preview is the parallelogram diag(f, 1) * M0 (the same mask as in test_global_scale_mouse.py)
                    z = zoom_of()
                    x0_, y0_ = to_window(0, 0)
                    ix0, iy0 = int(round(x0_ - 0.5 * z - S["area"].x)), int(round(y0_ - 0.5 * z - S["area"].y))
                    crop = after[iy0 + 1:iy0 + int(CH * z) - 1, ix0 + 1:ix0 + int(CW * z) - 1].mean(axis=2) > 0.55
                    M0 = np.array([[math.cos(ROT), -math.sin(ROT)], [math.sin(ROT), math.cos(ROT)]])
                    yy2, xx2 = np.mgrid[0:crop.shape[0], 0:crop.shape[1]]
                    q = np.linalg.inv(np.diag([f, 1.0]) @ M0) @ np.stack([xx2.ravel() + 1.5 - s0["c"][0], yy2.ravel() + 1.5 - s0["c"][1]], 0)
                    expm = ((np.abs(q[0]) <= TW / 2) & (np.abs(q[1]) <= TH / 2)).reshape(crop.shape)
                    iou_ = float((crop & expm).sum()) / max(1.0, float((crop | expm).sum()))
                    T.check("GLOBAL, S X (mid drag screenshot %s): the live preview is the parallelogram diag(f, 1) * M (IoU %.3f > 0.95)" % (name, iou_), iou_ > 0.95)
                    continue_check = False
                else:
                    continue_check = True
                if continue_check:
                    # expected: the same stretched rectangle (64 f x 48 half sizes along u, v) clipped to the canvas, fitted the same way
                    yy, xx = np.mgrid[0:CH, 0:CW]
                    dx, dy = xx + 0.5 - s0["c"][0], yy + 0.5 - s0["c"][1]       # the zoom is 1, canvas pixels = screenshot pixels
                    inside = (np.abs(dx * u[0] + dy * u[1]) <= TW / 2 * f) & (np.abs(dx * v[0] + dy * v[1]) <= TH / 2)
                    ey, ex = np.nonzero(inside)
                    pts = np.stack([ex - ex.mean(), ey - ey.mean()], 1).astype(np.float64)
                    w_, v_ = np.linalg.eigh(pts.T @ pts / len(pts))
                    want = math.degrees(math.atan2(v_[1, 1], v_[0, 1])) % 180.0
                    dd = None if ang is None else min(abs(ang - want), 180 - abs(ang - want))
                    # No coloured constraint axis line is drawn by the Image Editor transform (3D View only): what is drawn is the title
                    # "Scale: f along local X", the white dashed helper line from the pivot to the MOUSE with a double arrow, and the layer stretched
                    # live. The stretch lies along the layer's own axis (Local only: Global stretches along the canvas axis, handled in the branch above).
                    T.check("%s, S X (mid drag screenshot %s): the live preview is stretched along the layer's own X axis: long axis %s deg (%d bright px) = %.2f deg of the same "
                            "rectangle clipped to the canvas (own axis 30 deg)" % (orient, name, None if ang is None else round(ang, 2), n, want), dd is not None and dd < 1.5)
            p = s0["c"]
            if kind == 'uniform':
                exp_s = (s0["sx"] * f, s0["sy"] * f)
                exp_c = s0["c"]                      # pivot = the layer centre: the centre stays
            else:
                exp_s = (s0["sx"] * (f if kind == 'X' else 1.0), s0["sy"] * (f if kind == 'Y' else 1.0))
                exp_c = s0["c"]
            ds = max(abs(s1["sx"] - exp_s[0]), abs(s1["sy"] - exp_s[1]))
            dc = math.hypot(s1["c"][0] - exp_c[0], s1["c"][1] - exp_c[1])
            dr = abs(s1["r"] - s0["r"])
            if orient == 'GLOBAL' and kind != 'uniform':
                # round 14: applied to the pixels (plain placement afterwards); the picture is checked in test_global_scale_mouse.py
                # the numbers (round 14 review): the baked picture is the parallelogram diag(g) * M0 about the pivot (= the layer centre), g from the
                # factor the operator ended with, compared with the numpy mask (IoU), not only "applied"
                g_ = np.array([f if kind == 'X' else 1.0, f if kind == 'Y' else 1.0])
                M0_ = np.array([[math.cos(s0["r"]), -math.sin(s0["r"])], [math.sin(s0["r"]), math.cos(s0["r"])]]) @ np.diag([s0["sx"], s0["sy"]])
                lb_ = bpy.data.images[tag].bfa_layers.layers[1]
                # fix round 9 item 5: the baked layer is the box image at its offset: put it on a canvas sized plane first
                got_ = place(pix(lb_.image), int(round(lb_.offset[0])), int(round(lb_.offset[1])), CW, CH)[..., 3] > 0.5
                yy_, xx_ = np.mgrid[0:got_.shape[0], 0:got_.shape[1]]
                q_ = np.linalg.inv(np.diag(g_) @ M0_) @ np.stack([xx_.ravel() + 0.5 - s0["c"][0], yy_.ravel() + 0.5 - s0["c"][1]], 0)
                exp_ = ((np.abs(q_[0]) <= TW / 2) & (np.abs(q_[1]) <= TH / 2)).reshape(got_.shape)
                iou2_ = float((got_ & exp_).sum()) / max(1.0, float((got_ | exp_).sum()))
                T.check("GLOBAL, S%s by mouse: factor %.4f > 1.2, the skewing result is applied: plain placement (scale %.4f, %.4f, rotation %.5f), baked picture = diag(g) * M0 (IoU %.4f > 0.985)" % (" " + kind, f, s1["sx"], s1["sy"], s1["r"], iou2_),
                        f > 1.2 and abs(s1["sx"] - 1) < 1e-6 and abs(s1["sy"] - 1) < 1e-6 and abs(s1["r"]) < 1e-6 and iou2_ > 0.985)
                undo()
                yield 0.4
                continue
            T.check("%s, S%s by mouse: factor %.4f > 1.2, scale (%.4f, %.4f) = want (%.4f, %.4f), centre moved %.4f px (pivot is the centre), rotation kept (%.5f)" % (
                orient, "" if kind == 'uniform' else " " + kind, f, s1["sx"], s1["sy"], exp_s[0], exp_s[1], dc, dr),
                f > 1.2 and ds < 1e-3 and dc < 0.05 and dr < 1e-4, "scale err %.5f" % ds)
            undo()
            yield 0.4


run_gen(T, gen)
