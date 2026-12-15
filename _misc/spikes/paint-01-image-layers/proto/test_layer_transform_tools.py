# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Round 2, B: Move / Rotate / Scale / Transform tools of the Image Editor on the active layer of a layered image
(the real transform system, transform_convert_bfa_image_layer.cc), driven with REAL events in a real window.

What is checked, every item with the numbers it was measured with (see the RESULT lines):
  - the four tools are in the tool list of View mode; the key W / E / R switches the tool (event_simulate key press);
  - Move tool, drag on the red X arrow of the 2D gizmo: only X changes by the mouse travel (canvas px); a tweak drag in an empty
    place moves both; Rotate tool, drag on the ring: rotation follows the angle of the mouse about the layer centre (sign too);
    Scale tool, drag on the red X scale box: with an unrotated layer only the X scale changes by the mouse ratio;
    a rotated layer follows the formula of the two control vectors (documented approximation);
  - typed values through the real modal keys (X, digits, Enter): X 20 px, rotate 30 degrees, scale X 2;
  - Esc during a drag and a right click: values back, no undo step; one drag = one user undo step, Ctrl+Z restores exactly;
    the same in Edit Mode of a mesh (UVs unchanged);
  - pivot = 2D cursor (Image Editor pivot setting): the layer centre turns about the cursor; Alt+RMB places the cursor in View mode;
  - refusals: hidden, locked, group row, plain image: transform cancelled, nothing changed, UVs unchanged;
    layer operators refuse during a running transform.
Screenshots (looked at by the author): D:\\bfa_wt\\paint-spike\\tmp_xform2\\shots\\tools_*.png.
env FLOAT=0|1. Run windowed:  bforartists.exe --factory-startup --enable-event-simulate --python <this>.py
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("layer_transform_tools")
SHOTS = r"D:\bfa_wt\paint-spike\tmp_xform2\shots"
os.makedirs(SHOTS, exist_ok=True)
CW, CH = 256, 192
LW, LH = 128, 96
START = dict(offset_x=30.0, offset_y=20.0, scale=0.8, scale_y=0.5, rotation=0.35)


def build(tag="x_flat"):
    flat = make_img(tag, CW, CH)
    set_pix(flat, np.zeros((CH, CW, 4), np.float32))
    base = make_img(".%s.base" % tag, CW, CH)
    top = make_img(".%s.top" % tag, LW, LH)
    yy, xx = np.mgrid[0:CH, 0:CW]
    b = np.zeros((CH, CW, 4), np.float32)
    b[..., 0] = 0.05 + 0.1 * xx / CW
    b[..., 1] = 0.08 + 0.05 * yy / CH
    b[..., 2] = 0.12
    b[..., 3] = 1
    t = np.zeros((LH, LW, 4), np.float32)
    t[...] = (0.15, 0.25, 0.75, 1)       # blue: the red / green gizmo arrows stand out
    t[-18:, :18] = (1, 1, 1, 1)
    set_pix(base, b)
    set_pix(top, t)
    if FLT:
        flat.alpha_mode = base.alpha_mode = top.alpha_mode = 'PREMUL'
    flat["bfa_paint"] = {"version": 1, "active": 1, "count": 2, "layers": {
        "L000": {"image": base, "name": "base", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0},
        "L001": dict({"image": top, "name": "Badge", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0},
                     **START)}}
    flat.use_fake_user = True
    op("bfa_layers_flatten", tag)
    return flat


def undo_visible():
    """Number of user visible (not skipped) steps up to and including the active one."""
    path = os.environ["BFA_LAYERS_LOG"]
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="vis", filepath=path)
    lines = open(path).read().splitlines()
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    steps = [l for l in lines[start + 1:] if l.startswith("UNDOSTEP")]
    act = [i for i, l in enumerate(steps) if " active=1 " in l]
    return sum(1 for l in steps[:(act[0] + 1 if act else 0)] if " skip=0 " in l)


def undo_pos():
    path = os.environ["BFA_LAYERS_LOG"]
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="pos", filepath=path)
    lines = open(path).read().splitlines()
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    steps = [l for l in lines[start + 1:] if l.startswith("UNDOSTEP")]
    act = [i for i, l in enumerate(steps) if " active=1 " in l]
    return (act[0] if act else -1), len(steps)


def undo_names():
    path = os.environ["BFA_LAYERS_LOG"]
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="names", filepath=path)
    lines = open(path).read().splitlines()
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    return [l[:110] for l in lines[start + 1:] if l.startswith("UNDOSTEP")]


def lay():
    return S["space"].image.bfa_layers.layers[1]


def vals():
    l = lay()
    return dict(ox=l.offset[0], oy=l.offset[1], sx=l.scale[0], sy=l.scale[1], r=l.rotation)


def setl(**kw):
    """Set layer properties and push an undo step (a script property write is not an undo step: a later Ctrl+Z would go back past it)."""
    for k, v in kw.items():
        setattr(lay(), k, v)
    undo_push("set " + ",".join(kw))


def same(a, b, tol=1e-5):
    return all(abs(a[k] - b[k]) <= tol for k in a)


def zoom_of():
    z = S["space"].zoom
    return float(z[0]) if hasattr(z, "__len__") else float(z)


def to_window(px, py):
    z, r = zoom_of(), S["region"]
    return (r.x + r.width / 2 + 0.5 + z * (px - 0.5 - CW / 2), r.y + r.height / 2 + 0.5 + z * (py - 0.5 - CH / 2))


def centre(v=None):
    v = v or vals()
    return LW / 2 + v["ox"], LH / 2 + v["oy"]


def baked_iou(v0, g, pivot):
    """BFA - round 14 (review), fix round 9 item 5: Global scale of a rotated layer is APPLIED to the pixels, into an image the size of the
    bounding box of the parallelogram diag(g) * M0 (M0 = R(r) diag(sx, sy) of the values before, about `pivot`: the layer centre c0 goes to
    pivot + g (c0 - pivot)), rounded outwards to whole pixels, placed by the offset (nothing is cut by the canvas any more).
    Returns (IoU of the opaque part with the numpy parallelogram, image size, box_ok: the size and the offset ARE that box)."""
    M0 = np.array([[math.cos(v0["r"]), -math.sin(v0["r"])], [math.sin(v0["r"]), math.cos(v0["r"])]]) @ np.diag([v0["sx"], v0["sy"]])
    c0 = np.array(centre(v0))
    p = np.array(pivot)
    gg = np.array(g, dtype=np.float64)
    c1 = p + gg * (c0 - p)
    L = np.diag(gg) @ M0
    corners = (L @ (np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]], dtype=np.float64) * [LW / 2, LH / 2]).T).T + c1
    lo = np.floor(corners.min(0) + 1e-3)
    hi = np.ceil(corners.max(0) - 1e-3)
    l = lay()
    img = l.image
    got = pix(img)[..., 3] > 0.5
    ys, xs = np.mgrid[0:got.shape[0], 0:got.shape[1]]
    q = np.linalg.inv(L) @ np.stack([xs.ravel() + l.offset[0] + 0.5 - c1[0], ys.ravel() + l.offset[1] + 0.5 - c1[1]], 0)
    exp = ((np.abs(q[0]) <= LW / 2) & (np.abs(q[1]) <= LH / 2)).reshape(got.shape)
    box_ok = tuple(img.size) == (int(hi[0] - lo[0]), int(hi[1] - lo[1])) and abs(l.offset[0] - lo[0]) < 1e-3 and abs(l.offset[1] - lo[1]) < 1e-3
    return float((got & exp).sum()) / max(1.0, float((got | exp).sum())), tuple(img.size), box_ok


def last_resize_value():
    for o in reversed(list(bpy.context.window_manager.operators)):
        if o.bl_idname == "TRANSFORM_OT_resize":
            return tuple(o.properties.value)
    return None


def ev(t, val, x, y, **kw):
    S["win"].event_simulate(type=t, value=val, x=int(round(x)), y=int(round(y)), **kw)


def drag(points, release=True, **mod):
    x, y = points[0]
    ev('MOUSEMOVE', 'NOTHING', x, y, **mod)
    yield 0.25
    ev('MOUSEMOVE', 'NOTHING', x, y, **mod)
    yield 0.1
    ev('LEFTMOUSE', 'PRESS', x, y, **mod)
    yield 0.1
    for (x, y) in points[1:]:
        ev('MOUSEMOVE', 'NOTHING', x, y, **mod)
        yield 0.05
    if release:
        ev('LEFTMOUSE', 'RELEASE', x, y, **mod)
        yield 0.35


def steps(a, b, n=8):
    return [(round(a[0] + (b[0] - a[0]) * i / n), round(a[1] + (b[1] - a[1]) * i / n)) for i in range(n + 1)]


def start_index(points):
    inp, sysp = bpy.context.preferences.inputs, bpy.context.preferences.system
    thr = inp.drag_threshold_mouse * sysp.ui_scale * sysp.dpi / 72.0
    for i, p in enumerate(points[1:], 1):
        if math.hypot(p[0] - points[0][0], p[1] - points[0][1]) > thr:
            return i
    return len(points) - 1


def jump_first(pts, jump=16):
    x0, y0 = pts[0]
    x1, y1 = pts[1]
    d = math.hypot(x1 - x0, y1 - y0)
    if d >= jump or d == 0:
        return pts
    ux, uy = (x1 - x0) / d, (y1 - y0) / d
    return [pts[0], (round(x0 + ux * jump), round(y0 + uy * jump))] + [p for p in pts[1:] if math.hypot(p[0] - x0, p[1] - y0) > jump + 2]


def shot(name):
    path = os.path.join(SHOTS, name + ".png")
    with ctx():
        bpy.ops.screen.screenshot_area(filepath=path)
    im = bpy.data.images.load(path)
    p = pix(im)[..., :3].copy()
    bpy.data.images.remove(im)
    return p


def set_tool(idname):
    with ctx():
        bpy.ops.wm.tool_set_by_id(name=idname)
    S["area"].tag_redraw()


def region_rect():
    a, r = S["area"], S["region"]
    return r.y - a.y, r.y - a.y + r.height, r.x - a.x, r.x - a.x + r.width


def window_only(m):
    y0, y1, x0, x1 = region_rect()
    out = np.zeros_like(m)
    out[y0:y1, x0:x1] = m[y0:y1, x0:x1]
    a = S["area"]
    for r in a.regions:
        if r.type == 'WINDOW' or r.width <= 1 or r.height <= 1:
            continue
        out[max(r.y - a.y, 0):r.y - a.y + r.height, max(r.x - a.x, 0):r.x - a.x + r.width] = False
    return out


def gizmo_pixels(label, tool):
    """Pixels the 2D gizmo of `tool` adds to the editor: difference of a shot with the Sample tool and one with `tool`. Returns
    (diff colour image of the tool shot, mask) in WINDOW region screenshot coordinates (row 0 = top)."""
    set_tool("builtin.sample")
    yield 0.45
    a = shot("tools_%s_a_sample" % label)
    set_tool(tool)
    yield 1.2
    b = shot("tools_%s_b_%s" % (label, tool.split(".")[-1]))
    m = window_only(np.abs(a - b).max(axis=2) > 0.12)
    return b, m


def to_screenshot_rc(wx, wy):
    a = S["area"]
    return (a.y + a.height - 1) - wy, wx - a.x     # (row, col) of a window pixel (screenshot row 0 is the top)


def from_screenshot_rc(row, col):
    """Screenshot pixel -> window pixel with the mapping calibrated by #calibrate (the area rectangle alone does not give it)."""
    m = S["map"]
    return col + m[0], row + m[1]      # screenshot rows are counted from the BOTTOM (Image.pixels order), like window y


def calibrate():
    """The Rotate tool's ring is centred on the layer centre: its centroid in the screenshot and the layer centre in window coordinates
    (the same formula the editor draws with) give the mapping screenshot -> window."""
    set_tool("builtin.sample")
    yield 0.45
    a = shot("tools_calib_a")
    set_tool("builtin.rotate")
    yield 1.2
    T.log("INFO calibrate: active tool %s" % getattr(bpy.context.workspace.tools.from_space_image_mode('VIEW'), "idname", None))
    b = shot("tools_calib_b")
    m = window_only(np.abs(a - b).max(axis=2) > 0.12)
    rows, cols = np.nonzero(m)
    c0 = to_window(*centre())
    # the median, not the mean: a few other changed pixels (a header, a highlighted tool) must not pull the ring's centre
    S["map"] = (c0[0] - float(np.median(cols)), c0[1] - float(np.median(rows)))
    T.log("INFO calibration: ring of %d pixels, median row/col %.1f/%.1f, pivot window %s, region %s zoom %.3f, mapping %s" % (
        len(rows), float(np.median(rows)), float(np.median(cols)), tuple(round(v, 1) for v in c0), (S["region"].x, S["region"].y, S["region"].width, S["region"].height), zoom_of(),
        tuple(round(v, 2) for v in S["map"])))
    if os.environ.get("STOP_AFTER_CALIBRATE"):
        raise SystemExit


def colour_cluster(b, m, kind):
    """Window pixels of gizmo pixels that are mostly red (kind 'r') or green ('g')."""
    r, g, bl = b[..., 0], b[..., 1], b[..., 2]
    sel = m & ((r > 0.55) & (r > g + 0.25) & (r > bl + 0.2) if kind == 'r' else (g > 0.5) & (g > r + 0.2) & (g > bl + 0.1))
    rows, cols = np.nonzero(sel)
    return [from_screenshot_rc(a_, c_) for a_, c_ in zip(rows, cols)]


def keys(seq):
    """Real key events for the modal keymap: ('X',..) names of event types."""
    for k in seq:
        S["win"].event_simulate(type=k, value='PRESS', x=int(S["mx"]), y=int(S["my"]))
        yield 0.12


def begin_modal(opname, **kw):
    """Invoke the transform operator like the tool / key does, then park the mouse in the region (a modal transform with typed values)."""
    cx, cy = centre()
    wx, wy = to_window(cx, cy)
    S["mx"], S["my"] = wx + 30, wy + 10
    ev('MOUSEMOVE', 'NOTHING', S["mx"], S["my"])
    with ctx():
        r = getattr(bpy.ops.transform, opname)('INVOKE_DEFAULT', **kw)
    return r


def typed(opname, seq):
    r = begin_modal(opname)
    yield 0.3
    for k in seq:
        uni = {'ZERO': '0', 'ONE': '1', 'TWO': '2', 'THREE': '3', 'FOUR': '4', 'FIVE': '5', 'SIX': '6', 'SEVEN': '7', 'EIGHT': '8',
               'NINE': '9', 'PERIOD': '.', 'X': 'x', 'Y': 'y'}.get(k, "")
        S["win"].event_simulate(type=k, value='PRESS', unicode=uni, x=int(S["mx"]), y=int(S["my"]))
        yield 0.15
    yield 0.3
    return r


def push_baseline():
    """Active-index step count of ONE layer operator (bfa_layer_set pushes a layer step and a memfile step)."""
    n0 = undo_pos()
    op("bfa_layer_set", _flat="x_flat", index=1, name="Badge")
    n1 = undo_pos()
    undo()
    return n1[0] - n0[0]


def gen():
    import bfa_paint_layers_spike as addon
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    sp = setup_editor('VIEW', ui=False)
    sp.cursor_location = (-5000.0, -5000.0)
    sp.show_region_toolbar = True
    sc = bpy.context.scene
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.display_settings.display_device = 'sRGB'
    flat = build()
    sp.image = flat
    with ctx():
        bpy.ops.image.view_all(fit_view=True)
    undo_push("x start")
    yield 0.6
    one = push_baseline()
    T.log("INFO one layer operator = %d active undo steps (layer step + memfile step)" % one)

    # ---- the tools exist in View and Paint mode, W / E / R switch them
    for key, want in (('W', "builtin.move"), ('E', "builtin.rotate"), ('R', "builtin.scale")):
        S["win"].event_simulate(type=key, value='PRESS', x=int(S["region"].x + 60), y=int(S["region"].y + 60))
        yield 0.3
        t = bpy.context.workspace.tools.from_space_image_mode('VIEW')
        T.check("key %s makes %s the active tool of View mode" % (key, want), t is not None and t.idname == want, getattr(t, "idname", None))
    set_tool("builtin.layer_transform")
    yield 0.3
    t = bpy.context.workspace.tools.from_space_image_mode('VIEW')
    T.check("tool Transform (the one cage) exists in View mode", t is not None and t.idname == "builtin.layer_transform", getattr(t, "idname", None))

    yield from calibrate()
    # the legacy checks below assume the canvas axes: Global (the default for a layer is Local, tested in its own section)
    bpy.data.images["x_flat"].bfa_layers.orientation = 'GLOBAL'
    undo_push("orientation global")
    yield 0.2
    # ---- Move tool: arrow drag
    flat_v0 = vals()
    b, m = yield from gizmo_pixels("move", "builtin.move")
    red = colour_cluster(b, m, 'r')
    grn = colour_cluster(b, m, 'g')
    T.check("Move tool draws a red and a green arrow (%d red, %d green gizmo pixels)" % (len(red), len(grn)), len(red) > 30 and len(grn) > 30)
    if len(red) > 30:
        sx_ = sorted(red)[len(red) // 2][0]
        pts = [p for p in red]
        cxm = sum(p[0] for p in pts) / len(pts)
        cym = sum(p[1] for p in pts) / len(pts)
        v0 = vals()
        z = zoom_of()
        n0 = undo_pos()
        path = jump_first(steps((cxm, cym), (cxm + 48, cym + 30), 8))      # diagonal: only the arrow constrains it to X
        k = start_index(path)
        yield from drag(path)
        v1 = vals()
        exp = (path[-1][0] - path[k][0]) / z
        T.check("Move tool, X arrow dragged DIAGONALLY: offset X follows the X travel (%.2f -> %.2f px, expected %+.2f), Y does not move" % (v0["ox"], v1["ox"], exp),
                abs((v1["ox"] - v0["ox"]) - exp) < 1.0)
        T.check("Move tool, X arrow: offset Y, scale and rotation unchanged (dy %.4f)" % (v1["oy"] - v0["oy"]),
                abs(v1["oy"] - v0["oy"]) < 1e-3 and abs(v1["sx"] - v0["sx"]) < 1e-5 and abs(v1["sy"] - v0["sy"]) < 1e-5 and abs(v1["r"] - v0["r"]) < 1e-5)
        n1 = undo_pos()
        T.check("Move tool drag = exactly one user undo step (%d, a layer operator = %d)" % (n1[0] - n0[0], one), n1[0] - n0[0] == one)
        undo()
        yield 0.3
        T.check("Ctrl+Z restores the values exactly", same(vals(), v0, 1e-6), "%s vs %s" % (vals(), v0))
    # tweak drag in an empty place (the tool keymap): both axes
    v0 = vals()
    c0 = to_window(*centre(v0))
    empty = (c0[0] + 80, c0[1] + 60)
    path = jump_first(steps(empty, (empty[0] + 30, empty[1] - 24), 8))
    k = start_index(path)
    z = zoom_of()
    yield from drag(path)
    v1 = vals()
    ex, ey = (path[-1][0] - path[k][0]) / z, (path[-1][1] - path[k][1]) / z
    T.check("Move tool, tweak in an empty place: offset moves (%+.2f, %+.2f px, expected %+.2f, %+.2f)" % (v1["ox"] - v0["ox"], v1["oy"] - v0["oy"], ex, ey),
            abs(v1["ox"] - v0["ox"] - ex) < 1.0 and abs(v1["oy"] - v0["oy"] - ey) < 1.0)
    undo()
    yield 0.3

    # ---- Rotate tool: ring drag
    b, m = yield from gizmo_pixels("rotate", "builtin.rotate")
    c0 = to_window(*centre())
    ring = [p for p in (from_screenshot_rc(r_, c_) for r_, c_ in zip(*np.nonzero(m)))]
    dist = sorted(math.hypot(p[0] - c0[0], p[1] - c0[1]) for p in ring)
    T.check("Rotate tool draws a ring (%d gizmo pixels)" % len(ring), len(ring) > 100)
    if len(ring) > 100:
        rad = dist[len(dist) // 2]
        v0 = vals()
        a0 = math.radians(20)
        a1 = a0 + math.radians(40)
        pts = [(c0[0] + rad * math.cos(a0 + (a1 - a0) * i / 10), c0[1] + rad * math.sin(a0 + (a1 - a0) * i / 10)) for i in range(11)]
        pts = [(round(x), round(y)) for x, y in pts]
        k = start_index(pts)
        n0 = undo_pos()
        yield from drag(pts)
        v1 = vals()
        ang = lambda p: math.atan2(p[1] - c0[1], p[0] - c0[0])
        exp = ang(pts[-1]) - ang(pts[k])
        T.check("Rotate tool, ring drag: rotation changes by the angle of the mouse about the centre (%+.3f rad, expected %+.3f)" % (v1["r"] - v0["r"], exp),
                abs((v1["r"] - v0["r"]) - exp) < 0.04)
        T.check("Rotate tool: the layer centre does not move (%.3f, %.3f px)" % (v1["ox"] - v0["ox"], v1["oy"] - v0["oy"]),
                abs(v1["ox"] - v0["ox"]) < 0.02 and abs(v1["oy"] - v0["oy"]) < 0.02 and abs(v1["sx"] - v0["sx"]) < 1e-5)
        n1 = undo_pos()
        T.check("Rotate drag = one user undo step (%d)" % (n1[0] - n0[0]), n1[0] - n0[0] == one)
        undo()
        yield 0.3
        T.check("Ctrl+Z restores the values exactly", same(vals(), v0, 1e-6))

    # ---- Scale tool: scale box drag, unrotated layer (pure X)
    setl(rotation=0.0)
    yield 0.3
    b, m = yield from gizmo_pixels("scale", "builtin.scale")
    red = colour_cluster(b, m, 'r')
    T.check("Scale tool draws the red X scale box (%d red gizmo pixels)" % len(red), len(red) > 20)
    if len(red) > 20:
        c0 = to_window(*centre())
        allp = [from_screenshot_rc(r_, c_) for r_, c_ in zip(*np.nonzero(m))]
        T.log("INFO scale gizmo pixels: %d, x %s..%s, y %s..%s, pivot %s" % (len(allp), min([p[0] for p in allp] or [0]), max([p[0] for p in allp] or [0]), min([p[1] for p in allp] or [0]), max([p[1] for p in allp] or [0]), tuple(round(v, 1) for v in c0)))
        band = [p for p in allp if 12 < p[0] - c0[0] < 100 and abs(p[1] - c0[1]) < 3]       # the X axis of the gizmo: the line and its box
        T.check("the X axis of the Scale gizmo is found right of the layer centre (%d gizmo pixels)" % len(band), len(band) > 20)
        tip = (sum(p[0] for p in band) / len(band), sum(p[1] for p in band) / len(band))
        v0 = vals()
        end = (tip[0] + 40, tip[1] + 25)      # diagonal: only the X box constrains it to X
        path = jump_first(steps(tip, end, 8))
        k = start_index(path)
        n0 = undo_pos()
        T.log("INFO scale drag: pivot %s, grab %s, path %s, start index %d" % (tuple(round(x, 1) for x in c0), tuple(round(x, 1) for x in tip), path, k))
        yield from drag(path)
        v1 = vals()
        f = (path[-1][0] - c0[0]) / (path[k][0] - c0[0])
        T.check("Scale tool, X box, unrotated layer: scale X %.4f -> %.4f (factor %.3f, expected %.3f)" % (v0["sx"], v1["sx"], v1["sx"] / v0["sx"], f),
                abs(v1["sx"] / v0["sx"] - f) < 0.04 * f)
        T.check("Scale tool, X box: scale Y, rotation and centre unchanged (sy %.5f)" % v1["sy"],
                abs(v1["sy"] - v0["sy"]) < 1e-5 and abs(v1["r"]) < 1e-6 and abs(v1["ox"] - v0["ox"]) < 0.02 and abs(v1["oy"] - v0["oy"]) < 0.02)
        n1 = undo_pos()
        T.check("Scale drag = one user undo step (%d)" % (n1[0] - n0[0]), n1[0] - n0[0] == one)
        undo()
        yield 0.3
        T.check("Ctrl+Z restores the values exactly", same(vals(), v0, 1e-6))
    # rotated layer, X constrained: the control vector formula
    setl(rotation=START["rotation"])
    yield 0.3
    v0 = vals()
    r_, f = v0["r"], 1.5
    # BFA - round 14: the own-axis rule is the LOCAL orientation now; in Global a typed X scales along the canvas axis (a rotated layer is
    # then applied to its pixels, checked in the orientation section below and in test_global_scale_skew.py)
    bpy.data.images["x_flat"].bfa_layers.orientation = 'LOCAL'
    undo_push("orientation local for the typed X")
    yield 0.2
    yield from typed("resize", ['X', 'ONE', 'PERIOD', 'FIVE', 'RET'])
    v1 = vals()
    # round 8: a scale always acts along the layer's own axes (no approximation, no shear): X 1.5 multiplies ONLY the X scale
    exp_x, exp_y = v0["sx"] * f, v0["sy"]
    T.check("Scale X 1.5 typed on a layer rotated %.2f rad: scale (%.4f, %.4f) is exactly (%.4f, %.4f), the layer's own X axis" % (r_, v1["sx"], v1["sy"], exp_x, exp_y),
            abs(v1["sx"] - exp_x) < 2e-3 and abs(v1["sy"] - exp_y) < 2e-3)
    undo()
    yield 0.3
    # BFA - round 14: the legacy checks below assume the canvas axes (see the Global line at the top of this part): back to Global (the first
    # version of the change left Local on, and "Move, X, 0.1" then moved along the layer's own X axis)
    bpy.data.images["x_flat"].bfa_layers.orientation = 'GLOBAL'
    undo_push("orientation global again")
    yield 0.2

    # ---- typed values through the real modal keys
    v0 = vals()
    yield from typed("translate", ['X', 'ZERO', 'PERIOD', 'ONE', 'RET'])
    v1 = vals()
    # typed distances are in UV units here (SpaceImageEditor uses float coordinates in this setup, as in UV editing): 0.1 of the canvas width
    T.check("Move, X, 0.1, Enter: offset X +0.1 canvas widths = +%.1f px (%+.3f), Y unchanged (%+.4f)" % (0.1 * CW, v1["ox"] - v0["ox"], v1["oy"] - v0["oy"]),
            abs(v1["ox"] - v0["ox"] - 0.1 * CW) < 0.01 and abs(v1["oy"] - v0["oy"]) < 1e-3)
    undo()
    yield 0.3
    yield from typed("rotate", ['THREE', 'ZERO', 'RET'])
    v1 = vals()
    T.check("Rotate, 30, Enter: rotation %+.4f rad (30 degrees = %.4f; the sign is that of the transform system)" % (v1["r"] - v0["r"], math.radians(30)),
            abs(abs(v1["r"] - v0["r"]) - math.radians(30)) < 1e-3)
    T.log("INFO rotate typed 30 -> change %+.4f rad" % (v1["r"] - v0["r"]))
    T.log("INFO the sign of a typed rotation is that of the transform system (the same as in UV editing): %+.4f" % (v1["r"] - v0["r"]))
    undo()
    yield 0.3
    setl(rotation=0.0)
    yield 0.2
    v0 = vals()
    yield from typed("resize", ['X', 'TWO', 'RET'])
    v1 = vals()
    T.check("Scale, X, 2, Enter on an unrotated layer: X scale x2 (%.4f -> %.4f), Y unchanged (%.4f)" % (v0["sx"], v1["sx"], v1["sy"]),
            abs(v1["sx"] - 2 * v0["sx"]) < 1e-3 and abs(v1["sy"] - v0["sy"]) < 1e-4)
    undo()
    yield 0.3
    setl(rotation=START["rotation"])
    yield 0.2
    v0 = vals()
    yield from typed("resize", ['Y', 'ONE', 'PERIOD', 'FIVE', 'RET'])
    v1 = vals()
    T.check("Scale, Y, 1.5, Enter: scale (%.4f, %.4f)" % (v1["sx"], v1["sy"]), v1["sy"] > v0["sy"] * 1.2)
    undo()
    yield 0.3

    # ---- Esc and right click cancel, nothing pushed
    v0 = vals()
    n0 = undo_pos()
    r = begin_modal("translate")
    yield 0.3
    ev('MOUSEMOVE', 'NOTHING', S["mx"] + 40, S["my"] + 20)
    yield 0.2
    mid = vals()
    ev('ESC', 'PRESS', S["mx"] + 40, S["my"] + 20)
    yield 0.3
    T.check("while the transform ran the layer had moved (offset %+.2f)" % (mid["ox"] - v0["ox"]), abs(mid["ox"] - v0["ox"]) > 1.0)
    T.check("Esc: values back exactly", same(vals(), v0, 1e-6), "%s vs %s" % (vals(), v0))
    T.check("Esc: no undo step pushed", undo_pos() == n0, "%s vs %s" % (undo_pos(), n0))
    r = begin_modal("rotate")
    yield 0.3
    ev('MOUSEMOVE', 'NOTHING', S["mx"] - 30, S["my"] + 40)
    yield 0.2
    ev('RIGHTMOUSE', 'PRESS', S["mx"] - 30, S["my"] + 40)
    yield 0.3
    T.check("right click: values back exactly and no undo step", same(vals(), v0, 1e-6) and undo_pos() == n0)

    # ---- layer operators refuse while a transform runs
    r = begin_modal("translate")
    yield 0.3
    err = None
    try:
        with ctx():
            bpy.ops.image.bfa_layer_set(image="x_flat", index=1, name="during")
    except RuntimeError as e:
        err = str(e)
    T.check("a layer operator is refused during a running transform: %s" % (err.strip().splitlines()[-1] if err else None),
            err is not None and "Finish the transform" in err)
    ev('ESC', 'PRESS', S["mx"], S["my"])
    yield 0.3

    # ---- pivot = 2D cursor
    sp.pivot_point = 'CURSOR'
    cur_px = (60.0, 40.0)
    sp.cursor_location = (cur_px[0] / CW, cur_px[1] / CH)      # SpaceImageEditor.cursor_location is a fraction of the canvas here
    yield 0.2
    v0 = vals()
    c_old = centre(v0)
    yield from typed("rotate", ['NINE', 'ZERO', 'RET'])
    v1 = vals()
    d = (c_old[0] - cur_px[0], c_old[1] - cur_px[1])
    sgn = 1.0 if v1["r"] - v0["r"] > 0 else -1.0
    a_ = math.radians(90) * sgn
    exp_c = (cur_px[0] + d[0] * math.cos(a_) - d[1] * math.sin(a_), cur_px[1] + d[0] * math.sin(a_) + d[1] * math.cos(a_))
    c_new = centre(v1)
    T.check("pivot 2D cursor: the layer centre turned 90 degrees about the cursor (%.2f, %.2f), expected (%.2f, %.2f)" % (c_new[0], c_new[1], exp_c[0], exp_c[1]),
            abs(c_new[0] - exp_c[0]) < 0.05 and abs(c_new[1] - exp_c[1]) < 0.05 and abs(abs(v1["r"] - v0["r"]) - a_ * sgn) < 1e-3)
    undo()
    yield 0.3
    v0 = vals()
    yield from typed("resize", ['TWO', 'RET'])
    v1 = vals()
    c_new = centre(v1)
    exp_c = (cur_px[0] + (c_old[0] - cur_px[0]) * 2, cur_px[1] + (c_old[1] - cur_px[1]) * 2)
    T.check("pivot 2D cursor: scale 2 about the cursor: centre (%.2f, %.2f), expected (%.2f, %.2f), scale %.3f" % (c_new[0], c_new[1], exp_c[0], exp_c[1], v1["sx"] / v0["sx"]),
            abs(c_new[0] - exp_c[0]) < 0.05 and abs(c_new[1] - exp_c[1]) < 0.05 and abs(v1["sx"] / v0["sx"] - 2.0) < 1e-3)
    undo()
    yield 0.3
    sp.pivot_point = 'BOUNDING_BOX_CENTER'
    yield 0.2
    v0 = vals()
    yield from typed("resize", ['TWO', 'RET'])
    v1 = vals()
    T.check("pivot bounding box centre: scale 2 leaves the centre (moved %.3f, %.3f px)" % (v1["ox"] - v0["ox"], v1["oy"] - v0["oy"]),
            abs(v1["ox"] - v0["ox"]) < 0.02 and abs(v1["oy"] - v0["oy"]) < 0.02)
    undo()
    yield 0.3
    # Alt+RMB places the cursor in View mode
    tx, ty = to_window(100.0, 50.0)
    ev('RIGHTMOUSE', 'PRESS', tx, ty, alt=True)
    yield 0.15
    ev('RIGHTMOUSE', 'RELEASE', tx, ty, alt=True)
    yield 0.3
    cl = (sp.cursor_location[0] * CW, sp.cursor_location[1] * CH)
    T.check("Alt+RMB in View mode of a layered image places the 2D cursor (%.2f, %.2f), expected (100, 50) within 1 px" % cl, abs(cl[0] - 100.0) < 1.0 and abs(cl[1] - 50.0) < 1.0)
    # snap operators with that cursor
    sp.cursor_location = (150.0 / CW, 120.0 / CH)
    v0 = vals()
    op("bfa_layer_to_cursor", _flat="x_flat", index=1)
    v1 = vals()
    c_ = centre(v1)
    T.check("Layer to Cursor: the layer centre is the cursor (%.2f, %.2f)" % c_, abs(c_[0] - 150.0) < 1e-3 and abs(c_[1] - 120.0) < 1e-3 and abs(v1["sx"] - v0["sx"]) < 1e-6)
    undo()
    yield 0.3
    T.check("Layer to Cursor: one Ctrl+Z restores", same(vals(), v0, 1e-6))
    sp.cursor_location = (5.0 / CW, 5.0 / CH)
    op("bfa_layer_cursor_to_layer", _flat="x_flat", index=1)
    cl = (sp.cursor_location[0] * CW, sp.cursor_location[1] * CH)
    c_ = centre(v0)
    T.check("Cursor to Layer: the cursor is the layer centre (%.2f, %.2f) vs (%.2f, %.2f)" % (cl + c_), abs(cl[0] - c_[0]) < 1e-3 and abs(cl[1] - c_[1]) < 1e-3)
    sp.cursor_location = (-5000.0, -5000.0)

    # ---- cage: Shift on a corner = keep the aspect (like the mask / stencil cage): modifier held on EVERY simulated event
    set_tool("builtin.layer_transform")
    yield 0.4
    v0 = vals()
    cx_, cy_ = centre(v0)
    c_, s_ = math.cos(v0["r"]), math.sin(v0["r"])
    lx_, ly_ = LW / 2 * v0["sx"], LH / 2 * v0["sy"]
    corner = to_window(cx_ + c_ * lx_ - s_ * ly_, cy_ + s_ * lx_ + c_ * ly_)       # top right corner of the placed layer
    out = (math.cos(v0["r"] + 0.6), math.sin(v0["r"] + 0.6))
    pts = jump_first(steps(corner, (corner[0] + out[0] * 70, corner[1] + out[1] * 70), 10))
    ratios = []
    x, y = pts[0]
    ev('LEFT_SHIFT', 'PRESS', x, y, shift=True)       # the key itself first, as a real keyboard sends it, then the drag with the modifier
    yield 0.2
    ev('MOUSEMOVE', 'NOTHING', x, y, shift=True)
    yield 0.25
    ev('LEFTMOUSE', 'PRESS', x, y, shift=True)
    yield 0.1
    for (x, y) in pts[1:]:
        ev('MOUSEMOVE', 'NOTHING', x, y, shift=True)
        yield 0.12
        v = vals()
        ratios.append((v["sx"] / v0["sx"], v["sy"] / v0["sy"]))
    ev('LEFTMOUSE', 'RELEASE', x, y, shift=True)
    yield 0.2
    ev('LEFT_SHIFT', 'RELEASE', x, y)
    yield 0.3
    T.log("INFO cage corner drag, Shift key pressed during the drag, modifier on every move: factors per move (x, y): %s" % [(round(a, 3), round(b, 3)) for a, b in ratios])
    v1 = vals()
    T.check("cage corner drag with the Shift key pressed during the drag: both axes scaled by the same factor (x %.4f, y %.4f)" % (v1["sx"] / v0["sx"], v1["sy"] / v0["sy"]),
            abs(v1["sx"] / v0["sx"] - v1["sy"] / v0["sy"]) < 1e-3 and v1["sx"] / v0["sx"] > 1.05)
    undo()
    yield 0.3

    # ---- the header's gizmo toggles: off = nothing drawn and no handle hit
    TOLV = 1.5 / 255
    for flag, label in (("show_gizmo", "Show Gizmo (all)"),):
        setattr(sp, flag, False)
        yield 0.3
        b, m = yield from gizmo_pixels("hidden_" + flag, "builtin.move")
        T.check("%s off: the Move tool draws no gizmo (%d gizmo pixels)" % (label, int(m.sum())), int(m.sum()) < 30)
        # a diagonal drag on the place of the X arrow: with the arrow it moves X only, without it the tool tweak moves X and Y
        v0 = vals()
        c0 = to_window(*centre(v0))
        grab = (c0[0] + 45, c0[1])
        path = jump_first(steps(grab, (grab[0] + 40, grab[1] + 30), 8))
        yield from drag(path)
        v1 = vals()
        T.check("%s off: no handle is hit (the diagonal drag on the arrow's place moved Y by %+.2f px)" % (label, v1["oy"] - v0["oy"]), abs(v1["oy"] - v0["oy"]) > 1.0)
        undo()
        yield 0.3
        # the cage: the tool is selected ONCE; the toggle is switched off and on again without selecting it again
        setattr(sp, flag, True)
        yield 0.3
        set_tool("builtin.layer_transform")
        yield 0.4
        setattr(sp, flag, False)
        yield 0.4
        v0 = vals()
        c0 = to_window(*centre(v0))
        yield from drag(jump_first(steps(c0, (c0[0] + 40, c0[1] + 20), 8)))
        T.check("%s off: the cage's centre handle cannot be dragged (values unchanged)" % label, same(vals(), v0, 1e-6), "%s vs %s" % (vals(), v0))
        setattr(sp, flag, True)
        yield 0.4
        yield from drag(jump_first(steps(c0, (c0[0] + 40, c0[1] + 20), 8)))
        T.check("%s on again (cage tool not selected again): the cage's centre handle moves the layer (%+.2f px)" % (label, vals()["ox"] - v0["ox"]), abs(vals()["ox"] - v0["ox"]) > 1.0)
        undo()
        yield 0.3
        b, m = yield from gizmo_pixels("shown_" + flag, "builtin.move")
        T.check("%s on again: the Move tool draws its gizmo (%d gizmo pixels)" % (label, int(m.sum())), int(m.sum()) > 100)

    # ---- Auto Apply: cage drag and modal transform
    TOLA = 2.0 / 255 if not FLT else 1e-4

    def layer_img_now():
        return lay().image

    def snapshot():
        li = layer_img_now()
        refresh()
        return dict(v=vals(), lsize=tuple(li.size), lpix=pix(li).copy(), flat=pix(bpy.data.images["x_flat"]).copy(), name=li.name)

    bpy.data.images["x_flat"].bfa_layers.auto_apply = False
    undo_push("auto apply off")
    yield 0.3
    set_tool("builtin.layer_transform")
    yield 0.4
    pre = snapshot()
    c0 = to_window(*centre(pre["v"]))
    n0 = undo_pos()
    yield from drag(jump_first(steps(c0, (c0[0] + 40, c0[1] + 20), 8)))
    off = snapshot()
    T.check("Auto Apply off (cage): the transform stays a transform (offset %+.2f px, layer image %s)" % (off["v"]["ox"] - pre["v"]["ox"], off["lsize"]),
            abs(off["v"]["ox"] - pre["v"]["ox"]) > 1.0 and off["lsize"] == pre["lsize"] and abs(off["v"]["sx"] - pre["v"]["sx"]) < 1e-6)
    undo()
    yield 0.3
    bpy.data.images["x_flat"].bfa_layers.auto_apply = True
    undo_push("auto apply on")
    yield 0.3
    set_tool("builtin.layer_transform")
    yield 0.4
    pre = snapshot()
    n0 = undo_pos()
    yield from drag(jump_first(steps(c0, (c0[0] + 40, c0[1] + 20), 8)))
    on = snapshot()
    n1 = undo_pos()
    T.check("Auto Apply on (cage): identity transform after the drag (%s)" % on["v"], on["v"] == dict(ox=0.0, oy=0.0, sx=1.0, sy=1.0, r=0.0))
    T.check("Auto Apply on (cage): the layer image has the canvas size now (%s, was %s)" % (on["lsize"], pre["lsize"]), on["lsize"] == (CW, CH))
    d = np.abs(on["flat"] - off["flat"])
    T.check("Auto Apply on (cage): the picture equals the picture of the same drag without Auto Apply (max %.4f, tolerance %.4f)" % (d.max(), TOLA), d.max() <= TOLA)
    T.check("Auto Apply on (cage): the drag plus the apply is ONE user undo step (%d, a layer operator = %d)" % (n1[0] - n0[0], one), n1[0] - n0[0] == one)
    undo()
    yield 0.3
    back = snapshot()
    T.check("Auto Apply (cage): one Ctrl+Z restores the values exactly", same(back["v"], pre["v"], 1e-6), "%s vs %s" % (back["v"], pre["v"]))
    T.check("Auto Apply (cage): one Ctrl+Z restores the layer pixels and size exactly (%s)" % (back["lsize"],), back["lsize"] == pre["lsize"] and np.array_equal(back["lpix"], pre["lpix"]))
    d = np.abs(back["flat"] - pre["flat"]).max()
    T.check("Auto Apply (cage): after the undo the picture is the old one (max %.5f)" % d, d <= TOLA)
    # modal transform with Auto Apply
    set_tool("builtin.move")
    yield 0.3
    pre = snapshot()
    n0 = undo_pos()
    yield from typed("translate", ['X', 'ZERO', 'PERIOD', 'ONE', 'RET'])
    on = snapshot()
    n1 = undo_pos()
    T.check("Auto Apply on (modal Move): identity transform, canvas size layer (%s, %s)" % (on["v"], on["lsize"]), on["v"] == dict(ox=0.0, oy=0.0, sx=1.0, sy=1.0, r=0.0) and on["lsize"] == (CW, CH))
    undo()
    yield 0.3
    back0 = snapshot()
    bpy.data.images["x_flat"].bfa_layers.auto_apply = False
    yield 0.2
    undo_push("auto apply off")
    yield 0.2
    yield from typed("translate", ['X', 'ZERO', 'PERIOD', 'ONE', 'RET'])
    offm = snapshot()
    undo()
    yield 0.3
    T.check("Auto Apply on (modal Move): the picture equals the one without Auto Apply (max %.4f)" % np.abs(on["flat"] - offm["flat"]).max(), np.abs(on["flat"] - offm["flat"]).max() <= TOLA)
    T.check("Auto Apply on (modal Move): one user undo step (%d, a layer operator = %d)" % (n1[0] - n0[0], one), n1[0] - n0[0] == one)
    T.check("Auto Apply (modal): one Ctrl+Z restores values and layer pixels exactly", same(back0["v"], pre["v"], 1e-6) and back0["lsize"] == pre["lsize"] and np.array_equal(back0["lpix"], pre["lpix"]))
    # a layer image shared with another painting (Image.copy) is not written: copy on write
    bpy.data.images["x_flat"].bfa_layers.auto_apply = True
    undo_push("auto apply on")
    yield 0.2
    cp = bpy.data.images["x_flat"].copy()
    cpn = cp.name
    shared_img = cp.bfa_layers.layers[1].image
    shared_before = (tuple(shared_img.size), pix(shared_img).copy(), shared_img.name)
    cp_vals = tuple(cp.bfa_layers.layers[1].offset)
    same_img = lay().image == shared_img
    yield from typed("translate", ['X', 'ZERO', 'PERIOD', 'ONE', 'RET'])
    cp = bpy.data.images[cpn]
    si = cp.bfa_layers.layers[1].image
    T.check("Auto Apply on, shared layer image (%s): the copy keeps its image, pixels, size and values" % ("shared before" if same_img else "NOT shared before"),
            same_img and si.name == shared_before[2] and tuple(si.size) == shared_before[0] and np.array_equal(pix(si), shared_before[1]) and tuple(cp.bfa_layers.layers[1].offset) == cp_vals)
    T.check("Auto Apply on, shared layer image: the painting that was transformed got its own image (%s)" % lay().image.name, lay().image.name != shared_before[2] and vals()["ox"] == 0.0)
    undo()
    yield 0.3
    T.check("the undo of that transform also took the copy away (it was made after the last undo push)", cpn not in bpy.data.images)
    # cancel applies nothing
    bpy.data.images["x_flat"].bfa_layers.auto_apply = True
    undo_push("auto apply on")
    yield 0.2
    pre = snapshot()
    n0 = undo_pos()
    begin_modal("translate")
    yield 0.3
    ev('MOUSEMOVE', 'NOTHING', S["mx"] + 40, S["my"] + 20)
    yield 0.2
    ev('ESC', 'PRESS', S["mx"] + 40, S["my"] + 20)
    yield 0.3
    after = snapshot()
    T.check("Auto Apply on, Esc: nothing applied (values %s, layer %s), nothing pushed" % (after["v"] == pre["v"], after["lsize"]),
            same(after["v"], pre["v"], 1e-6) and after["lsize"] == pre["lsize"] and np.array_equal(after["lpix"], pre["lpix"]) and undo_pos() == n0)
    bpy.data.images["x_flat"].bfa_layers.auto_apply = False
    undo_push("auto apply off")
    yield 0.2

    # ---- Paint mode (no curve brush): the Move tool moves the layer and does not paint
    sp.mode = 'PAINT'
    yield 0.4
    set_tool("builtin.move")
    yield 0.4
    t = bpy.context.workspace.tools.from_space_image_mode('PAINT')
    T.check("Paint mode: the Move tool is active (%s)" % getattr(t, "idname", None), getattr(t, "idname", None) == "builtin.move")
    v0 = vals()
    px0 = pix(lay().image).copy()
    c0 = to_window(*centre(v0))
    empty = (c0[0] + 80, c0[1] + 60)
    yield from drag(jump_first(steps(empty, (empty[0] + 40, empty[1] + 20), 8)))
    v1 = vals()
    T.check("Paint mode, Move tool tweak: the layer moved (%+.2f, %+.2f px) and its pixels are untouched (no stroke)" % (v1["ox"] - v0["ox"], v1["oy"] - v0["oy"]),
            abs(v1["ox"] - v0["ox"]) > 1.0 and np.array_equal(pix(lay().image), px0))
    undo()
    yield 0.3
    T.check("Paint mode: Ctrl+Z restores the values", same(vals(), v0, 1e-6))
    sp.mode = 'VIEW'
    yield 0.4

    # ---- Orientation Local / Global (tool header dropdown, native image property)
    def set_orient(name):
        bpy.data.images["x_flat"].bfa_layers.orientation = name
        undo_push("orientation " + name)

    def box_of(v):
        """Axis aligned box (min, max) in canvas pixels around the placed layer."""
        cx_, cy_ = centre(v)
        c_, s_ = math.cos(v["r"]), math.sin(v["r"])
        pts = [(cx_ + c_ * sx_ * LW / 2 * v["sx"] - s_ * sy_ * LH / 2 * v["sy"], cy_ + s_ * sx_ * LW / 2 * v["sx"] + c_ * sy_ * LH / 2 * v["sy"])
               for sx_ in (-1, 1) for sy_ in (-1, 1)]
        return (min(p[0] for p in pts), min(p[1] for p in pts)), (max(p[0] for p in pts), max(p[1] for p in pts))

    op("bfa_layer_set", _flat="x_flat", index=1, visible=True, locked=False, make_active=True, offset_x=START["offset_x"], offset_y=START["offset_y"],
       scale=START["scale"], scale_y=START["scale_y"], rotation=START["rotation"])
    undo_push("orient start")
    yield 0.3
    sec = build("x_second")
    # Orientation is TOOL STATE now (Scene property, one setting for every image), never content of a stack:
    # the earlier sections set it to Global, a reset to Local shows in every image and no stack holds a key for it.
    bpy.context.scene.bfa_layer_orientation = 'LOCAL'
    T.check("orientation is tool state: Local after the reset, for every image (%s)" % sec.bfa_layers.orientation,
            sec.bfa_layers.orientation == 'LOCAL' and bpy.data.images["x_flat"].bfa_layers.orientation == 'LOCAL')
    T.check("no stack holds an orientation or auto_apply key (the options are not content)",
            all("orientation" not in i["bfa_paint"] and "auto_apply" not in i["bfa_paint"] for i in bpy.data.images if "bfa_paint" in i))
    sp.image = bpy.data.images["x_flat"]
    yield 0.3
    set_orient('LOCAL')
    with ctx():
        bpy.ops.image.view_all(fit_view=True)        # the Paint mode section above left another zoom and pan
    yield 0.8
    T.log("INFO orientation section: zoom %.3f region %dx%d at %d,%d" % (zoom_of(), S["region"].width, S["region"].height, S["region"].x, S["region"].y))
    yield from calibrate()
    r0_ = START["rotation"]
    for orient in ('LOCAL', 'GLOBAL'):
        set_orient(orient)
        yield 0.3
        # -- Move arrows: the X arrow points along the layer (Local) or along the canvas (Global)
        b, m = yield from gizmo_pixels("orient_move_" + orient.lower(), "builtin.move")
        c0 = to_window(*centre())
        red = [p for p in colour_cluster(b, m, 'r') if math.hypot(p[0] - c0[0], p[1] - c0[1]) < 140]       # the gizmo near the pivot
        T.log("INFO %s Move gizmo: %d red pixels, pivot (%.1f, %.1f), map %s" % (orient, len(red), c0[0], c0[1], tuple(round(v, 1) for v in S["map"])))
        T.check("%s: the Move gizmo is drawn (%d red pixels)" % (orient, len(red)), len(red) > 30)
        if len(red) > 30:
            cxm = sum(p[0] for p in red) / len(red)
            cym = sum(p[1] for p in red) / len(red)
            ang = math.atan2(cym - c0[1], cxm - c0[0])
            want = r0_ if orient == 'LOCAL' else 0.0
            T.check("%s: the X arrow points at %.3f rad (layer rotation %.2f, expected %.3f)" % (orient, ang, r0_, want), abs(ang - want) < 0.06)
            # drag along the mouse path that is diagonal to the arrow: only the displacement along the arrow axis counts
            ux, uy = math.cos(want), math.sin(want)
            vx, vy = -uy, ux
            v0 = vals()
            z = zoom_of()
            n0 = undo_pos()
            start = (cxm, cym)
            end = (cxm + ux * 40 + vx * 25, cym + uy * 40 + vy * 25)
            path = jump_first(steps(start, end, 8))
            k = start_index(path)
            yield from drag(path)
            v1 = vals()
            along = ((path[-1][0] - path[k][0]) * ux + (path[-1][1] - path[k][1]) * uy) / z
            cross = ((path[-1][0] - path[k][0]) * vx + (path[-1][1] - path[k][1]) * vy) / z
            moved = ((v1["ox"] - v0["ox"]) * ux + (v1["oy"] - v0["oy"]) * uy, (v1["ox"] - v0["ox"]) * vx + (v1["oy"] - v0["oy"]) * vy)
            T.check("%s: Move arrow dragged DIAGONALLY moves the layer exactly along the arrow axis (across %.3f px, mouse across %.2f), forward %.2f px" % (orient, moved[1], cross, moved[0]),
                    abs(moved[1]) < 0.3 and moved[0] > 1.0)
            T.log("INFO %s: diagonal arrow drag: moved %.2f px along the axis, mouse travel along it %.2f (ratio %.2f)" % (orient, moved[0], along, moved[0] / along if along else 0))
            n1 = undo_pos()
            T.check("%s: Move drag = one user undo step (%d)" % (orient, n1[0] - n0[0]), n1[0] - n0[0] == one)
            undo()
            yield 0.3
            # the same arrow dragged straight along its axis: the move equals the mouse travel along it
            v0 = vals()
            path = jump_first(steps(start, (cxm + ux * 60, cym + uy * 60), 8))
            k = start_index(path)
            yield from drag(path)
            v1 = vals()
            along = ((path[-1][0] - path[k][0]) * ux + (path[-1][1] - path[k][1]) * uy) / z
            moved = ((v1["ox"] - v0["ox"]) * ux + (v1["oy"] - v0["oy"]) * uy, -(v1["ox"] - v0["ox"]) * uy + (v1["oy"] - v0["oy"]) * ux)
            T.check("%s: Move arrow dragged straight along its axis moves %.2f px (mouse travel %.2f), across %.3f" % (orient, moved[0], along, moved[1]),
                    abs(moved[0] - along) < 0.04 * along + 0.3 and abs(moved[1]) < 0.3)
            undo()
            yield 0.3
        # -- Scale box
        b, m = yield from gizmo_pixels("orient_scale_" + orient.lower(), "builtin.scale")
        c0 = to_window(*centre())
        allp = [from_screenshot_rc(r_, c_) for r_, c_ in zip(*np.nonzero(m))]
        want = r0_ if orient == 'LOCAL' else 0.0      # round 14: the scale handles follow the Orientation again (Global: the canvas axes)
        ux, uy = math.cos(want), math.sin(want)
        band = [p for p in allp if 12 < (p[0] - c0[0]) * ux + (p[1] - c0[1]) * uy < 100 and abs(-(p[0] - c0[0]) * uy + (p[1] - c0[1]) * ux) < 3]
        T.check("%s: the X scale axis is found along %.2f rad (%d gizmo pixels)" % (orient, want, len(band)), len(band) > 20)
        if len(band) > 20:
            grab = (sum(p[0] for p in band) / len(band), sum(p[1] for p in band) / len(band))
            v0 = vals()
            n0 = undo_pos()
            end = (grab[0] + ux * 40, grab[1] + uy * 40)
            path = jump_first(steps(grab, end, 8))
            k = start_index(path)
            yield from drag(path)
            v1 = vals()
            d0 = math.hypot(path[k][0] - c0[0], path[k][1] - c0[1])
            d1 = math.hypot(path[-1][0] - c0[0], path[-1][1] - c0[1])
            f = d1 / d0
            if orient == 'LOCAL':
                T.check("LOCAL: Scale box drag changes ONLY the X stored scale (%.4f -> %.4f, factor %.3f, mouse ratio %.3f), Y %.4f -> %.4f, rotation unchanged, centre fixed (%.3f, %.3f)" % (
                    v0["sx"], v1["sx"], v1["sx"] / v0["sx"], f, v0["sy"], v1["sy"], v1["ox"] - v0["ox"], v1["oy"] - v0["oy"]),
                    abs(v1["sx"] / v0["sx"] - f) < 0.05 * f and abs(v1["sy"] - v0["sy"]) < 1e-5 and abs(v1["r"] - v0["r"]) < 1e-5 and abs(v1["ox"] - v0["ox"]) < 0.05 and abs(v1["oy"] - v0["oy"]) < 0.05)
            else:
                fv_ = last_resize_value() or (1.0, 1.0, 1.0)
                iou_, size_, box_ok_ = baked_iou(v0, (fv_[0], fv_[1]), centre(v0))
                T.check("GLOBAL: Scale box along the canvas X of a layer rotated %.2f rad (operator factor %.4f, mouse ratio %.3f): the skewing result is applied (plain placement: scale %.4f, %.4f, rotation %.5f), baked picture (image %s, the box of the parallelogram: %s) = diag(g) * M0 (IoU %.4f > 0.985)" % (r0_, fv_[0], f, v1["sx"], v1["sy"], v1["r"], size_, box_ok_, iou_),
                        abs(v1["sx"] - 1.0) < 1e-6 and abs(v1["sy"] - 1.0) < 1e-6 and abs(v1["r"]) < 1e-6 and box_ok_ and iou_ > 0.985 and abs(fv_[0] - f) < 0.1 * f and fv_[1] == 1.0)
            n1 = undo_pos()
            T.check("%s: Scale drag = one user undo step (%d)" % (orient, n1[0] - n0[0]), n1[0] - n0[0] == one)
            undo()
            yield 0.3
        # -- modal X constraint follows the orientation
        v0 = vals()
        yield from typed("resize", ['X', 'TWO', 'RET'])
        v1 = vals()
        if orient == 'LOCAL':
            T.check("LOCAL: typed S X 2 doubles ONLY the X stored scale (%.4f -> %.4f, Y %.4f -> %.4f)" % (v0["sx"], v1["sx"], v0["sy"], v1["sy"]),
                    abs(v1["sx"] - 2 * v0["sx"]) < 1e-3 and abs(v1["sy"] - v0["sy"]) < 1e-4)
        else:
            iou_, size_, box_ok_ = baked_iou(v0, (2.0, 1.0), centre(v0))
            T.check("GLOBAL: typed S X 2 acts on the canvas X axis: the skewing result is applied (plain placement: scale %.4f, %.4f, rotation %.5f), baked picture (image %s, the box of the parallelogram: %s) = diag(2, 1) * M0 (IoU %.4f > 0.985)" % (v1["sx"], v1["sy"], v1["r"], size_, box_ok_, iou_),
                    abs(v1["sx"] - 1.0) < 1e-6 and abs(v1["sy"] - 1.0) < 1e-6 and abs(v1["r"]) < 1e-6 and box_ok_ and iou_ > 0.985)
        undo()
        yield 0.3
        # -- the cage
        set_tool("builtin.layer_transform")
        yield 0.5
        shot("orient_cage_" + orient.lower())
        v0 = vals()
        (bx0, by0), (bx1, by1) = box_of(v0)
        cxx, cyy = centre(v0)
        if orient == 'LOCAL':
            vx_, vy_ = -math.sin(r0_), math.cos(r0_)
            top = to_window(cxx + vx_ * LH / 2 * v0["sy"], cyy + vy_ * LH / 2 * v0["sy"])
            bot_c = (cxx - vx_ * LH / 2 * v0["sy"], cyy - vy_ * LH / 2 * v0["sy"])
            grab = top
            direction = (vx_, vy_)
        else:
            top = to_window((bx0 + bx1) / 2, by1)
            bot_c = ((bx0 + bx1) / 2, by0)
            grab = top
            direction = (0.0, 1.0)
        n0 = undo_pos()
        path = jump_first(steps(grab, (grab[0] + direction[0] * 45, grab[1] + direction[1] * 45), 8))
        k = start_index(path)
        yield from drag(path)
        v1 = vals()
        z = zoom_of()
        grow = ((path[-1][0] - path[k][0]) * direction[0] + (path[-1][1] - path[k][1]) * direction[1]) / z
        if orient == 'LOCAL':
            exp_h = LH * v0["sy"] + grow
            T.check("LOCAL cage, top edge dragged along the layer's Y: ONLY the Y stored scale changes (%.4f -> %.4f, height %.2f -> %.2f px, expected %.2f), X scale and rotation unchanged" % (
                v0["sy"], v1["sy"], LH * v0["sy"], LH * v1["sy"], exp_h), abs(LH * v1["sy"] - exp_h) < 0.04 * exp_h and abs(v1["sx"] - v0["sx"]) < 1e-5 and abs(v1["r"] - v0["r"]) < 1e-5)
            cxn, cyn = centre(v1)
            bot1 = (cxn - vx_ * LH / 2 * v1["sy"], cyn - vy_ * LH / 2 * v1["sy"])
            T.check("LOCAL cage: the opposite (bottom) edge stays fixed (moved %.3f px)" % math.hypot(bot1[0] - bot_c[0], bot1[1] - bot_c[1]), math.hypot(bot1[0] - bot_c[0], bot1[1] - bot_c[1]) < 0.3)
        else:
            # the factor of the drag: the box grew by `grow` pixels, the bottom edge of the box stays: g = (1, (h0 + grow) / h0), pivot (cx, by0)
            exp_gy = ((by1 - by0) + grow) / (by1 - by0)
            iou_, size_, box_ok_ = baked_iou(v0, (1.0, exp_gy), (cxx, by0))
            T.check("GLOBAL cage, top edge of the box dragged up by %.2f px (box height %.2f, factor %.4f): the skewing result is applied (plain placement: scale %.4f, %.4f, rotation %.5f), baked picture (image %s, the box of the parallelogram: %s) = diag(1, g) * M0 about the bottom edge (IoU %.4f > 0.985)" % (grow, by1 - by0, exp_gy, v1["sx"], v1["sy"], v1["r"], size_, box_ok_, iou_),
                    abs(v1["sx"] - 1.0) < 1e-6 and abs(v1["sy"] - 1.0) < 1e-6 and abs(v1["r"]) < 1e-6 and box_ok_ and iou_ > 0.985)
        n1 = undo_pos()
        T.check("%s cage drag = one user undo step (%d)" % (orient, n1[0] - n0[0]), n1[0] - n0[0] == one)
        undo()
        yield 0.3
    set_orient('LOCAL')

    # ---- fix round 9 item 3: a MOVE of the layer by the Global cage (the centre of the box) must not perturb scale and rotation. The
    # Global path used to decompose L * M0 for every drag, even a pure translation, so the float rounding of the two cage matrices
    # showed in scale_y (0.5 -> 0.49999997) and the rotation (0.35 -> 0.34999996). Four layers: unrotated, rotated and non-uniform,
    # rotated, uniformly scaled. The values after the move must be bit-identical, only the offset changes.
    set_orient('GLOBAL')
    bpy.data.images["x_flat"].bfa_layers.auto_apply = False
    for k, (s_, sy_, r_) in enumerate([(1.0, 1.0, 0.0), (0.8, 0.5, 0.35), (1.0, 1.0, 0.7), (0.6, 0.6, 0.0)]):
        l_ = lay()
        l_.offset = (30.0, 20.0)
        l_.scale = (s_, sy_)
        l_.rotation = r_
        undo_push("cage move case %d" % k)
        yield 0.3
        set_tool("builtin.layer_transform")
        yield 0.4
        v0 = vals()
        c0 = to_window(*centre(v0))
        n0 = undo_pos()
        yield from drag(jump_first(steps(c0, (c0[0] + 40, c0[1] + 20), 8)))
        yield 0.3
        v1 = vals()
        n1 = undo_pos()
        T.check("Global cage move case %d (scale %.1f x %.1f, rotation %.2f): the offset changed (%.2f, %.2f -> %.2f, %.2f)" % (k, s_, sy_, r_, v0["ox"], v0["oy"], v1["ox"], v1["oy"]), abs(v1["ox"] - v0["ox"]) > 1.0)
        T.check("Global cage move case %d: scale and rotation are bit exact (sx %r -> %r, sy %r -> %r, r %r -> %r), image not baked (%s)" % (k, v0["sx"], v1["sx"], v0["sy"], v1["sy"], v0["r"], v1["r"], tuple(lay().image.size)),
                v1["sx"] == v0["sx"] and v1["sy"] == v0["sy"] and v1["r"] == v0["r"] and tuple(lay().image.size) == (LW, LH))
        undo()
        yield 0.3
    set_orient('LOCAL')

    # ---- the 2D cursor UI for a layered image: sidebar panel, overlay, typed location, pivot
    from bl_ui.space_image import IMAGE_PT_uv_cursor as CP
    with ctx():
        layered_poll = CP.poll(bpy.context)
    plain_img = bpy.data.images.get("x_plain") or make_img("x_plain", 64, 64)
    sp.image = plain_img
    yield 0.2
    with ctx():
        plain_poll = CP.poll(bpy.context)
    sp.image = bpy.data.images["x_flat"]
    yield 0.2
    T.check("the 2D Cursor panel polls True for a layered image in View mode (%s) and False for a plain image outside UV mode (%s)" % (layered_poll, plain_poll), layered_poll and not plain_poll)
    sp.show_region_ui = True
    yield 0.5
    sp.cursor_location = (-5000.0, -5000.0)
    yield 0.4
    a_ = shot("cursor_a_far")
    sp.cursor_location = (80.0 / CW, 120.0 / CH)       # what typing a location in the panel does
    yield 0.5
    b_ = shot("cursor_b_typed")
    dm = window_only(np.abs(a_ - b_).max(axis=2) > 0.15)
    rows, cols = np.nonzero(dm)
    ex_, ey_ = to_window(80.0, 120.0)
    if len(rows):
        gx, gy = from_screenshot_rc(rows.mean(), cols.mean())
        T.check("typing a cursor location in the panel moves the drawn cursor: %d changed pixels centred at (%.1f, %.1f), expected (%.1f, %.1f)" % (len(rows), gx, gy, ex_, ey_), abs(gx - ex_) < 4 and abs(gy - ey_) < 4)
    else:
        T.check("typing a cursor location in the panel moves the drawn cursor", False, "no changed pixels")
    sp.pivot_point = 'CURSOR'
    v0 = vals()
    yield from typed("rotate", ['NINE', 'ZERO', 'RET'])
    v1 = vals()
    cx_a, cy_a = centre(v0)
    cx_b, cy_b = centre(v1)
    T.check("pivot 2D Cursor uses the typed location: the layer centre moved (%.1f, %.1f) -> (%.1f, %.1f)" % (cx_a, cy_a, cx_b, cy_b),
            abs(math.hypot(cx_b - 80, cy_b - 120) - math.hypot(cx_a - 80, cy_a - 120)) < 0.1 and abs(cx_b - cx_a) > 5)
    undo()
    yield 0.3
    sp.pivot_point = 'BOUNDING_BOX_CENTER'
    sp.cursor_location = (-5000.0, -5000.0)
    sp.show_region_ui = False

    # ---- Edit Mode of a mesh: the transform is a layer step, UVs untouched
    with ctx():
        bpy.ops.object.select_all(action='DESELECT')
        bpy.ops.mesh.primitive_cube_add()
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
    undo_push("edit mode cube")          # script operators push no undo step here: without it Ctrl+Z would go back before the cube
    import bmesh

    def uvs():
        o = bpy.context.view_layer.objects.active          # the object is looked up again: undo replaces it
        if o is None:
            return None
        bm_ = bmesh.from_edit_mesh(o.data)
        uvl_ = bm_.loops.layers.uv.verify()
        return [tuple(l[uvl_].uv) for f in bm_.faces for l in f.loops]
    uv_before = uvs()
    yield 0.4
    set_tool("builtin.move")
    yield 0.3
    v0 = vals()
    n0 = undo_pos()
    vis0 = undo_visible()
    T.log("INFO undo stack before the Edit Mode drag: %s" % undo_names())
    c0 = to_window(*centre())
    path = jump_first(steps((c0[0] + 80, c0[1] + 60), (c0[0] + 200, c0[1] + 60), 8))
    yield from drag(path)
    v1 = vals()
    T.log("INFO undo stack after the Edit Mode drag: %s" % undo_names())
    uv_after = uvs()
    n1 = undo_pos()
    T.check("Edit Mode: the layer moved (%+.2f px) and the UVs did not (max change %.2e)" % (v1["ox"] - v0["ox"], max(abs(a - b) for p, q in zip(uv_before, uv_after) for a, b in zip(p, q))),
            abs(v1["ox"] - v0["ox"]) > 5 and uv_before == uv_after)
    T.check("Edit Mode: exactly ONE new user visible undo step (%d; %d steps in all: the skipped layer step, the edit mesh step and what the undo system adds)" % (undo_visible() - vis0, n1[0] - n0[0]), undo_visible() - vis0 == 1)
    undo()
    yield 0.3
    T.log("INFO after the Edit Mode undo: active object %s, mode %s, undo position %s" % (
        getattr(bpy.context.view_layer.objects.active, "name", None), getattr(bpy.context.view_layer.objects.active, "mode", None), undo_pos()))
    T.check("Edit Mode: one Ctrl+Z restores the layer exactly and the object stays in Edit Mode (%s)" % getattr(bpy.context.view_layer.objects.active, "mode", None),
            same(vals(), v0, 1e-6) and getattr(bpy.context.view_layer.objects.active, "mode", None) == 'EDIT', "%s vs %s" % (vals(), v0))
    # refusals in Edit Mode
    def refuse(label, prep, undo_prep):
        prep()
        yield 0.3
        vb = vals()
        c0_ = to_window(*centre(vb))
        p_ = jump_first(steps((c0_[0] + 80, c0_[1] + 60), (c0_[0] + 200, c0_[1] + 60), 8))
        yield from drag(p_)
        r = None
        try:
            with ctx():
                r = bpy.ops.transform.translate(value=(5.0, 0.0, 0.0))
        except RuntimeError as e:
            r = "error: " + str(e).strip().splitlines()[-1]
        uv_now = uvs()
        T.check("%s: tweak drag and transform.translate change nothing (op: %s), UVs unchanged" % (label, r),
                same(vals(), vb, 1e-6) and uv_now == uv_before and (isinstance(r, str) and ('CANCELLED' in r or r.startswith("error")) or r == {'CANCELLED'}))
        undo_prep()
        yield 0.2
    yield from refuse("hidden layer", lambda: setl(visible=False), lambda: setl(visible=True))
    yield from refuse("locked layer", lambda: setl(locked=True), lambda: setl(locked=False))
    yield from refuse("group row active", lambda: op("bfa_layer_group_new", _flat="x_flat"), lambda: (undo(), None))
    with ctx():
        bpy.ops.object.mode_set(mode='OBJECT')
    # plain image
    plain = make_img("x_plain", 64, 64)
    set_pix(plain, np.zeros((64, 64, 4), np.float32))
    sp.image = plain
    yield 0.3
    with ctx():
        bpy.ops.object.mode_set(mode='EDIT')
    uv_before = uvs()
    r = None
    try:
        with ctx():
            r = bpy.ops.transform.translate(value=(0.1, 0.0, 0.0))
    except RuntimeError as e:
        r = "error: " + str(e).strip().splitlines()[-1]
    uv_now = uvs()
    T.check("plain image in View mode, mesh in Edit Mode: transform.translate result %s, UVs unchanged" % r, uv_now == uv_before and r == {'CANCELLED'})
    with ctx():
        bpy.ops.object.mode_set(mode='OBJECT')
    sp.image = bpy.data.images["x_flat"]       # looked up again: undo replaces datablocks
    yield 0.4

    # ---- screenshots: each gizmo on the rotated non-uniform layer, the UV editor's gizmo for comparison
    op("bfa_layer_set", _flat="x_flat", index=1, visible=True, locked=False, make_active=True,
       offset_x=START["offset_x"], offset_y=START["offset_y"], scale=START["scale"], scale_y=START["scale_y"], rotation=START["rotation"])
    undo_push("screenshots")
    yield 0.4
    T.check("the layer is back in its start state for the screenshots (%s)" % vals(), same(vals(), dict(ox=30.0, oy=20.0, sx=0.8, sy=0.5, r=0.35), 1e-5))
    set_tool("builtin.layer_transform")
    yield 0.5
    shot("tools_transform_on_rotated_nonuniform_layer")
    for tname in ("builtin.move", "builtin.rotate", "builtin.scale"):
        set_tool(tname)
        yield 0.5
        shot("tools_%s_on_rotated_nonuniform_layer" % tname.split(".")[1])
    with ctx():
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
    sp.mode = 'UV'
    yield 0.5
    for tname in ("builtin.move", "builtin.rotate", "builtin.scale"):
        set_tool(tname)
        yield 0.5
        shot("tools_uv_editor_%s" % tname.split(".")[1])
    sp.mode = 'VIEW'
    with ctx():
        bpy.ops.object.mode_set(mode='OBJECT')
    yield 0.3


run_gen(T, gen)
