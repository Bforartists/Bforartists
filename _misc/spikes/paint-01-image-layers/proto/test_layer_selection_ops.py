# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Round 10, step 1: the layer operators on the SELECTION of layers (key `selected`, the active layer counts as selected).
Delete, Duplicate, Move Up / Down, New Group from the selection, Merge Selected: each on selections inside one group and
across groups, a selected group together with its child (acts once), a locked layer in the selection (refused, the layer
named, nothing changes), the pixels of Merge Selected against the numpy reference of the compositor (pcommon.reference_flat),
one undo step each, undo and redo restore the exact state (stack, selection keys, pixels of every layer image, the set of
images). env FLOAT=0|1.
Run: bforartists.exe --factory-startup --enable-event-simulate --python test_layer_selection_ops.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("layer_selection_ops")
W, H = 64, 48
NAMES = "ABCDEFG"


def idp_layers(flat):
    p = flat["bfa_paint"]
    return [p["layers"]["L%03d" % i] for i in range(p["count"])]


def selflags(flat):
    return [int(g.get("selected", 0)) for g in idp_layers(flat)]


def names_of(flat):
    return [t[1] for t in describe(flat)["layers"]]


def levels_of(flat):
    return [t[12] for t in describe(flat)["layers"]]


def fresh(n=5, blends=None):
    for im in list(bpy.data.images):
        bpy.data.images.remove(im)
    flat = make_img("flat", W, H)
    set_pix(flat, gradient(W, H))
    bpy.context.window_manager.windows[0]  # noqa
    op("bfa_make_layered", "flat")
    for i in range(1, n):
        op("bfa_layer_new", "flat")
    L = flat.bfa_layers.layers
    for i in range(n):
        L[i].name = NAMES[i]
        set_pix(L[i].image, random_layer(W, H, 100 + i))
    refresh()
    S["space"].image = flat
    return flat


def sel(flat, idx, active=None):
    L = flat.bfa_layers.layers
    for i, l in enumerate(L):
        l.select = i in idx
    flat.bfa_layers.active_index = idx[-1] if active is None else active


def full(flat):
    flat = bpy.data.images["flat"]
    st = state()
    st["sel"] = selflags(flat)
    return st


def same(a, b):
    e = diff_states(a, b)
    if a["sel"] != b["sel"]:
        e.append("selection keys %s != %s" % (a["sel"], b["sel"]))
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
    nm = names()
    return next((i + 1 for i, n in enumerate(nm) if n.endswith("*")), len(nm))


def call(fn, **kw):
    try:
        with ctx():
            return str(fn(image="flat", **kw)), ""
    except RuntimeError as e:
        return "ERR", str(e)


def case(label, flat, do, expect_error=None, expect_cancel=False):
    """Generator. do() -> (result, message). With expect_error: the call must fail with that text in its message and change
    nothing (state, selection, undo depth). Else: FINISHED, state changed, ONE visible undo step, undo and redo exact.
    Returns the state after (or None)."""
    # Fix round 8 (item 3): this marker makes the selection part of the memfile of the step BEFORE the operator, which is why an
    # undo that lost the selection stayed unnoticed here. The selection <-> undo behaviour is tested WITHOUT such a marker in
    # test_fix8_selection_undo.py (script-set selection, A, Alt+A, Delete; Object / Edit Mode, Global Undo on / off) and, with real
    # Shift+click events, in py_roundtrip/w5_range_collapsed.py. The marker stays here for the other things these cases check.
    undo_push("set-up of " + label)   # the RNA writes of the set-up (names, selection, active layer) belong to a step of their own
    yield 0.3
    s0 = full(flat)
    d0 = depth()
    r, msg = do()
    yield 0.35
    s1 = full(flat)
    d1 = depth()
    if expect_cancel:
        T.check("%s: CANCELLED, nothing to do" % label, "CANCELLED" in r, r)
    if expect_error is not None:
        T.check("%s: refused with '%s'" % (label, expect_error), r == "ERR" and expect_error in msg, "%s | %s" % (r, msg.strip().splitlines()[-1:]))
    if expect_error is not None or expect_cancel:
        T.check("%s: nothing changed (state, selection keys, undo depth)" % label, same(s1, s0) == [] and d1 == d0, same(s1, s0))
        return None
    T.check("%s: FINISHED" % label, 'FINISHED' in r, "%s %s" % (r, msg))
    T.check("%s: the state changed" % label, bool(same(s1, s0)))
    T.check("%s: ONE visible undo step" % label, d1 - d0 == 1, "%d" % (d1 - d0))
    undo(); yield 0.35
    e = same(full(flat), s0)
    T.check("%s: undo restores the exact state" % label, not e, e)
    redo(); yield 0.35
    e = same(full(flat), s1)
    T.check("%s: redo restores the exact state" % label, not e, e)
    return s1


def add_group(flat, children):
    """New empty group above the active layer, then the children moved into it. Returns the group index."""
    sel(flat, [children[-1]])
    op("bfa_layer_group_new", "flat")
    L = flat.bfa_layers.layers
    gi = flat.bfa_layers.active_index
    L[gi].name = "G"
    for c in children:
        # indices shift when a child is below the group: find by name
        pass
    return gi


def gen():
    import bfa_paint_layers_spike as addon
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    sp = setup_editor('VIEW', ui=True)
    bpy.context.preferences.edit.undo_steps = 200   # the default limit (32) would drop old steps while the cases run and hide the counts

    # ---------------------------------------------------------------- Delete
    flat = fresh()
    sel(flat, [1, 3])
    imgs_before = {t[0] for t in describe(flat)["layers"]}
    s1 = yield from case("Delete {B, D}", flat, lambda: call(bpy.ops.image.bfa_layer_delete))
    flat = bpy.data.images["flat"]   # an undo re-creates the datablock: look it up again
    T.check("Delete {B, D}: A, C, E are left, the active layer is the one below the deleted run (C)",
            names_of(flat) == ["A", "C", "E"] and flat.bfa_layers.active_index == 1,
            "%s active %d" % (names_of(flat), flat.bfa_layers.active_index))
    gone = imgs_before - {t[0] for t in describe(flat)["layers"]}
    T.check("Delete {B, D}: both layer images are freed", len(gone) == 2 and not any(bpy.data.images.get(n) for n in gone), gone)

    flat = fresh()
    sel(flat, [0, 1, 2, 3, 4])
    yield from case("Delete everything", flat, lambda: call(bpy.ops.image.bfa_layer_delete), expect_error="last layer")
    flat = bpy.data.images["flat"]   # an undo re-creates the datablock: look it up again
    flat = fresh()
    flat.bfa_layers.layers[3].locked = True
    sel(flat, [1, 3])
    yield from case("Delete with D locked", flat, lambda: call(bpy.ops.image.bfa_layer_delete), expect_error="'D' is locked")
    flat = bpy.data.images["flat"]   # an undo re-creates the datablock: look it up again

    # a selected group with its selected child acts once; selection across a group boundary
    flat = fresh(6)
    L = flat.bfa_layers.layers
    sel(flat, [3])
    op("bfa_layer_group_new", "flat")                   # group above D (index 4), E and F follow at 5, 6
    gi = flat.bfa_layers.active_index
    L[gi].name = "G"
    op("bfa_layer_move_to", "flat", index=2, target=gi, location='INTO')   # C into G
    d = names_of(flat)
    gi = d.index("G")
    ci = d.index("C")
    T.check("set-up: C is inside G (level 1) right below it", levels_of(flat)[ci] == 1 and ci == gi - 1, "%s %s" % (d, levels_of(flat)))
    sel(flat, [gi, ci], active=gi)
    s1 = yield from case("Delete selected group G + its selected child C", flat, lambda: call(bpy.ops.image.bfa_layer_delete))
    flat = bpy.data.images["flat"]   # an undo re-creates the datablock: look it up again
    T.check("Delete G + C: the group and its child went once, nothing else", names_of(flat) == [n for n in d if n not in ("G", "C")],
            names_of(flat))
    flat = fresh(6)
    L = flat.bfa_layers.layers
    sel(flat, [3])
    op("bfa_layer_group_new", "flat")
    gi = flat.bfa_layers.active_index
    L[gi].name = "G"
    op("bfa_layer_move_to", "flat", index=2, target=gi, location='INTO')
    d = names_of(flat)
    gi, ci = d.index("G"), d.index("C")
    ai = d.index("A")
    sel(flat, [ai, ci], active=ci)
    s1 = yield from case("Delete across a group (A at the top level, C inside G)", flat, lambda: call(bpy.ops.image.bfa_layer_delete))
    flat = bpy.data.images["flat"]   # an undo re-creates the datablock: look it up again
    T.check("Delete across: only A and C went, G stays (empty is allowed)", names_of(flat) == [n for n in d if n not in ("A", "C")], names_of(flat))

    # ---------------------------------------------------------------- Duplicate
    flat = fresh()
    sel(flat, [1, 3])
    pre = {n: pix(flat.bfa_layers.layers[i].image).copy() for i, n in enumerate(names_of(flat))}
    s1 = yield from case("Duplicate {B, D}", flat, lambda: call(bpy.ops.image.bfa_layer_duplicate))
    flat = bpy.data.images["flat"]   # an undo re-creates the datablock: look it up again
    nm = names_of(flat)
    T.check("Duplicate {B, D}: each copy sits right above its source", nm == ["A", "B", "B copy", "C", "D", "D copy", "E"], nm)
    sf = selflags(flat)
    T.check("Duplicate {B, D}: the copies are the selection, the originals are not; the active layer is the copy of the old active (D copy)",
            sf == [0, 0, 1, 0, 0, 1, 0] and flat.bfa_layers.active_index == 5, "%s active %d" % (sf, flat.bfa_layers.active_index))
    L = flat.bfa_layers.layers
    ok = all(np.array_equal(pix(L[i].image), pre[n]) for i, n in ((2, "B"), (5, "D")))
    T.check("Duplicate {B, D}: the copies hold the pixels of their sources", ok)

    flat = fresh(6)
    L = flat.bfa_layers.layers
    sel(flat, [3])
    op("bfa_layer_group_new", "flat")
    gi = flat.bfa_layers.active_index
    L[gi].name = "G"
    op("bfa_layer_move_to", "flat", index=2, target=gi, location='INTO')
    d = names_of(flat)
    gi, ci = d.index("G"), d.index("C")
    sel(flat, [gi, ci], active=gi)
    yield from case("Duplicate selected group G + its selected child C (acts once)", flat, lambda: call(bpy.ops.image.bfa_layer_duplicate))
    flat = bpy.data.images["flat"]   # an undo re-creates the datablock: look it up again
    nm = names_of(flat)
    T.check("Duplicate G + C: one copy of the group with one copy of C inside, no second copy of C",
            nm.count("C copy") == 1 and nm.count("G copy") == 1 and len(nm) == len(d) + 2, nm)

    # ---------------------------------------------------------------- Move
    for label, idx, direction, expect in (
            ("Move Up {B, C}", [1, 2], 1, "ADBCE"),
            ("Move Up {C, E} (E is at the top and stays, C moves)", [2, 4], 1, "ABDCE"),
            ("Move Down {A, C} (A is at the bottom and stays, C moves)", [0, 2], -1, "ACBDE"),
            ("Move Down {C, D}", [2, 3], -1, "ACDBE")):
        flat = fresh()
        sel(flat, idx)
        yield from case(label, flat, lambda: call(bpy.ops.image.bfa_layer_move, direction=direction))
        flat = bpy.data.images["flat"]   # an undo re-creates the datablock: look it up again
        T.check("%s: order %s" % (label, expect), "".join(names_of(flat)) == expect, "".join(names_of(flat)))
        T.check("%s: the selection keys stay on the same layers" % label,
                sorted(n for n, f in zip(names_of(flat), selflags(flat)) if f) == sorted(NAMES[i] for i in idx),
                "%s" % [(n, f) for n, f in zip(names_of(flat), selflags(flat))])
    flat = fresh()
    sel(flat, [3, 4])
    yield from case("Move Up {D, E} (both at the top end: nothing moves)", flat, lambda: call(bpy.ops.image.bfa_layer_move, direction=1), expect_cancel=True)
    flat = bpy.data.images["flat"]   # an undo re-creates the datablock: look it up again
    flat = fresh()
    sel(flat, [0, 1])
    yield from case("Move Down {A, B} (both at the bottom end)", flat, lambda: call(bpy.ops.image.bfa_layer_move, direction=-1), expect_cancel=True)
    flat = bpy.data.images["flat"]   # an undo re-creates the datablock: look it up again

    # inside a group: two children move, a selected layer outside the group is blocked at the top of its level
    flat = fresh(6)
    L = flat.bfa_layers.layers
    sel(flat, [3])
    op("bfa_layer_group_new", "flat")
    gi = flat.bfa_layers.active_index
    L[gi].name = "G"
    op("bfa_layer_move_to", "flat", index=2, target=gi, location='INTO')
    gi = names_of(flat).index("G")
    op("bfa_layer_move_to", "flat", index=1, target=gi, location='INTO')   # B into G too: G holds B, C (C on top)
    d = names_of(flat)
    T.check("set-up: group G holds C below B (B was dropped on top)", [n for n, l in zip(d, levels_of(flat)) if l == 1] == ["C", "B"], "%s %s" % (d, levels_of(flat)))
    bi, ci, fi = d.index("B"), d.index("C"), d.index("F")
    sel(flat, [ci, fi], active=fi)
    yield from case("Move Up {C in G, F at the top level}", flat, lambda: call(bpy.ops.image.bfa_layer_move, direction=1))
    flat = bpy.data.images["flat"]   # an undo re-creates the datablock: look it up again
    d2 = names_of(flat)
    T.check("Move Up {C in G, F at the top}: C moved above B inside G (still level 1), F (top of the top level) stayed",
            d2.index("C") > d2.index("B") and d2[-1] == "F" and levels_of(flat)[d2.index("C")] == 1, "%s %s" % (d2, levels_of(flat)))

    # ---------------------------------------------------------------- New Group from the selection
    flat = fresh()
    sel(flat, [1, 3])
    yield from case("New Group from {B, D}", flat, lambda: call(bpy.ops.image.bfa_layer_group_new))
    flat = bpy.data.images["flat"]   # an undo re-creates the datablock: look it up again
    nm = names_of(flat)
    lv = levels_of(flat)
    T.check("New Group from {B, D}: the group sits at the topmost selected position, B and D inside it in stack order, C stays below",
            nm[:3] == ["A", "C", "B"] and nm[3] == "D" and nm[4].startswith("Group") and lv == [0, 0, 1, 1, 0, 0] and nm[5] == "E", "%s %s" % (nm, lv))
    T.check("New Group from {B, D}: the group is active, no layer is selected",
            flat.bfa_layers.active_index == 4 and selflags(flat) == [0] * 6, "%d %s" % (flat.bfa_layers.active_index, selflags(flat)))
    flat = fresh()
    sel(flat, [2])
    yield from case("New Group with one layer selected (the old behaviour: an empty group above it)", flat, lambda: call(bpy.ops.image.bfa_layer_group_new))
    flat = bpy.data.images["flat"]   # an undo re-creates the datablock: look it up again
    nm = names_of(flat)
    T.check("New Group, one selected: empty group directly above C, nothing moved", nm[:3] == ["A", "B", "C"] and nm[3].startswith("Group") and nm[4:] == ["D", "E"] and levels_of(flat) == [0] * 6, "%s %s" % (nm, levels_of(flat)))

    # ---------------------------------------------------------------- Merge Selected
    def ref_of(flat, idxs):
        """Expected merged layer pixels: the reference compositor on a stack of copies of just these layers."""
        tmp = make_img("refflat", W, H)
        p = flat["bfa_paint"]
        group = {}
        tmp_imgs = []
        for k, i in enumerate(idxs):
            g = p["layers"]["L%03d" % i]
            im = make_img(".refflat.%d" % k, g["image"].size[0], g["image"].size[1])
            set_pix(im, pix(g["image"]))
            tmp_imgs.append(im)
            entry = {"image": im, "name": "r%d" % k, "visible": 1, "locked": 0, "reference": 0, "opacity": float(g["opacity"]),
                     "blend": int(g["blend"])}
            for key in ("offset_x", "offset_y", "scale", "scale_y", "rotation"):
                if key in g:
                    entry[key] = float(g[key])
            group["L%03d" % k] = entry
        tmp["bfa_paint"] = {"version": 1, "active": 0, "count": len(idxs), "layers": group}
        ref = reference_flat(tmp)
        for im in tmp_imgs + [tmp]:
            bpy.data.images.remove(im)
        return ref

    flat = fresh()
    L = flat.bfa_layers.layers
    flat_set = lambda i, **kw: op("bfa_layer_set", "flat", index=i, **kw)
    flat_set(1, opacity=0.6)
    flat_set(2, opacity=0.8)
    flat_set(3, opacity=0.5)
    sel(flat, [0, 1, 3])
    pre_all = {n: pix(L[i].image).copy() for i, n in enumerate(names_of(flat))}
    ref = ref_of(flat, [0, 1, 3])
    s1 = yield from case("Merge Selected {A, B(0.6), D(0.5)} (Mix)", flat, lambda: call(bpy.ops.image.bfa_layer_merge_selected))
    flat = bpy.data.images["flat"]   # an undo re-creates the datablock: look it up again
    nm = names_of(flat)
    d = describe(flat)["layers"]
    T.check("Merge Selected: A (lowest) keeps name and position, B and D are gone, C and E stay", nm == ["A", "C", "E"], nm)
    T.check("Merge Selected: result opacity 1, blend Mix, active = the merged layer", d[0][4] == 1.0 and d[0][5] == 0 and flat.bfa_layers.active_index == 0,
            "%s %s" % (d[0][4:6], flat.bfa_layers.active_index))
    n_bad, mx = ref_diff(pix(flat.bfa_layers.layers[0].image), ref)
    T.check("Merge Selected: the merged pixels equal the reference compositor of the three layers", n_bad == 0, "%d px, max %.5f" % (n_bad, mx))
    T.check("Merge Selected: C and E pixels untouched", np.array_equal(pix(flat.bfa_layers.layers[1].image), pre_all["C"]) and np.array_equal(pix(flat.bfa_layers.layers[2].image), pre_all["E"]))
    T.check("Merge Selected: the layer images of B and D are freed", not any(bpy.data.images.get(t[0]) is None for t in d) and len([i for i in bpy.data.images if i.name.startswith(".flat.")]) == 3, [i.name for i in bpy.data.images])

    # blend modes: the lowest layer is at the bottom of the stack, so no visible layer is below it
    flat = fresh()
    flat_set = lambda i, **kw: op("bfa_layer_set", "flat", index=i, **kw)
    flat_set(2, blend=3, opacity=0.7)      # Multiply
    flat_set(3, blend=13, opacity=0.5)     # Screen
    flat_set(4, blend=1, opacity=0.4)      # Add
    sel(flat, [0, 2, 3, 4])
    ref = ref_of(flat, [0, 2, 3, 4])
    yield from case("Merge Selected {A, C(Multiply), D(Screen), E(Add)}", flat, lambda: call(bpy.ops.image.bfa_layer_merge_selected))
    flat = bpy.data.images["flat"]   # an undo re-creates the datablock: look it up again
    n_bad, mx = ref_diff(pix(flat.bfa_layers.layers[0].image), ref)
    T.check("Merge Selected with blend modes: pixels equal the reference compositor", n_bad == 0, "%d px, max %.5f" % (n_bad, mx))
    T.check("Merge Selected with blend modes: B stays, the result is Mix at 1", names_of(flat) == ["A", "B"] and describe(flat)["layers"][0][5] == 0)

    # a placed layer is applied first
    flat = fresh()
    flat_set = lambda i, **kw: op("bfa_layer_set", "flat", index=i, **kw)
    flat_set(2, offset_x=7.0, offset_y=-3.0, rotation=0.4, scale=0.9, opacity=0.9)
    sel(flat, [0, 2])
    ref = ref_of(flat, [0, 2])
    yield from case("Merge Selected {A, C (moved, rotated, scaled)}", flat, lambda: call(bpy.ops.image.bfa_layer_merge_selected))
    flat = bpy.data.images["flat"]   # an undo re-creates the datablock: look it up again
    got = pix(flat.bfa_layers.layers[0].image).astype(np.float64)
    # Compared premultiplied: at the edge of the placed layer the coverage is a fraction of a byte (alpha 0.0005 rounds to 0
    # in the 8 bit layer, whose colour is then 0 while the continuous reference keeps a colour): the same picture.
    pm = lambda a: a if FLT else np.concatenate([a[..., :3] * a[..., 3:4], a[..., 3:4]], -1)
    d = np.abs(pm(got) - pm(ref))
    tol = 1.5 / 255 if not FLT else 2e-4
    n_bad, mx = int((d.max(axis=2) > tol).sum()), float(d.max())
    T.check("Merge Selected with a placed layer: pixels equal the reference compositor (transform applied first)", n_bad == 0, "%d px, max %.5f" % (n_bad, mx))

    # refusals
    flat = fresh()
    flat.bfa_layers.layers[2].locked = True
    sel(flat, [0, 2])
    yield from case("Merge Selected with C locked", flat, lambda: call(bpy.ops.image.bfa_layer_merge_selected), expect_error="'C' is locked")
    flat = bpy.data.images["flat"]   # an undo re-creates the datablock: look it up again
    flat = fresh()
    sel(flat, [2])
    yield 0.2
    r, msg = call(bpy.ops.image.bfa_layer_merge_selected)
    T.check("Merge Selected with one layer selected: refused (poll)", r == "ERR", msg.strip().splitlines()[-1:] )
    flat = fresh()
    flat_set = lambda i, **kw: op("bfa_layer_set", "flat", index=i, **kw)
    flat_set(2, blend=3)
    sel(flat, [1, 2])
    yield from case("Merge Selected {B, C(Multiply)} with A visible below", flat, lambda: call(bpy.ops.image.bfa_layer_merge_selected), expect_error="Blend mode is not Mix")
    flat = bpy.data.images["flat"]   # an undo re-creates the datablock: look it up again
    flat = fresh()
    flat.bfa_layers.layers[1].visible = False
    sel(flat, [0, 1])
    yield from case("Merge Selected with B hidden", flat, lambda: call(bpy.ops.image.bfa_layer_merge_selected), expect_error="'B' is hidden")
    flat = bpy.data.images["flat"]   # an undo re-creates the datablock: look it up again

    # across groups: C inside a group, A below it at the top level
    flat = fresh(6)
    L = flat.bfa_layers.layers
    sel(flat, [3])
    op("bfa_layer_group_new", "flat")
    gi = flat.bfa_layers.active_index
    L[gi].name = "G"
    op("bfa_layer_move_to", "flat", index=2, target=gi, location='INTO')
    d = names_of(flat)
    gi, ci, ai = d.index("G"), d.index("C"), d.index("A")
    sel(flat, [ai, ci, gi], active=gi)         # the group in the selection is ignored, A and C merge
    ref = ref_of(flat, [ai, ci])
    yield from case("Merge Selected {A, C in group G, G itself selected}", flat, lambda: call(bpy.ops.image.bfa_layer_merge_selected))
    flat = bpy.data.images["flat"]   # an undo re-creates the datablock: look it up again
    nm = names_of(flat)
    T.check("Merge Selected across groups: the merged layer is A at its place, C is gone, G stays", nm[0] == "A" and "C" not in nm and "G" in nm, nm)
    n_bad, mx = ref_diff(pix(flat.bfa_layers.layers[0].image), ref)
    T.check("Merge Selected across groups: pixels equal the reference compositor", n_bad == 0, "%d px, max %.5f" % (n_bad, mx))

    # the flat picture after a refresh equals the reference of the new stack (nothing stale)
    refresh()
    T.check("after the last merge the stored flat equals the reference of the stack", ref_diff(pix(flat), reference_flat(flat))[0] == 0)
    T.done()


run_gen(T, gen)
