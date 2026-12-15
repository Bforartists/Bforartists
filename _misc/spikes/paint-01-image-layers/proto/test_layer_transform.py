# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Layer transform operators (native): Apply Transform, Clear Transform, Fit to Canvas, Flip, their refusals,
their undo steps and the way forward the paint refusal names.

Independent reference: the placement is computed again in numpy from the layer pixels (nothing of the C++ is
used): the layer centre at size / 2 + offset, scale and rotation about the centre, bilinear filtering of the
premultiplied pixels (byte layers filtered in linear light, edge clamped, a pixel the layer does not cover is
transparent), integer offsets without scale and rotation are copied pixel for pixel. Checks per case:
  1. the native flatten of the stack equals the numpy blend of that placement (tolerance TOL_REF);
  2. Apply Transform: the layer image has the canvas size, holds the numpy placement (TOL_REF), offset, scale and
     rotation are back to 0 / 1 / 0, the picture after (native refresh) equals the picture before (TOL_APPLY);
  3. ONE Ctrl+Z undoes Apply (the step before it, a marker edit, stays), Ctrl+Shift+Z redoes it, pixels and
     stack exactly.
Then Clear, Fit (3 modes), Flip (2 directions) against the numpy reference, the refusals, the paint refusal
message and a stroke after Apply, and every operator called while a brush stroke runs.
env FLOAT=0|1. Run windowed:  bforartists.exe --factory-startup --enable-event-simulate --python <this>.py
Tolerances: TOL_REF = 1.5/255 byte (premultiplied difference), 3e-4 float; TOL_APPLY = 2/255 byte (the layer is
stored in 8 bit after the resample, one rounding step more than the flat), 1e-4 float.
"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("layer_transform")
FW, FH = 96, 64
TOL_REF = 3e-4 if FLT else 1.5 / 255
TOL_APPLY = 1e-4 if FLT else 2.0 / 255


# ---- numpy reference -----------------------------------------------------------------------------------
def srgb_to_lin(c):
    c = np.asarray(c, np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(c):
    c = np.maximum(np.asarray(c, np.float64), 0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def place_ref(top, fw, fh, offset_x=0.0, offset_y=0.0, scale=1.0, rotation=0.0, scale_y=None):
    """The layer `top` (h, w, 4) placed on a (fh, fw) canvas, in the storage convention (byte straight,
    float premultiplied). Written from the definition in FORMAT.md, not from the C++."""
    ox, oy, s, rot = offset_x, offset_y, scale, rotation
    sy = s if scale_y is None else scale_y   # scale is in the layer's own axes (scale, rotate, move)
    lh, lw = top.shape[:2]
    ys, xs = np.mgrid[0:fh, 0:fw].astype(np.float64)
    px, py = xs + 0.5, ys + 0.5
    pcx, pcy = lw / 2 + ox, lh / 2 + oy
    c, sn = np.cos(rot), np.sin(rot)
    lx = (c * (px - pcx) + sn * (py - pcy)) / s + lw / 2
    ly = (-sn * (px - pcx) + c * (py - pcy)) / sy + lh / 2
    inside = (lx >= 0) & (ly >= 0) & (lx < lw) & (ly < lh)
    t = top.astype(np.float64)
    aligned = (s == 1 and sy == 1 and rot == 0 and ox == round(ox) and oy == round(oy))
    if aligned:
        ix = np.clip(np.floor(lx).astype(int), 0, lw - 1)
        iy = np.clip(np.floor(ly).astype(int), 0, lh - 1)
        smp = t[iy, ix]
        return np.where((inside & (smp[..., 3] > 0))[..., None], smp, 0.0)
    if FLT:
        pm = t
    else:
        a = t[..., 3:4]
        pm = np.concatenate([srgb_to_lin(t[..., :3]) * a, a], -1)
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
    if FLT:
        return np.where(ok, tt, 0.0)
    straight = lin_to_srgb(np.where(al > 0, tt[..., :3] / np.maximum(al, 1e-30), 0))
    return np.where(ok, np.concatenate([straight, al], -1), 0.0)


def over_ref(placed, base, opacity=1.0):
    """Mix blend of the placed layer over an opaque base, storage convention in and out."""
    a = placed[..., 3:4] * opacity
    if FLT:
        return np.concatenate([placed[..., :3] * opacity + (1 - a) * base[..., :3], a + base[..., 3:4] - a * base[..., 3:4]], -1)
    ba = base[..., 3:4]
    newp = placed[..., :3] * a + (1 - a) * base[..., :3] * ba
    na = a + ba - a * ba
    return np.concatenate([np.where(na > 0, newp / np.maximum(na, 1e-30), 0), na], -1)


def premul(px):
    """Compare in premultiplied form (a straight byte colour of a nearly transparent pixel means nothing)."""
    px = np.asarray(px, np.float64)
    if FLT:
        return px
    return np.concatenate([px[..., :3] * px[..., 3:4], px[..., 3:4]], -1)


def cmp_px(got, exp, tol):
    d = np.abs(premul(got) - premul(exp)).max(axis=2)
    return int((d > tol).sum()), float(d.max())


# ---- stacks ---------------------------------------------------------------------------------------------
def rnd_opaque(w, h, seed):
    rng = np.random.default_rng(seed)
    p = np.round(rng.random((h, w, 4)) * 255) / 255
    p[..., 3] = 1
    return p.astype(np.float32)


def top_pattern(w, h):
    """Varying alpha with a fully transparent block and opaque areas: the premultiplied filtering matters."""
    x = np.tile(np.linspace(0, 1, w), (h, 1))
    y = np.tile(np.linspace(0, 1, h)[:, None], (1, w))
    a = np.round(np.clip(0.3 + 0.7 * np.sin(x * 9) ** 2, 0, 1) * 255) / 255
    a[: h // 4, : w // 4] = 0
    a[-h // 5:, -w // 5:] = 1
    c = np.stack([x, y, 1 - x, a], -1).astype(np.float32)
    if FLT:
        c[..., :3] *= c[..., 3:4]
    return c


def make_hand_stack(tag, tw, th, tf=None, opacity=1.0):
    """Plain image `tag` with a stack made by hand: opaque base the size of the canvas and a top layer of any
    size (the way a script or an import makes other sized layers). Returns (flat, base_px, top_px)."""
    flat = make_img(tag, FW, FH)
    set_pix(flat, np.zeros((FH, FW, 4), np.float32))
    base = make_img(".%s.base" % tag, FW, FH)
    top = make_img(".%s.top" % tag, tw, th)
    bpx, tpx = rnd_opaque(FW, FH, 5), top_pattern(tw, th)
    set_pix(base, bpx)
    set_pix(top, tpx)
    if FLT:
        flat.alpha_mode = base.alpha_mode = top.alpha_mode = 'PREMUL'
    g = {"image": top, "name": "top", "visible": 1, "opacity": opacity, "blend": 0, "locked": 0, "reference": 0}
    g.update(tf or {})
    flat["bfa_paint"] = {"version": 1, "active": 1, "count": 2, "layers": {
        "L000": {"image": base, "name": "base", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0},
        "L001": g}}
    flat.use_fake_user = True
    op("bfa_layers_flatten", flat.name)
    return flat, bpx, tpx


def layer_img(flat, i):
    return bpy.data.images[describe(flat)["layers"][i][0]]


def tf_of(flat, i=1):
    t = describe(flat)["layers"][i]
    return dict(offset_x=t[7], offset_y=t[8], scale=t[9], rotation=t[10], scale_y=t[14])   # scale = X


def win_xy(u, v):
    r = S["region"]
    x, y = r.view2d.view_to_region(u, v, clip=False)
    return r.x + x, r.y + y


def ev(t, val, x, y):
    S["win"].event_simulate(type=t, value=val, x=int(x), y=int(y))


def real_stroke():
    """Generator: a stroke made with real mouse events across the middle of the picture."""
    x0, y0 = win_xy(0.2, 0.5)
    ev("MOUSEMOVE", "NOTHING", x0, y0)
    yield 0.2
    ev("LEFTMOUSE", "PRESS", x0, y0)
    yield 0.1
    for i in range(1, 15):
        x, y = win_xy(0.2 + 0.04 * i, 0.5 + 0.1 * np.sin(i / 3.0))
        ev("MOUSEMOVE", "NOTHING", x, y)
        yield 0.05
    ev("LEFTMOUSE", "RELEASE", x, y)
    yield 0.4


def err_of(fn):
    try:
        fn()
        return None
    except RuntimeError as e:
        return str(e).strip().splitlines()[-1]


CASES = [
    ("integer offset (13,-9)", dict(offset_x=13, offset_y=-9), (FW, FH)),
    ("fractional offset (10.5,3.25)", dict(offset_x=10.5, offset_y=3.25), (FW, FH)),
    ("scale 0.5", dict(scale=0.5), (FW, FH)),
    ("scale 1.7 (cropped at the edges)", dict(scale=1.7), (FW, FH)),
    ("rotation 30 deg", dict(rotation=0.5236), (FW, FH)),
    ("rotation 90 deg + offset (20,10)", dict(offset_x=20, offset_y=10, rotation=1.5708), (FW, FH)),
    ("combined scale 0.8, rot -20 deg, offset (-12.5, 7)", dict(scale=0.8, rotation=-0.349, offset_x=-12.5, offset_y=7), (FW, FH)),
    ("other size 48x32, no transform", dict(), (48, 32)),
    ("other size 150x40, wider than the canvas, offset (-20,0)", dict(offset_x=-20), (150, 40)),
    ("other size 64x48 with scale 1.3, rot 20 deg, offset (5,-4)", dict(scale=1.3, rotation=0.35, offset_x=5, offset_y=-4), (64, 48)),
    ("non-uniform scale (1.5, 0.6)", dict(scale=1.5, scale_y=0.6), (FW, FH)),
    ("non-uniform scale (0.7, 1.6), scale_y larger", dict(scale=0.7, scale_y=1.6, offset_x=4.5), (FW, FH)),
    ("non-uniform (1.4, 0.7) + rotation 30 deg + offset (6,-4)", dict(scale=1.4, scale_y=0.7, rotation=0.5236, offset_x=6, offset_y=-4), (FW, FH)),
    ("non-uniform (0.9, 1.3) + rotation 90 deg", dict(scale=0.9, scale_y=1.3, rotation=1.5708), (FW, FH)),
    ("other size 64x48, non-uniform (1.2, 0.8), rot -25 deg", dict(scale=1.2, scale_y=0.8, rotation=-0.436, offset_x=5, offset_y=-4), (64, 48)),
    ("opacity 0.6 layer, rotation 30 deg (opacity stays on the layer)", dict(rotation=0.5236, opacity=0.6), (FW, FH)),
]


def gen():
    import bfa_paint_layers_spike as addon
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    sp = setup_editor('VIEW', ui=True)
    # ------------------------------------------------------------------ Apply Transform, every case
    for ci, (label, tf, (tw, th)) in enumerate(CASES):
        tf = dict(tf)
        opacity = tf.pop("opacity", 1.0)
        tag = "ap%d" % ci
        flat, bpx, tpx = make_hand_stack(tag, tw, th, tf, opacity)
        sp.image = flat
        # the marker step: one undo of Apply must stop here
        op("bfa_layer_set", _flat=tag, index=0, name="base")
        yield 0.3
        ok = yield from wait_not_stale()
        T.check("%s: flat refreshed" % label, ok)
        ref = over_ref(place_ref(tpx, FW, FH, **tf), bpx, opacity)
        n, m = cmp_px(pix(flat), ref, TOL_REF)
        T.check("%s: native flatten equals the numpy reference of the placement" % label, n == 0, "%d px off, max %.5f" % (n, m))
        flat_before = pix(flat).copy()
        s_before = state(tag)
        layers_before = describe(flat)
        r = op("bfa_layer_transform_apply", _flat=tag, index=1)
        T.check("%s: Apply Transform runs" % label, 'FINISHED' in r, r)
        img = layer_img(flat, 1)
        T.check("%s: layer image has the canvas size" % label, tuple(img.size) == (FW, FH), tuple(img.size))
        T.check("%s: transform is back to identity" % label, tf_of(flat) == dict(offset_x=0, offset_y=0, scale=1.0, rotation=0.0, scale_y=1.0), tf_of(flat))
        n, m = cmp_px(pix(img), place_ref(tpx, FW, FH, **tf), TOL_REF)
        T.check("%s: layer pixels = numpy placement" % label, n == 0, "%d px off, max %.5f" % (n, m))
        refresh()
        n, m = cmp_px(pix(flat), flat_before, TOL_APPLY)
        T.check("%s: picture after Apply = picture before (tol %.5f)" % (label, TOL_APPLY), n == 0, "%d px off, max %.5f" % (n, m))
        s_after = state(tag)
        d = describe(flat)["layers"][1]
        T.check("%s: opacity / blend / name kept" % label, d[4] == opacity and d[5] == 0 and d[1] == "top", d)
        undo()
        flat = bpy.data.images[tag]
        e = diff_states(state(tag), s_before)
        T.check("%s: ONE undo restores layers, stack, picture exactly" % label, not e, e)
        T.check("%s: the step before (marker) is still there" % label, describe(flat) == layers_before)
        redo()
        flat = bpy.data.images[tag]
        e = diff_states(state(tag), s_after)
        T.check("%s: redo restores exactly" % label, not e, e)
        yield 0.05

    # ------------------------------------------------------------------ Clear / Fit / Flip on a canvas sized layer
    flat, bpx, tpx = make_hand_stack("misc", 48, 32)
    sp.image = flat
    undo_push("misc start")
    yield 0.3

    marker = [0]

    def one_step(tag, label, fn, expect_change=True):
        """The operator is ONE undo step: undo gets back to the state before it, not further."""
        marker[0] += 1
        want = "mark%d" % marker[0]
        op("bfa_layer_set", _flat=tag, index=0, name=want)              # marker step (changes no pixel)
        s_marker = state(tag)
        fn()
        s_after = state(tag)
        if expect_change:
            T.check("%s: changes something" % label, bool(diff_states(s_after, s_marker)))
        undo()
        e = diff_states(state(tag), s_marker)
        T.check("%s: one undo goes back to the state before it" % label, not e, e)
        redo()
        e = diff_states(state(tag), s_after)
        T.check("%s: redo restores exactly" % label, not e, e)
        undo()
        undo()
        T.check("%s: a second undo reaches the step before the marker" % label, describe(bpy.data.images[tag])["layers"][0][1] != want,
                describe(bpy.data.images[tag])["layers"][0][1])
        redo()
        redo()

    op("bfa_layer_set", _flat="misc", index=1, offset_x=7.5, offset_y=-3, scale=0.8, rotation=0.3)
    px_before_clear = pix(layer_img(flat, 1)).copy()
    one_step("misc", "Clear Transform", lambda: op("bfa_layer_transform_clear", _flat="misc", index=1))
    flat = bpy.data.images["misc"]
    T.check("Clear Transform: identity", tf_of(flat) == dict(offset_x=0, offset_y=0, scale=1.0, rotation=0.0, scale_y=1.0), tf_of(flat))
    T.check("Clear Transform: layer pixels untouched (nothing resampled)", np.array_equal(pix(layer_img(flat, 1)), px_before_clear))
    n0 = undo_step_count()
    r = str(op("bfa_layer_transform_clear", _flat="misc", index=1))
    n1 = undo_step_count()
    T.check("Clear on an untransformed layer is cancelled and pushes no undo step", 'CANCELLED' in r and n0 == n1, "%s %d->%d" % (r, n0, n1))
    # Fit / Fill / Center, with a layer that is turned and scaled before: the rotation is kept, Fit and Fill count the
    # bounding box of the turned layer, Center keeps scale and rotation. The sizes differ in aspect from the canvas
    # (96x64) so FIT and FILL give different numbers (a layer with the aspect of the canvas would give the same).
    fit_scales = {}
    for mode, (lw, lh), rot in (("FIT", (64, 32), 0.0), ("FILL", (64, 32), 0.0), ("CENTER", (64, 32), 0.0),
                                ("FIT", (40, 48), 0.0), ("FILL", (40, 48), 0.0),
                                ("FIT", (64, 32), 0.4), ("FILL", (64, 32), 0.4), ("CENTER", (64, 32), 0.4),
                                ("STRETCH", (64, 32), 0.0), ("STRETCH", (40, 48), 0.0)):
        f2, _b, t2 = make_hand_stack("fit_%s_%d_%d" % (mode, lw, int(rot * 10)), lw, lh)
        tag = f2.name
        sp.image = f2
        op("bfa_layer_set", _flat=tag, index=1, rotation=rot, offset_x=3, scale=0.8, scale_y=0.5)   # starts non-uniform
        op("bfa_layer_fit", _flat=tag, index=1, mode=mode)
        got = tf_of(f2)
        cs, sn = abs(math.cos(rot)), abs(math.sin(rot))
        bw, bh = lw * cs + lh * sn, lw * sn + lh * cs
        sx, sy = FW / bw, FH / bh
        want_s = {"FIT": min(sx, sy), "FILL": max(sx, sy), "CENTER": 0.8, "STRETCH": sx}[mode]
        # Fit and Fill make the layer uniform again, Center keeps the Y scale it had, Stretch scales each axis
        want_sy = {"FIT": want_s, "FILL": want_s, "CENTER": 0.5, "STRETCH": sy}[mode]
        want = dict(offset_x=(FW - lw) / 2, offset_y=(FH - lh) / 2, scale=want_s, rotation=rot, scale_y=want_sy)
        fit_scales[(mode, lw, rot)] = got["scale"]
        T.check("Fit %s %dx%d rot %.1f: offset, scale, rotation (rotation kept; scale %.4f)" % (mode, lw, lh, rot, want_s),
                all(abs(got[k] - want[k]) < 1e-4 for k in want), "%s want %s" % (got, want))
        yield 0.2
        ok = yield from wait_not_stale()
        ref = over_ref(place_ref(t2, FW, FH, **got), rnd_opaque(FW, FH, 5))
        n, m = cmp_px(pix(f2), ref, TOL_REF)
        T.check("Fit %s %dx%d rot %.1f: picture = numpy placement" % (mode, lw, lh, rot), ok and n == 0, "%d px off, max %.5f" % (n, m))
        T.check("Fit %s: layer image untouched (no resample)" % mode, tuple(layer_img(f2, 1).size) == (lw, lh))
        if mode == "FIT":
            # the placed layer lies inside the canvas, centred
            _ox, _oy = got["offset_x"] + lw / 2, got["offset_y"] + lh / 2
            T.check("Fit %s %dx%d rot %.1f: the layer centre is the canvas centre" % (mode, lw, lh, rot), abs(_ox - FW / 2) < 1e-4 and abs(_oy - FH / 2) < 1e-4)
    T.check("FIT and FILL differ for a layer that has another aspect than the canvas (%.3f vs %.3f; %.3f vs %.3f)" % (
        fit_scales[("FIT", 64, 0.0)], fit_scales[("FILL", 64, 0.0)], fit_scales[("FIT", 40, 0.0)], fit_scales[("FILL", 40, 0.0)]),
        fit_scales[("FIT", 64, 0.0)] < fit_scales[("FILL", 64, 0.0)] - 0.05 and fit_scales[("FIT", 40, 0.0)] < fit_scales[("FILL", 40, 0.0)] - 0.05)
    # ---- E: a picture of another aspect is added without resampling: own size, centred, uniformly scaled down only when larger
    for (sw, sh) in ((64, 32), (200, 50), (30, 90)):
        ef, _b, _t = make_hand_stack("aspect%d" % sw, 64, 48)
        sp.image = ef
        src = make_img("asrc%d" % sw, sw, sh)
        spx = top_pattern(sw, sh)
        set_pix(src, spx)
        spx = pix(src).copy()     # what the source image really holds (8-bit quantised for a byte image)
        op("bfa_layer_new_from_image", _flat=ef.name, source=src.name)
        n = len(describe(ef)["layers"])
        t = describe(ef)["layers"][n - 1]
        li = layer_img(ef, n - 1)
        T.check("add %dx%d image: the layer image keeps its own size %s" % (sw, sh, (sw, sh)), tuple(li.size) == (sw, sh), tuple(li.size))
        T.check("add %dx%d image: pixels are exactly the source (no resample)" % (sw, sh), np.array_equal(pix(li), spx))
        want_s = min(FW / sw, FH / sh) if (sw > FW or sh > FH) else 1.0
        got = (t[7], t[8], t[9], t[14])
        want = ((FW - sw) / 2, (FH - sh) / 2, want_s, want_s)
        T.check("add %dx%d: centred offset, uniform scale only if larger than the canvas (%s want %s)" % (sw, sh, tuple(round(v, 4) for v in got), tuple(round(v, 4) for v in want)),
                all(abs(a_ - b_) < 1e-4 for a_, b_ in zip(got, want)))
        yield 0.2
        ok = yield from wait_not_stale()
        below = over_ref(place_ref(pix(layer_img(ef, 1)), FW, FH), pix(layer_img(ef, 0)), 1.0)   # base + the hand made top layer
        ref = over_ref(place_ref(spx, FW, FH, offset_x=want[0], offset_y=want[1], scale=want_s), below, 1.0)
        n_, m_ = cmp_px(pix(ef), ref, TOL_REF)
        T.check("add %dx%d: the picture equals the numpy placement of the unresampled image" % (sw, sh), ok and n_ == 0, "%d px off, max %.5f" % (n_, m_))
    # resample=True (Paint Over reference layers) keeps the old behaviour: canvas size, no placement
    rf, _b, _t = make_hand_stack("resamp", 64, 48)
    sp.image = rf
    rsrc = make_img("rsrc", 30, 90)
    set_pix(rsrc, top_pattern(30, 90))
    op("bfa_layer_new_from_image", _flat=rf.name, source=rsrc.name, resample=True)
    rt = describe(rf)["layers"][-1]
    T.check("resample=True: layer image has the canvas size and no placement", tuple(layer_img(rf, len(describe(rf)["layers"]) - 1).size) == (FW, FH) and
            rt[7] == 0 and rt[8] == 0 and rt[9] == 1.0 and rt[14] == 1.0, (rt[7], rt[8], rt[9], rt[14]))
    # ---- format / compatibility of scale_y (FORMAT.md v1.4)
    fc, _b, _t = make_hand_stack("compat", 64, 48, dict(scale=0.9))          # an old file: no scale_y key
    sp.image = fc
    rl = fc.bfa_layers.layers[1]
    T.check("old stack without scale_y: RNA scale is (0.9, 0.9)", tuple(round(v, 5) for v in rl.scale) == (0.9, 0.9), tuple(rl.scale))
    op("bfa_layer_set", _flat="compat", index=1, name="x")                  # a native rewrite of a uniform stack
    g1 = fc["bfa_paint"]["layers"]["L001"]
    T.check("rewrite of a uniform stack writes no scale_y and keeps version 1", "scale_y" not in g1 and fc["bfa_paint"]["version"] == 1,
            (list(g1.keys()), fc["bfa_paint"]["version"]))
    op("bfa_layer_set", _flat="compat", index=1, scale=0.9, scale_y=0.5)
    g1 = fc["bfa_paint"]["layers"]["L001"]
    T.check("non-uniform scale stores scale_y and the stack becomes version 3", abs(g1["scale_y"] - 0.5) < 1e-6 and fc["bfa_paint"]["version"] == 3,
            (g1.get("scale_y"), fc["bfa_paint"]["version"]))
    T.check("RNA reads (0.9, 0.5)", tuple(round(v, 5) for v in fc.bfa_layers.layers[1].scale) == (0.9, 0.5), tuple(fc.bfa_layers.layers[1].scale))
    fc.bfa_layers.layers[1].scale = (0.7, 0.7)
    T.check("RNA write of equal values removes scale_y", "scale_y" not in fc["bfa_paint"]["layers"]["L001"])
    op("bfa_layer_set", _flat="compat", index=1, scale=0.8)
    T.check("operator scale alone makes the layer uniform again and the stack returns to version 1",
            "scale_y" not in fc["bfa_paint"]["layers"]["L001"] and fc["bfa_paint"]["version"] == 1, fc["bfa_paint"]["version"])
    fc["bfa_paint"]["layers"]["L001"]["scale_y"] = 0.0                       # bad value written by a script
    T.check("a stored scale_y of 0 reads as the X scale", abs(fc.bfa_layers.layers[1].scale[1] - 0.8) < 1e-6, tuple(fc.bfa_layers.layers[1].scale))
    sp.image = flat
    yield 0.2
    one_step("misc", "Fit to Canvas", lambda: op("bfa_layer_fit", _flat="misc", index=1, mode='FILL'))

    # Flip: pixels mirrored about the layer centre, rotation turns the other way. A fresh stack per direction.
    for direction, fn in (("HORIZONTAL", np.fliplr), ("VERTICAL", np.flipud)):
        tag = "flip_" + direction
        ff, _b, _t = make_hand_stack(tag, 48, 32)
        sp.image = ff
        op("bfa_layer_set", _flat=tag, index=1, rotation=0.5, offset_x=4)
        before_px = pix(layer_img(ff, 1)).copy()
        one_step(tag, "Flip %s" % direction, lambda d=direction, t=tag: op("bfa_layer_flip", _flat=t, index=1, direction=d))
        ff = bpy.data.images[tag]
        after_px = pix(layer_img(ff, 1))
        T.check("Flip %s: pixels mirrored" % direction, np.array_equal(after_px, fn(before_px)))
        T.check("Flip %s: rotation negated" % direction, abs(tf_of(ff)["rotation"] + 0.5) < 1e-5, tf_of(ff))
        yield 0.2
        ok = yield from wait_not_stale()
        ref = over_ref(place_ref(fn(top_pattern(48, 32)), FW, FH, **tf_of(ff)), rnd_opaque(FW, FH, 5))
        n, m = cmp_px(pix(ff), ref, TOL_REF)
        T.check("Flip %s: picture is the mirrored layer, placed" % direction, ok and n == 0, "%d px off, max %.5f" % (n, m))
        # The visual flip is on the CANVAS axes: the placed layer after equals the placed layer before
        # mirrored about the vertical (HORIZONTAL) or horizontal (VERTICAL) line through the placed centre
        # (24 + 4, 16). The centre is a whole pixel, so the mirror maps pixel centres onto pixel centres.
        placed_after = place_ref(pix(layer_img(ff, 1)), FW, FH, **tf_of(ff))
        placed_before = place_ref(before_px, FW, FH, offset_x=4, rotation=0.5)
        cx, cy = 24 + 4, 16
        yy, xx = np.mgrid[0:FH, 0:FW]
        mx = np.clip(2 * cx - 1 - xx, 0, FW - 1) if direction == "HORIZONTAL" else xx
        my = np.clip(2 * cy - 1 - yy, 0, FH - 1) if direction == "VERTICAL" else yy
        # every canvas pixel whose mirror lies on the canvas, where the layer covers one of the two pixels
        raw_mx = 2 * cx - 1 - xx if direction == "HORIZONTAL" else xx
        raw_my = 2 * cy - 1 - yy if direction == "VERTICAL" else yy
        valid = (raw_mx >= 0) & (raw_mx < FW) & (raw_my >= 0) & (raw_my < FH)
        covered = valid & ((placed_after[..., 3] > 0) | (placed_before[..., 3] > 0)[my, mx])
        diff = np.abs(premul(placed_after) - premul(placed_before)[my, mx]).max(axis=2)[covered]
        # The mirror line goes through the centre of a whole pixel row/column (28, 16), so the mirror maps pixel centres
        # onto pixel centres and the two placed layers agree to float rounding: no tolerance beyond 1e-6.
        T.check("Flip %s: the picture is a flip on the canvas axes of the rotated layer (%d px compared, max difference %.2e)" % (
            direction, covered.sum(), diff.max()), covered.sum() > 500 and diff.max() < 1e-6, "median %.4f" % np.median(diff))

    # ------------------------------------------------------------------ copy on write, names, non-finite values
    ap, _b, tpx = make_hand_stack("cow_a", 96, 64, dict(offset_x=7.0, offset_y=-3.0, rotation=0.3, scale=0.8))
    sp.image = ap
    bp = ap.copy()
    bp.name = "cow_b"
    shared_im = ap["bfa_paint"]["layers"]["L001"]["image"]
    T.check("setup: cow_b shares the top layer image of cow_a (Image.copy)", bp["bfa_paint"]["layers"]["L001"]["image"] == shared_im)
    op("bfa_layers_flatten", "cow_b")
    undo_push("cow setup")
    b_before, top_before = pix(bpy.data.images["cow_b"]).copy(), pix(shared_im).copy()
    r = op("bfa_layer_transform_apply", _flat="cow_a", index=1)
    ap, bp = bpy.data.images["cow_a"], bpy.data.images["cow_b"]
    a_im = ap["bfa_paint"]["layers"]["L001"]["image"]
    b_im = bp["bfa_paint"]["layers"]["L001"]["image"]
    T.check("shared layer image: Apply gives cow_a a NEW image, cow_b keeps the shared one", a_im != b_im and b_im == shared_im, "%s / %s" % (a_im.name, b_im.name))
    T.check("shared layer image: the shared image's pixels are untouched", np.array_equal(pix(b_im), top_before))
    T.check("shared layer image: cow_b keeps its transform", abs(bp["bfa_paint"]["layers"]["L001"]["rotation"] - 0.3) < 1e-6)
    op("bfa_layers_flatten", "cow_b")
    T.check("shared layer image: cow_b's picture is unchanged", cmp_px(pix(bp), b_before, TOL_APPLY)[0] == 0)
    n, m = cmp_px(pix(a_im), place_ref(tpx, 96, 64, offset_x=7.0, offset_y=-3.0, rotation=0.3, scale=0.8), TOL_REF)
    T.check("shared layer image: cow_a's new image holds the placement", n == 0, "%d px, max %.5f" % (n, m))
    # a second Apply on cow_a (now unshared in practice, cow_a's image has one user) does nothing: identity
    undo()
    ap, bp = bpy.data.images["cow_a"], bpy.data.images["cow_b"]
    T.check("shared layer image: ONE undo gives cow_a the shared image back", ap["bfa_paint"]["layers"]["L001"]["image"] == bp["bfa_paint"]["layers"]["L001"]["image"] and abs(ap["bfa_paint"]["layers"]["L001"]["rotation"] - 0.3) < 1e-6)
    redo()
    # Flip on a shared image
    cp, _b, _t = make_hand_stack("cow_c", 48, 32, dict(rotation=0.4))
    sp.image = cp
    dp = cp.copy()
    dp.name = "cow_d"
    op("bfa_layers_flatten", "cow_d")
    d_before = pix(bpy.data.images["cow_d"]).copy()
    shared_px = pix(cp["bfa_paint"]["layers"]["L001"]["image"]).copy()
    op("bfa_layer_flip", _flat="cow_c", index=1, direction='HORIZONTAL')
    cp, dp = bpy.data.images["cow_c"], bpy.data.images["cow_d"]
    c_im, d_im = cp["bfa_paint"]["layers"]["L001"]["image"], dp["bfa_paint"]["layers"]["L001"]["image"]
    T.check("shared layer image: Flip gives cow_c a new image (flipped, its own size 48x32), cow_d keeps the shared one",
            c_im != d_im and tuple(c_im.size) == (48, 32) and np.array_equal(pix(c_im), np.fliplr(shared_px)) and np.array_equal(pix(d_im), shared_px))
    op("bfa_layers_flatten", "cow_d")
    T.check("shared layer image: Flip leaves cow_d's picture unchanged", cmp_px(pix(dp), d_before, TOL_APPLY)[0] == 0)
    # name drift: a layer image that is not shared keeps its name through Apply of another sized layer
    nm, _b, _t = make_hand_stack("cow_n", 48, 32, dict(rotation=0.2))
    sp.image = nm
    undo_push("name setup")
    old_name = nm["bfa_paint"]["layers"]["L001"]["image"].name
    op("bfa_layer_transform_apply", _flat="cow_n", index=1)
    new_name = bpy.data.images["cow_n"]["bfa_paint"]["layers"]["L001"]["image"].name
    T.check("Apply on a layer of another size keeps the image name (no .001 drift): %s -> %s" % (old_name, new_name), old_name == new_name)
    undo()
    T.check("... and undo brings the old image back under the same name", bpy.data.images["cow_n"]["bfa_paint"]["layers"]["L001"]["image"].name == old_name and
            tuple(bpy.data.images["cow_n"]["bfa_paint"]["layers"]["L001"]["image"].size) == (48, 32))
    redo()
    # non-finite offsets / rotation written by a script, a stored scale of 0
    for label, tfv in (("NaN offset", dict(offset_x=float('nan'))), ("inf rotation", dict(rotation=float('inf'))),
                       ("-inf offset y", dict(offset_y=float('-inf')))):
        tag = "nf_" + label.split()[0].lstrip("-")
        nf, _b, nt = make_hand_stack(tag, 96, 64, tfv)
        sp.image = nf
        before = float(pix(nf["bfa_paint"]["layers"]["L001"]["image"])[..., 3].sum())
        yield 0.2
        r = err_of(lambda: op("bfa_layer_transform_apply", _flat=tag, index=1))
        nf = bpy.data.images[tag]
        top = nf["bfa_paint"]["layers"]["L001"]["image"]
        after = float(pix(top)[..., 3].sum())
        ref = place_ref(nt, 96, 64)
        T.check("%s: Apply does not wipe the layer (alpha sum %.0f -> %.0f; non-finite values read as 0, so the placement is the default one)" % (label, before, after),
                after > 0.9 * float(ref[..., 3].sum()), r)
        rl = nf.bfa_layers.layers[1]
        rna = dict(offset_x=rl.offset[0], offset_y=rl.offset[1], scale=rl.scale[0], rotation=rl.rotation, scale_y=rl.scale[1])
        T.check("%s: the RNA properties read it as unplaced (the stored raw value is repaired on read; Apply says there is nothing to apply)" % label,
                rna == dict(offset_x=0, offset_y=0, scale=1.0, rotation=0.0, scale_y=1.0), rna)
    sc0, _b, _t = make_hand_stack("sc0", 48, 32, dict(scale=0.0))
    T.check("a stored scale of 0 reads as 1.0 in RNA, like the native reader and the drawing", abs(sc0.bfa_layers.layers[1].scale[0] - 1.0) < 1e-6, tuple(sc0.bfa_layers.layers[1].scale))

    # ------------------------------------------------------------------ refusals
    f3, _b, _t = make_hand_stack("refuse", 48, 32)
    sp.image = f3
    op("bfa_layer_set", _flat="refuse", index=1, locked=True, rotation=0.3)
    for name, kw in (("bfa_layer_transform_apply", {}), ("bfa_layer_transform_clear", {}), ("bfa_layer_fit", {}),
                     ("bfa_layer_flip", {})):
        e = err_of(lambda: op(name, _flat="refuse", index=1, **kw))
        T.check("%s refuses a locked layer" % name, e is not None and "locked" in e, e)
    op("bfa_layer_set", _flat="refuse", index=1, locked=False)
    # group row
    op("bfa_layer_group_new", _flat="refuse")
    gi = int(f3["bfa_paint"]["active"])
    T.check("the new group is the active entry", describe(f3)["layers"][gi][11] == 1, describe(f3)["layers"][gi])
    for name in ("bfa_layer_transform_apply", "bfa_layer_transform_clear", "bfa_layer_fit", "bfa_layer_flip"):
        e = err_of(lambda: op(name, _flat="refuse", index=gi))
        T.check("%s refuses a group row (says Select a layer)" % name, e is not None and "Select a layer" in e, e)
    # plain image
    plain = make_img("plain", 32, 32)
    for name in ("bfa_layer_transform_apply", "bfa_layer_transform_clear", "bfa_layer_fit", "bfa_layer_flip"):
        e = err_of(lambda: op(name, _flat="plain"))
        T.check("%s refuses a plain (not layered) image" % name, e is not None and "not layered" in e, e)
    # a layer that has no transform and the canvas size: nothing to apply, no undo step pushed
    f4, _b, _t = make_hand_stack("noop", FW, FH)
    sp.image = f4
    n0 = undo_step_count()
    r = None
    try:
        r = op("bfa_layer_transform_apply", _flat="noop", index=1)
    except RuntimeError as ex:
        r = str(ex)
    n1 = undo_step_count()
    T.check("Apply on an untransformed canvas sized layer is cancelled and pushes no undo step", 'CANCELLED' in str(r) and n1 == n0, "%s %d->%d" % (r, n0, n1))

    # ------------------------------------------------------------------ paint refusal names the way forward; paintable after Apply
    sp.mode = 'PAINT'
    pf = build_painting("pflat", 192, 3)
    sp.image = pf
    setup_paint_brush(30)
    act = int(pf["bfa_paint"]["active"])
    op("bfa_layer_set", _flat="pflat", index=act, rotation=0.4, scale=0.7, offset_x=10)
    undo_push("transformed")
    yield 0.4
    lay = layer_img(pf, act)
    before_px = pix(lay).copy()
    cap = r"D:\bfa_wt\paint-spike\tmp_xform\paint_refusal_console.txt"
    fd, fe = os.dup(1), os.dup(2)
    f = os.open(cap, os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
    sys.stdout.flush()
    os.dup2(f, 1)
    os.dup2(f, 2)
    try:
        yield from real_stroke()
        try:
            import ctypes
            ctypes.CDLL("ucrtbase").fflush(None)       # the C side buffers its console output
        except Exception:
            pass
    finally:
        os.dup2(fd, 1)
        os.dup2(fe, 2)
        os.close(f)
        os.close(fd)
        os.close(fe)
    changed = int((np.abs(pix(lay) - before_px).max(axis=2) > 0).sum())
    T.check("a stroke on a transformed layer is refused (layer pixels unchanged)", changed == 0, "%d px changed" % changed)
    # The warning of the refused stroke goes to the console (and the report popup): read what the console got.
    text = open(cap, errors="ignore").read()
    T.check("the refusal message names the way forward: Apply Transform", "Apply Transform" in text,
            text.strip().replace("\n", " | ")[-300:] or "nothing captured")
    op("bfa_layer_transform_apply", _flat="pflat", index=act)
    yield 0.3
    lay = layer_img(pf, act)
    before_px = pix(lay).copy()
    r = stroke(0.5, (1.0, 0.0, 0.0))
    yield 0.5
    changed = int((np.abs(pix(lay) - before_px).max(axis=2) > 0).sum())
    T.check("after Apply Transform the layer can be painted", changed > 50, "%d px changed" % changed)

    # a differently sized layer cannot be painted either, Apply Transform makes it paintable
    f5, _b, _t = make_hand_stack("odd", 64, 40)
    sp.image = f5
    lay = layer_img(f5, 1)
    before_px = pix(lay).copy()
    stroke(0.5, (0.0, 1.0, 0.0))
    yield 0.4
    T.check("a stroke on a differently sized layer is refused", int((np.abs(pix(lay) - before_px).max(axis=2) > 0).sum()) == 0)
    op("bfa_layer_transform_apply", _flat="odd", index=1)
    yield 0.3
    lay = layer_img(f5, 1)
    before_px = pix(lay).copy()
    stroke(0.5, (0.0, 1.0, 0.0))
    yield 0.5
    T.check("after Apply Transform the differently sized layer can be painted",
            int((np.abs(pix(lay) - before_px).max(axis=2) > 0).sum()) > 20)

    # ------------------------------------------------------------------ the operators while a brush stroke runs
    sf = build_painting("sflat", 256, 3)
    sp.image = sf
    setup_paint_brush(30)
    op("bfa_layer_set", _flat="sflat", index=0, rotation=0.3)
    undo_push("state0")
    yield 0.5
    r = S["region"]

    def win_xy(u, v):
        x, y = r.view2d.view_to_region(u, v, clip=False)
        return r.x + x, r.y + y

    def ev(t, val, x, y):
        S["win"].event_simulate(type=t, value=val, x=int(x), y=int(y))
    x0, y0 = win_xy(0.2, 0.5)
    ev('MOUSEMOVE', 'NOTHING', x0, y0)
    ev('LEFTMOUSE', 'PRESS', x0, y0)
    refused = {}
    seen = False
    for i in range(1, 25):
        x, y = win_xy(0.2 + 0.025 * i, 0.5 + 0.1 * np.sin(i / 3.0))
        ev('MOUSEMOVE', 'NOTHING', x, y)
        yield 0.05
        if i == 12:
            seen = any(len(w.modal_operators) for w in bpy.context.window_manager.windows)
            for name, kw in (("bfa_layer_transform_apply", dict(index=0)), ("bfa_layer_transform_clear", dict(index=0)),
                             ("bfa_layer_fit", dict(index=0)), ("bfa_layer_flip", dict(index=0))):
                refused[name] = err_of(lambda: op(name, _flat="sflat", **kw))
    ev('LEFTMOUSE', 'RELEASE', x, y)
    yield 0.8
    T.check("a stroke was running while the transform operators were called", seen)
    for name, e in refused.items():
        T.check("%s refused while a stroke runs" % name, e is not None and "running" in e, e)
    e = err_of(lambda: op("bfa_layer_transform_clear", _flat="sflat", index=0))
    T.check("Clear Transform works again after the stroke", e is None, e)


run_gen(T, gen)




