# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Fix round 8, items 1 and 10: Auto Apply applies the layers that were TRANSFORMED, never the active layer when it was not a
target (locked / hidden / a group), and the cage, the 2D box, the pivot and the transform tool use the SAME target list when the
selection resolves to one layer that is not the active one. Also item 12 (Apply of several layers: validation first) and the
lock guard of Apply on a locked layer. env FLOAT=0|1.
Run: bforartists.exe --factory-startup --enable-event-simulate --python test_fix8_targets.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv8 import *

T = Test("fix8_targets")


def gen():
    setup_editor('VIEW', ui=True)
    bpy.context.preferences.edit.undo_steps = 200
    yield 0.5
    # ---- case 1: active B is locked and rotated, C selected; Auto Apply on
    fresh(3)
    setl(1, rotation=0.5, offset_x=3.0)
    setl(1, locked=True)
    sel([2, 1], active=1)
    bpy.context.scene.bfa_layer_auto_apply = True
    yield 0.3
    b0, c0 = vals(1), vals(2)
    hb0, hc0 = hsh(LS()[1].image), hsh(LS()[2].image)
    r, m = xf(bpy.ops.transform.translate, value=(0.1, 0.0, 0.0), orient_type='GLOBAL')
    yield 0.5
    b1, c1 = vals(1), vals(2)
    T.check("case1: the move ran (FINISHED)", "FINISHED" in r, (r, m))
    T.check("case1: locked active layer B keeps its placement (rotation 0.5, offset 3)", b1 == b0 and abs(b1["r"] - 0.5) < 1e-4, (b0, b1))
    T.check("case1: locked active layer B keeps its pixels", hsh(LS()[1].image) == hb0)
    T.check("case1: the moved layer C was auto-applied (offset 0, pixels changed)", c1["ox"] == 0 and hsh(LS()[2].image) != hc0, (c0, c1))
    # ---- case 2: hidden active layer
    fresh(3)
    setl(1, offset_x=5.0)
    setl(1, visible=False)
    sel([2, 1], active=1)
    yield 0.3
    b0, c0 = vals(1), vals(2)
    hb0, hc2 = hsh(LS()[1].image), hsh(LS()[2].image)
    r, m = xf(bpy.ops.transform.translate, value=(0.1, 0.0, 0.0), orient_type='GLOBAL')
    yield 0.5
    b1, c1 = vals(1), vals(2)
    T.check("case2: hidden active B untouched (placement and pixels)", b1 == b0 and hsh(LS()[1].image) == hb0, (b0, b1))
    T.check("case2: moved C was auto-applied (offset 0, pixels resampled)", c1["ox"] == 0 and hsh(LS()[2].image) != hc2, (c0, c1))
    # ---- case 3: active GROUP with one child layer
    fresh(3)
    sel([2], active=2)
    op("bfa_layer_group_new", "flat")
    yield 0.2
    gi = next(i for i, l in enumerate(LS()) if l.is_group)
    ci = next(i for i, l in enumerate(LS()) if l.name == "C")
    call(bpy.ops.image.bfa_layer_move_to, image="flat", index=ci, target=gi, location="INTO")
    yield 0.2
    gi = next(i for i, l in enumerate(LS()) if l.is_group)
    for l in LS():
        l.select = False
    fl().bfa_layers.active_index = gi
    yield 0.3
    ci = next(i for i, l in enumerate(LS()) if l.name == "C")
    c0 = vals(ci)
    hc0 = hsh(LS()[ci].image)
    r, m = xf(bpy.ops.transform.translate, value=(0.1, 0.0, 0.0), orient_type='GLOBAL')
    yield 0.5
    ci = next(i for i, l in enumerate(LS()) if l.name == "C")
    c1 = vals(ci)
    T.check("case3: the only child of the active group moved and was auto-applied", c1["ox"] == 0 and hsh(LS()[ci].image) != hc0, (c0, c1))
    bpy.context.scene.bfa_layer_auto_apply = False
    # ---- case 4: no Auto Apply: undo restores the single non-active target
    fresh(3)
    setl(1, rotation=0.5)
    setl(1, locked=True)
    undo_push("mark4")
    sel([2, 1], active=1)
    yield 0.3
    c0 = vals(2)
    xf(bpy.ops.transform.translate, value=(0.1, 0.0, 0.0), orient_type='GLOBAL')
    yield 0.4
    c1 = vals(2)
    undo(); yield 0.4
    c2 = vals(2)
    T.check("case4: undo of the move of the non-active single target restores it", c2 == c0 and c1 != c0, (c0, c1, c2))

    # ---- item 10: cage, box, pivot and tool agree (active B locked, C selected)
    fresh(3)
    flat = fl()
    setl(2, offset_x=6.0, offset_y=-4.0, rotation=0.3, scale=0.5)
    setl(1, locked=True)
    sel([2, 1], active=1)
    with ctx():
        bpy.ops.wm.tool_set_by_id(name="builtin.layer_transform")
    yield 0.8
    S["area"].tag_redraw()
    yield 0.6
    info = layer_info("one_target")
    T.log("layer_info", info)
    T.check("item 10: the transform targets are exactly layer C (index 2)", info["targets_ok"] and info["targets"] == [2], info["targets"])
    T.check("item 10: the cage is linked, shown and on layer C (not the locked active B)",
            info["cage"] and not info["cage_hidden"] and info["cage_index"] == 2 and not info["cage_multi"], info)
    # the 2D box = the bounds of layer C placed (UV units), computed from the properties
    import math
    w, h = flat.size
    l = LS()[2]
    lw, lh = l.image.size
    cx, cy = lw * 0.5 + l.offset[0], lh * 0.5 + l.offset[1]
    c_, s_ = math.cos(l.rotation), math.sin(l.rotation)
    xs, ys = [], []
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        x, y = sx * 0.5 * lw * l.scale[0], sy * 0.5 * lh * l.scale[1]
        xs.append((cx + c_ * x - s_ * y) / w)
        ys.append((cy + s_ * x + c_ * y) / h)
    want = (min(xs), min(ys), max(xs), max(ys))
    T.check("item 10: the 2D box is the box of layer C (|diff| < 1e-4 UV)",
            info["has_bounds"] and max(abs(a - b) for a, b in zip(info["bounds"], want)) < 1e-4, (info["bounds"], want))
    T.check("item 10: the pivot is the centre of layer C (UV)",
            info["has_pivot"] and abs(info["pivot"][0] - cx / w) < 1e-4 and abs(info["pivot"][1] - cy / h) < 1e-4,
            (info["pivot"], cx / w, cy / h))
    c0, b0 = vals(2), vals(1)
    xf(bpy.ops.transform.translate, value=(0.1, 0.0, 0.0), orient_type='GLOBAL')
    yield 0.4
    c1, b1 = vals(2), vals(1)
    T.check("item 10: the Move changed layer C and not the locked active B", c1["ox"] != c0["ox"] and b1 == b0, (c0, c1, b0, b1))
    # three layers selected, active locked: cage on all of them
    sel([0, 2, 1], active=1)
    yield 0.6
    S["area"].tag_redraw(); yield 0.5
    info = layer_info("two_targets")
    T.check("item 10: two targets (A and C), one cage around both", info["targets"] == [0, 2] and info["cage"] and info["cage_multi"] and not info["cage_hidden"], info)

    # ---- locked layer: Apply Transform with an explicit index refuses (lock guard) and changes nothing
    fresh(2)
    setl(1, offset_x=4.0)
    setl(1, locked=True)
    v0, h0 = vals(1), hsh(LS()[1].image)
    r, m = call(bpy.ops.image.bfa_layer_transform_apply, image="flat", index=1)
    yield 0.2
    T.check("Apply on a locked layer is refused, nothing changes", r == "ERR" and vals(1) == v0 and hsh(LS()[1].image) == h0, (r, m.strip()[-80:]))

    # ---- item 12: Apply of several layers: all done in ONE step, or nothing (a layer that cannot be applied refuses first)
    fresh(4)
    for i in (1, 2, 3):
        setl(i, offset_x=2.0 * i)
    undo_push("mark12")
    sel([1, 2, 3], active=3)
    d0 = len(names())
    r, m = call(bpy.ops.image.bfa_layer_transform_apply, image="flat")
    yield 0.4
    T.check("item 12: Apply of 3 selected layers: FINISHED, all offsets 0, ONE undo step",
            "FINISHED" in r and all(vals(i)["ox"] == 0 for i in (1, 2, 3)) and len(names()) - d0 == 1, (r, m, len(names()) - d0, names()[-4:]))
    undo(); yield 0.5
    T.check("item 12: one undo gives all three offsets back", [vals(i)["ox"] for i in (1, 2, 3)] == [2.0, 4.0, 6.0], [vals(i)["ox"] for i in (1, 2, 3)])


run_gen(T, gen)
