# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Round 14, part B: Orientation Global scales along the canvas axes. A result that still fits (offset, scale, scale_y, rotation) stays a plain
non-destructive placement; a result that would be a parallelogram is APPLIED to the layer's pixels when the transform ends (with Auto Apply off
or on), with the live shear existing only at runtime. All expectations are computed here with numpy from the definition, nothing is shared
with the C++ code.
 1  "fits": uniform factors, an unrotated layer, a quarter turn (axes swapped): non-destructive, the pixels (hash) and the layer image are
    unchanged, the four corners = diag(gx, gy) applied about the pivot (2e-3 px), Auto Apply off.
 2  "does not fit": rotated layers, non-uniform (gx, gy), pivots centre / cursor / individual: the layer is applied (placement back to the plain
    one, the image holds the parallelogram) with Auto Apply off AND on; its picture equals the numpy resampling with diag(g) * M0;
    the stored group has no shear key, the version is as before; ONE visible undo step; Ctrl+Z gives pixels and placement back exactly,
    redo gives the same baked pixels.
 3  F9 (redo panel): a changed value after the transform equals a fresh transform with that value from the original pixels.
 4  Several layers with different rotations, Global S X: mixed (one fits, others bake), a locked layer untouched, one step, undo / redo
    exact, Esc restores everything and bakes nothing. Local keeps the uniform-only rule.
 5  The runtime shear preview (`image.bfa_layer_test_shear`): the flat of the sheared layer equals the numpy reference, nothing is stored.
env FLOAT=0|1.   Run: bforartists.exe --factory-startup --enable-event-simulate --python test_global_scale_skew.py"""
import sys, os, math, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("global_scale_skew")
CW, CH = 256, 192
TW, TH = 120, 90
RNG = np.random.default_rng(14)


# ---- the maths, written out here ----------------------------------------------------------------------------------------
def Mx(rot, sx, sy, sh=0.0):
    R = np.array([[math.cos(rot), -math.sin(rot)], [math.sin(rot), math.cos(rot)]])
    return R @ np.array([[1.0, sh], [0.0, 1.0]]) @ np.diag([sx, sy])


def qr_parts(M):
    """M = R(rot) H(sh) S(sx, sy): sx = |col0|, rot = atan2, sy = det / sx, sh = (cos b + sin d) / sy."""
    a, c, b, d = M[0, 0], M[1, 0], M[0, 1], M[1, 1]
    sx = math.hypot(a, c)
    rot = math.atan2(c, a)
    sy = (a * d - b * c) / sx
    sh = (math.cos(rot) * b + math.sin(rot) * d) / sy
    return rot, sx, sy, sh


def corners_of(M, c, lw=TW, lh=TH):
    q = np.array([[-lw / 2, -lh / 2], [lw / 2, -lh / 2], [lw / 2, lh / 2], [-lw / 2, lh / 2]])
    return c + q @ M.T


def val(tag, i=1):
    l = bpy.data.images[tag].bfa_layers.layers[i]
    lw, lh = l.image.size
    c = np.array([l.offset[0] + lw / 2.0, l.offset[1] + lh / 2.0])
    return dict(c=c, sx=l.scale[0], sy=l.scale[1], r=l.rotation, M=Mx(l.rotation, l.scale[0], l.scale[1]), size=(lw, lh), name=l.image.name)


def put(tag, c, rot, sx, sy, i=1):
    l = bpy.data.images[tag].bfa_layers.layers[i]
    lw, lh = l.image.size
    l.offset = (c[0] - lw / 2.0, c[1] - lh / 2.0)
    l.scale = (sx, sy)
    l.rotation = rot


def h(px):
    return hashlib.md5(np.ascontiguousarray(px).tobytes()).hexdigest()


def make(tag, n_extra=0, seed=3):
    flat = make_img(tag, CW, CH)
    set_pix(flat, np.zeros((CH, CW, 4), np.float32))
    base = make_img(".%s.base" % tag, CW, CH)
    set_pix(base, np.ones((CH, CW, 4), np.float32) * 0.5)
    layers = {"L000": {"image": base, "name": "base", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0}}
    for k in range(1 + n_extra):
        top = make_img(".%s.top%d" % (tag, k), TW, TH)
        set_pix(top, random_layer(TW, TH, seed + k, hole=0.3, alpha=1.0))
        layers["L%03d" % (k + 1)] = {"image": top, "name": "top%d" % k, "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0}
    if FLT:
        for im in [flat, base] + [l["image"] for l in layers.values() if l.get("image") is not None and l["image"] is not base]:
            im.alpha_mode = 'PREMUL'
    flat["bfa_paint"] = {"version": 1, "active": 1, "count": len(layers), "layers": layers}
    flat.use_fake_user = True
    op("bfa_layers_flatten", tag)
    S["space"].image = flat
    return flat


def xf(fn, **kw):
    try:
        with ctx():
            return str(fn('EXEC_DEFAULT', True, **kw)), ""
    except RuntimeError as e:
        return "ERR", str(e).strip().splitlines()[-1]


def set_pivot(kind, cursor=(0.3, 0.7)):
    sp = S["space"]
    sp.pivot_point = kind
    sp.cursor_location = cursor
    return np.array([cursor[0] * CW, cursor[1] * CH])


def names():
    path = os.environ["BFA_LAYERS_LOG"]
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="names", filepath=path)
    lines = open(path).read().splitlines()
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    return [l.split(" name=")[-1] + ("*" if " active=1 " in l else "") for l in lines[start + 1:] if l.startswith("UNDOSTEP") and " skip=0 " in l]


def depth():
    nm = names()
    act = next((i for i, n in enumerate(nm) if n.endswith("*")), len(nm) - 1)
    mark = max((i for i, n in enumerate(nm) if n.startswith("set-up of")), default=-1)
    return act - mark


def layer_px(tag, i=1):
    return pix(bpy.data.images[tag].bfa_layers.layers[i].image).copy()


def layer_pic(tag, i=1):
    """The layer alone on the canvas, as the stack places it now (fix round 9 item 5: a baked skewed layer is a box image with an offset, not a
    canvas sized image any more): numpy resampling with the stored placement."""
    l = bpy.data.images[tag].bfa_layers.layers[i]
    return place_transformed(pix(l.image).astype(np.float64), l.offset[0], l.offset[1], l.scale[0], l.rotation, CW, CH, FLT, sy=l.scale[1])


def box_of_parallelogram(M, c, lw=TW, lh=TH):
    """The image the skew bake must make: bounding box of the parallelogram, rounded outwards (as the C++ does, 1e-3 px of slack)."""
    cs = corners_of(M, c, lw, lh)
    lo = np.floor(cs.min(0) + 1e-3)
    hi = np.ceil(cs.max(0) - 1e-3)
    return lo, (int(hi[0] - lo[0]), int(hi[1] - lo[1]))


def is_box_bake(tag, M, c, i=1):
    """True when layer i of `tag` is the bake of the parallelogram M about c: plain placement (scale 1, rotation 0), the image is the box
    of the parallelogram and its offset is the box corner. Returns (ok, detail)."""
    l = bpy.data.images[tag].bfa_layers.layers[i]
    lo, size = box_of_parallelogram(M, c)
    ok = (l.scale[0] == 1 and l.scale[1] == 1 and l.rotation == 0 and tuple(l.image.size) == size
          and abs(l.offset[0] - lo[0]) < 1e-3 and abs(l.offset[1] - lo[1]) < 1e-3)
    return ok, (tuple(l.scale), l.rotation, tuple(l.image.size), size, tuple(l.offset), tuple(lo))


def expected_layer_picture(orig_px, lw, lh, M, c):
    """The layer alone on the canvas (storage convention), placed by the 2x2 matrix M about the centre c (numpy reference)."""
    rot, sx, sy, sh = qr_parts(M)
    return place_transformed(orig_px.astype(np.float64), c[0] - lw / 2.0, c[1] - lh / 2.0, sx, rot, CW, CH, FLT, sy=sy, shear=sh)


def picture_ok(got, exp):
    """Whole picture criterion of the Apply tests: mean <= 1/255 (float 2e-4 per px count), few pixels off the storage rounding."""
    tol = 1.5 / 255 if not FLT else 2e-4
    d = np.abs(got.astype(np.float64) - exp).max(axis=2)
    bad = int((d > tol).sum())
    return bad <= 0.002 * d.size and float(d.mean()) <= 0.002, bad, float(d.mean()), float(d.max())


def case_state(tag):
    return dict(v=val(tag), px=layer_px(tag), pic=layer_pic(tag), img=val(tag)["name"])


def run_resize(g, pivot_kind, axis=(True, True, False)):
    return xf(bpy.ops.transform.resize, value=(g[0], g[1], 1.0), constraint_axis=axis, orient_type='GLOBAL')


# ---------------------------------------------------------------------------------------------------------------------------
def part1():
    """Results that fit: values only, non-destructive."""
    tag = "g1"
    make(tag)
    yield 0.2
    set_pivot('BOUNDING_BOX_CENTER')
    worst = 0.0
    kinds = []
    for case in range(12):
        c0 = np.array([RNG.uniform(90, 170), RNG.uniform(70, 120)])
        sx0, sy0 = RNG.uniform(0.6, 1.5), RNG.uniform(0.6, 1.5)
        if case % 4 == 0:        # uniform factor on a rotated, non-uniform layer
            rot0, g = RNG.uniform(-3.0, 3.0), np.array([1.0, 1.0]) * RNG.uniform(0.5, 2.0)
            kinds.append("uniform")
        elif case % 4 == 1:      # unrotated, X only
            rot0, g = 0.0, np.array([RNG.uniform(0.5, 2.0), 1.0])
            kinds.append("unrotated X")
        elif case % 4 == 2:      # quarter turn, Y only: the axes swap
            rot0, g = math.pi / 2 * RNG.choice([1, -1, 2]), np.array([1.0, RNG.uniform(0.5, 2.0)])
            kinds.append("quarter turn Y")
        else:                    # unrotated, both
            rot0, g = 0.0, np.array([RNG.uniform(0.5, 2.0), RNG.uniform(0.5, 2.0)])
            kinds.append("unrotated XY")
        put(tag, c0, rot0, sx0, sy0)
        bpy.data.images[tag].bfa_layers.active_index = 1
        yield 0.05
        s0 = case_state(tag)
        r, err = run_resize(g, 'BOUNDING_BOX_CENTER')
        s1 = case_state(tag)
        want = c0 + (corners_of(s0["v"]["M"], s0["v"]["c"]) - c0) * g
        got = corners_of(s1["v"]["M"], s1["v"]["c"])
        e = float(np.abs(got - want).max())
        worst = max(worst, e)
        ok = r == "{'FINISHED'}" and e < 2e-3 and h(s1["px"]) == h(s0["px"]) and s1["img"] == s0["img"]
        if not ok:
            T.check("1: case %d (%s) g=%s rot0=%.3f: fits, non-destructive" % (case, kinds[-1], np.round(g, 3), rot0), False,
                    "%s %s corner err %.5f pixels same=%s image same=%s" % (r, err, e, h(s1["px"]) == h(s0["px"]), s1["img"] == s0["img"]))
    T.check("1: 12 Global scales that fit (uniform, unrotated, quarter turn): corners exact (worst %.5f px < 2e-3), pixels and layer image untouched, Auto Apply off" % worst, worst < 2e-3)
    T.check("1: no shear key and the version is as before (%d)" % bpy.data.images[tag]["bfa_paint"]["version"], bpy.data.images[tag]["bfa_paint"]["version"] in (1, 3)
            and all("shear" not in bpy.data.images[tag]["bfa_paint"]["layers"]["L%03d" % i] for i in range(2)))


def part2():
    """Results that do not fit: applied, Auto Apply off and on."""
    tag = "g2"
    for auto in (False, True):
        bpy.context.scene.bfa_layer_auto_apply = auto
        for pivot in ('BOUNDING_BOX_CENTER', 'CURSOR', 'INDIVIDUAL_ORIGINS'):
            for case in range(3):
                t2 = tag + "_w"          # a fresh painting per case: the original pixels are always the same
                make(t2)
                yield 0.1
                set_pivot(pivot)
                c0 = np.array([RNG.uniform(100, 160), RNG.uniform(80, 110)])
                rot0 = float(RNG.uniform(0.25, 1.2) * RNG.choice([-1, 1]))
                sx0, sy0 = float(RNG.uniform(0.7, 1.3)), float(RNG.uniform(0.7, 1.3))
                put(t2, c0, rot0, sx0, sy0)
                bpy.data.images[t2].bfa_layers.active_index = 1
                undo_push("set-up of g2")
                yield 0.15
                s0 = case_state(t2)
                root0 = bpy.data.images[t2]["bfa_paint"]["version"]
                g = np.array([RNG.uniform(1.2, 1.9), RNG.uniform(0.6, 0.9)])
                r, err = run_resize(g, pivot)
                s1 = case_state(t2)
                lab = "Auto Apply %s, %s pivot, rot %.2f, g=(%.2f, %.2f)" % ("on" if auto else "off", pivot, rot0, g[0], g[1])
                T.check("2: %s: runs" % lab, r == "{'FINISHED'}", err)
                p = set_pivot(pivot) if pivot == 'CURSOR' else c0
                Mn = np.diag(g) @ s0["v"]["M"]
                cn = p + g * (s0["v"]["c"] - p) if pivot != 'INDIVIDUAL_ORIGINS' else c0
                exp = expected_layer_picture(s0["px"], TW, TH, Mn, cn)
                ok, bad, mean, mx = picture_ok(s1["pic"], exp)
                T.check("2: %s: the layer is applied: its picture = numpy resampling with diag(g) * M (%d px off, mean %.5f, max %.3f)" % (lab, bad, mean, mx), ok and h(s1["px"]) != h(s0["px"]))
                v = s1["v"]
                okb, detail = is_box_bake(t2, Mn, cn)
                T.check("2: %s: placement is the plain one afterwards (scale 1, rotation 0) and the image is the bounding box of the parallelogram at its place (nothing cut by the canvas)" % lab, okb, detail)
                grp = bpy.data.images[t2]["bfa_paint"]["layers"]["L001"]
                T.check("2: %s: nothing sheared is stored (no shear key; the placement is plain again so the version is %d, it was %d with the non-uniform scale)" % (lab, bpy.data.images[t2]["bfa_paint"]["version"], root0), "shear" not in grp and bpy.data.images[t2]["bfa_paint"]["version"] == 1)
                refresh()
                n, m = ref_diff(pix(bpy.data.images[t2]), reference_flat(bpy.data.images[t2]))
                T.check("2: %s: the flat equals the numpy reference of the stack" % lab, n == 0, "%d px, max %.4f" % (n, m))
                T.check("2: %s: ONE visible undo step (%d, %s)" % (lab, depth(), names()[-3:]), depth() == 1)
                undo()
                yield 0.3
                s2 = case_state(t2)
                T.check("2: %s: Ctrl+Z gives pixels and placement back exactly" % lab,
                        h(s2["px"]) == h(s0["px"]) and np.array_equal(s2["v"]["M"], s0["v"]["M"]) and np.array_equal(s2["v"]["c"], s0["v"]["c"]) and s2["v"]["size"] == (TW, TH))
                redo()
                yield 0.3
                s3 = case_state(t2)
                T.check("2: %s: redo gives the same baked pixels" % lab, h(s3["px"]) == h(s1["px"]) and s3["v"]["size"] == s1["v"]["size"])
                for im in [i for i in bpy.data.images if i.name.startswith(t2) or i.name.startswith("." + t2)]:
                    bpy.data.images.remove(im)
    bpy.context.scene.bfa_layer_auto_apply = False


def part3():
    """F9: a changed value after the transform = a fresh transform with that value from the original pixels."""
    t = "g3"
    make(t)
    yield 0.2
    set_pivot('BOUNDING_BOX_CENTER')
    put(t, np.array([130.0, 95.0]), 0.6, 1.1, 0.9)
    bpy.data.images[t].bfa_layers.active_index = 1
    undo_push("set-up of g3")
    yield 0.2
    s0 = case_state(t)
    g1, g2 = (1.7, 0.8), (1.3, 1.4)
    r, err = run_resize(g1, 'BOUNDING_BOX_CENTER')
    p1 = layer_px(t)
    bpy.context.window_manager.operators[-1].properties.value = (g2[0], g2[1], 1.0)
    with ctx():
        bpy.ops.ed.undo_redo()
    yield 0.4
    sA = case_state(t)
    T.check("3: F9: the redo panel value changed after the first transform: ONE visible step (%d)" % depth(), depth() == 1)
    undo()
    yield 0.3
    s0b = case_state(t)
    T.check("3: undo goes back to the original pixels and placement", h(s0b["px"]) == h(s0["px"]) and np.array_equal(s0b["v"]["M"], s0["v"]["M"]))
    run_resize(g2, 'BOUNDING_BOX_CENTER')
    sB = case_state(t)
    T.check("3: the F9 result equals a fresh transform with the new value from the original pixels (pixels identical: %s, size %s)" % (h(sA["px"]) == h(sB["px"]), sA["v"]["size"]),
            h(sA["px"]) == h(sB["px"]) and h(sA["px"]) != h(p1) and sA["v"]["size"] == sB["v"]["size"])
    exp = expected_layer_picture(s0["px"], TW, TH, np.diag(g2) @ s0["v"]["M"], s0["v"]["c"])
    ok, bad, mean, mx = picture_ok(sB["pic"], exp)
    T.check("3: and it equals the numpy resampling of the ORIGINAL pixels with the new factors (%d px off, mean %.5f)" % (bad, mean), ok)
    undo()
    yield 0.3


def part4():
    """Several layers with different rotations."""
    t = "g4"
    flat = make(t, n_extra=2)
    yield 0.2
    LY = flat.bfa_layers.layers
    specs = [(np.array([90.0, 80.0]), 0.0, 0.9, 0.8), (np.array([150.0, 100.0]), -0.8, 1.1, 0.7), (np.array([120.0, 70.0]), 1.2, 0.7, 1.0)]
    for i, (c, rot, sx, sy) in enumerate(specs):
        put(t, c, rot, sx, sy, i=i + 1)
    for i in range(len(LY)):
        LY[i].select = i in (1, 2, 3)
    flat.bfa_layers.active_index = 3
    set_pivot('BOUNDING_BOX_CENTER')
    undo_push("set-up of g4")
    yield 0.3
    S0 = [dict(v=val(t, i), px=layer_px(t, i)) for i in (1, 2, 3)]
    pts0 = np.concatenate([corners_of(s["v"]["M"], s["v"]["c"]) for s in S0])
    P = np.array([(pts0[:, 0].min() + pts0[:, 0].max()) / 2, (pts0[:, 1].min() + pts0[:, 1].max()) / 2])
    gx = 1.6
    r, err = xf(bpy.ops.transform.resize, value=(gx, 1.0, 1.0), constraint_axis=(True, False, False), orient_type='GLOBAL')
    T.check("4: Global S X on three layers of different rotations runs (%s)" % r, r == "{'FINISHED'}", err)
    S1 = [dict(v=val(t, i), px=layer_px(t, i), pic=layer_pic(t, i)) for i in (1, 2, 3)]
    # layer 1 (rotation 0): fits, the pixels are untouched
    want = P + (corners_of(S0[0]["v"]["M"], S0[0]["v"]["c"]) - P) * np.array([gx, 1.0])
    e = float(np.abs(corners_of(S1[0]["v"]["M"], S1[0]["v"]["c"]) - want).max())
    T.check("4: the unrotated layer fits: values only (corner err %.5f), pixels untouched" % e, e < 2e-3 and h(S1[0]["px"]) == h(S0[0]["px"]) and S1[0]["v"]["size"] == (TW, TH))
    for k in (1, 2):
        s0, s1 = S0[k], S1[k]
        Mn = np.diag([gx, 1.0]) @ s0["v"]["M"]
        cn = P + (s0["v"]["c"] - P) * np.array([gx, 1.0])
        ok, bad, mean, mx = picture_ok(s1["pic"], expected_layer_picture(s0["px"], TW, TH, Mn, cn))
        okb, detail = is_box_bake(t, Mn, cn, i=k + 1)
        T.check("4: rotated layer %d is applied into the box of its parallelogram, its picture = numpy resampling with diag(gx, 1) * M (%d px off, mean %.5f)" % (k + 1, bad, mean), ok and okb and s1["v"]["r"] == 0, detail)
    T.check("4: ONE visible undo step for the three layers (%d, %s)" % (depth(), names()[-3:]), depth() == 1)
    undo()
    yield 0.4
    S2 = [dict(v=val(t, i), px=layer_px(t, i)) for i in (1, 2, 3)]
    T.check("4: ONE Ctrl+Z restores all three exactly (pixels, size, placement)", all(h(S2[k]["px"]) == h(S0[k]["px"]) and np.array_equal(S2[k]["v"]["M"], S0[k]["v"]["M"]) and np.array_equal(S2[k]["v"]["c"], S0[k]["v"]["c"]) and S2[k]["v"]["size"] == (TW, TH) for k in range(3)))
    redo()
    yield 0.4
    S3 = [dict(v=val(t, i), px=layer_px(t, i)) for i in (1, 2, 3)]
    T.check("4: redo gives the same result exactly", all(h(S3[k]["px"]) == h(S1[k]["px"]) for k in range(3)))
    undo()
    yield 0.4
    # a locked layer is left out
    LY[2].locked = True
    S0 = [dict(v=val(t, i), px=layer_px(t, i)) for i in (1, 2, 3)]
    xf(bpy.ops.transform.resize, value=(gx, 1.0, 1.0), constraint_axis=(True, False, False), orient_type='GLOBAL')
    S1 = [dict(v=val(t, i), px=layer_px(t, i), pic=layer_pic(t, i)) for i in (1, 2, 3)]
    T.check("4: a locked layer is not transformed and not baked", h(S1[1]["px"]) == h(S0[1]["px"]) and np.array_equal(S1[1]["v"]["M"], S0[1]["v"]["M"]) and S1[1]["v"]["size"] == (TW, TH))
    # fix round 9 item 7: the pivot IS asserted. The pivot of Bounding Box Center is the box of the layers that MOVE (1 and 3), not of all
    # three: the locked layer 2 is left out. Both layers are checked against the numpy result about that pivot, and the picture of the
    # baked one must NOT match the result about the pivot of all three layers (the two pivots differ, so the check can tell them apart).
    pts_m = np.concatenate([corners_of(S0[k]["v"]["M"], S0[k]["v"]["c"]) for k in (0, 2)])
    P_m = np.array([(pts_m[:, 0].min() + pts_m[:, 0].max()) / 2, (pts_m[:, 1].min() + pts_m[:, 1].max()) / 2])
    pts_a = np.concatenate([corners_of(S0[k]["v"]["M"], S0[k]["v"]["c"]) for k in (0, 1, 2)])
    P_a = np.array([(pts_a[:, 0].min() + pts_a[:, 0].max()) / 2, (pts_a[:, 1].min() + pts_a[:, 1].max()) / 2])
    g_ = np.array([gx, 1.0])
    T.check("4: the two pivots differ (box of the moving layers %s, box of all three %s): the pivot check can tell them apart" % (np.round(P_m, 2), np.round(P_a, 2)), float(np.abs(P_m - P_a).max()) > 3.0)
    e1 = float(np.abs(corners_of(S1[0]["v"]["M"], S1[0]["v"]["c"]) - (P_m + (corners_of(S0[0]["v"]["M"], S0[0]["v"]["c"]) - P_m) * g_)).max())
    T.check("4: locked layer 2: the unrotated layer 1 scaled about the box of the MOVING layers (corner err %.5f px < 2e-3)" % e1, e1 < 2e-3)
    ok_m, bad_m, mean_m, _mx = picture_ok(S1[2]["pic"], expected_layer_picture(S0[2]["px"], TW, TH, np.diag(g_) @ S0[2]["v"]["M"], P_m + (S0[2]["v"]["c"] - P_m) * g_))
    ok_a, bad_a, mean_a, _mx = picture_ok(S1[2]["pic"], expected_layer_picture(S0[2]["px"], TW, TH, np.diag(g_) @ S0[2]["v"]["M"], P_a + (S0[2]["v"]["c"] - P_a) * g_))
    T.check("4: locked layer 2: the baked layer 3 equals the numpy result about the box of the moving layers (%d px off) and NOT the one about all three (%d px off)" % (bad_m, bad_a), ok_m and not ok_a)
    T.check("4: the unlocked rotated layer was baked (image %s, no longer the layer size %s), the pivot is the box of the layers that move" % (S1[2]["v"]["size"], (TW, TH)), S1[2]["v"]["size"] != (TW, TH) and S1[2]["v"]["r"] == 0)
    undo()
    yield 0.4
    LY[2].locked = False
    # cancel (Esc) with the modal operator: everything back, nothing baked
    S0 = [dict(v=val(t, i), px=layer_px(t, i)) for i in (1, 2, 3)]
    undo_push("set-up of g4 esc")
    yield 0.3
    r_ = S["region"]
    cx, cy = r_.x + r_.width // 2, r_.y + r_.height // 2
    S["win"].event_simulate(type='MOUSEMOVE', value='NOTHING', x=cx + 60, y=cy)
    yield 0.3
    with ctx():
        bpy.ops.transform.resize('INVOKE_DEFAULT')
    yield 0.3
    S["win"].event_simulate(type='X', value='PRESS', x=cx + 60, y=cy)
    S["win"].event_simulate(type='X', value='RELEASE', x=cx + 60, y=cy)
    yield 0.2
    for k in range(1, 8):
        S["win"].event_simulate(type='MOUSEMOVE', value='NOTHING', x=cx + 60 + 14 * k, y=cy)
        yield 0.08
    yield 0.3
    mid = [dict(v=val(t, i)) for i in (1, 2, 3)]
    T.check("4: during the drag the layers moved (stored values changed: %s)" % [round(m["v"]["sx"], 3) for m in mid], any(not np.array_equal(mid[k]["v"]["M"], S0[k]["v"]["M"]) for k in range(3)))
    S["win"].event_simulate(type='ESC', value='PRESS', x=cx + 150, y=cy)
    S["win"].event_simulate(type='ESC', value='RELEASE', x=cx + 150, y=cy)
    yield 0.5
    S4 = [dict(v=val(t, i), px=layer_px(t, i)) for i in (1, 2, 3)]
    T.check("4: Esc: all values and pixels back exactly, nothing baked", all(h(S4[k]["px"]) == h(S0[k]["px"]) and np.array_equal(S4[k]["v"]["M"], S0[k]["v"]["M"]) and np.array_equal(S4[k]["v"]["c"], S0[k]["v"]["c"]) and S4[k]["v"]["size"] == (TW, TH) for k in range(3)))
    T.check("4: Esc pushed no undo step (%d)" % depth(), depth() == 0)
    # Local: the uniform-only rule stays
    before = [val(t, i) for i in (1, 2, 3)]
    xf(bpy.ops.transform.resize, value=(1.5, 1.0, 1.0), constraint_axis=(True, False, False), orient_type='LOCAL')
    uni = all(abs(val(t, i)["sx"] - before[i - 1]["sx"] * 1.5) < 1e-4 and abs(val(t, i)["sy"] - before[i - 1]["sy"] * 1.5) < 1e-4 and val(t, i)["size"] == (TW, TH) for i in (1, 2, 3))
    T.check("4: Local X 1.5 on layers of different rotations is the uniform 1.5 of before (rule kept, nothing baked)", uni)
    undo()
    yield 0.3


def part5():
    """The runtime shear preview: drawn and flattened, never stored."""
    t = "g5"
    flat = make(t)
    yield 0.2
    put(t, np.array([130.0, 95.0]), 0.4, 1.2, 0.8)
    sh = 0.45
    desc0 = describe(flat)
    ver0 = flat["bfa_paint"]["version"]
    op("bfa_layer_test_shear", t, index=1, shear=sh)
    refresh()
    ref = reference_flat(flat, shears={1: sh})
    n, m = ref_diff(pix(flat), ref)
    T.check("5: runtime shear %.2f: the flat of the sheared layer equals the numpy reference (%d px off, max %.5f)" % (sh, n, m), n <= 0.002 * CW * CH)
    ref0 = reference_flat(flat)
    T.check("5: and it differs from the unsheared one (the shear is drawn)", float(np.abs(pix(flat) - ref0).max()) > 0.1)
    T.check("5: nothing is stored: description, version and keys as before", describe(flat) == desc0 and flat["bfa_paint"]["version"] == ver0
            and all("shear" not in flat["bfa_paint"]["layers"]["L%03d" % i] for i in range(2)))
    op("bfa_layer_test_shear", t, index=1, shear=0.0)
    refresh()
    n, m = ref_diff(pix(flat), ref0)
    T.check("5: shear removed: the flat is the plain one again (%d px off)" % n, n == 0)


def part6():
    """Fix round 9 item 4: the skew tolerance is 0.05 px of corner displacement. A layer with a rotation of 1.7e-5 rad scaled by 2 along
    the canvas X has a shear of about 1.5 * 1.7e-5, which moves a corner of the 90 px high layer by about 1e-3 px: not a parallelogram
    any more, so NOT baked (the old tolerance, 2e-3 px of the whole height, baked it)."""
    t = "g6"
    make(t)
    yield 0.2
    set_pivot('BOUNDING_BOX_CENTER')
    eps = 1.7e-5
    put(t, np.array([130.0, 95.0]), eps, 1.0, 1.0)
    bpy.data.images[t].bfa_layers.active_index = 1
    undo_push("set-up of g6")
    yield 0.2
    s0 = case_state(t)
    r, err = xf(bpy.ops.transform.resize, value=(2.0, 1.0, 1.0), constraint_axis=(True, False, False), orient_type='GLOBAL')
    s1 = case_state(t)
    T.check("6: Global S X 2 on a layer rotated %.1e rad runs (%s)" % (eps, r), r == "{'FINISHED'}", err)
    T.check("6: it is NOT baked: the layer image is the same one, size %s, pixels untouched" % (s1["v"]["size"],), s1["v"]["size"] == (TW, TH) and s1["img"] == s0["img"] and h(s1["px"]) == h(s0["px"]))
    T.check("6: the placement took the scale: X %.5f (2), Y %.5f (1), rotation %.3e (about %.3e)" % (s1["v"]["sx"], s1["v"]["sy"], s1["v"]["r"], eps / 2),
            abs(s1["v"]["sx"] - 2.0) < 1e-3 and abs(s1["v"]["sy"] - 1.0) < 1e-4 and abs(s1["v"]["r"] - eps / 2) < 1e-6)
    want = s0["v"]["c"] + (corners_of(s0["v"]["M"], s0["v"]["c"]) - s0["v"]["c"]) * np.array([2.0, 1.0])
    e = float(np.abs(corners_of(s1["v"]["M"], s1["v"]["c"]) - want).max())
    T.check("6: every corner is where diag(2, 1) puts it, within the tolerance (%.5f px < 0.05)" % e, e < 0.05)
    undo()
    yield 0.3


def part7():
    """Fix round 9 item 7: a skewing Global scale of a layer that CANNOT be applied (an 8-bit layer in a float painting): the layer goes back
    to its values from before the transform, nothing is stored, the image stays, no crash. (Warning text: Global scale: the skewed layer
    could not be applied, it keeps its size from before.)"""
    t = "g7"
    flat = make_img(t, CW, CH, flt=True)
    set_pix(flat, np.zeros((CH, CW, 4), np.float32))
    base = make_img(".%s.base" % t, CW, CH, flt=True)
    set_pix(base, np.ones((CH, CW, 4), np.float32) * 0.5)
    top = make_img(".%s.top" % t, TW, TH, flt=False)
    set_pix(top, random_layer(TW, TH, 5, hole=0.3, alpha=1.0) if not FLT else np.ones((TH, TW, 4), np.float32) * 0.6)
    for im in (flat, base):
        im.alpha_mode = 'PREMUL'
    flat["bfa_paint"] = {"version": 1, "active": 1, "count": 2, "layers": {
        "L000": {"image": base, "name": "base", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0},
        "L001": {"image": top, "name": "top", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0,
                 "offset_x": 60.0, "offset_y": 40.0, "scale": 1.0, "rotation": 0.5}}}
    flat.use_fake_user = True
    S["space"].image = flat
    set_pivot('BOUNDING_BOX_CENTER')
    undo_push("set-up of g7")
    yield 0.3
    l = flat.bfa_layers.layers[1]
    T.check("7: the set-up is an 8-bit layer in a float painting", (not l.image.is_float) and flat.is_float, (l.image.is_float, flat.is_float))
    flat.bfa_layers.active_index = 1
    before = (tuple(l.offset), tuple(l.scale), l.rotation, l.image.name, tuple(l.image.size))
    px0 = pix(l.image).copy()
    r, err = xf(bpy.ops.transform.resize, value=(1.7, 1.0, 1.0), constraint_axis=(True, False, False), orient_type='GLOBAL')
    yield 0.3
    l = bpy.data.images[t].bfa_layers.layers[1]
    after = (tuple(l.offset), tuple(l.scale), l.rotation, l.image.name, tuple(l.image.size))
    T.check("7: Global S X 1.7 of the rotated 8-bit layer in a float painting runs (%s) and keeps the layer as it was: values, image, pixels (before %s, after %s)" % (r, before, after),
            r == "{'FINISHED'}" and before == after and np.array_equal(pix(l.image), px0), err)
    T.check("7: nothing sheared is stored", all("shear" not in bpy.data.images[t]["bfa_paint"]["layers"]["L%03d" % i] for i in range(2)))
    undo()
    yield 0.3


def gen():
    import bfa_paint_layers_spike as addon
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    setup_editor('VIEW', ui=False)
    bpy.context.scene.bfa_layer_auto_apply = False
    yield 0.5
    for fn in (part1, part2, part3, part4, part5, part6, part7):
        yield from fn()


run_gen(T, gen)
