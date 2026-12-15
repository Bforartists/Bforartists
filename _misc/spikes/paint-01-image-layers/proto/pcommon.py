# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Shared helpers of the prototype tests. Run a test with

    bforartists.exe --factory-startup --enable-event-simulate --python <test>.py     (windowed, quits itself)

Every check prints a line "PASS <label> | <numbers>" or "FAIL <label> | <numbers>", the last line is
"SUMMARY <test>: <n> pass, <m> fail". Output also goes to D:\\bfa_wt\\paint-spike\\tmp\\proto\\<test>.txt.
"""
import bpy, numpy as np, os, sys, time, traceback

PL = r"D:\bfa_wt\paint-spike\src\_misc\spikes\paint-01-image-layers"
TMP = os.environ.get("BFA_TEST_OUT", r"D:\bfa_wt\paint-spike\tmp\proto")      # BFA_TEST_OUT: where the tests write (fix round 8: tmp_fix8\out)
os.makedirs(TMP, exist_ok=True)
for p in (PL + r"\py_layers", PL + r"\gpu"):
    if p not in sys.path:
        sys.path.insert(0, p)
os.environ.setdefault("BFA_LAYERS_LOG", os.path.join(TMP, "oplog.txt"))

FLT = os.environ.get("FLOAT", "0") == "1"
MODE = os.environ.get("MODE", "")


class Test:
    def __init__(self, name):
        self.name = name + ("_float" if FLT else "_byte") + (("_" + MODE) if MODE else "")
        self.out = os.path.join(TMP, self.name + ".txt")
        open(self.out, "w").close()
        self.npass = 0
        self.nfail = 0
        if os.path.exists(os.environ["BFA_LAYERS_LOG"]):
            os.remove(os.environ["BFA_LAYERS_LOG"])

    def log(self, *a):
        s = " ".join(str(x) for x in a)
        print("RESULT", s, flush=True)
        with open(self.out, "a") as f:
            f.write(s + "\n")

    def check(self, label, ok, detail=""):
        ok = bool(ok)
        if ok:
            self.npass += 1
        else:
            self.nfail += 1
        self.log("%s %s%s" % ("PASS" if ok else "FAIL", label, (" | " + str(detail)) if detail != "" else ""))
        return ok

    def done(self):
        self.log("SUMMARY %s: %d pass, %d fail" % (self.name, self.npass, self.nfail))


S = {}


def ctx():
    return bpy.context.temp_override(window=S["win"], area=S["area"], region=S["region"])


def setup_editor(mode='VIEW', ui=False):
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == 'VIEW_3D')
    area.type = 'IMAGE_EDITOR'
    sp = area.spaces.active
    sp.mode = mode
    sp.cursor_location = (-5000.0, -5000.0)   # round 2: View mode of a layered image draws the 2D cursor; park it off screen
    sp.show_region_ui = ui
    S.update(win=win, area=area, space=sp, region=next(r for r in area.regions if r.type == 'WINDOW'))
    return sp


def run_gen(test, gen_fn):
    """Run a generator test function: every `yield seconds` waits (the editor keeps running), the
    function finishing ends the test, the window quits."""
    g = gen_fn()
    st = {"splash": False}

    def tick():
        if not st["splash"]:
            st["splash"] = True
            w = bpy.context.window_manager.windows[0]
            w.event_simulate(type='MOUSEMOVE', value='NOTHING', x=5, y=5)
            w.event_simulate(type='ESC', value='PRESS', x=5, y=5)
            w.event_simulate(type='ESC', value='RELEASE', x=5, y=5)
            return 1.0
        try:
            return max(float(next(g)), 0.02)
        except StopIteration:
            pass
        except Exception:
            test.check("test script exception", False, traceback.format_exc().replace("\n", " | "))
        test.done()
        bpy.ops.wm.quit_blender()
        return None

    bpy.app.timers.register(tick, first_interval=1.0)


# ---- images ---------------------------------------------------------------------------------------
def pix(img):
    p = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(p)
    return p.reshape(img.size[1], img.size[0], 4)


def set_pix(img, arr):
    img.pixels.foreach_set(np.ascontiguousarray(arr, np.float32).ravel())
    img.update()


def make_img(name, w, h, flt=None):
    return bpy.data.images.new(name, w, h, alpha=True, float_buffer=FLT if flt is None else flt)


def gradient(w, h, seed=0):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    px = np.stack([xx / w, yy / h, 0.5 + 0.25 * np.sin(seed + xx / 9.0), np.ones_like(xx)], -1).astype(np.float32)
    return px


def random_layer(w, h, seed, hole=0.4, alpha=0.8):
    """Byte-exact random content with transparent holes. float images get premultiplied pixels."""
    rng = np.random.default_rng(seed)
    a = ((rng.random((h, w, 1)) > hole) * alpha).astype(np.float32)
    a = np.round(a * 255) / 255
    c = np.round(rng.random((h, w, 3)) * 255) / 255
    c = c.astype(np.float32)
    return np.concatenate([c * a if FLT else c, a], -1).astype(np.float32)


def op(_n, _flat="flat", **kw):
    with ctx():
        return getattr(bpy.ops.image, _n)(image=_flat, **kw)


def refresh():
    with ctx():
        return bpy.ops.image.bfa_layers_refresh()


def is_stale():
    """True when any layered flat is out of date (test helper operator: FINISHED = stale)."""
    with ctx():
        return 'FINISHED' in bpy.ops.image.bfa_layers_refresh(check_only=True)


def undo():
    with ctx():
        return bpy.ops.ed.undo()


def redo():
    with ctx():
        return bpy.ops.ed.redo()


def undo_push(msg):
    with ctx():
        return bpy.ops.ed.undo_push(message=msg)


def undo_step_count():
    path = os.environ["BFA_LAYERS_LOG"]
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="n", filepath=os.environ["BFA_LAYERS_LOG"])
    lines = open(path).read().splitlines()
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    return len([l for l in lines[start + 1:] if l.startswith("UNDOSTEP")])


# ---- stack description and state snapshots -------------------------------------------------------
def describe(flat):
    p = flat.get("bfa_paint")
    if p is None:
        return None
    out = []
    for i in range(p["count"]):
        g = p["layers"]["L%03d" % i]
        im = g.get("image")
        out.append((im.name if im else None, g["name"], int(g["visible"]), int(g["locked"]),
                    round(float(g["opacity"]), 6), int(g["blend"]), int(g["reference"]),
                    round(float(g.get("offset_x", 0)), 5), round(float(g.get("offset_y", 0)), 5),
                    round(float(g.get("scale", 1.0)), 5), round(float(g.get("rotation", 0.0)), 5),
                    int(g.get("group", 0)), int(g.get("level", 0)), int(g.get("expanded", 1)),
                    round(float(g.get("scale_y", g.get("scale", 1.0))), 5)))   # index 14: scale_y (absent = scale)
    return {"active": int(p["active"]), "layers": out}


def wait_not_stale(timeout=3.0, step=0.05):
    """Generator: wait for the lazy refresh (poll `check_only` until no flat is out of date), at most
    `timeout` seconds. `ok = yield from wait_not_stale()` gives True when the flat caught up by itself."""
    waited = 0.0
    while is_stale() and waited < timeout:
        yield step
        waited += step
    return not is_stale()


def state_lazy(flat_name="flat"):
    """Generator: state of the painting WITHOUT calling refresh. Waits for the lazy refresh to finish (the
    native timer, nothing else), then reads the stored flat as it is. `lazy_ok` is False when the flat was
    still out of date after the timeout. The numpy reference is computed from the layers like in `state`."""
    ok = yield from wait_not_stale()
    st = state(flat_name, do_refresh=False)
    st["lazy_ok"] = ok
    return st


def lazy_errors(st):
    """What a non-refreshing state says about itself: the lazy refresh finished, and the stored flat equals
    the numpy blend of its layers (only checkable where `reference_flat` can place the layers)."""
    errs = []
    if not st.get("lazy_ok", True):
        errs.append("stored flat still out of date after the wait: the lazy refresh did not run")
    if st.get("ref") is not None and st["flat"] is not None:
        n, m = ref_diff(st["flat"], st["ref"])
        if n:
            errs.append("stored flat (no refresh call) differs from the numpy blend of its layers: %d px (max %.5f)" % (n, m))
    return errs


def state(flat_name="flat", do_refresh=True):
    if do_refresh:
        refresh()
    flat = bpy.data.images.get(flat_name)
    st = {"stack": None, "layers": [], "flat": pix(flat).copy() if flat else None,
          "images": sorted(im.name for im in bpy.data.images)}
    d = describe(flat) if flat else None
    st["stack"] = d
    if d:
        for t in d["layers"]:
            im = bpy.data.images.get(t[0]) if t[0] else None      # a group has no image
            st["layers"].append(pix(im).copy() if im else None)
    # What the user sees (the editor draws the stack, never the stored picture) computed by the numpy
    # reference from the layer pixels and the stack alone: no native flatten, no refresh involved.
    # The reference places layers like FORMAT.md says (offset, scale, rotation about the layer centre,
    # bilinear on premultiplied pixels): see place_transformed.
    st["ref"] = None
    st["refreshed"] = do_refresh
    if flat and d and all((t[11] or bpy.data.images.get(t[0]) is not None) for t in d["layers"]):
        st["ref"] = reference_flat(flat)
    return st


def diff_states(got, exp):
    errs = []
    if got["stack"] != exp["stack"]:
        errs.append("stack %s != %s" % (got["stack"], exp["stack"]))
    if got["images"] != exp["images"]:
        errs.append("images got-only %s missing %s" % (sorted(set(got["images"]) - set(exp["images"])),
                                                         sorted(set(exp["images"]) - set(got["images"]))))
    if len(got["layers"]) == len(exp["layers"]):
        for i, (a, b) in enumerate(zip(got["layers"], exp["layers"])):
            if a is None or b is None or a.shape != b.shape:
                if not (a is None and b is None):
                    errs.append("layer %d missing/shape" % i)
                continue
            n = int((a != b).any(axis=2).sum())
            if n:
                errs.append("layer %d: %d px differ (max %.5f)" % (i, n, float(np.abs(a - b).max())))
    if got.get("ref") is not None and exp.get("ref") is not None and got["ref"].shape == exp["ref"].shape:
        worst = float(np.abs(got["ref"] - exp["ref"]).max())
        if worst > 0.0:
            errs.append("what the user sees (numpy reference of the stack): max diff %.6f" % worst)
    if got.get("refreshed") and got.get("ref") is not None and got["flat"] is not None:
        n, m = ref_diff(got["flat"], got["ref"])
        if n:
            errs.append("flat after refresh differs from the numpy reference: %d px (max %.5f)" % (n, m))
    if got["flat"] is not None and exp["flat"] is not None and got["flat"].shape == exp["flat"].shape:
        n = int((got["flat"] != exp["flat"]).any(axis=2).sum())
        if n:
            errs.append("flat: %d px differ (max %.5f)" % (n, float(np.abs(got["flat"] - exp["flat"]).max())))
    return errs


# ---- numpy reference blend (independent of the C++ code) ----------------------------------------------
def _blend(mode, cb, cs):
    if mode == 1: return cb + cs
    if mode == 2: return cb - cs
    if mode == 3: return cb * cs
    if mode == 4: return np.maximum(cb, cs)
    if mode == 5: return np.minimum(cb, cs)
    if mode == 18: return np.abs(cb - cs)
    cb = np.clip(cb, 0, 1); cs = np.clip(cs, 0, 1)
    if mode == 13: return cb + cs - cb * cs
    if mode == 8: return np.where(cb <= 0.5, 2 * cb * cs, cs + (2 * cb - 1) - cs * (2 * cb - 1))
    if mode == 9: return np.where(cs <= 0.5, 2 * cb * cs, cb + (2 * cs - 1) - cb * (2 * cs - 1))
    if mode == 19: return cb + cs - 2 * cb * cs
    return cs


def _srgb_to_lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _lin_to_srgb(c):
    c = np.maximum(c, 0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def place_transformed(px, ox, oy, s, rot, w, h, fl, sy=None, shear=0.0):
    """Layer pixels `px` (h', w', 4; byte straight / float premultiplied) placed on a (h, w) canvas with offset, scale
    and rotation about the layer CENTRE (the layer's lower left corner on the canvas origin before that), written
    from the definition in FORMAT.md and independent of the C++: bilinear filtering of the premultiplied pixels
    (byte layers in linear light, edge clamped), a pixel the layer does not cover is transparent. Integer offsets
    without scale and rotation are copied pixel for pixel. Same storage convention out as in. `s` is the X scale, `sy`
    the Y scale (None = same): scale is in the layer's own axes, the layer is scaled first, then rotated, then moved.
    Round 14: `shear` (RUNTIME only, never stored; the tests of the Global scale pass it): M = R(rot) * H(shear) * S(s, sy),
    H = [[1, shear], [0, 1]], so the sampling is S^-1 * H^-1 * R^-1 (written out here, not shared with the C++)."""
    sy = s if sy is None else sy
    lh, lw = px.shape[:2]
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float64)
    pxc, pyc = xs + 0.5, ys + 0.5
    pcx, pcy = lw / 2 + ox, lh / 2 + oy
    c, sn = np.cos(rot), np.sin(rot)
    rx = c * (pxc - pcx) + sn * (pyc - pcy)
    ry = -sn * (pxc - pcx) + c * (pyc - pcy)
    lx = (rx - shear * ry) / s + lw / 2
    ly = ry / sy + lh / 2
    inside = (lx >= 0) & (ly >= 0) & (lx < lw) & (ly < lh)
    t = px.astype(np.float64)
    if s == 1 and sy == 1 and rot == 0 and shear == 0 and ox == round(ox) and oy == round(oy):
        ix = np.clip(np.floor(lx).astype(int), 0, lw - 1)
        iy = np.clip(np.floor(ly).astype(int), 0, lh - 1)
        smp = t[iy, ix]
        return np.where((inside & (smp[..., 3] > 0))[..., None], smp, 0.0)
    if fl:
        pm = t
    else:
        a = t[..., 3:4]
        pm = np.concatenate([_srgb_to_lin(t[..., :3]) * a, a], -1)
    qx, qy = lx - 0.5, ly - 0.5
    x0, y0 = np.floor(qx).astype(int), np.floor(qy).astype(int)
    fx, fy = (qx - x0)[..., None], (qy - y0)[..., None]

    def tap(xx, yy):
        return pm[np.clip(yy, 0, lh - 1), np.clip(xx, 0, lw - 1)]
    t00, t10, t01, t11 = tap(x0, y0), tap(x0 + 1, y0), tap(x0, y0 + 1), tap(x0 + 1, y0 + 1)
    a_ = t00 + (t10 - t00) * fx
    b_ = t01 + (t11 - t01) * fx
    tt = a_ + (b_ - a_) * fy
    al = tt[..., 3:4]
    ok = inside[..., None] & (al > 0)
    if fl:
        return np.where(ok, tt, 0.0)
    straight = _lin_to_srgb(np.where(al > 0, tt[..., :3] / np.maximum(al, 1e-30), 0))
    return np.where(ok, np.concatenate([straight, al], -1), 0.0)


def place(px, ox, oy, w, h):
    """Layer pixels pasted into a transparent (h, w) canvas: lower left corner at (ox, oy) in flat pixels,
    anything outside the canvas is cut. Whole pixel offsets only."""
    if px.shape[:2] == (h, w) and ox == 0 and oy == 0:
        return px
    out = np.zeros((h, w, 4))
    lh, lw = px.shape[:2]
    x0, y0 = max(ox, 0), max(oy, 0)
    x1, y1 = min(ox + lw, w), min(oy + lh, h)
    if x1 > x0 and y1 > y0:
        out[y0:y1, x0:x1] = px[y0 - oy:y1 - oy, x0 - ox:x1 - ox]
    return out


def effective_params(p):
    """(visible, reference, opacity) of every entry of the stack group `p` with the groups above it applied
    (FORMAT.md v1.3, pass-through groups): written independently of the C++ code. A group follows its children
    in storage; walking backwards meets the group first."""
    n = p["count"]
    eff = [None] * n
    open_groups = []                       # (level, vis, ref, opacity)
    for i in range(n - 1, -1, -1):
        g = p["layers"]["L%03d" % i]
        level = int(g.get("level", 0))
        while open_groups and open_groups[-1][0] >= level:
            open_groups.pop()
        vis, ref, opa = bool(int(g.get("visible", 1))), bool(int(g.get("reference", 0))), float(g.get("opacity", 1.0))
        if open_groups:
            _l, pv, pr, po = open_groups[-1]
            vis, ref, opa = vis and pv, ref or pr, opa * po
        eff[i] = (vis, ref, opa)
        if int(g.get("group", 0)):
            open_groups.append((level, vis, ref, opa))
    return eff


def reference_flat(flat, is_float=None, shears=None):
    """Blend the stack of `flat` bottom to top in float64 (same layer sizes, no transforms).
    Returns an array in the storage convention of the flat (float premultiplied / byte straight)."""
    fl = FLT if is_float is None else is_float
    p = flat["bfa_paint"]
    h, w = flat.size[1], flat.size[0]
    acc = np.zeros((h, w, 4))
    eff = effective_params(p)
    for i in range(p["count"]):
        g = p["layers"]["L%03d" % i]
        e_vis, e_ref, e_op = eff[i]
        if int(g.get("group", 0)):
            continue
        if not e_vis or e_ref or e_op <= 0 or g.get("image") is None:
            continue
        px = place_transformed(pix(g["image"]).astype(np.float64), float(g.get("offset_x", 0)), float(g.get("offset_y", 0)),
                               float(g.get("scale", 1.0)), float(g.get("rotation", 0.0)), w, h, fl,
                               sy=float(g.get("scale_y", g.get("scale", 1.0))), shear=float((shears or {}).get(i, 0.0)))
        a = px[..., 3:4]
        op_ = e_op
        cs = np.where(a > 0, px[..., :3] / np.maximum(a, 1e-30), 0) if fl else px[..., :3]
        as_ = a * op_
        ps = cs * as_
        ab = acc[..., 3:4]
        pp = acc[..., :3]
        if int(g["blend"]) == 0:
            newp = ps + (1 - as_) * pp
        else:
            cb = np.where(ab > 0, pp / np.maximum(ab, 1e-30), 0)
            B = _blend(int(g["blend"]), cb, cs)
            newp = np.where(ab > 0, (1 - as_) * pp + (1 - ab) * ps + as_ * ab * B, ps + (1 - as_) * pp)
        acc = np.concatenate([newp, as_ + ab - as_ * ab], -1)
    if fl:
        return acc
    a = acc[..., 3:4]
    rgb = np.where(a > 0, acc[..., :3] / np.maximum(a, 1e-30), 0)
    return np.concatenate([np.clip(rgb, 0, 1), np.clip(a, 0, 1)], -1)


def ref_diff(flat_px, ref):
    """(count of pixels off by more than the rounding of the storage type, max abs diff)."""
    tol = 1.5 / 255 if not FLT else 2e-4
    d = np.abs(flat_px.astype(np.float64) - ref)
    return int((d.max(axis=2) > tol).sum()), float(d.max())


# ---- painting ----------------------------------------------------------------------------------------
def setup_paint_brush(size=40):
    ts = bpy.context.scene.tool_settings
    ts.image_paint.mode = 'IMAGE'
    S["space"].mode = 'PAINT'
    with ctx():
        bpy.ops.wm.tool_set_by_id(name="builtin.brush")
        bpy.ops.brush.asset_activate(asset_library_type='ESSENTIALS', asset_library_identifier="",
                                     relative_asset_identifier="brushes/essentials_brushes-mesh_texture.blend/Brush/Paint Hard")
        bpy.ops.image.view_all(fit_view=True)
    br = ts.image_paint.brush
    br.size = size
    br.strength = 1.0


def stroke(vc, color):
    v2d = S["region"].view2d
    br = bpy.context.scene.tool_settings.image_paint.brush
    br.color = color
    pts = []
    for i in range(30):
        t = i / 29.0
        pts.append(v2d.view_to_region(0.15 + 0.7 * t, vc + 0.2 * np.sin(t * 12.0), clip=False))
    elems = [{"name": "", "is_start": i == 0, "location": (0, 0, 0), "mouse": p, "mouse_event": p,
              "pressure": 1.0, "size": 24.0, "time": i * 0.01, "x_tilt": 0.0, "y_tilt": 0.0}
             for i, p in enumerate(pts)]
    with ctx():
        return bpy.ops.paint.image_paint(stroke=elems)


def build_painting(flat_name="flat", size=256, nlayers=3, src_name="src_img"):
    """A layered painting made ONLY by native operators: make_layered, then new / new_from_image."""
    flat = make_img(flat_name, size, size)
    set_pix(flat, gradient(size, size))
    src = make_img(src_name, size, size)
    set_pix(src, random_layer(size, size, 3))
    op("bfa_make_layered", flat_name)
    for i in range(nlayers - 1):
        if i % 2 == 0:
            op("bfa_layer_new_from_image", flat_name, source=src_name)
        else:
            op("bfa_layer_new", flat_name)
    return flat
