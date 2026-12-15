# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Round 14: Global scale with REAL mouse events (a skewing result is applied to the pixels when the transform ends).
 A  `S X` on a layer rotated 30 degrees with the Orientation Global: the transform is started like the S key does, X is pressed, the mouse
    is moved away from the pivot, a screenshot is taken DURING the drag (tmp_ui\\shots\\global_scale_shear.png: the live sheared preview and the
    warning text in the header), Enter confirms. The layer is applied: its picture (the opaque part of the baked layer image) is the
    parallelogram diag(f, 1) * M of the numpy reference; the live preview in the screenshot is that parallelogram (compared with the
    expected mask, clearly closer to it than to the old "stretch along the layer's own axis" rectangle); Ctrl+Z restores exactly.
 B  The cage of the Transform Layer tool with the Orientation Global: the axis aligned box around the rotated layer; a drag of its right
    side handle: a screenshot DURING the drag (tmp_ui\\shots\\global_cage_shear.png), release: the layer is applied, its picture is the
    numpy parallelogram, one visible undo step, Ctrl+Z restores exactly. The top side handle too.
    bforartists.exe --factory-startup --enable-event-simulate --python test_global_scale_mouse.py   (env FLOAT=0|1)"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("global_scale_mouse")
SHOTS = r"D:\bfa_wt\paint-spike\tmp_ui\shots"
os.makedirs(SHOTS, exist_ok=True)
CW, CH = 256, 192
TW, TH = 128, 96
ROT = math.radians(float(os.environ.get("BROT", "30")))
BORIENT = os.environ.get("BORIENT", "GLOBAL")
ONLY_B = os.environ.get("ONLY_B", "0") == "1"
ONLY_C = os.environ.get("ONLY_C", "0") == "1"
CASES = os.environ.get("CASES", "C1,C2,C3")   # which cases of part C run
PAUSE = float(os.environ.get("PAUSE", "1.0"))     # seconds the mouse rests in the middle of a cage drag (see gdrag)


def Mx(rot, sh, sx, sy):
    R = np.array([[math.cos(rot), -math.sin(rot)], [math.sin(rot), math.cos(rot)]])
    return R @ np.array([[1.0, sh], [0.0, 1.0]]) @ np.diag([sx, sy])


def corners_of(M, c):
    q = np.array([[-TW / 2, -TH / 2], [TW / 2, -TH / 2], [TW / 2, TH / 2], [-TW / 2, TH / 2]])
    return c + q @ M.T


def make(tag, **tf):
    flat = make_img(tag, CW, CH)
    set_pix(flat, np.zeros((CH, CW, 4), np.float32))
    base = make_img(".%s.base" % tag, CW, CH)
    top = make_img(".%s.top" % tag, TW, TH)
    set_pix(base, np.ones((CH, CW, 4), np.float32) * 0.15)
    if FLT:
        flat.alpha_mode = base.alpha_mode = top.alpha_mode = 'PREMUL'
    set_pix(top, np.ones((TH, TW, 4), np.float32) * 0.8)
    g = {"image": top, "name": "top", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0,
         "offset_x": 64.0, "offset_y": 48.0, "scale": 1.0, "rotation": ROT}
    g.update(tf)
    flat["bfa_paint"] = {"version": 1, "active": 1, "count": 2, "layers": {
        "L000": {"image": base, "name": "base", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0}, "L001": g}}
    flat.use_fake_user = True
    op("bfa_layers_flatten", tag)
    S["space"].image = flat
    return flat


def val(tag):
    l = bpy.data.images[tag].bfa_layers.layers[1]
    lw, lh = l.image.size
    c = np.array([l.offset[0] + lw / 2.0, l.offset[1] + lh / 2.0])
    return dict(c=c, sx=l.scale[0], sy=l.scale[1], r=l.rotation, M=Mx(l.rotation, 0.0, l.scale[0], l.scale[1]))


def baked_mask(layer):
    """Fix round 9 item 5: a baked skewed layer is an image of the box of its parallelogram placed by the offset (scale 1, rotation 0). Its
    opaque pixels on a canvas sized plane (what the old canvas sized bake held, without the crop)."""
    px = pix(layer.image)
    full = place(px, int(round(layer.offset[0])), int(round(layer.offset[1])), CW, CH)
    return full[..., 3] > 0.5


def box_bake_ok(layer, M, c, lw=TW, lh=TH):
    """True when `layer` is the bake of the parallelogram M about c: plain placement and the image is its bounding box, rounded outwards."""
    q = np.array([[-lw / 2, -lh / 2], [lw / 2, -lh / 2], [lw / 2, lh / 2], [-lw / 2, lh / 2]])
    cs = c + q @ M.T
    lo, hi = np.floor(cs.min(0) + 1e-3), np.ceil(cs.max(0) - 1e-3)
    return (layer.scale[0] == 1 and layer.scale[1] == 1 and layer.rotation == 0 and tuple(layer.image.size) == (int(hi[0] - lo[0]), int(hi[1] - lo[1]))
            and abs(layer.offset[0] - lo[0]) < 1e-3 and abs(layer.offset[1] - lo[1]) < 1e-3)


def zoom_of():
    z = S["space"].zoom
    return float(z[0]) if hasattr(z, "__len__") else float(z)


def to_window(px, py):
    z, r = zoom_of(), S["region"]
    return r.x + r.width / 2 + 0.5 + z * (px - 0.5 - CW / 2), r.y + r.height / 2 + 0.5 + z * (py - 0.5 - CH / 2)


def ev(t, val_, x, y, **kw):
    S["win"].event_simulate(type=t, value=val_, x=int(round(x)), y=int(round(y)), **kw)


def shot_area(name):
    path = os.path.join(SHOTS, name + ".png")
    with ctx():
        bpy.ops.screen.screenshot_area(filepath=path)
    im = bpy.data.images.load(path)
    p = pix(im)[..., :3].copy()
    bpy.data.images.remove(im)
    return p


def canvas_crop(shot, zoom):
    x0, y0 = to_window(0, 0)
    ix0, iy0 = int(round(x0 - 0.5 * zoom - S["area"].x)), int(round(y0 - 0.5 * zoom - S["area"].y))
    cw_, ch_ = int(round(CW * zoom)), int(round(CH * zoom))
    return shot[iy0:iy0 + ch_, ix0:ix0 + cw_]


def expected_mask(M, c, zoom):
    """Canvas pixels (at `zoom`, screenshot pixels) inside the layer placed by M about the centre c."""
    ys, xs = np.mgrid[0:int(round(CH * zoom)), 0:int(round(CW * zoom))]
    px, py = (xs + 0.5) / zoom, (ys + 0.5) / zoom
    q = np.linalg.inv(M) @ np.stack([px - c[0], py - c[1]], 0).reshape(2, -1)
    q = q.reshape(2, *px.shape)
    return (np.abs(q[0]) <= TW / 2) & (np.abs(q[1]) <= TH / 2)


def iou(a, b):
    return float((a & b).sum()) / max(1.0, float((a | b).sum()))


def ev_key(k, x, y):
    ev(k, 'PRESS', x, y)
    ev(k, 'RELEASE', x, y)


def undo_pos():
    path = os.environ["BFA_LAYERS_LOG"]
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="pos", filepath=path)
    lines = open(path).read().splitlines()
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    steps = [l for l in lines[start + 1:] if l.startswith("UNDOSTEP") and " skip=0 " in l]
    act = [i for i, l in enumerate(steps) if " active=1 " in l]
    return (act[0] if act else -1), len(steps)


def drag_threshold():
    inp = bpy.context.preferences.inputs
    sysp = bpy.context.preferences.system
    return inp.drag_threshold_mouse * sysp.ui_scale * sysp.dpi / 72.0


def steps_(a, b, n=8):
    return [(round(a[0] + (b[0] - a[0]) * i / n), round(a[1] + (b[1] - a[1]) * i / n)) for i in range(n + 1)]


def jump_first(pts, jump=16):
    x0, y0 = pts[0]
    x1, y1 = pts[1]
    d = math.hypot(x1 - x0, y1 - y0)
    if d >= jump or d == 0:
        return pts
    ux, uy = (x1 - x0) / d, (y1 - y0) / d
    j = (round(x0 + ux * jump), round(y0 + uy * jump))
    return [pts[0], j] + [p for p in pts[1:] if math.hypot(p[0] - x0, p[1] - y0) > jump + 2]


def start_index(points):
    thr = drag_threshold()
    for i, p in enumerate(points[1:], 1):
        if math.hypot(p[0] - points[0][0], p[1] - points[0][1]) > thr:
            return i
    return len(points) - 1


def gdrag(points, release=True, pause_at=None, pause=1.0):
    """pause_at: index of a point after which the mouse STAYS for `pause` seconds with the button held (round 14: a pause of 0.35 s or
    more mid drag lets the lazy refresh of the layers end its modal operator, which used to end the modal cage gizmo with it and crash
    the next event: EXCEPTION_ACCESS_VIOLATION in gizmo_cage2d_modal, null interaction_data)."""
    x, y = points[0]
    ev('MOUSEMOVE', 'NOTHING', x, y)
    yield 0.25
    ev('MOUSEMOVE', 'NOTHING', x, y)
    yield 0.1
    ev('LEFTMOUSE', 'PRESS', x, y)
    yield 0.1
    for i, (x, y) in enumerate(points[1:], 1):
        ev('MOUSEMOVE', 'NOTHING', x, y)
        if os.environ.get("TRACE") == "1":
            T.log("TRACE move to %s" % ((x, y),))
        yield 0.05
        if pause_at is not None and i == pause_at:
            yield pause
    if release:
        ev('LEFTMOUSE', 'RELEASE', x, y)
        yield 0.35


def part_a():
    sp = S["space"]
    tag = "ga"
    make(tag)
    sp.pivot_point = 'BOUNDING_BOX_CENTER'
    bpy.context.scene.bfa_layer_orientation = 'GLOBAL'
    undo_push("ga start")
    yield 0.4
    v0 = val(tag)
    z = zoom_of()
    pw = to_window(*v0["c"])
    m0 = (pw[0] + 70, pw[1] + 25)
    m1 = (pw[0] + 70 + 90, pw[1] + 25 + 30)
    ev('MOUSEMOVE', 'NOTHING', *m0)
    yield 0.3
    with ctx():
        bpy.ops.transform.resize('INVOKE_DEFAULT')       # what the S key starts, at the mouse position
    yield 0.3
    ev_key('X', *m0)
    yield 0.3
    for i in range(1, 9):
        ev('MOUSEMOVE', 'NOTHING', m0[0] + (m1[0] - m0[0]) * i / 8, m0[1] + (m1[1] - m0[1]) * i / 8)
        yield 0.08
    yield 0.4
    live = shot_area("global_scale_shear")
    ev('RET', 'PRESS', *m1)
    ev('RET', 'RELEASE', *m1)
    yield 0.5
    last = bpy.context.window_manager.operators[-1]
    fv = tuple(last.properties.value)
    f = fv[0]
    v1 = val(tag)
    Mn = np.diag([f, 1.0]) @ v0["M"]
    l1 = bpy.data.images[tag].bfa_layers.layers[1]
    opaque = baked_mask(l1)
    exp_mask_full = expected_mask(Mn, v0["c"], 1.0)
    T.log("INFO S X Global: factor value %s, after: image %s, rotation %.4f, scale (%.4f, %.4f)" % (tuple(round(x, 4) for x in fv), tuple(l1.image.size), v1["r"], v1["sx"], v1["sy"]))
    T.check("A: S X by mouse, Global, layer rotated 30 degrees (factor %.4f > 1.2): the layer is applied into the box of its parallelogram: image %s, plain placement (rotation %.4f, scale %.3f, %.3f)" % (f, tuple(l1.image.size), v1["r"], v1["sx"], v1["sy"]),
            f > 1.2 and box_bake_ok(l1, Mn, v0["c"]) and v1["r"] == 0 and v1["sx"] == 1 and v1["sy"] == 1)
    ii = iou(opaque, exp_mask_full[:opaque.shape[0], :opaque.shape[1]])
    T.check("A: the baked picture is the parallelogram diag(f, 1) * M of the numpy reference (IoU %.4f > 0.985)" % ii, ii > 0.985)
    # the preview during the drag
    crop = canvas_crop(live, z)
    mask = crop.mean(axis=2) > 0.55
    exp_par = expected_mask(np.diag([f, 1.0]) @ v0["M"], v0["c"], z)
    exp_own = expected_mask(Mx(ROT, 0.0, f, 1.0), v0["c"], z)     # the old behaviour: stretched along the layer's own X axis
    sh_ = min(mask.shape[0], exp_par.shape[0]), min(mask.shape[1], exp_par.shape[1])
    mask, exp_par, exp_own = mask[:sh_[0], :sh_[1]], exp_par[:sh_[0], :sh_[1]], exp_own[:sh_[0], :sh_[1]]
    i_par, i_own = iou(mask, exp_par), iou(mask, exp_own)
    T.check("A: the live preview in the screenshot is the parallelogram: IoU with the expected mask %.3f (> 0.95), with the old own-axis rectangle %.3f" % (i_par, i_own),
            i_par > 0.95 and i_par > i_own + 0.03)
    undo()
    yield 0.4
    vb = val(tag)
    T.check("A: Ctrl+Z restores the layer exactly (image %s, placement)" % (tuple(bpy.data.images[tag].bfa_layers.layers[1].image.size),),
            float(np.abs(vb["M"] - v0["M"]).max()) == 0.0 and tuple(bpy.data.images[tag].bfa_layers.layers[1].image.size) == (TW, TH))


def part_b():
    sp = S["space"]
    sp.show_region_toolbar = True
    tag = "gb"
    make(tag)
    bpy.context.scene.bfa_layer_orientation = BORIENT
    with ctx():
        bpy.ops.image.view_all(fit_view=True)
    with ctx():
        bpy.ops.wm.tool_set_by_id(name="builtin.layer_transform")
    undo_push("set-up of gb")
    yield 0.8
    v0 = val(tag)
    z = zoom_of()
    cs = corners_of(v0["M"], v0["c"])
    x0, x1 = float(cs[:, 0].min()), float(cs[:, 0].max())
    y0, y1 = float(cs[:, 1].min()), float(cs[:, 1].max())
    mid_r = to_window(x1, (y0 + y1) / 2)
    d_win = 70.0
    path = jump_first(steps_(mid_r, (mid_r[0] + d_win, mid_r[1]), 10))
    k = start_index(path)
    a_before, n_before = undo_pos()
    yield from gdrag(path, release=False, pause_at=len(path) // 2, pause=PAUSE)          # still holding the button: the live preview
    yield 0.4
    live = shot_area("global_cage_shear") if os.environ.get("MIDSHOT", "1") == "1" else None
    exp_g = (x1 - x0 + (path[-1][0] - path[k][0]) / z) / (x1 - x0)
    # the live preview is the parallelogram diag(g, 1) about the left side of the box
    Mn = np.diag([exp_g, 1.0]) @ v0["M"]
    cn = np.array([x0 + exp_g * (v0["c"][0] - x0), v0["c"][1]])
    if live is not None:
        crop = canvas_crop(live, z)
        mask = crop.mean(axis=2) > 0.55
        exp_par = expected_mask(Mn, cn, z)
        sh_ = min(mask.shape[0], exp_par.shape[0]), min(mask.shape[1], exp_par.shape[1])
        ii = iou(mask[:sh_[0], :sh_[1]], exp_par[:sh_[0], :sh_[1]])
        T.check("B: Global cage, right side handle held at +%.0f px: the live preview is the parallelogram diag(g, 1) * M (IoU %.3f > 0.93, g %.3f)" % (d_win, ii, exp_g), ii > 0.93)
    ev('LEFTMOUSE', 'RELEASE', *path[-1])
    yield 0.5
    v1 = val(tag)
    l1 = bpy.data.images[tag].bfa_layers.layers[1]
    opaque = baked_mask(l1)
    # the factor the drag really had: the width of the baked parallelogram over the width of the box before
    ys, xs = np.nonzero(opaque)
    g = float(xs.max() + 1 - xs.min()) / (x1 - x0)
    # fix round 9 item 7: the factor the MOUSE asked for, from the drag geometry (the grabbed edge moved by the mouse travel in canvas pixels), compared TIGHTLY:
    # within 4 percent of the CHANGE (g - 1) plus the one pixel rounding of the baked width (the bake rounds the box outwards)
    exp_g0 = (x1 - x0 + (path[-1][0] - path[0][0]) / z) / (x1 - x0)
    T.log("INFO B right handle: exp_g from the first drag point %.4f, from the press %.4f, measured %.4f, box width %.2f px" % (exp_g, exp_g0, g, x1 - x0))
    exp_mask = expected_mask(np.diag([g, 1.0]) @ v0["M"], np.array([x0 + g * (v0["c"][0] - x0), v0["c"][1]]), 1.0)
    ii = iou(opaque, exp_mask[:opaque.shape[0], :opaque.shape[1]])
    T.log("INFO cage side handle Global: baked width factor %.4f (mouse says %.4f), image %s" % (g, exp_g, tuple(l1.image.size)))
    T.check("B: after the release the layer is applied (image %s, plain placement) and its picture is the parallelogram of factor %.4f (IoU %.4f > 0.985)" % (tuple(l1.image.size), g, ii),
            v1["r"] == 0 and v1["sx"] == 1 and ii > 0.985 and tuple(l1.image.size) != (TW, TH))
    tol_b = 0.04 * abs(exp_g - 1.0) + 1.0 / (x1 - x0)
    T.check("B: the factor %.4f is the width ratio of the mouse drag %.4f within %.4f (4 percent of the change %.4f + 1 px rounding)" % (g, exp_g, tol_b, exp_g - 1.0), abs(g - exp_g) < tol_b)
    a, n = undo_pos()
    T.check("B: ONE visible user step for the drag (active step %d -> %d)" % (a_before, a), a == a_before + 1)
    undo()
    yield 0.4
    vb = val(tag)
    T.check("B: Ctrl+Z restores pixels and placement exactly (image %s)" % (tuple(bpy.data.images[tag].bfa_layers.layers[1].image.size),),
            float(np.abs(vb["M"] - v0["M"]).max()) == 0.0 and float(np.abs(vb["c"] - v0["c"]).max()) == 0.0 and tuple(bpy.data.images[tag].bfa_layers.layers[1].image.size) == (TW, TH))
    # the top side handle (Y stretch of the rotated layer) too
    mid_t = to_window((x0 + x1) / 2, y1)
    path = jump_first(steps_(mid_t, (mid_t[0], mid_t[1] + 90), 10))
    yield from gdrag(path, pause_at=len(path) // 2, pause=PAUSE)
    l2 = bpy.data.images[tag].bfa_layers.layers[1]
    opaque = baked_mask(l2)
    ys, xs = np.nonzero(opaque)
    gy = float(ys.max() + 1 - ys.min()) / (y1 - y0)
    k2 = start_index(path)
    exp_gy = (y1 - y0 + (path[-1][1] - path[k2][1]) / z) / (y1 - y0)
    exp_mask = expected_mask(np.diag([1.0, gy]) @ v0["M"], np.array([v0["c"][0], y0 + gy * (v0["c"][1] - y0)]), 1.0)
    ii = iou(opaque, exp_mask[:opaque.shape[0], :opaque.shape[1]])
    T.check("B: top side handle dragged up: applied, the picture is the parallelogram of factor %.4f (IoU %.4f > 0.985)" % (gy, ii), gy > 1.05 and tuple(l2.image.size) != (TW, TH) and ii > 0.985)
    tol_t = 0.04 * abs(exp_gy - 1.0) + 1.0 / (y1 - y0)
    T.check("B: top handle: the factor %.4f is the height ratio of the mouse drag %.4f within %.4f (4 percent of the change %.4f + 1 px rounding)" % (gy, exp_gy, tol_t, exp_gy - 1.0), abs(gy - exp_gy) < tol_t)
    undo()
    yield 0.3


def mask_of(M, c, w, h):
    """Canvas pixels (zoom 1) inside the w x h layer placed by M about the centre c."""
    ys, xs = np.mgrid[0:CH, 0:CW]
    q = np.linalg.inv(M) @ np.stack([xs.ravel() + 0.5 - c[0], ys.ravel() + 0.5 - c[1]], 0)
    return ((np.abs(q[0]) <= w / 2) & (np.abs(q[1]) <= h / 2)).reshape(CH, CW)


def cage_path(start, delta):
    return jump_first(steps_(start, (start[0] + delta[0], start[1] + delta[1]), 10))


def part_c():
    """Round 14, the crash that was open: a PAUSE of the mouse mid drag (the lazy refresh of the layers ended, and with it the modal
    gizmo). Every kind of cage drag is run with a pause of PAUSE seconds in the middle: Global corner handle, Local side handle of a
    rotated layer, Global side handle of two selected layers (one rotated, one not)."""
    for name, fn in (("C1", part_c1), ("C2", part_c2), ("C3", part_c3)):
        if name in CASES:
            yield from fn()


def part_c1():
    sp = S["space"]
    sp.show_region_toolbar = True
    # ---- C1: Global, corner handle (top right) of the rotated layer
    tag = "gc"
    make(tag)
    bpy.context.scene.bfa_layer_orientation = 'GLOBAL'
    with ctx():
        bpy.ops.image.view_all(fit_view=True)
    with ctx():
        bpy.ops.wm.tool_set_by_id(name="builtin.layer_transform")
    undo_push("set-up of gc")
    yield 0.8
    v0 = val(tag)
    z = zoom_of()
    cs = corners_of(v0["M"], v0["c"])
    x0, x1 = float(cs[:, 0].min()), float(cs[:, 0].max())
    y0, y1 = float(cs[:, 1].min()), float(cs[:, 1].max())
    start = to_window(x1, y1)
    path = cage_path(start, (60.0, 45.0))
    k = start_index(path)
    a_before, _n = undo_pos()
    yield from gdrag(path, pause_at=len(path) // 2, pause=PAUSE)
    exp_gx = 1.0 + (path[-1][0] - path[k][0]) / z / (x1 - x0)
    exp_gy = 1.0 + (path[-1][1] - path[k][1]) / z / (y1 - y0)
    l1 = bpy.data.images[tag].bfa_layers.layers[1]
    opaque = baked_mask(l1)
    ys, xs = np.nonzero(opaque)
    gx = float(xs.max() + 1 - xs.min()) / (x1 - x0)
    gy = float(ys.max() + 1 - ys.min()) / (y1 - y0)
    # the reference uses the factors of the MOUSE (independent of the measured ones; the measured ones come from the integer bounding box)
    Mn = np.diag([exp_gx, exp_gy]) @ v0["M"]
    cn = np.array([x0 + exp_gx * (v0["c"][0] - x0), y0 + exp_gy * (v0["c"][1] - y0)])
    ii = iou(opaque, mask_of(Mn, cn, TW, TH)[:opaque.shape[0], :opaque.shape[1]])
    T.check("C1: Global corner handle with a %.1f s pause in the drag (no crash): applied (image %s), factors (%.4f, %.4f) = mouse (%.4f, %.4f) within 0.03, picture is diag(mouse g) * M (IoU %.4f > 0.98)" % (
        PAUSE, tuple(l1.image.size), gx, gy, exp_gx, exp_gy, ii),
        tuple(l1.image.size) != (TW, TH) and l1.scale[0] == 1 and l1.rotation == 0 and abs(gx - exp_gx) < 0.03 and abs(gy - exp_gy) < 0.03 and ii > 0.98)
    a, _n = undo_pos()
    T.check("C1: ONE visible user step (%d -> %d)" % (a_before, a), a == a_before + 1)
    undo()
    yield 0.4
    vb = val(tag)
    T.check("C1: Ctrl+Z restores exactly", float(np.abs(vb["M"] - v0["M"]).max()) == 0.0 and tuple(bpy.data.images[tag].bfa_layers.layers[1].image.size) == (TW, TH))


def part_c2():
    sp = S["space"]
    sp.show_region_toolbar = True
    # ---- C2: Local, side handle of the rotated layer (its own right edge), pause mid drag
    tag = "gl"
    make(tag)
    bpy.context.scene.bfa_layer_orientation = 'LOCAL'
    with ctx():
        bpy.ops.image.view_all(fit_view=True)
    with ctx():
        bpy.ops.wm.tool_set_by_id(name="builtin.layer_transform")
    undo_push("set-up of gl")
    yield 0.8
    v0 = val(tag)
    z = zoom_of()
    u = np.array([math.cos(ROT), math.sin(ROT)])
    hand = v0["c"] + u * v0["sx"] * TW / 2
    start = to_window(hand[0], hand[1])
    path = cage_path(start, (u[0] * 60.0, u[1] * 60.0))
    k = start_index(path)
    a_before, _n = undo_pos()
    yield from gdrag(path, pause_at=len(path) // 2, pause=PAUSE)
    proj = ((path[-1][0] - path[k][0]) * u[0] + (path[-1][1] - path[k][1]) * u[1]) / z
    exp_sx = v0["sx"] + proj / TW
    v1 = val(tag)
    T.check("C2: Local side handle (rotated layer) with a %.1f s pause in the drag (no crash): scale X %.4f -> %.4f (expected %.4f), Y and rotation unchanged, not applied (image %s)" % (
        PAUSE, v0["sx"], v1["sx"], exp_sx, tuple(bpy.data.images[tag].bfa_layers.layers[1].image.size)),
        abs(v1["sx"] - exp_sx) < 0.03 and abs(v1["sy"] - v0["sy"]) < 1e-5 and abs(v1["r"] - v0["r"]) < 1e-5 and tuple(bpy.data.images[tag].bfa_layers.layers[1].image.size) == (TW, TH))
    a, _n = undo_pos()
    T.check("C2: ONE visible user step (%d -> %d)" % (a_before, a), a == a_before + 1)
    undo()
    yield 0.4
    T.check("C2: Ctrl+Z restores exactly", float(np.abs(val(tag)["M"] - v0["M"]).max()) == 0.0)


def part_c3():
    sp = S["space"]
    sp.show_region_toolbar = True
    # ---- C3: Global, two selected layers (A rotated 30 degrees, B unrotated), right side handle of the box around both
    tag = "gm"
    flat = make_img(tag, CW, CH)
    set_pix(flat, np.zeros((CH, CW, 4), np.float32))
    base = make_img(".gm.base", CW, CH)
    set_pix(base, np.ones((CH, CW, 4), np.float32) * 0.15)
    imgs = []
    for nm, (w_, h_), col in (("a", (80, 60), 0.8), ("b", (60, 40), 0.6)):
        im = make_img(".gm.%s" % nm, w_, h_)
        if FLT:
            im.alpha_mode = 'PREMUL'
        set_pix(im, np.ones((h_, w_, 4), np.float32) * col)
        imgs.append(im)
    if FLT:
        flat.alpha_mode = base.alpha_mode = 'PREMUL'
    LA = {"image": imgs[0], "name": "A", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0,
          "offset_x": 30.0, "offset_y": 40.0, "scale": 1.0, "rotation": ROT}
    LB = {"image": imgs[1], "name": "B", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0,
          "offset_x": 150.0, "offset_y": 110.0, "scale": 1.0, "rotation": 0.0}
    flat["bfa_paint"] = {"version": 1, "active": 2, "count": 3, "layers": {
        "L000": {"image": base, "name": "base", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0}, "L001": LA, "L002": LB}}
    flat.use_fake_user = True
    op("bfa_layers_flatten", tag)
    S["space"].image = flat
    bpy.context.scene.bfa_layer_orientation = 'GLOBAL'
    with ctx():
        bpy.ops.image.view_all(fit_view=True)
    ls = bpy.data.images[tag].bfa_layers.layers
    ls[1].select = True
    ls[2].select = True
    with ctx():
        bpy.ops.wm.tool_set_by_id(name="builtin.layer_transform")
    undo_push("set-up of gm")
    yield 0.8
    sizes = [(80, 60), (60, 40)]

    def lv(i):
        l = bpy.data.images[tag].bfa_layers.layers[i]
        lw, lh = l.image.size
        return dict(c=np.array([l.offset[0] + lw / 2.0, l.offset[1] + lh / 2.0]), M=Mx(l.rotation, 0.0, l.scale[0], l.scale[1]), sx=l.scale[0], sy=l.scale[1], size=tuple(l.image.size), off=tuple(l.offset))

    a0, b0 = lv(1), lv(2)
    pts = []
    for d, (w_, h_) in zip((a0, b0), sizes):
        q = np.array([[-w_ / 2, -h_ / 2], [w_ / 2, -h_ / 2], [w_ / 2, h_ / 2], [-w_ / 2, h_ / 2]])
        pts.append(d["c"] + q @ d["M"].T)
    pts = np.concatenate(pts)
    bx0, bx1 = float(pts[:, 0].min()), float(pts[:, 0].max())
    by0, by1 = float(pts[:, 1].min()), float(pts[:, 1].max())
    z = zoom_of()
    start = to_window(bx1, (by0 + by1) / 2)
    path = cage_path(start, (70.0, 0.0))
    k = start_index(path)
    a_before, _n = undo_pos()
    yield from gdrag(path, pause_at=len(path) // 2, pause=PAUSE)
    exp_g = 1.0 + (path[-1][0] - path[k][0]) / z / (bx1 - bx0)
    a1, b1 = lv(1), lv(2)
    opaque = baked_mask(bpy.data.images[tag].bfa_layers.layers[1])
    ys, xs = np.nonzero(opaque)
    ca = a0["c"]
    # the rotated layer: its box width grows by g
    wa0 = float((pts[:len(pts) // 2, 0]).max() - (pts[:len(pts) // 2, 0]).min())
    g = float(xs.max() + 1 - xs.min()) / wa0
    Mn = np.diag([g, 1.0]) @ a0["M"]
    cn = np.array([bx0 + g * (ca[0] - bx0), ca[1]])
    ii = iou(opaque, mask_of(Mn, cn, 80, 60)[:opaque.shape[0], :opaque.shape[1]])
    T.check("C3: Global side handle of two layers with a %.1f s pause in the drag (no crash): the rotated layer A is applied (image %s), width factor %.4f = mouse %.4f within 0.03, picture is diag(g, 1) * M (IoU %.4f > 0.985)" % (
        PAUSE, a1["size"], g, exp_g, ii), a1["size"] != (80, 60) and abs(g - exp_g) < 0.03 and ii > 0.985)
    T.check("C3: the unrotated layer B fits: values only (image %s unchanged), scale X %.4f = mouse factor %.4f within 0.03, scale Y %.4f unchanged, centre x %.2f = box left + g * (cx - left) = %.2f" % (
        b1["size"], b1["sx"], exp_g, b1["sy"], b1["c"][0], bx0 + exp_g * (b0["c"][0] - bx0)),
        b1["size"] == (60, 40) and abs(b1["sx"] - exp_g) < 0.03 and b1["sy"] == b0["sy"] and abs(b1["c"][0] - (bx0 + b1["sx"] * 1.0 * (b0["c"][0] - bx0))) < 0.5)
    a, _n = undo_pos()
    T.check("C3: ONE visible user step (%d -> %d)" % (a_before, a), a == a_before + 1)
    undo()
    yield 0.4
    a2, b2 = lv(1), lv(2)
    T.check("C3: Ctrl+Z restores both layers exactly (A image %s, B scale %.4f)" % (a2["size"], b2["sx"]),
            a2["size"] == (80, 60) and float(np.abs(a2["M"] - a0["M"]).max()) == 0.0 and float(np.abs(a2["c"] - a0["c"]).max()) == 0.0 and
            float(np.abs(b2["M"] - b0["M"]).max()) == 0.0 and float(np.abs(b2["c"] - b0["c"]).max()) == 0.0)


def gen():
    import bfa_paint_layers_spike as addon
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    sp = setup_editor('VIEW', ui=False)
    sc = bpy.context.scene
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.display_settings.display_device = 'sRGB'
    yield 0.5
    if not ONLY_B and not ONLY_C:
        yield from part_a()
    if not ONLY_C:
        yield from part_b()
    yield from part_c()


run_gen(T, gen)
