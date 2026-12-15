# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Does the stored (flat) picture match what the editor draws on the GPU?
Every case is compared in six views: zoom 1 with the picture panned by 0, half a pixel in x, in y and in both,
and zoom 2 with pans 0 and (0.5, 0.5). Interior tolerance: 1/255 (what was measured).
For every case a two layer stack is built (opaque base + a transformed top layer), the editor shows the
stack (GPU path), the screen is captured; then the stack is flattened natively, the flat's pixels are copied
into a PLAIN image (no stack, ordinary drawing), that is shown and captured the same way. The two captures
go through the same colour management, so any difference comes from the flatten or the GPU compositing.
Cases: moved (integer, fractional), scaled down/up, rotated, other size, combined, with Mix and Multiply.
env FLOAT=0|1. Run with --enable-event-simulate. Result thresholds are printed with the numbers."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *
import harness as H

# BFA - round 14: BFA_CASESET=shear runs the same comparison for layers with a RUNTIME shear (the state of a Global scale in progress,
# set with `image.bfa_layer_test_shear`, never stored) AND checks the stored flat
# against the numpy reference of pcommon (place_transformed, written from the definition, not from the C++ code).
SHEAR = os.environ.get("BFA_CASESET", "") == "shear"
T = Test("flatten_vs_gpu_shear" if SHEAR else "flatten_vs_gpu")
W, HH = 256, 192
H.S = S  # share the window/area state


def rnd(w, h, seed):
    rng = np.random.default_rng(seed)
    p = np.round(rng.random((h, w, 4)) * 255) / 255
    p[..., 3] = 1
    return p.astype(np.float32)


def top_pattern(w, h):
    x = np.tile(np.linspace(0, 1, w), (h, 1))
    y = np.tile(np.linspace(0, 1, h)[:, None], (1, w))
    a = np.round(np.clip(0.35 + 0.65 * np.sin(x * 9) ** 2, 0, 1) * 255) / 255   # varying alpha: premult filtering matters
    c = np.stack([x, y, 1 - x, a], -1).astype(np.float32)
    if FLT:
        c[..., :3] *= c[..., 3:4]
    return c


def to_storage(px):
    """Opaque base: straight == premultiplied."""
    return px


CASES = [
    ("integer offset (17,-9)", dict(offset_x=17, offset_y=-9), (128, 128), 0),
    ("fractional offset (10.5,3.25)", dict(offset_x=10.5, offset_y=3.25), (128, 128), 0),
    ("scale 0.5", dict(scale=0.5), (128, 128), 0),
    ("scale 1.7", dict(scale=1.7), (96, 96), 0),
    ("rotation 30 deg", dict(rotation=0.5236), (128, 128), 0),
    ("rotation 90 deg + offset (40,30)", dict(offset_x=40, offset_y=30, rotation=1.5708), (128, 128), 0),
    ("other size 64x48 (no transform)", dict(), (64, 48), 0),
    ("other size 300x40 (wider than flat)", dict(offset_x=-20), (300, 40), 0),
    ("combined: scale 0.8, rot -20 deg, offset (-12.5, 7), size 100x70", dict(scale=0.8, rotation=-0.349, offset_x=-12.5, offset_y=7), (100, 70), 0),
    ("rotation 30 deg, Multiply", dict(rotation=0.5236), (128, 128), 3),
    ("scale 0.5 offset (3.5,0), Add", dict(scale=0.5, offset_x=3.5), (128, 128), 1),
    # layer groups (FORMAT.md v1.3): the top layer sits inside a group whose opacity is multiplied into it
    ("in a group of opacity 0.6, rotation 30 deg", dict(group_opacity=0.6, rotation=0.5236), (128, 128), 0),
    ("in a group of opacity 0.6, offset (5,5), Multiply", dict(group_opacity=0.6, offset_x=5, offset_y=5), (128, 128), 3),
]


SHEAR_CASES = [
    ("shear 0.4", dict(shear=0.4), (128, 128), 0),
    ("shear -0.7 + offset (12.5, -4)", dict(shear=-0.7, offset_x=12.5, offset_y=-4), (128, 128), 0),
    ("shear 0.5, rotation 30 deg", dict(shear=0.5, rotation=0.5236), (128, 128), 0),
    ("shear 0.3, scale 0.8 / 1.4, rotation -50 deg, size 100x70", dict(shear=0.3, scale=0.8, scale_y=1.4, rotation=-0.873, offset_x=-8.5, offset_y=6), (100, 70), 0),
    ("shear 1.2, scale 0.6, Multiply", dict(shear=1.2, scale=0.6, offset_x=30, offset_y=20), (128, 128), 3),
    ("shear -0.5, rotation 90 deg, in a group of opacity 0.6", dict(shear=-0.5, rotation=1.5708, group_opacity=0.6), (128, 128), 0),
    ("global-scale result: scale (1.6, 0.9), shear 0.7, rotation 30 deg", dict(shear=0.7, scale=1.6, scale_y=0.9, rotation=0.5236), (96, 80), 0),
]
if SHEAR:
    CASES = SHEAR_CASES


def grab(name, zoom=1.0):
    """The picture area of the editor (W x HH image pixels at `zoom`) from a screenshot."""
    full = H.shot(name)
    ox, oy = H.image_origin(W, HH)
    dx, dy = S.get("org_delta", (0, 0))
    return full[oy + dy: oy + dy + int(HH * zoom), ox + dx: ox + dx + int(W * zoom)]


def set_zoom(zoom):
    with H.ctx():
        bpy.ops.image.view_zoom_ratio(ratio=zoom)


def pan(offset):
    with H.ctx():
        bpy.ops.image.view_pan(offset=offset)


def shift_or(m, k, fn):
    out = m.copy()
    for dy in range(-k, k + 1):
        for dx in range(-k, k + 1):
            out = fn(out, np.roll(np.roll(m, dy, 0), dx, 1))
    return out


# (zoom, pan in region pixels). Half pixel pans move the pixel grid of the flat against the screen pixel grid,
# which is where a half pixel centring error of the GPU path would show; zoom 2 shows every flat pixel twice.
VIEWS = [(1.0, (0.0, 0.0)), (1.0, (0.5, 0.0)), (1.0, (0.0, 0.5)), (1.0, (0.5, 0.5)), (2.0, (0.0, 0.0)), (2.0, (0.5, 0.5))]
if SHEAR:
    VIEWS = [(1.0, (0.0, 0.0)), (1.0, (0.5, 0.5)), (2.0, (0.0, 0.0))]   # the three that matter, the shear cases are 7 x 3
# The measured worst difference inside the layer is 1/255 (one rounding step of the 8 bit output).
INTERIOR_TOL = 1.01   # one 8 bit step (the differences are computed in float, 1/255 comes out as 1.0000001)


def gen():
    H.setup_editor('VIEW')   # draw handler and colour settings of the harness (replaces our editor state)
    H.calibrate_start()
    yield 0.5
    H.zoom_one(); yield 0.4
    H.zoom_one(); yield 0.4
    T.log("calibration", H.calibrate_finish())
    for ci, (label, tf, (tw, th), blend) in enumerate(CASES):
        flat = make_img("fs%d" % ci, W, HH)
        set_pix(flat, np.zeros((HH, W, 4), np.float32))
        base = make_img(".fs%d.base" % ci, W, HH)
        top = make_img(".fs%d.top" % ci, tw, th)
        set_pix(base, rnd(W, HH, ci))
        set_pix(top, top_pattern(tw, th))
        if FLT:
            flat.alpha_mode = base.alpha_mode = top.alpha_mode = 'PREMUL'
        tf = dict(tf)
        group_opacity = tf.pop("group_opacity", None)
        shear = tf.pop("shear", 0.0)
        g = {"image": top, "name": "top", "visible": 1, "opacity": 0.85, "blend": blend, "locked": 0, "reference": 0}
        g.update(tf)
        layers_ = {
            "L000": {"image": base, "name": "base", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0},
            "L001": g}
        if group_opacity is not None:
            g["level"] = 1            # the group follows its child; a script's group has no image key
            layers_["L002"] = {"name": "grp", "group": 1, "level": 0, "visible": 1, "opacity": group_opacity,
                               "blend": 0, "locked": 0, "reference": 0}
        flat["bfa_paint"] = {"version": 1, "active": 1, "count": len(layers_), "layers": layers_}
        flat.use_fake_user = True
        if shear:
            op("bfa_layer_test_shear", flat.name, index=1, shear=shear)
        op("bfa_layers_flatten", flat.name)
        copy = make_img("fc%d" % ci, W, HH)
        set_pix(copy, pix(flat))
        if FLT:
            copy.alpha_mode = 'PREMUL'
        # the flat contains the layer (the transform reached the stored picture)
        base_only = pix(base)
        moved = int((np.abs(pix(flat) - base_only).max(axis=2) > 3 / 255).sum())
        T.check("%s: flat contains the layer" % label, moved > 100, "%d px differ from the base alone" % moved)
        cov = (np.abs(pix(flat) - base_only).max(axis=2) > 0)
        near_edge = shift_or(cov, 2, np.logical_or) & ~shift_or(cov, 2, np.logical_and)
        if SHEAR:
            # the stored flat against the numpy reference (independent of the C++ placement): count of pixels off by more
            # than the storage rounding, interior only (a 2 px band around the outline is a coverage decision)
            ref = reference_flat(flat, shears={1: shear})
            dref = np.abs(pix(flat).astype(np.float64) - ref).max(axis=2)
            tolr = 1.5 / 255 if not FLT else 2e-4
            keep_r = ~near_edge
            T.check("%s: stored flat equals the numpy reference (interior, tol %.4f)" % (label, tolr),
                    float(dref[keep_r].max()) <= tolr, "max interior diff %.5f over %d px, %d px excluded" % (float(dref[keep_r].max()), int(keep_r.sum()), int((~keep_r).sum())))
        for vi, (zoom, offs) in enumerate(VIEWS):
            shots = []
            for which, im in (("gpu", flat), ("flat", copy)):
                H.show(im); H.zoom_one()
                if zoom != 1.0:
                    set_zoom(zoom)
                yield 0.4
                if offs != (0.0, 0.0):
                    pan(offs)
                    yield 0.3
                shots.append(grab("f%s%d_%d" % (which[0], ci, vi), zoom))
                if offs != (0.0, 0.0):
                    pan((-offs[0], -offs[1]))
            d = np.abs(shots[0] - shots[1]) * 255
            dm = d.max(axis=2)
            inner = dm[3:-3, 3:-3]
            bad = int((inner > 3).sum())
            big = int((inner > 24).sum())
            view = "zoom %g pan %s" % (zoom, offs)
            T.log("case %-62s %-22s max %.1f  mean %.4f  px>3/255: %d of %d  (px>24: %d)" % (
                label + (" [%s]" % ("float" if FLT else "byte")), view, inner.max(), inner.mean(), bad, inner.size, big))
            # Edge pixels of rotated/scaled layers can differ by a whole pixel step (coverage decision), so the
            # whole-picture criterion is the mean (<=1/255) and the share of pixels off by more than 24/255 (<=0.5%).
            T.check("%s, %s: GPU drawing and flatten agree (mean <= 1/255, <= 0.5%% of px off by > 24/255)" % (label, view),
                    inner.mean() <= 1.0 and big <= 0.005 * inner.size,
                    "max %.1f mean %.4f px>3: %d px>24: %d" % (inner.max(), inner.mean(), bad, big))
            # tight criterion: away from the edges of the layer (a 2 px band around its outline is excluded: a
            # coverage decision there can differ by one pixel) every pixel agrees within one 8 bit step
            ne = near_edge if zoom == 1.0 else np.repeat(np.repeat(near_edge, int(zoom), 0), int(zoom), 1)
            keep = ~ne[3:-3, 3:-3]
            worst = float(inner[keep].max()) if keep.any() else 0.0
            T.check("%s, %s: interior (2 px band at the layer outline excluded) agrees within %g/255" % (label, view, INTERIOR_TOL),
                    worst <= INTERIOR_TOL, "worst %.1f/255 over %d px, %d px excluded" % (worst, int(keep.sum()), int((~keep).sum())))


run_gen(T, gen)
