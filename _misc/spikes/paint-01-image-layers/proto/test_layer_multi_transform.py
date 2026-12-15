# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Round 11, step 3: transforms of SEVERAL selected layers.
3a  Apply Transform, Clear Transform, Fit / Fill / Stretch / Center, Flip, Layer to Cursor on every selected unlocked layer
    (a selected group gives its layers, a locked layer stays put), one visible undo step, undo / redo exact.
3b  Move / Rotate / Scale (`transform.translate / rotate / resize`) about the bounding box centre or the 2D cursor, exact values
    computed here from the pivot maths, uniform-only scale for layers of different rotations, redo panel, cancel, Auto Apply.
3c  the cage and the transform gizmo groups of several layers.
env FLOAT=0|1.   Run: bforartists.exe --factory-startup --enable-event-simulate --python test_layer_multi_transform.py"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("layer_multi_transform")
W, H = 64, 48
NAMES = "ABCDEFG"
SIZES = [(64, 48), (40, 30), (20, 50), (30, 30), (64, 48)]


def idp_layers(flat):
    p = flat["bfa_paint"]
    return [p["layers"]["L%03d" % i] for i in range(p["count"])]


def selflags(flat):
    return [int(g.get("selected", 0)) for g in idp_layers(flat)]


def fl():
    return bpy.data.images["flat"]


def LS():
    return fl().bfa_layers.layers


def vals(i):
    l = LS()[i]
    return dict(ox=l.offset[0], oy=l.offset[1], s=l.scale[0], sy=l.scale[1], r=l.rotation, size=tuple(l.image.size))


def fresh():
    for im in list(bpy.data.images):
        bpy.data.images.remove(im)
    flat = make_img("flat", W, H)
    set_pix(flat, gradient(W, H))
    op("bfa_make_layered", "flat")
    for i, (w, h) in enumerate(SIZES):
        if i == 0:
            continue
        if i == len(SIZES) - 1:
            op("bfa_layer_new", "flat")
        else:
            src = make_img("src%d" % i, w, h)
            set_pix(src, random_layer(w, h, 40 + i))
            op("bfa_layer_new_from_image", "flat", source=src.name)
    for i, l in enumerate(LS()):
        l.name = NAMES[i]
        if i in (0, len(SIZES) - 1):
            set_pix(l.image, random_layer(W, H, 100 + i))
    refresh()
    S["space"].image = fl()


def sel(idx, active=None):
    for i, l in enumerate(LS()):
        l.select = i in idx
    fl().bfa_layers.active_index = idx[-1] if active is None else active


def setl(i, **kw):
    op("bfa_layer_set", "flat", index=i, **kw)


def full():
    st = state()
    st["sel"] = selflags(fl())
    return st


def same(a, b):
    e = diff_states(a, b)
    if a["sel"] != b["sel"]:
        e.append("selection keys differ")
    return e


def names():
    path = os.environ["BFA_LAYERS_LOG"]
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="names", filepath=path)
    lines = open(path).read().splitlines()
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    return [l.split(" name=")[-1] + ("*" if " active=1 " in l else "") for l in lines[start + 1:]
            if l.startswith("UNDOSTEP") and " skip=0 " in l]


def depth():
    """Visible steps from the "set-up of" marker of the running case up to the active one (counted from the marker, not from the
    bottom of the stack: a full undo stack drops its oldest steps and would hide a new one)."""
    nm = names()
    act = next((i for i, n in enumerate(nm) if n.endswith("*")), len(nm) - 1)
    mark = max((i for i, n in enumerate(nm) if n.startswith("set-up of")), default=-1)
    return act - mark


def call(fn, **kw):
    try:
        with ctx():
            return str(fn(image="flat", **kw)), ""
    except RuntimeError as e:
        return "ERR", str(e)


def case(label, do, expect_error=None, expect_cancel=False):
    """Generator: do() -> (result, message). FINISHED + changed + ONE visible undo step + exact undo / redo; or the refusal
    with nothing changed. Returns (state_before, state_after)."""
    # Fix round 8 (item 3): this marker makes the selection part of the memfile of the step BEFORE the operator, which is why an
    # undo that lost the selection stayed unnoticed here. The selection <-> undo behaviour is tested WITHOUT such a marker in
    # test_fix8_selection_undo.py (script-set selection, A, Alt+A, Delete; Object / Edit Mode, Global Undo on / off) and, with real
    # Shift+click events, in py_roundtrip/w5_range_collapsed.py. The marker stays here for the other things these cases check.
    undo_push("set-up of " + label)
    yield 0.3
    s0 = full()
    d0 = depth()
    assert d0 == 0, d0
    r, msg = do()
    yield 0.4
    s1 = full()
    d1 = depth()
    if expect_cancel or expect_error is not None:
        if expect_error is not None:
            T.check("%s: refused with '%s'" % (label, expect_error), r == "ERR" and expect_error in msg, "%s | %s" % (r, msg.strip().splitlines()[-1:]))
        else:
            T.check("%s: CANCELLED" % label, "CANCELLED" in r, r)
        T.check("%s: nothing changed" % label, same(s1, s0) == [] and d1 == 0, same(s1, s0))
        return s0, s1
    T.check("%s: FINISHED" % label, 'FINISHED' in r, "%s %s" % (r, msg))
    T.check("%s: the state changed" % label, bool(same(s1, s0)))
    T.check("%s: ONE visible undo step" % label, d1 - d0 == 1, "%d  steps now %s" % (d1 - d0, names()[-3:]))
    undo(); yield 0.4
    e = same(full(), s0)
    T.check("%s: undo restores the exact state" % label, not e, e)
    redo(); yield 0.4
    e = same(full(), s1)
    T.check("%s: redo restores the exact state" % label, not e, e)
    return s0, s1


def close(a, b, tol=1e-4):
    return abs(a - b) <= tol


def placed_corners(v, lw, lh):
    cx, cy = lw / 2 + v["ox"], lh / 2 + v["oy"]
    hw, hh = lw / 2 * v["s"], lh / 2 * v["sy"]
    c, s = math.cos(v["r"]), math.sin(v["r"])
    out = []
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        x, y = sx * hw, sy * hh
        out.append((cx + c * x - s * y, cy + s * x + c * y))
    return out


def bbox_center(vs):
    pts = []
    for v in vs:
        pts += placed_corners(v, *v["size"])
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def decorate():
    """Placements of B, C, D (different sizes and rotations) and E, A untouched."""
    setl(1, offset_x=6.0, offset_y=-4.0, rotation=0.4, scale=0.8)
    setl(2, offset_x=-3.0, offset_y=5.0, rotation=-0.3, scale=1.2, scale_y=1.5)
    setl(3, offset_x=10.0, offset_y=2.0, rotation=0.9, scale=0.7)


def picture_ok(label):
    refresh()
    n, m = ref_diff(pix(fl()), reference_flat(fl()))
    T.check("%s: the stored picture equals the reference of the stack" % label, n == 0, "%d px, max %.5f" % (n, m))


def part_3a():
    # ------------------------------------------------------------ Apply Transform
    fresh(); decorate()
    refresh()
    sel([1, 3])
    pic0 = pix(fl()).copy()
    ref0 = reference_flat(fl())
    vC = vals(2)
    yield from case("Apply {B, D}", lambda: call(bpy.ops.image.bfa_layer_transform_apply))
    T.check("Apply {B, D}: both are identity placements at the canvas size", all(vals(i)["ox"] == 0 and vals(i)["s"] == 1 and vals(i)["r"] == 0 and vals(i)["size"] == (W, H) for i in (1, 3)), [vals(1), vals(3)])
    T.check("Apply {B, D}: C (not selected) keeps its placement", vals(2) == vC, vals(2))
    n, m = ref_diff(reference_flat(fl()), ref0)
    T.check("Apply {B, D}: the picture of the stack is unchanged (what the picture showed became the pixels; bytes within 3/255)", m < (3 / 255 if not FLT else 5e-3), "%d px max %.5f" % (n, m))
    # locked layer stays put
    fresh(); decorate()
    LS()[3].locked = True
    sel([1, 2, 3])
    vD = vals(3)
    yield from case("Apply {B, C, D locked}", lambda: call(bpy.ops.image.bfa_layer_transform_apply))
    T.check("Apply with D locked: B and C applied, D left alone", vals(1)["r"] == 0 and vals(2)["r"] == 0 and vals(3) == vD, [vals(1)["r"], vals(2)["r"], vals(3)])
    # selected group gives its layers
    fresh(); decorate()
    sel([3]); op("bfa_layer_group_new", "flat")
    gi = fl().bfa_layers.active_index
    LS()[gi].name = "G"
    op("bfa_layer_move_to", "flat", index=1, target=gi, location='INTO')
    gi = [l.name for l in LS()].index("G")
    op("bfa_layer_move_to", "flat", index=[l.name for l in LS()].index("C"), target=gi, location='INTO')
    gi = [l.name for l in LS()].index("G")
    sel([gi], active=gi)
    sel_idx = [i for i, l in enumerate(LS()) if l.name in ("B", "C")]
    yield from case("Apply with group G (B, C inside) selected", lambda: call(bpy.ops.image.bfa_layer_transform_apply))
    byname = {l.name: l for l in LS()}
    T.check("Apply group: B and C applied, D (outside the group) keeps its placement", byname["B"].rotation == 0 and byname["C"].rotation == 0 and abs(byname["D"].rotation - 0.9) < 1e-5, [byname[n].rotation for n in "BCD"])
    # nothing to apply (the layers have their own size: a layer of another size always counts as "to apply", so use full-size ones)
    fresh()
    sel([0, 4])
    yield from case("Apply {A, E} with nothing to apply", lambda: call(bpy.ops.image.bfa_layer_transform_apply), expect_cancel=True)
    # ------------------------------------------------------------ Clear
    fresh(); decorate()
    sel([1, 2])
    vD = vals(3)
    yield from case("Clear {B, C}", lambda: call(bpy.ops.image.bfa_layer_transform_clear))
    T.check("Clear {B, C}: default placement, D untouched", all(vals(i)["ox"] == 0 and vals(i)["oy"] == 0 and vals(i)["s"] == 1 and vals(i)["sy"] == 1 and vals(i)["r"] == 0 for i in (1, 2)) and vals(3) == vD, [vals(1), vals(2)])
    fresh()
    sel([0, 4])
    yield from case("Clear {A, E} without a transform", lambda: call(bpy.ops.image.bfa_layer_transform_clear), expect_cancel=True)
    # ------------------------------------------------------------ Fit / Fill / Stretch / Center
    for mode in ('FIT', 'FILL', 'STRETCH', 'CENTER'):
        fresh(); decorate()
        sel([1, 2, 3])
        before = {i: vals(i) for i in (1, 2, 3)}
        yield from case("%s {B, C, D}" % mode, lambda: call(bpy.ops.image.bfa_layer_fit, mode=mode))
        ok = True
        info = []
        for i in (1, 2, 3):
            b = before[i]
            lw, lh = b["size"]
            cs, sn = abs(math.cos(b["r"])), abs(math.sin(b["r"]))
            bw, bh = lw * cs + lh * sn, lw * sn + lh * cs
            sx, sy = W / bw, H / bh
            if mode == 'FIT':
                es = esy = min(sx, sy)
            elif mode == 'FILL':
                es = esy = max(sx, sy)
            elif mode == 'STRETCH':
                es, esy = sx, sy
            else:
                es, esy = b["s"], b["sy"]
            v = vals(i)
            good = close(v["s"], es) and close(v["sy"], esy) and close(v["ox"], (W - lw) / 2) and close(v["oy"], (H - lh) / 2) and close(v["r"], b["r"])
            ok = ok and good
            info.append((i, v["s"], es, v["sy"], esy))
        T.check("%s: every selected layer is placed against the canvas by its own size and rotation" % mode, ok, info)
    # ------------------------------------------------------------ Flip
    for horizontal, dname in ((True, 'HORIZONTAL'), (False, 'VERTICAL')):
        fresh(); decorate()
        sel([1, 3])
        pre = {i: pix(LS()[i].image).copy() for i in range(5)}
        rot = {i: LS()[i].rotation for i in range(5)}
        yield from case("Flip %s {B, D}" % dname, lambda: call(bpy.ops.image.bfa_layer_flip, direction=dname))
        ax = 1 if horizontal else 0
        okp = all(np.array_equal(pix(LS()[i].image), np.flip(pre[i], axis=ax)) for i in (1, 3))
        T.check("Flip %s {B, D}: the pixels of B and D are mirrored exactly, rotation negated" % dname, okp and all(close(LS()[i].rotation, -rot[i]) for i in (1, 3)))
        T.check("Flip %s {B, D}: C untouched" % dname, np.array_equal(pix(LS()[2].image), pre[2]) and close(LS()[2].rotation, rot[2]))
    fresh(); decorate()
    LS()[3].locked = True
    sel([1, 3])
    pre1 = pix(LS()[1].image).copy(); pre3 = pix(LS()[3].image).copy()
    yield from case("Flip {B, D locked}", lambda: call(bpy.ops.image.bfa_layer_flip, direction='HORIZONTAL'))
    T.check("Flip with D locked: B mirrored, D untouched", np.array_equal(pix(LS()[1].image), np.flip(pre1, axis=1)) and np.array_equal(pix(LS()[3].image), pre3))
    # ------------------------------------------------------------ Layer to Cursor
    fresh(); decorate()
    sel([1, 2, 3])
    S["space"].cursor_location = (0.25, 0.6)
    before = {i: vals(i) for i in (1, 2, 3)}
    cx0, cy0 = bbox_center([before[i] for i in (1, 2, 3)])
    yield from case("Layer to Cursor {B, C, D}", lambda: call(bpy.ops.image.bfa_layer_to_cursor))
    cx1, cy1 = bbox_center([vals(i) for i in (1, 2, 3)])
    T.check("Layer to Cursor: the bounding box centre of the three layers is on the cursor (%.3f, %.3f)" % (cx1, cy1), close(cx1, 0.25 * W, 1e-3) and close(cy1, 0.6 * H, 1e-3))
    T.check("Layer to Cursor: every layer moved by the same vector, nothing else changed", all(close(vals(i)["ox"] - before[i]["ox"], 0.25 * W - cx0, 1e-3) and close(vals(i)["oy"] - before[i]["oy"], 0.6 * H - cy0, 1e-3) and close(vals(i)["r"], before[i]["r"]) and close(vals(i)["s"], before[i]["s"]) for i in (1, 2, 3)))
    # a single selected layer: its own centre (old behaviour)
    fresh(); decorate()
    sel([2])
    S["space"].cursor_location = (0.5, 0.5)
    yield from case("Layer to Cursor {C}", lambda: call(bpy.ops.image.bfa_layer_to_cursor))
    v = vals(2)
    T.check("Layer to Cursor with one layer: its centre on the cursor", close(v["size"][0] / 2 + v["ox"], W / 2, 1e-3) and close(v["size"][1] / 2 + v["oy"], H / 2, 1e-3))

def rot2(v, a):
    c, s_ = math.cos(a), math.sin(a)
    return (c * v[0] - s_ * v[1], s_ * v[0] + c * v[1])


def centre_of(v):
    return (v["size"][0] / 2 + v["ox"], v["size"][1] / 2 + v["oy"])


def set_pivot(kind, cursor=(0.3, 0.7)):
    sp = S["space"]
    sp.pivot_point = {'BBOX': 'BOUNDING_BOX_CENTER', 'MEDIAN': 'MEDIAN_POINT', 'CURSOR': 'CURSOR'}[kind]
    sp.cursor_location = cursor


def pivot_px(kind, vs, cursor=(0.3, 0.7)):
    if kind == 'CURSOR':
        return (cursor[0] * W, cursor[1] * H)
    if kind == 'BBOX':
        return bbox_center(vs)
    cs = [centre_of(v) for v in vs]
    return (sum(c[0] for c in cs) / len(cs), sum(c[1] for c in cs) / len(cs))


def xf(fn, **kw):
    try:
        with ctx():
            return str(fn('EXEC_DEFAULT', True, **kw)), ""
    except RuntimeError as e:
        return "ERR", str(e)


def tcheck(label, got, exp, tol=2e-3):
    ok = all(abs(a - b) <= tol for a, b in zip(got, exp))
    T.check(label, ok, "got %s want %s" % ([round(x, 5) for x in got], [round(x, 5) for x in exp]))
    return ok


def vec6(v):
    return (v["ox"], v["oy"], v["s"], v["sy"], v["r"])


def part_3b():
    idx = (1, 2, 3)
    bpy.context.scene.bfa_layer_orientation = 'GLOBAL'
    # ---- calibration on ONE layer: the translate value to canvas pixels (UV units times the isotropic aspect), and the sign of rotate
    fresh(); decorate()
    sel([2])
    bpy.context.scene.bfa_layer_orientation = 'GLOBAL'
    v0 = vals(2)
    yield from case("calibration: Move one layer, value (0.1, 0.05), Global", lambda: xf(bpy.ops.transform.translate, value=(0.1, 0.05, 0.0), orient_type='GLOBAL'))
    v1 = vals(2)
    kx, ky = (v1["ox"] - v0["ox"]) / 0.1, (v1["oy"] - v0["oy"]) / 0.05
    T.check("one layer: a translate value is in canvas HEIGHTS (the isotropic UV aspect is the height): %.4f px per unit in X, %.4f in Y (height %d)" % (kx, ky, H),
            close(kx, H, 1e-2) and close(ky, H, 1e-2), (kx, ky))
    K = H
    # ---- Move
    for pv in ('BBOX', 'MEDIAN', 'CURSOR'):
        fresh(); decorate()
        sel(list(idx))
        set_pivot(pv)
        before = [vals(i) for i in idx]
        d = (0.08, -0.04)
        yield from case("Move {B, C, D} (%s pivot)" % pv, lambda: xf(bpy.ops.transform.translate, value=(d[0], d[1], 0.0), orient_type='GLOBAL'))
        ok = True
        for i, b in zip(idx, before):
            ok = tcheck("Move %s: layer %d offset moved by exactly the value, scale and rotation unchanged" % (pv, i), vec6(vals(i)), (b["ox"] + d[0] * K, b["oy"] + d[1] * K, b["s"], b["sy"], b["r"])) and ok
        T.check("Move %s: A and E untouched" % pv, vals(0)["ox"] == 0 and vals(4)["ox"] == 0)
    # ---- Rotate / Scale about every pivot
    for pv in ('BBOX', 'MEDIAN', 'CURSOR'):
        for kind in ('rotate', 'scale'):
            fresh(); decorate()
            sel(list(idx))
            set_pivot(pv)
            before = [vals(i) for i in idx]
            P = pivot_px(pv, before)
            if kind == 'rotate':
                ang = 0.5            # the 2D value is clockwise positive: the layers turn by -ang
                yield from case("Rotate {B, C, D} by %.2f (%s pivot)" % (ang, pv), lambda: xf(bpy.ops.transform.rotate, value=ang, orient_axis='Z'))
            else:
                f = 1.5
                yield from case("Scale {B, C, D} by %.1f (%s pivot)" % (f, pv), lambda: xf(bpy.ops.transform.resize, value=(f, f, f)))
            for i, b in zip(idx, before):
                c = centre_of(b)
                rel = (c[0] - P[0], c[1] - P[1])
                if kind == 'rotate':
                    nc = rot2(rel, -ang)
                    exp = (b["ox"] + P[0] + nc[0] - c[0], b["oy"] + P[1] + nc[1] - c[1], b["s"], b["sy"], b["r"] - ang)
                else:
                    exp = (b["ox"] + (f - 1) * rel[0], b["oy"] + (f - 1) * rel[1], b["s"] * f, b["sy"] * f, b["r"])
                tcheck("%s %s: layer %d (rotation %.2f, size %s) value exact" % (kind, pv, i, b["r"], b["size"]), vec6(vals(i)), exp)
            T.check("%s %s: A and E untouched" % (kind, pv), vals(0)["ox"] == 0 and vals(4)["ox"] == 0)
    # ---- a locked layer stays put and does not count in the pivot; a selected group gives its layers
    fresh(); decorate()
    LS()[3].locked = True
    sel(list(idx))
    set_pivot('BBOX')
    before = {i: vals(i) for i in idx}
    P = pivot_px('BBOX', [before[1], before[2]])
    f = 1.5
    yield from case("Scale {B, C, D locked} by 1.5", lambda: xf(bpy.ops.transform.resize, value=(f, f, f)))
    T.check("locked D did not move", vals(3) == before[3])
    for i in (1, 2):
        c = centre_of(before[i])
        tcheck("locked in the selection: layer %d scaled about the box of B and C only" % i, vec6(vals(i)), (before[i]["ox"] + (f - 1) * (c[0] - P[0]), before[i]["oy"] + (f - 1) * (c[1] - P[1]), before[i]["s"] * f, before[i]["sy"] * f, before[i]["r"]))
    fresh(); decorate()
    sel([3]); op("bfa_layer_group_new", "flat")
    gi = fl().bfa_layers.active_index
    LS()[gi].name = "G"
    op("bfa_layer_move_to", "flat", index=1, target=gi, location='INTO')
    gi = [l.name for l in LS()].index("G")
    op("bfa_layer_move_to", "flat", index=[l.name for l in LS()].index("C"), target=gi, location='INTO')
    gi = [l.name for l in LS()].index("G")
    sel([gi], active=gi)
    set_pivot('BBOX')
    byn = {l.name: vals(i) for i, l in enumerate(LS()) if not l.is_group}
    P = bbox_center([byn["B"], byn["C"]])
    yield from case("Move group G (B, C inside) by (0.05, 0.05)", lambda: xf(bpy.ops.transform.translate, value=(0.05, 0.05, 0.0), orient_type='GLOBAL'))
    now = {l.name: vals(i) for i, l in enumerate(LS()) if not l.is_group}
    T.check("group selected: B and C moved by the value, D (outside) did not", all(close(now[n]["ox"], byn[n]["ox"] + 0.05 * K, 2e-3) for n in "BC") and now["D"] == byn["D"], [now[n]["ox"] - byn[n]["ox"] for n in "BCD"])
    # ---- scale of layers with DIFFERENT rotations: constraint ignored, still the uniform result
    fresh(); decorate()
    sel(list(idx))
    set_pivot('BBOX')
    before = [vals(i) for i in idx]
    P = pivot_px('BBOX', before)
    f = 1.5
    yield from case("Scale {B, C, D} with an X constraint (different rotations)", lambda: xf(bpy.ops.transform.resize, value=(f, 1.0, 1.0), constraint_axis=(True, False, False), orient_type='LOCAL'))
    for i, b in zip(idx, before):
        c = centre_of(b)
        tcheck("different rotations + X constraint: layer %d got the UNIFORM scale (constraint ignored)" % i, vec6(vals(i)), (b["ox"] + (f - 1) * (c[0] - P[0]), b["oy"] + (f - 1) * (c[1] - P[1]), b["s"] * f, b["sy"] * f, b["r"]))
    # ---- the same rotation on every layer: own-axis non-uniform scale is allowed
    for axis in ('X', 'Y'):
        fresh()
        for i in idx:
            setl(i, offset_x=4.0 * i, offset_y=-2.0 * i, rotation=0.4, scale=1.0)
        sel(list(idx))
        set_pivot('BBOX')
        before = [vals(i) for i in idx]
        P = pivot_px('BBOX', before)
        f = 1.5
        u = (math.cos(0.4), math.sin(0.4)) if axis == 'X' else (-math.sin(0.4), math.cos(0.4))
        val = (f, 1.0, 1.0) if axis == 'X' else (1.0, f, 1.0)
        con = (True, False, False) if axis == 'X' else (False, True, False)
        yield from case("Scale {B, C, D} same rotation, %s constraint" % axis, lambda: xf(bpy.ops.transform.resize, value=val, constraint_axis=con, orient_type='LOCAL'))
        for i, b in zip(idx, before):
            c = centre_of(b)
            dd = (c[0] - P[0]) * u[0] + (c[1] - P[1]) * u[1]
            exp = (b["ox"] + (f - 1) * dd * u[0], b["oy"] + (f - 1) * dd * u[1], b["s"] * (f if axis == 'X' else 1.0), b["sy"] * (f if axis == 'Y' else 1.0), b["r"])
            tcheck("same rotation, %s constraint: layer %d scaled along its own axis, centre moved along it" % (axis, i), vec6(vals(i)), exp)
    # ---- negative scale keeps everything
    fresh(); decorate()
    sel(list(idx))
    before = [vals(i) for i in idx]
    r, m = xf(bpy.ops.transform.resize, value=(-1.0, -1.0, -1.0))
    yield 0.4
    T.check("a negative factor changed no layer", all(vec6(vals(i)) == vec6(b) for i, b in zip(idx, before)), [vals(i) for i in idx])
    # ---- Auto Apply applies every transformed layer in the same step
    fresh(); decorate()
    sel(list(idx))
    bpy.context.scene.bfa_layer_auto_apply = True
    yield 0.2
    set_pivot('BBOX')
    yield from case("Move {B, C, D} with Auto Apply", lambda: xf(bpy.ops.transform.translate, value=(0.05, 0.02, 0.0)))
    T.check("Auto Apply: all three layers applied (identity placement at the canvas size)", all(vals(i)["s"] == 1 and vals(i)["r"] == 0 and vals(i)["size"] == (W, H) and vals(i)["ox"] == 0 for i in idx), [vals(i) for i in idx])
    bpy.context.scene.bfa_layer_auto_apply = False
    # ---- F9 / the redo panel: change the value of the last operator, all layers follow
    fresh(); decorate()
    sel(list(idx))
    set_pivot('BBOX')
    before = [vals(i) for i in idx]
    undo_push("before redo panel")
    yield 0.3
    r, m = xf(bpy.ops.transform.translate, value=(0.03, 0.0, 0.0), orient_type='GLOBAL')
    yield 0.4
    n0 = depth()
    lastop = bpy.context.window_manager.operators[-1]
    lastop.properties.value = (0.07, 0.01, 0.0)
    with ctx():
        r2 = str(bpy.ops.ed.undo_redo('EXEC_DEFAULT', True))
    yield 0.5
    T.check("redo panel: undo_redo finished (%s) and made no extra step (%d -> %d)" % (r2, n0, depth()), 'FINISHED' in r2 and depth() == n0)
    for i, b in zip(idx, before):
        tcheck("redo panel: layer %d follows the new value" % i, vec6(vals(i)), (b["ox"] + 0.07 * K, b["oy"] + 0.01 * K, b["s"], b["sy"], b["r"]))


# ======================================================================================================== real events
def zoom_of():
    z = S["space"].zoom
    return float(z[0]) if hasattr(z, "__len__") else float(z)


def to_window(px, py):
    z = zoom_of()
    r = S["region"]
    X = r.width / 2 + 0.5 + z * (px - 0.5 - W / 2)
    Y = r.height / 2 + 0.5 + z * (py - 0.5 - H / 2)
    return r.x + X, r.y + Y


def ev(t, val, x, y, **kw):
    S["win"].event_simulate(type=t, value=val, x=int(round(x)), y=int(round(y)), **kw)


def steps_(a, b, n=8):
    return [(round(a[0] + (b[0] - a[0]) * i / n), round(a[1] + (b[1] - a[1]) * i / n)) for i in range(n + 1)]


def drag_threshold():
    inp = bpy.context.preferences.inputs
    sysp = bpy.context.preferences.system
    return inp.drag_threshold_mouse * sysp.ui_scale * sysp.dpi / 72.0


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


def gdrag(points, release=True):
    x, y = points[0]
    ev('MOUSEMOVE', 'NOTHING', x, y)
    yield 0.25
    ev('MOUSEMOVE', 'NOTHING', x, y)
    yield 0.1
    ev('LEFTMOUSE', 'PRESS', x, y)
    yield 0.1
    for (x, y) in points[1:]:
        ev('MOUSEMOVE', 'NOTHING', x, y)
        yield 0.05
    if release:
        ev('LEFTMOUSE', 'RELEASE', x, y)
        yield 0.35


def region_centre():
    r = S["region"]
    return r.x + r.width // 2, r.y + r.height // 2


def key_press(k, x, y, **kw):
    ev(k, 'PRESS', x, y, **kw)
    ev(k, 'RELEASE', x, y, **kw)


UNI = {'ZERO': '0', 'ONE': '1', 'TWO': '2', 'THREE': '3', 'FOUR': '4', 'FIVE': '5', 'SIX': '6', 'SEVEN': '7', 'EIGHT': '8',
       'NINE': '9', 'PERIOD': '.', 'X': 'x', 'Y': 'y'}


def modal(opname, path, typed=None, confirm=True, cancel_with='ESC'):
    """Generator: the transform operator is invoked like the tool does (mouse at the first path point; the View mode of the Image
    Editor has no G / R / S keys, see the tools test), the mouse follows the path, typed keys (event types, real key events with
    their characters), then Enter confirms or Esc / right click cancels."""
    x, y = path[0]
    ev('MOUSEMOVE', 'NOTHING', x, y)
    yield 0.3
    with ctx():
        getattr(bpy.ops.transform, opname)('INVOKE_DEFAULT')
    yield 0.3
    for (x, y) in path[1:]:
        ev('MOUSEMOVE', 'NOTHING', x, y)
        yield 0.08
    for k in (typed or []):
        S["win"].event_simulate(type=k, value='PRESS', unicode=UNI.get(k, ""), x=int(x), y=int(y))
        yield 0.15
    if confirm:
        key_press('RET', x, y)
    elif cancel_with == 'ESC':
        key_press('ESC', x, y)
    else:
        ev('RIGHTMOUSE', 'PRESS', x, y)
        ev('RIGHTMOUSE', 'RELEASE', x, y)
    yield 0.5


def last_op_props():
    op_ = bpy.context.window_manager.operators[-1]
    return op_.bl_idname, op_.properties


def live_bbox():
    vs = [vals(i) for i in (1, 2, 3)]
    pts = []
    for v in vs:
        pts += placed_corners(v, *v["size"])
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    return min(xs), min(ys), max(xs), max(ys)


def undo_pos():
    path = os.environ["BFA_LAYERS_LOG"]
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="pos", filepath=path)
    lines = open(path).read().splitlines()
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    st = [l for l in lines[start + 1:] if l.startswith("UNDOSTEP")]
    act = [i for i, l in enumerate(st) if " active=1 " in l]
    return (act[0] if act else -1), len(st)


def part_real():
    idx = (1, 2, 3)
    sp = S["space"]
    bpy.context.scene.bfa_layer_orientation = 'GLOBAL'
    fresh(); decorate()
    sp.mode = 'VIEW'
    sp.cursor_location = (-5000.0, -5000.0)
    with ctx():
        bpy.ops.image.view_all(fit_view=True)
    yield 0.6
    sel(list(idx))
    set_pivot('BBOX', cursor=(-5000.0, -5000.0))
    undo_push("real start")
    yield 0.4
    z = zoom_of()
    cx, cy = region_centre()
    # ---- G with the mouse: every layer follows the mouse travel (Global orientation)
    before = [vals(i) for i in idx]
    undo_push("set-up of G mouse")
    yield 0.4
    path = [(cx, cy), (cx + 40, cy + 6), (cx + 80, cy + 12), (cx + 120, cy - 30)]
    yield from modal('translate', path)
    idn, pr = last_op_props()
    T.check("G + mouse: the operator that ran is %s" % idn, idn == "TRANSFORM_OT_translate")
    ex, ey = (path[-1][0] - path[0][0]) / z, (path[-1][1] - path[0][1]) / z
    for i, b in zip(idx, before):
        tcheck("G + mouse: layer %d moved by the mouse travel in canvas pixels (%.2f, %.2f)" % (i, ex, ey), vec6(vals(i)), (b["ox"] + ex, b["oy"] + ey, b["s"], b["sy"], b["r"]), tol=0.6)
    d0 = vals(1)["ox"] - before[0]["ox"]
    T.check("G + mouse: all three layers moved by the SAME vector", all(close(vals(i)["ox"] - b["ox"], d0, 1e-4) and close(vals(i)["oy"] - b["oy"], vals(1)["oy"] - before[0]["oy"], 1e-4) for i, b in zip(idx, before)))
    T.check("G + mouse: the three layers are ONE visible user undo step (%d, steps %s)" % (depth(), names()[-3:]), depth() == 1)
    undo(); yield 0.4
    T.check("G + mouse: ONE Ctrl+Z restores all three exactly", all(vec6(vals(i)) == vec6(b) for i, b in zip(idx, before)), [vals(i) for i in idx])
    redo(); yield 0.4
    T.check("G + mouse: redo brings the move back", close(vals(1)["ox"] - before[0]["ox"], d0, 1e-4))
    undo(); yield 0.4
    # ---- Esc and right click restore all, no step
    for how in ('ESC', 'RMB'):
        before = [vals(i) for i in idx]
        undo_push("set-up of cancel " + how)
        yield 0.4
        yield from modal('translate', path, confirm=False, cancel_with=how)
        T.check("G + mouse, cancelled with %s: all three layers are back exactly" % how, all(vec6(vals(i)) == vec6(b) for i, b in zip(idx, before)), [vals(i) for i in idx])
        T.check("G cancelled with %s pushes no undo step" % how, depth() == 0, "%d %s" % (depth(), names()[-3:]))
    # ---- typed values
    for key, typed, label in (('rotate', ['THREE', 'ZERO'], "R 30"), ('resize', ['ONE', 'PERIOD', 'FIVE'], "S 1.5")):
        before = [vals(i) for i in idx]
        P = pivot_px('BBOX', before)
        yield from modal(key, [(cx, cy), (cx + 30, cy)], typed=typed)
        idn, pr = last_op_props()
        if key == 'rotate':
            ang = pr.value
            T.check("%s typed: the operator value is 30 degrees (%.4f rad)" % (label, ang), close(abs(ang), math.radians(30), 1e-4), ang)
            for i, b in zip(idx, before):
                c = centre_of(b)
                rel = (c[0] - P[0], c[1] - P[1])
                nc = rot2(rel, -ang)
                tcheck("%s typed: layer %d turned about the bounding box centre, rotation added to its own" % (label, i), vec6(vals(i)), (b["ox"] + P[0] + nc[0] - c[0], b["oy"] + P[1] + nc[1] - c[1], b["s"], b["sy"], b["r"] - ang))
        else:
            f = pr.value[0]
            T.check("%s typed: the operator value is 1.5 (%s)" % (label, f), close(f, 1.5, 1e-4) and close(pr.value[1], 1.5, 1e-4), tuple(pr.value))
            for i, b in zip(idx, before):
                c = centre_of(b)
                tcheck("%s typed: layer %d scaled uniformly about the bounding box centre (rotations differ)" % (label, i), vec6(vals(i)), (b["ox"] + 0.5 * (c[0] - P[0]), b["oy"] + 0.5 * (c[1] - P[1]), b["s"] * 1.5, b["sy"] * 1.5, b["r"]))
        undo(); yield 0.4
    # ---- S with the mouse about the pivot, then an X constraint typed while the layers differ in rotation
    before = [vals(i) for i in idx]
    P = pivot_px('BBOX', before)
    pw = to_window(*P)
    yield from modal('resize', [(pw[0] + 60, pw[1]), (pw[0] + 90, pw[1]), (pw[0] + 120, pw[1])])
    idn, pr = last_op_props()
    f = pr.value[0]
    T.check("S + mouse: factor %.4f is the distance ratio of the mouse to the pivot (2.0)" % f, close(f, 2.0, 0.05), f)
    for i, b in zip(idx, before):
        c = centre_of(b)
        tcheck("S + mouse: layer %d exact for the factor of the operator" % i, vec6(vals(i)), (b["ox"] + (f - 1) * (c[0] - P[0]), b["oy"] + (f - 1) * (c[1] - P[1]), b["s"] * f, b["sy"] * f, b["r"]))
    undo(); yield 0.4
    # BFA - round 14: this check is about the LOCAL orientation (layers of different rotations have no common axes: uniform only). With the
    # Global orientation the same keys stretch every layer along the canvas X (shear): test_global_scale_skew.py part 4 (three layers of different rotations, Global S X) and test_global_scale_mouse.py part C3 (the Global cage of two layers).
    bpy.context.scene.bfa_layer_orientation = 'LOCAL'
    before = [vals(i) for i in idx]
    yield from modal('resize', [(pw[0] + 60, pw[1]), (pw[0] + 90, pw[1])], typed=['X', 'ONE', 'PERIOD', 'FIVE'])
    for i, b in zip(idx, before):
        c = centre_of(b)
        tcheck("S X 1.5 typed with different rotations: layer %d got the uniform 1.5 (axis ignored)" % i, vec6(vals(i)), (b["ox"] + 0.5 * (c[0] - P[0]), b["oy"] + 0.5 * (c[1] - P[1]), b["s"] * 1.5, b["sy"] * 1.5, b["r"]))
    undo(); yield 0.4
    bpy.context.scene.bfa_layer_orientation = 'LOCAL'   # BFA - round 14: the old cage of several layers (uniform corners, inert sides) is the Local one; Global is in test_global_scale_mouse.py

    # ================================================================ the cage of several layers
    with ctx():
        bpy.ops.wm.tool_set_by_id(name="builtin.layer_transform")
    yield 0.6
    sel(list(idx))
    undo_push("cage start")
    yield 0.4
    lo_x, lo_y, hi_x, hi_y = live_bbox()
    r_ = S["region"]
    with ctx():
        bpy.ops.image.view_zoom_ratio(ratio=min(r_.height / (2.2 * (hi_y - lo_y)), r_.width / (1.8 * (hi_x - lo_x))))
    yield 0.5
    z = zoom_of()
    handle = 0.15 * bpy.context.preferences.view.gizmo_size * bpy.context.preferences.system.ui_scale * bpy.context.preferences.system.dpi / 72.0
    # centre handle: move
    before = [vals(i) for i in idx]
    c0 = to_window((lo_x + hi_x) / 2, (lo_y + hi_y) / 2)
    target = (c0[0] + 36, c0[1] - 24)
    path = jump_first(steps_(c0, target))
    k = start_index(path)
    undo_push("set-up of cage move")
    yield 0.4
    yield from gdrag(path)
    ex, ey = (target[0] - path[k][0]) / z, (target[1] - path[k][1]) / z
    for i, b in zip(idx, before):
        tcheck("cage centre handle: layer %d moved by the mouse path (%.2f, %.2f), scale and rotation unchanged" % (i, ex, ey), vec6(vals(i)), (b["ox"] + ex, b["oy"] + ey, b["s"], b["sy"], b["r"]), tol=0.6)
    T.check("cage move: all three layers are ONE visible user undo step (%d, %s)" % (depth(), names()[-3:]), depth() == 1)
    undo(); yield 0.4
    T.check("cage move: ONE Ctrl+Z restores all three exactly", all(vec6(vals(i)) == vec6(b) for i, b in zip(idx, before)))
    # Esc during a cage drag
    undo_push("set-up of cage esc")
    yield 0.4
    pts = jump_first(steps_(c0, (c0[0] + 80, c0[1] + 60)))
    x, y = pts[0]
    ev('MOUSEMOVE', 'NOTHING', x, y); yield 0.3
    ev('LEFTMOUSE', 'PRESS', x, y); yield 0.1
    for (x, y) in pts[1:]:
        ev('MOUSEMOVE', 'NOTHING', x, y); yield 0.05
    T.check("cage Esc test: the layers moved while dragging", abs(vals(1)["ox"] - before[0]["ox"]) > 1.0)
    ev('ESC', 'PRESS', x, y); yield 0.1
    ev('ESC', 'RELEASE', x, y); yield 0.2
    ev('LEFTMOUSE', 'RELEASE', x, y); yield 0.4
    T.check("cage Esc: all three layers are back exactly and no step was pushed", all(vec6(vals(i)) == vec6(b) for i, b in zip(idx, before)) and depth() == 0, "%d %s" % (depth(), names()[-3:]))
    # corner handle (top right): uniform scale about the opposite (bottom left) corner of the box
    before = [vals(i) for i in idx]
    lo_x, lo_y, hi_x, hi_y = live_bbox()
    tr = to_window(hi_x, hi_y)
    pivot_c = (lo_x, lo_y)
    pw = to_window(*pivot_c)
    dirv = (tr[0] - pw[0], tr[1] - pw[1])
    dl = math.hypot(*dirv)
    p_end = (tr[0] + dirv[0] / dl * 60, tr[1] + dirv[1] / dl * 60)
    path = jump_first(steps_(tr, p_end, 10))
    k = start_index(path)
    undo_push("set-up of cage corner")
    yield 0.4
    yield from gdrag(path)
    f = vals(1)["s"] / before[0]["s"]
    expect = math.hypot(p_end[0] - pw[0], p_end[1] - pw[1]) / math.hypot(path[k][0] - pw[0], path[k][1] - pw[1])
    T.check("cage corner: factor %.4f is the distance ratio to the opposite corner (%.4f)" % (f, expect), abs(f - expect) / expect < 0.04)
    for i, b in zip(idx, before):
        c = centre_of(b)
        tcheck("cage corner: layer %d scaled by the SAME factor about the opposite corner, rotation unchanged (uniform: both scales)" % i,
               vec6(vals(i)), (b["ox"] + (f - 1) * (c[0] - pivot_c[0]), b["oy"] + (f - 1) * (c[1] - pivot_c[1]), b["s"] * f, b["sy"] * f, b["r"]), tol=3e-3)
    T.check("cage corner: ONE visible user undo step (%d, %s)" % (depth(), names()[-3:]), depth() == 1)
    undo(); yield 0.4
    T.check("cage corner: Ctrl+Z restores all three exactly", all(vec6(vals(i)) == vec6(b) for i, b in zip(idx, before)))
    # side handle: no handle, nothing changes
    lo_x, lo_y, hi_x, hi_y = live_bbox()
    mid_r = to_window(hi_x, (lo_y + hi_y) / 2)
    path = jump_first(steps_(mid_r, (mid_r[0] + 50, mid_r[1]), 8))
    yield from gdrag(path)
    T.check("cage side handle: a drag on the right edge changes nothing (no side handles for several layers)", all(vec6(vals(i)) == vec6(b) for i, b in zip(idx, before)), [vals(i) for i in idx])
    # rotate handle above the box
    before = [vals(i) for i in idx]
    lo_x, lo_y, hi_x, hi_y = live_bbox()
    cc = ((lo_x + hi_x) / 2, (lo_y + hi_y) / 2)
    cw = to_window(*cc)
    r_dist = z * (hi_y - lo_y) / 2 + 1.5 * handle
    h0 = (cw[0], cw[1] + r_dist)
    phi = 0.5
    pts = []
    for i in range(11):
        ang = math.atan2(h0[1] - cw[1], h0[0] - cw[0]) + phi * i / 10
        pts.append((round(cw[0] + r_dist * math.cos(ang)), round(cw[1] + r_dist * math.sin(ang))))
    pts = jump_first(pts)
    k = start_index(pts)
    expect_dr = math.atan2(pts[-1][1] - cw[1], pts[-1][0] - cw[0]) - math.atan2(pts[k][1] - cw[1], pts[k][0] - cw[0])
    undo_push("set-up of cage rotate")
    yield 0.4
    yield from gdrag(pts)
    dr = vals(1)["r"] - before[0]["r"]
    T.check("cage rotate handle: rotation changed by %.4f rad, expected %.4f (the mouse turn after the drag started)" % (dr, expect_dr), abs(dr - expect_dr) < 0.015)
    for i, b in zip(idx, before):
        c = centre_of(b)
        rel = (c[0] - cc[0], c[1] - cc[1])
        nc = rot2(rel, dr)
        tcheck("cage rotate: layer %d turned about the box centre by the same angle, scale unchanged" % i, vec6(vals(i)), (b["ox"] + cc[0] + nc[0] - c[0], b["oy"] + cc[1] + nc[1] - c[1], b["s"], b["sy"], b["r"] + dr), tol=3e-3)
    T.check("cage rotate: ONE visible user undo step (%d, %s)" % (depth(), names()[-3:]), depth() == 1)
    undo(); yield 0.4
    T.check("cage rotate: Ctrl+Z restores all three exactly", all(vec6(vals(i)) == vec6(b) for i, b in zip(idx, before)))
    # one layer: the old cage (its own rectangle, side handles work)
    sel([2])
    yield 0.5
    v0 = vals(2)
    c = centre_of(v0)
    top_mid = (c[0] - math.sin(v0["r"]) * v0["size"][1] / 2 * v0["sy"], c[1] + math.cos(v0["r"]) * v0["size"][1] / 2 * v0["sy"])
    tw = to_window(*top_mid)
    uy = (-math.sin(v0["r"]), math.cos(v0["r"]))
    path = jump_first(steps_(tw, (tw[0] + uy[0] * 40, tw[1] + uy[1] * 40), 10))
    yield from gdrag(path)
    T.check("one layer selected: the side handle of its own cage still scales it (Y scale %.3f -> %.3f)" % (v0["sy"], vals(2)["sy"]), vals(2)["sy"] > v0["sy"] * 1.05 and close(vals(2)["s"], v0["s"], 1e-4))
    undo(); yield 0.4


def gen():
    import bfa_paint_layers_spike as addon
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    setup_editor('VIEW', ui=True)
    bpy.context.preferences.edit.undo_steps = 200
    yield from part_3a()
    for name in ("part_3b", "part_real"):
        fn = globals().get(name)
        if fn:
            yield from fn()


run_gen(T, gen)
