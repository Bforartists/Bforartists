# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""The cage gizmo of the "Transform Layer" tool, driven with REAL events in a real window.

The tool is switched on through the tool system (wm.tool_set_by_id "builtin.layer_transform", the call the tool
bar button makes). The gizmo is then used with event_simulate: mouse move, press, drag, release on
  - the centre handle (move), a corner handle (uniform scale about the opposite corner), the rotate handle,
and for each drag the layer properties are read back and compared with what the geometry of the drag says;
one Ctrl+Z (ed.undo) must restore the values exactly and cost exactly one undo step (undo stack dump); Esc during
a drag must restore the values and push nothing. In Paint mode the same drag works; the cage is NOT there with
another tool, for a hidden layer, a locked layer, a group row, a plain image and in UV mode.
Pixel checks (not code reading): two screenshots of the editor, one with another tool (no cage) and one with the
Transform Layer tool; the layer is a magenta rectangle on a dark picture, so the layer mask is known from the first
shot, the cage pixels are the difference of the two. For the four sides of the (rotated) rectangle the mean position
of the cage line is compared with the edge of the drawn layer (tolerance 1.0 px) at zoom 1, zoom 2 and after a drag.
Pictures go to D:\\bfa_wt\\paint-spike\\tmp_xform\\shots\\ and are looked at by the author.
env FLOAT=0|1. Run windowed:  bforartists.exe --factory-startup --enable-event-simulate --python <this>.py
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("layer_gizmo")
SHOTS = r"D:\bfa_wt\paint-spike\tmp_xform2\shots"
os.makedirs(SHOTS, exist_ok=True)
CW, CH = 256, 192            # canvas
LW, LH = 128, 96             # layer image
START = dict(offset_x=30.0, offset_y=20.0, scale=0.8, rotation=0.35)


def build():
    flat = make_img("g_flat", CW, CH)
    set_pix(flat, np.zeros((CH, CW, 4), np.float32))
    base = make_img(".g_flat.base", CW, CH)
    top = make_img(".g_flat.top", LW, LH)
    yy, xx = np.mgrid[0:CH, 0:CW]
    b = np.zeros((CH, CW, 4), np.float32)
    b[..., 0] = 0.05 + 0.1 * xx / CW
    b[..., 1] = 0.08 + 0.05 * yy / CH
    b[..., 2] = 0.12
    b[..., 3] = 1
    t = np.zeros((LH, LW, 4), np.float32)
    t[...] = (1, 0, 1, 1)
    t[-18:, :18] = (1, 1, 1, 1)           # white square at the layer's top left (row 0 is the bottom: top = last rows)
    set_pix(base, b)
    set_pix(top, t)
    if FLT:
        flat.alpha_mode = base.alpha_mode = top.alpha_mode = 'PREMUL'
    flat["bfa_paint"] = {"version": 1, "active": 1, "count": 2, "layers": {
        "L000": {"image": base, "name": "base", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0},
        "L001": dict({"image": top, "name": "Badge", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0},
                     **START)}}
    flat.use_fake_user = True
    op("bfa_layers_flatten", "g_flat")
    return flat


def undo_pos():
    """(index of the active undo step, number of steps) from the undo stack dump. Undone steps stay in the list until
    the next push replaces them, so a plain count cannot tell a new step from a replaced one: use the active index."""
    path = os.environ["BFA_LAYERS_LOG"]
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="pos", filepath=path)
    lines = open(path).read().splitlines()
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    steps = [l for l in lines[start + 1:] if l.startswith("UNDOSTEP")]
    act = [i for i, l in enumerate(steps) if " active=1 " in l]
    return (act[0] if act else -1), len(steps)


def drag_threshold():
    """Pixels the mouse has to move after the press before the gizmo drag starts (the tweak starts at the first
    mouse move event beyond this distance, and the cage measures the drag from THERE)."""
    inp = bpy.context.preferences.inputs
    sysp = bpy.context.preferences.system
    return inp.drag_threshold_mouse * sysp.ui_scale * sysp.dpi / 72.0


def start_index(points):
    """Index of the path point where the gizmo drag starts (first point farther than the threshold from the press)."""
    thr = drag_threshold()
    for i, p in enumerate(points[1:], 1):
        if math.hypot(p[0] - points[0][0], p[1] - points[0][1]) > thr:
            return i
    return len(points) - 1


def lay(flat=None):
    return (flat or bpy.data.images["g_flat"]).bfa_layers.layers[1]


def values():
    l = lay()
    return dict(ox=l.offset[0], oy=l.offset[1], s=l.scale[0], sy=l.scale[1], r=l.rotation)


def close_vals(a, b, tol=1e-3):
    return all(abs(a[k] - b[k]) <= tol for k in a)


# ---- geometry of the cage in canvas pixels / window pixels ---------------------------------------------
def handle_px():
    v = bpy.context.preferences.view
    sysp = bpy.context.preferences.system
    return 0.15 * v.gizmo_size * sysp.ui_scale * sysp.dpi / 72.0


def zoom_of():
    z = S["space"].zoom
    return float(z[0]) if hasattr(z, "__len__") else float(z)


def to_window(px, py, zoom=None):
    """Canvas pixel (continuous, origin lower left of the picture) -> window pixel, the image drawing formula
    (image_instance.hh) with the picture centred (pan 0)."""
    z = zoom or zoom_of()
    r = S["region"]
    X = r.width / 2 + 0.5 + z * (px - 0.5 - CW / 2)
    Y = r.height / 2 + 0.5 + z * (py - 0.5 - CH / 2)
    return r.x + X, r.y + Y


def cage_corners(v=None):
    v = v or values()
    cx, cy = LW / 2 + v["ox"], LH / 2 + v["oy"]
    c, s = math.cos(v["r"]), math.sin(v["r"])
    out = {}
    for name, (sx, sy) in dict(tr=(1, 1), tl=(-1, 1), bl=(-1, -1), br=(1, -1)).items():
        lx, ly = sx * LW / 2 * v["s"], sy * LH / 2 * v["sy"]
        out[name] = (cx + c * lx - s * ly, cy + s * lx + c * ly)
    return (cx, cy), out


def ev(t, val, x, y, **kw):
    S["win"].event_simulate(type=t, value=val, x=int(round(x)), y=int(round(y)), **kw)


def drag(points, release=True, hold_between=0.05, **mod):
    """Generator: mouse move to points[0], press, move through the rest, release. Real events. `mod` = modifier
    keywords of event_simulate (shift=True ...), sent with every event of the drag."""
    x, y = points[0]
    if mod.get("shift"):
        # The Shift KEY event first, as a real keyboard sends it: modifier flags on the mouse events alone do not reach the
        # cage's modal (measured: the corner scaled non-uniformly although every event carried Shift).
        ev('LEFT_SHIFT', 'PRESS', x, y, **mod)
        yield 0.2
    ev('MOUSEMOVE', 'NOTHING', x, y, **mod)
    yield 0.25
    ev('MOUSEMOVE', 'NOTHING', x + 0.0, y + 0.0, **mod)
    yield 0.1
    ev('LEFTMOUSE', 'PRESS', x, y, **mod)
    yield 0.1
    for (x, y) in points[1:]:
        ev('MOUSEMOVE', 'NOTHING', x, y, **mod)
        yield hold_between
    if release:
        ev('LEFTMOUSE', 'RELEASE', x, y, **mod)
        if mod.get("shift"):
            yield 0.15
            ev('LEFT_SHIFT', 'RELEASE', x, y)
        yield 0.3


def steps(a, b, n=8):
    """Points from a to b as whole window pixels (what an event carries), so the expectations use the true positions."""
    return [(round(a[0] + (b[0] - a[0]) * i / n), round(a[1] + (b[1] - a[1]) * i / n)) for i in range(n + 1)]


def jump_first(pts, jump=16):
    """Make the first move after the press a jump of `jump` pixels (more than any drag threshold) along the path, so
    the drag starts at a known point: the gizmo starts the drag at the first mouse move beyond the threshold."""
    x0, y0 = pts[0]
    x1, y1 = pts[1]
    d = math.hypot(x1 - x0, y1 - y0)
    if d >= jump or d == 0:
        return pts
    ux, uy = (x1 - x0) / d, (y1 - y0) / d
    j = (round(x0 + ux * jump), round(y0 + uy * jump))
    return [pts[0], j] + [p for p in pts[1:] if math.hypot(p[0] - x0, p[1] - y0) > jump + 2]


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
    """Rows and columns of the WINDOW region inside a screenshot of the area."""
    a, r = S["area"], S["region"]
    return r.y - a.y, r.y - a.y + r.height, r.x - a.x, r.x - a.x + r.width


def window_only(m):
    """The mask restricted to the WINDOW region, minus the rectangles of the other regions of the area (the toolbar,
    the tool header and the sidebar overlap the window region and change with the active tool)."""
    y0, y1, x0, x1 = region_rect()
    out = np.zeros_like(m)
    out[y0:y1, x0:x1] = m[y0:y1, x0:x1]
    a = S["area"]
    for r in a.regions:
        if r.type == 'WINDOW' or r.width <= 1 or r.height <= 1:
            continue
        out[max(r.y - a.y, 0):r.y - a.y + r.height, max(r.x - a.x, 0):r.x - a.x + r.width] = False
    return out


def cage_mask(label, thr=0.12):
    """Cage pixels = difference of a shot with the Sample tool and one with Transform Layer (WINDOW region only)."""
    set_tool("builtin.sample")
    yield 0.45
    a = shot(label + "_a_no_tool")
    set_tool("builtin.layer_transform")
    yield 0.6
    b = shot(label + "_b_tool")
    d = np.abs(a - b).max(axis=2) > thr
    return a, b, window_only(d)


def layer_mask(a):
    """The drawn layer: magenta and the white marker square (the dark picture has no channel above 0.3)."""
    m = (a[..., 0] > 0.85) & (a[..., 2] > 0.85)
    # (the 2D cursor, shown in View mode of a layered image since round 2, is parked far outside the picture in gen())
    return window_only(m)


def edge_report(label, a, m_cage, rot, tol=None):
    """Compare the mean cage line position on the four sides of the layer rectangle with the layer's drawn edge.
    The edges of the drawn layer come from the moments of its mask (centre = mean, width = sqrt(12 var) along the
    layer axes), not from the extreme pixels: at high zoom the picture is drawn in blocks of whole canvas pixels, whose
    staircase edge would put the extreme pixels up to one block outside the true edge."""
    z = zoom_of()
    tol = tol if tol is not None else 1.0 + 0.1 * z
    ys, xs = np.nonzero(layer_mask(a))
    T.check("%s: the layer is visible in the shot" % label, len(xs) > 500, "%d px" % len(xs))
    if len(xs) < 500:
        return
    c, s = math.cos(rot), math.sin(rot)
    # screenshot (col, row) -> window x = area.x + col; the pixel centre is col + 0.5
    pu = (xs + 0.5) * c + (ys + 0.5) * s
    pv = -(xs + 0.5) * s + (ys + 0.5) * c
    cu, cv = pu.mean(), pv.mean()
    w, h = math.sqrt(12 * pu.var()), math.sqrt(12 * pv.var())
    exp_w, exp_h = z * START_SCALE() * LW, z * START_SCALE() * LH
    T.check("%s: drawn layer size from the mask %.1f x %.1f px, from the properties %.1f x %.1f" % (label, w, h, exp_w, exp_h),
            abs(w - exp_w) < 1.5 and abs(h - exp_h) < 1.5)
    cy_, cx_ = np.nonzero(m_cage)
    T.check("%s: the cage is drawn (%d px differ from the shot without the tool)" % (label, len(cx_)), len(cx_) > 300, len(cx_))
    if len(cx_) < 300:
        return
    qu = (cx_ + 0.5) * c + (cy_ + 0.5) * s
    qv = -(cx_ + 0.5) * s + (cy_ + 0.5) * c
    res = {}
    for side, sel, ref, coord in (
            ("left", (np.abs(qv - cv) < 0.3 * h) & (np.abs(qu - (cu - w / 2)) < 5), cu - w / 2, qu),
            ("right", (np.abs(qv - cv) < 0.3 * h) & (np.abs(qu - (cu + w / 2)) < 5), cu + w / 2, qu),
            ("bottom", (np.abs(qu - cu) < 0.3 * w) & (np.abs(qv - (cv - h / 2)) < 5), cv - h / 2, qv),
            ("top", (np.abs(qu - cu) > 0.28 * w) & (np.abs(qu - cu) < 0.4 * w) & (np.abs(qv - (cv + h / 2)) < 5), cv + h / 2, qv)):
        if sel.sum() < 10:
            res[side] = None
            continue
        res[side] = float(coord[sel].mean() - ref)
    T.check("%s: cage line on the drawn layer edge on all sides (|mean offset| <= %.1f px): %s" % (
        label, tol, {k: (round(v, 2) if v is not None else None) for k, v in res.items()}),
        all(v is not None and abs(v) <= tol for v in res.values()))
    # the centre of the drawn rectangle against the cage centre from the properties
    (gx, gy), _c = cage_corners()
    wx, wy = to_window(gx, gy)
    mx, my = S["area"].x + float(xs.mean() + 0.5), S["area"].y + float(ys.mean() + 0.5)
    T.check("%s: centre of the drawn layer (%.2f, %.2f) = centre of the cage from the properties (%.2f, %.2f) within %.1f px" % (
        label, mx, my, wx, wy, tol), abs(mx - wx) <= tol and abs(my - wy) <= tol)


def START_SCALE():
    return values()["s"]


def cage_pixels_count(label):
    a, b, m = yield from cage_mask(label)
    return int(m.sum())


def count(sp_label):
    n = yield from cage_pixels_count(sp_label)
    return n


def gen():
    import bfa_paint_layers_spike as addon
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    sp = setup_editor('VIEW', ui=False)
    sp.cursor_location = (-5000.0, -5000.0)   # park the 2D cursor (drawn in View mode of a layered image) far away: its white ring would count as layer in the masks
    sp.show_region_toolbar = True
    sc = bpy.context.scene
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.display_settings.display_device = 'sRGB'
    flat = build()
    sp.image = flat
    with ctx():
        bpy.ops.image.view_all(fit_view=True)
    undo_push("g start")
    yield 0.6
    set_tool("builtin.layer_transform")
    yield 0.5
    tool = bpy.context.workspace.tools.from_space_image_mode('VIEW')
    T.check("the Transform Layer tool is the active tool (View mode)", tool is not None and tool.idname == "builtin.layer_transform",
            getattr(tool, "idname", None))
    T.log("INFO zoom %s handle px %.2f region %dx%d at %d,%d" % (zoom_of(), handle_px(), S["region"].width, S["region"].height, S["region"].x, S["region"].y))

    # ---- screenshots and the pixel check: zoom as fitted, zoom 2 (the zoom_ratio operator keeps the pan 0 after view_all)
    a, b, m = yield from cage_mask("zoom_fit")
    edge_report("zoom %.2f, layer rotated %.2f rad" % (zoom_of(), START["rotation"]), a, m, START["rotation"])
    with ctx():
        bpy.ops.image.view_zoom_ratio(ratio=1.0)
    yield 0.4
    a, b, m = yield from cage_mask("zoom_1")
    edge_report("zoom 1.00", a, m, START["rotation"])
    with ctx():
        bpy.ops.image.view_zoom_ratio(ratio=2.0)
    yield 0.4
    a, b, m = yield from cage_mask("zoom_2")
    edge_report("zoom 2.00", a, m, START["rotation"])
    with ctx():
        bpy.ops.image.view_zoom_ratio(ratio=1.0)
    yield 0.4

    # ---- centre handle: move
    v0 = values()
    (cx, cy), corners = cage_corners()
    c0 = to_window(cx, cy)
    n0 = undo_pos()
    z = zoom_of()
    target = (c0[0] + 36, c0[1] - 24)
    path = jump_first(steps(c0, target))
    k = start_index(path)         # the cage measures the drag from the point where the drag started
    ex, ey = (target[0] - path[k][0]) / z, (target[1] - path[k][1]) / z
    yield from drag(path)
    v1 = values()
    T.check("move (centre handle): offset follows the mouse (%.2f,%.2f), expected (%.2f,%.2f) = the mouse path from the point where the drag started (step %d of %d)" % (
        v1["ox"] - v0["ox"], v1["oy"] - v0["oy"], ex, ey, k, len(path) - 1),
        abs(v1["ox"] - v0["ox"] - ex) < 0.6 and abs(v1["oy"] - v0["oy"] - ey) < 0.6)
    T.check("move: scale and rotation unchanged", abs(v1["s"] - v0["s"]) < 1e-6 and abs(v1["r"] - v0["r"]) < 1e-6)
    n1 = undo_pos()
    T.check("move: exactly ONE user undo step (a layer step that is skipped + the memfile step) for the whole drag (active step %d -> %d)" % (n0[0], n1[0]), n1[0] - n0[0] == 2)
    undo()
    yield 0.3
    T.check("move: ONE Ctrl+Z restores all values exactly", close_vals(values(), v0, 1e-6), "%s vs %s" % (values(), v0))
    redo()
    yield 0.3
    T.check("move: redo brings the moved values back", close_vals(values(), v1, 1e-4))
    undo()
    yield 0.3

    # ---- Esc during a drag restores and pushes nothing
    v0 = values()
    n0 = undo_pos()
    pts = jump_first(steps(c0, (c0[0] + 40, c0[1] + 30)))
    x, y = pts[0]
    ev('MOUSEMOVE', 'NOTHING', x, y)
    yield 0.3
    ev('LEFTMOUSE', 'PRESS', x, y)
    yield 0.1
    for (x, y) in pts[1:]:
        ev('MOUSEMOVE', 'NOTHING', x, y)
        yield 0.05
    mid = values()
    T.check("Esc test: the layer moved while dragging", abs(mid["ox"] - v0["ox"]) > 10, "%s" % mid)
    ev('ESC', 'PRESS', x, y)
    yield 0.1
    ev('ESC', 'RELEASE', x, y)
    yield 0.2
    ev('LEFTMOUSE', 'RELEASE', x, y)
    yield 0.4
    v1 = values()
    T.check("Esc during the drag restores the values (within 1e-3 px)", close_vals(v1, v0, 1e-3), "%s vs %s" % (v1, v0))
    n1 = undo_pos()
    T.check("Esc during the drag pushes no undo step (active step %d -> %d, %d steps)" % (n0[0], n1[0], n1[1]), n1 == n0)

    # ---- corner handle: uniform scale about the opposite corner
    v0 = values()
    (cx, cy), corners = cage_corners(v0)
    tr = to_window(*corners["tr"])
    bl_canvas = corners["bl"]
    outward = (math.cos(v0["r"] + math.atan2(LH, LW)), math.sin(v0["r"] + math.atan2(LH, LW)))
    p_end = (tr[0] + outward[0] * 40, tr[1] + outward[1] * 40)
    n0 = undo_pos()
    path = jump_first(steps(tr, p_end, 10))
    k = start_index(path)
    yield from drag(path, shift=True)     # Shift = uniform for the drag (like the stencil / mask cage)
    v1 = values()
    pivot = to_window(*bl_canvas)
    expect = v0["s"] * math.hypot(p_end[0] - pivot[0], p_end[1] - pivot[1]) / math.hypot(path[k][0] - pivot[0], path[k][1] - pivot[1])
    T.check("scale (corner handle, Shift): both scales scaled by the same factor (%.4f, %.4f)" % (v1["s"], v1["sy"]), abs(v1["s"] / v0["s"] - v1["sy"] / v0["sy"]) < 1e-3)
    T.check("scale (corner handle): scale %.3f -> %.3f, expected %.3f (distance to the opposite corner, from the drag start point)" % (v0["s"], v1["s"], expect),
            abs(v1["s"] - expect) / expect < 0.04)
    T.check("scale: rotation unchanged", abs(v1["r"] - v0["r"]) < 1e-4)
    _c, corners1 = cage_corners(v1)
    d = math.hypot(corners1["bl"][0] - bl_canvas[0], corners1["bl"][1] - bl_canvas[1])
    T.check("scale: the OPPOSITE corner stays where it was (moved %.3f canvas px)" % d, d < 0.5)
    n1 = undo_pos()
    T.check("scale: exactly ONE user undo step (a layer step that is skipped + the memfile step) (active step %d -> %d)" % (n0[0], n1[0]), n1[0] - n0[0] == 2)
    undo()
    yield 0.3
    T.check("scale: ONE Ctrl+Z restores all values exactly", close_vals(values(), v0, 1e-6), "%s vs %s" % (values(), v0))

    # ---- corner handle WITHOUT Shift: both axes follow the mouse independently, the opposite corner stays
    v0 = values()
    (cx, cy), corners = cage_corners(v0)
    tr = to_window(*corners["tr"])
    bl_canvas = corners["bl"]
    ux, uy = math.cos(v0["r"]), math.sin(v0["r"])            # layer X axis on the canvas
    vx, vy = -math.sin(v0["r"]), math.cos(v0["r"])           # layer Y axis
    p_end = (tr[0] + ux * 50, tr[1] + uy * 50)               # outward along X only: X grows, Y must not
    path = jump_first(steps(tr, p_end, 10))
    yield from drag(path)
    v1 = values()
    T.check("corner handle, no Shift, drag along the layer X axis: X scale grows (%.3f -> %.3f), Y scale unchanged (%.4f -> %.4f)" % (
        v0["s"], v1["s"], v0["sy"], v1["sy"]), v1["s"] > v0["s"] * 1.05 and abs(v1["sy"] - v0["sy"]) < 0.06 * v0["sy"])   # measured 3.4 %: the press point is not exactly on the corner
    _c, corners1 = cage_corners(v1)
    d = math.hypot(corners1["bl"][0] - bl_canvas[0], corners1["bl"][1] - bl_canvas[1])
    shot("round2_cage_rotated_nonuniform_x%.2f_y%.2f" % (v1["s"], v1["sy"]))   # picture for the report (look at it)
    T.check("corner handle, no Shift: the opposite corner stays (moved %.3f canvas px)" % d, d < 0.5)
    undo()
    yield 0.3
    T.check("corner no Shift: Ctrl+Z restores", close_vals(values(), v0, 1e-6), "%s vs %s" % (values(), v0))

    # ---- edge handle (top edge midpoint): ONLY the Y scale changes, the bottom edge stays
    v0 = values()
    (cx, cy), _c = cage_corners(v0)
    top_mid = (cx + vx * LH / 2 * v0["sy"], cy + vy * LH / 2 * v0["sy"])
    bot_mid = (cx - vx * LH / 2 * v0["sy"], cy - vy * LH / 2 * v0["sy"])
    top_w = to_window(*top_mid)
    p_end = (top_w[0] + vx * 40, top_w[1] + vy * 40)
    path = jump_first(steps(top_w, p_end, 10))
    k = start_index(path)
    n0 = undo_pos()
    yield from drag(path)
    v1 = values()
    piv = to_window(*bot_mid)
    proj = lambda p: (p[0] - piv[0]) * vx + (p[1] - piv[1]) * vy
    expect = v0["sy"] * proj(p_end) / proj(path[k])
    T.check("edge handle (top): Y scale %.4f -> %.4f, expected %.4f (distance to the bottom edge)" % (v0["sy"], v1["sy"], expect), abs(v1["sy"] - expect) / expect < 0.04)
    T.check("edge handle: X scale and rotation unchanged (%.5f -> %.5f)" % (v0["s"], v1["s"]), abs(v1["s"] - v0["s"]) < 1e-4 and abs(v1["r"] - v0["r"]) < 1e-4)
    cb = (v1["ox"] + LW / 2, v1["oy"] + LH / 2)
    bot1 = (cb[0] - vx * LH / 2 * v1["sy"], cb[1] - vy * LH / 2 * v1["sy"])
    d = math.hypot(bot1[0] - bot_mid[0], bot1[1] - bot_mid[1])
    T.check("edge handle: the OPPOSITE edge stays where it was (moved %.3f canvas px)" % d, d < 0.5)
    n1 = undo_pos()
    T.check("edge handle: exactly ONE user undo step (active step %d -> %d)" % (n0[0], n1[0]), n1[0] - n0[0] == 2)
    undo()
    yield 0.3
    T.check("edge handle: Ctrl+Z restores", close_vals(values(), v0, 1e-6), "%s vs %s" % (values(), v0))

    # ---- rotate handle
    v0 = values()
    (cx, cy), _c = cage_corners(v0)
    cwin = to_window(cx, cy)
    z = zoom_of()
    r_dist = z * v0["s"] * LH / 2 + 1.5 * handle_px()
    ux, uy = -math.sin(v0["r"]), math.cos(v0["r"])        # the "up" axis of the cage in window pixels
    h0 = (cwin[0] + ux * r_dist, cwin[1] + uy * r_dist)
    phi = 0.5
    pts = []
    for i in range(11):
        ang = math.atan2(h0[1] - cwin[1], h0[0] - cwin[0]) + phi * i / 10
        rad = math.hypot(h0[0] - cwin[0], h0[1] - cwin[1])
        pts.append((round(cwin[0] + rad * math.cos(ang)), round(cwin[1] + rad * math.sin(ang))))
    n0 = undo_pos()
    pts = jump_first(pts)
    k = start_index(pts)
    expect_dr = (math.atan2(pts[-1][1] - cwin[1], pts[-1][0] - cwin[0]) -
                 math.atan2(pts[k][1] - cwin[1], pts[k][0] - cwin[0]))    # the mouse turned this far after the drag started
    yield from drag(pts)
    v1 = values()
    dr = v1["r"] - v0["r"]
    T.check("rotate (handle above the cage): rotation changed by %.3f rad, expected %.3f (the mouse turned %.3f counter clockwise, %.3f of it before the drag started)" % (
        dr, expect_dr, phi, phi - expect_dr), abs(dr - expect_dr) < 0.015)
    T.check("rotate: scale and offset unchanged (pivot is the layer centre)", abs(v1["s"] - v0["s"]) < 1e-5 and abs(v1["ox"] - v0["ox"]) < 1e-3 and abs(v1["oy"] - v0["oy"]) < 1e-3, "%s vs %s" % (v1, v0))
    n1 = undo_pos()
    T.check("rotate: exactly ONE user undo step (a layer step that is skipped + the memfile step) (active step %d -> %d)" % (n0[0], n1[0]), n1[0] - n0[0] == 2)
    # shot of the rotated layer (the picture the author looks at) and the pixel check after the drag
    a, b, m = yield from cage_mask("after_rotate_drag")
    edge_report("after the rotate drag (rot %.2f)" % v1["r"], a, m, v1["r"])
    undo()
    yield 0.3
    T.check("rotate: ONE Ctrl+Z restores all values exactly", close_vals(values(), v0, 1e-6), "%s vs %s" % (values(), v0))

    # ---- Paint mode: same tool, same drag
    sp.mode = 'PAINT'
    yield 0.4
    set_tool("builtin.layer_transform")
    yield 0.5
    tool = bpy.context.workspace.tools.from_space_image_mode('PAINT')
    T.check("the Transform Layer tool can be the active tool in Paint mode", tool is not None and tool.idname == "builtin.layer_transform", getattr(tool, "idname", None))
    v0 = values()
    (cx, cy), _c = cage_corners(v0)
    c0 = to_window(cx, cy)
    path = jump_first(steps(c0, (c0[0] - 20, c0[1] + 14)))
    k = start_index(path)
    ex, ey = (path[-1][0] - path[k][0]) / zoom_of(), (path[-1][1] - path[k][1]) / zoom_of()
    n0 = undo_pos()
    yield from drag(path)
    v1 = values()
    n1 = undo_pos()
    T.check("Paint mode: the drag is exactly ONE user undo step (a layer step that is skipped + the memfile step) (active step %d -> %d)" % (n0[0], n1[0]), n1[0] - n0[0] == 2)
    T.check("Paint mode: the centre handle moves the layer by (%.2f, %.2f), expected (%.2f, %.2f)" % (v1["ox"] - v0["ox"], v1["oy"] - v0["oy"], ex, ey),
            abs(v1["ox"] - v0["ox"] - ex) < 0.6 and abs(v1["oy"] - v0["oy"] - ey) < 0.6, "%s vs %s" % (v1, v0))
    undo()
    yield 0.3
    T.check("Paint mode: ONE Ctrl+Z restores the values exactly", close_vals(values(), v0, 1e-6), "%s vs %s" % (values(), v0))
    sp.mode = 'VIEW'
    yield 0.4
    set_tool("builtin.layer_transform")
    yield 0.4

    # ---- no cage: hidden layer, locked layer, group row, plain image, UV mode
    base_n = yield from count("state_normal")
    T.check("reference: the cage is drawn in the normal state (%d px)" % base_n, base_n > 300)
    flat = bpy.data.images["g_flat"]
    lay().visible = False
    yield 0.2
    n = yield from count("state_hidden")
    T.check("no cage for a hidden layer (%d px)" % n, n < 40)
    lay().visible = True
    lay().locked = True
    yield 0.2
    n = yield from count("state_locked")
    T.check("no cage for a locked layer (%d px)" % n, n < 40)
    lay().locked = False
    op("bfa_layer_group_new", "g_flat")
    yield 0.3
    n = yield from count("state_group")
    T.check("no cage while a group row is active (%d px)" % n, n < 40)
    undo()
    yield 0.4
    plain = make_img("g_plain", CW, CH)
    set_pix(plain, np.full((CH, CW, 4), 0.4, np.float32))
    sp.image = plain
    yield 0.3
    n = yield from count("state_plain")
    T.check("no cage on a plain (not layered) image (%d px)" % n, n < 40)
    sp.image = bpy.data.images["g_flat"]
    yield 0.3
    n = yield from count("state_back")
    T.check("the cage is back after switching to the layered image again (%d px)" % n, n > 300)
    sp.mode = 'UV'
    yield 0.4
    shot("state_uv")      # the picture the author looks at: UV mode, no cage
    # In UV mode the Transform Layer tool is not in the tool list, so the tool system links no cage group.
    tool = bpy.context.workspace.tools.from_space_image_mode('UV')
    T.check("UV mode: the Transform Layer tool is not the active tool there", tool is None or tool.idname != "builtin.layer_transform", getattr(tool, "idname", None))
    sp.mode = 'VIEW'
    yield 0.3


    # ======================================================================= review round: more drags
    sp.mode = 'VIEW'
    sp.image = bpy.data.images["g_flat"]
    with ctx():
        bpy.ops.image.view_zoom_ratio(ratio=1.0)
    set_tool("builtin.layer_transform")
    yield 0.6

    # ---- another corner handle: the bottom left one, the top right corner stays
    v0 = values()
    (cx, cy), corners = cage_corners(v0)
    bl = to_window(*corners["bl"])
    tr_canvas = corners["tr"]
    inward = (math.cos(v0["r"] + math.atan2(LH, LW) + math.pi), math.sin(v0["r"] + math.atan2(LH, LW) + math.pi))
    p_end = (bl[0] + inward[0] * 30, bl[1] + inward[1] * 30)       # away from the centre: bigger
    path = jump_first(steps(bl, p_end, 10))
    n0 = undo_pos()
    yield from drag(path)
    v1 = values()
    _c, corners1 = cage_corners(v1)
    d = math.hypot(corners1["tr"][0] - tr_canvas[0], corners1["tr"][1] - tr_canvas[1])
    T.check("bottom left corner handle: scale %.3f -> %.3f (bigger), the OPPOSITE corner (top right) stays (moved %.3f canvas px)" % (v0["s"], v1["s"], d),
            v1["s"] > v0["s"] * 1.05 and d < 0.5)
    T.check("bottom left corner handle: one user undo step", undo_pos()[0] - n0[0] == 2)
    undo()
    yield 0.3
    T.check("bottom left corner handle: one Ctrl+Z restores", close_vals(values(), v0, 1e-6))

    # ---- right click cancels like Esc
    v0 = values()
    n0 = undo_pos()
    cwin = to_window(cx, cy)
    pts = jump_first(steps(cwin, (cwin[0] + 40, cwin[1] + 30)))
    x, y = pts[0]
    ev('MOUSEMOVE', 'NOTHING', x, y)
    yield 0.3
    ev('LEFTMOUSE', 'PRESS', x, y)
    yield 0.1
    for (x, y) in pts[1:]:
        ev('MOUSEMOVE', 'NOTHING', x, y)
        yield 0.05
    T.check("right click test: the layer moved while dragging", abs(values()["ox"] - v0["ox"]) > 10)
    ev('RIGHTMOUSE', 'PRESS', x, y)
    yield 0.1
    ev('RIGHTMOUSE', 'RELEASE', x, y)
    yield 0.2
    ev('LEFTMOUSE', 'RELEASE', x, y)
    yield 0.5
    T.check("right click during the drag restores the values", close_vals(values(), v0, 1e-3), "%s vs %s" % (values(), v0))
    T.check("right click during the drag pushes no undo step", undo_pos() == n0)

    # ---- the stack cannot change during a drag: a layer operator is refused while the cage is modal, and the Esc
    # restore writes the dragged layer only
    fb = make_stack_three()
    sp.image = fb
    with ctx():
        bpy.ops.image.view_zoom_ratio(ratio=1.0)
    set_tool("builtin.layer_transform")
    undo_push("three start")
    yield 0.6
    def v3(i):
        l = bpy.data.images["g_three"].bfa_layers.layers[i]
        return (round(l.offset[0], 3), round(l.offset[1], 3), round(l.scale[0], 4), round(l.scale[1], 4), round(l.rotation, 4))
    t2_0, t3_0 = v3(2), v3(3)
    l2 = bpy.data.images["g_three"].bfa_layers.layers[2]
    c2 = to_window(l2.image.size[0] / 2 + l2.offset[0], l2.image.size[1] / 2 + l2.offset[1])
    pts = jump_first(steps(c2, (c2[0] + 30, c2[1])))
    x, y = pts[0]
    ev('MOUSEMOVE', 'NOTHING', x, y)
    yield 0.3
    ev('LEFTMOUSE', 'PRESS', x, y)
    yield 0.1
    for (x, y) in pts[1:]:
        ev('MOUSEMOVE', 'NOTHING', x, y)
        yield 0.05
    refused = {}
    for name, kw in (("bfa_layer_delete", dict(index=0)), ("bfa_layer_move", dict(index=1, direction=1)),
                     ("bfa_layer_new", {}), ("bfa_layer_transform_clear", dict(index=3))):
        refused[name] = err_of2(lambda: op(name, "g_three", **kw))
    T.check("layer operators are refused while the cage is dragged: %s" % {k: (v or "RAN")[:60] for k, v in refused.items()},
            all(v is not None and "Finish the transform" in v for v in refused.values()))
    ev('ESC', 'PRESS', x, y)
    yield 0.1
    ev('ESC', 'RELEASE', x, y)
    yield 0.2
    ev('LEFTMOUSE', 'RELEASE', x, y)
    yield 0.5
    T.check("Esc restores the dragged layer", v3(2) == t2_0, "%s vs %s" % (v3(2), t2_0))
    T.check("the layer that was never dragged keeps its values", v3(3) == t3_0, "%s vs %s" % (v3(3), t3_0))
    # the layer operators work again after the drag
    T.check("layer operators work again after the drag", err_of2(lambda: op("bfa_layer_set", "g_three", index=1, name="again")) is None)

    # ---- Edit Mode: the active object is a mesh in Edit Mode (edit mesh undo type would be picked by a plain undo push)
    sp.image = bpy.data.images["g_flat"]
    with ctx():
        bpy.ops.image.view_zoom_ratio(ratio=1.0)
    set_tool("builtin.layer_transform")
    bpy.ops.mesh.primitive_cube_add()
    cube = bpy.context.active_object
    cube_name = cube.name
    with bpy.context.temp_override(window=S["win"], active_object=cube, object=cube):
        bpy.ops.object.mode_set(mode='EDIT')
    undo_push("edit start")
    yield 0.6
    T.check("the mesh is in Edit Mode", cube.mode == 'EDIT', cube.mode)
    v0 = values()
    (cx, cy), _c = cage_corners(v0)
    c0 = to_window(cx, cy)
    n0 = undo_pos()
    yield from drag(jump_first(steps(c0, (c0[0] + 40, c0[1] + 25))))
    v1 = values()
    n1 = undo_pos()
    T.check("Edit Mode: the drag moved the layer", abs(v1["ox"] - v0["ox"]) > 10, "%s -> %s" % (v0, v1))
    T.check("Edit Mode: the drag is ONE user undo step (active step %d -> %d)" % (n0[0], n1[0]), n1[0] - n0[0] == 2)
    undo()
    yield 0.4
    T.check("Edit Mode: ONE Ctrl+Z restores the layer exactly", close_vals(values(), v0, 1e-6), "%s vs %s" % (values(), v0))
    redo()
    yield 0.4
    T.check("Edit Mode: Ctrl+Shift+Z brings the drag back", close_vals(values(), v1, 1e-4))
    undo()
    yield 0.3
    # a layer operator in Edit Mode (it has its own push, the same path the cage uses now)
    n0 = undo_pos()
    op("bfa_layer_set", "g_flat", index=1, offset_x=5.0)
    T.check("Edit Mode: bfa_layer_set is one user undo step", undo_pos()[0] - n0[0] == 2)
    undo()
    yield 0.3
    T.check("Edit Mode: its undo restores the layer", close_vals(values(), v0, 1e-6), "%s vs %s" % (values(), v0))
    cube = bpy.data.objects.get(cube_name)
    bpy.context.view_layer.objects.active = cube
    with bpy.context.temp_override(window=S["win"], active_object=cube, object=cube):
        bpy.ops.object.mode_set(mode='OBJECT')
    yield 0.4

    # ---- pixel aspect 1 x 2: a rotate drag changes the rotation only, not the scale
    fa = make_aspect_flat()
    sp.image = fa
    with ctx():
        bpy.ops.image.view_all(fit_view=True)
    set_tool("builtin.layer_transform")
    undo_push("aspect start")
    yield 0.6
    def va():
        l = bpy.data.images["g_aspect"].bfa_layers.layers[1]
        return dict(ox=l.offset[0], oy=l.offset[1], s=l.scale[0], sy=l.scale[1], r=l.rotation)
    v0 = va()
    z = zoom_of()
    r = S["region"]
    aspy = 2.0
    def to_win_asp(px, py):
        X = r.width / 2 + 0.5 + z * (px - 0.5 - CW / 2)
        Y = r.height / 2 + 0.5 + z * aspy * (py - 0.5 - CH / 2)
        return r.x + X, r.y + Y
    cxa, cya = LW / 2 + v0["ox"], LH / 2 + v0["oy"]
    cwin = to_win_asp(cxa, cya)
    r_dist = z * aspy * v0["s"] * LH / 2 + 1.5 * handle_px()
    h0 = (cwin[0], cwin[1] + r_dist)
    pts = []
    for i in range(11):
        ang = math.pi / 2 + 0.6 * i / 10
        rad = r_dist
        pts.append((round(cwin[0] + rad * math.cos(ang)), round(cwin[1] + rad * math.sin(ang))))
    pts[0] = (round(h0[0]), round(h0[1]))
    pts = jump_first(pts)
    yield from drag(pts)
    v1 = va()
    T.check("aspect 1x2: the rotate drag leaves the scale alone (%.4f -> %.4f)" % (v0["s"], v1["s"]), abs(v1["s"] - v0["s"]) < 1e-4)
    T.check("aspect 1x2: the rotate drag leaves the offset alone", abs(v1["ox"] - v0["ox"]) < 1e-3 and abs(v1["oy"] - v0["oy"]) < 1e-3)
    T.check("aspect 1x2: the rotation changed in the direction of the mouse (%.3f rad)" % (v1["r"] - v0["r"]), v1["r"] - v0["r"] > 0.15)
    undo()
    yield 0.3
    T.check("aspect 1x2: ONE Ctrl+Z restores", abs(va()["r"] - v0["r"]) < 1e-6 and abs(va()["s"] - v0["s"]) < 1e-6)
    # and a scale drag on the same image still scales
    v0 = va()
    c, s_ = math.cos(v0["r"]), math.sin(v0["r"])
    trc = (cxa + c * LW / 2 * v0["s"] - s_ * LH / 2 * v0["s"], cya + s_ * LW / 2 * v0["s"] + c * LH / 2 * v0["s"])
    tr = to_win_asp(*trc)
    path = jump_first(steps(tr, (tr[0] + 30, tr[1] + 30 * aspy / 2), 10))
    yield from drag(path)
    T.check("aspect 1x2: a corner drag still scales (%.3f -> %.3f)" % (v0["s"], va()["s"]), va()["s"] > v0["s"] * 1.05)
    undo()
    yield 0.3

    # ---- fix round 9 item 2: the same on the GLOBAL cage (the axis aligned box). The rotate handle drags in the stretched space
    # of the editor (pixel aspect 1 x 2), where a rotation of the screen is no rotation of the canvas pixels (S^-1 R S): the Global
    # path decomposed that into a SHEAR and baked the layer. A pure rotate, a pure move and a uniform scale must never shear.
    bpy.context.scene.bfa_layer_orientation = 'GLOBAL'
    bpy.context.scene.bfa_layer_auto_apply = False
    undo_push("aspect global start")
    yield 0.5
    v0 = va()
    size0 = tuple(bpy.data.images["g_aspect"].bfa_layers.layers[1].image.size)
    cwin = to_win_asp(cxa, cya)
    r_dist = z * aspy * v0["s"] * LH / 2 + 1.5 * handle_px()
    pts = []
    for i in range(11):
        ang = math.pi / 2 + 0.6 * i / 10
        pts.append((round(cwin[0] + r_dist * math.cos(ang)), round(cwin[1] + r_dist * math.sin(ang))))
    pts = jump_first(pts)
    yield from drag(pts)
    yield 0.3
    v1 = va()
    size1 = tuple(bpy.data.images["g_aspect"].bfa_layers.layers[1].image.size)
    T.check("aspect 1x2, GLOBAL cage: the rotate drag rotates the layer (%.3f rad)" % (v1["r"] - v0["r"]), v1["r"] - v0["r"] > 0.15)
    T.check("aspect 1x2, GLOBAL cage: the rotate drag does NOT bake the layer (image %s, was %s)" % (size1, size0), size1 == size0)
    T.check("aspect 1x2, GLOBAL cage: the rotate drag leaves scale (%.6f, %.6f) and offset (%.4f, %.4f) alone, bit exact" % (v1["s"], v1["sy"], v1["ox"], v1["oy"]),
            v1["s"] == v0["s"] and v1["sy"] == v0["sy"] and v1["ox"] == v0["ox"] and v1["oy"] == v0["oy"])
    undo()
    yield 0.3
    T.check("aspect 1x2, GLOBAL cage: ONE Ctrl+Z restores", va() == v0)
    # a scale by the top right corner of the box: no shear, no bake, the rotation of the start stays exactly
    v0 = va()
    trc = (cxa + LW / 2 * v0["s"], cya + LH / 2 * v0["s"])
    tr = to_win_asp(*trc)
    path = jump_first(steps(tr, (tr[0] + 30, tr[1] + 30 * aspy / 2), 10))
    yield from drag(path)
    yield 0.3
    v1 = va()
    size1 = tuple(bpy.data.images["g_aspect"].bfa_layers.layers[1].image.size)
    T.check("aspect 1x2, GLOBAL cage: a corner drag scales (follows the mouse, an unrotated layer stays a rectangle) (%.3f -> %.3f, y %.3f -> %.3f), rotation %r -> %r exactly, not baked (image %s)" % (v0["s"], v1["s"], v0["sy"], v1["sy"], v0["r"], v1["r"], size1),
            v1["s"] > v0["s"] * 1.05 and v1["sy"] > v0["sy"] * 1.02 and v1["r"] == v0["r"] and size1 == size0)
    undo()
    yield 0.3
    # a move by the middle of the box
    v0 = va()
    cw0 = to_win_asp(cxa, cya)
    path = jump_first(steps(cw0, (cw0[0] + 40, cw0[1] + 25), 8))
    yield from drag(path)
    yield 0.3
    v1 = va()
    T.check("aspect 1x2, GLOBAL cage: a move changes the offset only (%.2f, %.2f -> %.2f, %.2f), scale and rotation bit exact, not baked" % (v0["ox"], v0["oy"], v1["ox"], v1["oy"]),
            abs(v1["ox"] - v0["ox"]) > 5 and v1["s"] == v0["s"] and v1["sy"] == v0["sy"] and v1["r"] == v0["r"] and tuple(bpy.data.images["g_aspect"].bfa_layers.layers[1].image.size) == size0)
    undo()
    yield 0.3
    bpy.context.scene.bfa_layer_orientation = 'LOCAL'
    sp.mode = 'VIEW'
    yield 0.3


def err_of2(fn):
    try:
        fn()
        return None
    except RuntimeError as e:
        return str(e).strip().splitlines()[-1]


def make_stack_three():
    """base + two layers (t2 active, t3 above) of 128x96, all placed, for the stack change test."""
    flat = make_img("g_three", CW, CH)
    set_pix(flat, np.zeros((CH, CW, 4), np.float32))
    base = make_img(".g_three.base", CW, CH)
    b = np.zeros((CH, CW, 4), np.float32)
    b[..., :3] = 0.15
    b[..., 3] = 1
    set_pix(base, b)
    L = lambda im, n, **kw: dict({"image": im, "name": n, "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0}, **kw)
    layers = {"L000": L(base, "base")}
    for i, col in ((1, (1, 0, 1, 1)), (2, (0, 1, 1, 1)), (3, (1, 1, 0, 1))):
        im = make_img(".g_three.t%d" % i, 128, 96)
        a = np.zeros((96, 128, 4), np.float32)
        a[...] = col
        set_pix(im, a)
        layers["L%03d" % i] = L(im, "t%d" % i, offset_x=15.0 * i, offset_y=8.0 * i, scale=0.8, rotation=0.1 * i)
    if FLT:
        for g in layers.values():
            g["image"].alpha_mode = 'PREMUL'
        flat.alpha_mode = 'PREMUL'
    flat["bfa_paint"] = {"version": 1, "active": 2, "count": 4, "layers": layers}
    flat.use_fake_user = True
    op("bfa_layers_flatten", "g_three")
    return flat


def make_aspect_flat():
    flat = build_named("g_aspect")
    flat.display_aspect = (1.0, 2.0)
    return flat


def build_named(name):
    flat = make_img(name, CW, CH)
    set_pix(flat, np.zeros((CH, CW, 4), np.float32))
    base = make_img(".%s.base" % name, CW, CH)
    top = make_img(".%s.top" % name, LW, LH)
    b = np.zeros((CH, CW, 4), np.float32)
    b[..., :3] = 0.15
    b[..., 3] = 1
    t = np.zeros((LH, LW, 4), np.float32)
    t[...] = (1, 0, 1, 1)
    set_pix(base, b)
    set_pix(top, t)
    if FLT:
        flat.alpha_mode = base.alpha_mode = top.alpha_mode = 'PREMUL'
    flat["bfa_paint"] = {"version": 1, "active": 1, "count": 2, "layers": {
        "L000": {"image": base, "name": "base", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0},
        "L001": {"image": top, "name": "Badge", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0,
                 "offset_x": 40.0, "offset_y": 30.0, "scale": 0.8, "rotation": 0.0}}}
    flat.use_fake_user = True
    op("bfa_layers_flatten", name)
    return flat


run_gen(T, gen)

