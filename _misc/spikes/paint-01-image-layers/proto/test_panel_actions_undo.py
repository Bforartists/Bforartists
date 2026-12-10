# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Every Layers panel action, then undo and redo: layer pixels, stack and flat must come back exactly.
Also drives the panel's mirror (the path a click in the list takes) and counts undo steps.
env FLOAT=0|1."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("panel_actions_undo")
SIZE = 128


def png_file():
    im = make_img("_png", 64, 64, False)
    set_pix(im, random_layer(64, 64, 9))
    p = os.path.join(TMP, "add_layer.png")
    im.filepath_raw = p
    im.file_format = 'PNG'
    im.save()
    bpy.data.images.remove(im)
    return p


def gen():
    import bfa_paint_layers_spike as addon
    from bfa_paint_layers_spike import ops as pops, stack as pstack
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    sp = setup_editor('VIEW', ui=True)
    flat = build_painting("flat", SIZE, 3)
    sp.image = flat
    undo_push("state0")
    yield 0.3
    T.check("layer images are dot-prefixed", all(n.startswith(".flat.") for n in describe(flat)["layers"] and [t[0] for t in describe(flat)["layers"]]),
            [t[0] for t in describe(flat)["layers"]])
    png = png_file()

    actions = [
        ("new layer", lambda: op("bfa_layer_new")),
        ("add image as layer (datablock)", lambda: op("bfa_layer_new_from_image", source="src_img")),
        ("add image as layer (file)", lambda: op("bfa_layer_new_from_image", filepath=png)),
        ("duplicate", lambda: op("bfa_layer_duplicate")),
        ("merge down", lambda: op("bfa_layer_merge_down", index=4)),
        ("delete", lambda: op("bfa_layer_delete", index=2)),
        ("move up", lambda: op("bfa_layer_move", index=1, direction=1)),
        ("move down", lambda: op("bfa_layer_move", index=2, direction=-1)),
        ("set opacity", lambda: op("bfa_layer_set", index=1, opacity=0.4)),
        ("set blend multiply", lambda: op("bfa_layer_set", index=1, blend=3)),
        ("set visible off", lambda: op("bfa_layer_set", index=0, visible=False)),
        ("set locked", lambda: op("bfa_layer_set", index=2, locked=True)),
        ("unlock", lambda: op("bfa_layer_set", index=2, locked=False)),
        ("set reference", lambda: op("bfa_layer_set", index=2, reference=True)),
        ("rename", lambda: op("bfa_layer_set", index=1, name="Renamed")),
        ("make active", lambda: op("bfa_layer_set", index=0, make_active=True)),
        ("set transform", lambda: op("bfa_layer_set", index=1, offset_x=7.5, offset_y=-3, scale=0.8, rotation=0.3)),
    ]
    if FLT:   # file load is a byte image: byte and float cannot be mixed, the operator refuses (documented)
        actions = [a for a in actions if "file" not in a[0]]
    # first make_layered itself, on a fresh plain image
    plain = make_img("plain", SIZE, SIZE)
    set_pix(plain, gradient(SIZE, SIZE, 2))
    undo_push("plain made")
    s0 = state("plain")
    r = op("bfa_make_layered", "plain")
    s1 = state("plain")
    T.check("make layered: finished", 'FINISHED' in r)
    undo()
    e = diff_states(state("plain"), s0)
    T.check("make layered: undo restores", not e, e)
    redo()
    e = diff_states(state("plain"), s1)
    T.check("make layered: redo restores", not e, e)
    yield 0.2
    for label, fn in actions:
        before = state()
        try:
            r = fn()
        except RuntimeError as ex:
            T.check(label + ": runs", False, str(ex).strip().splitlines()[-1])
            continue
        after = state()
        if 'FINISHED' not in r:
            T.check(label + ": runs", False, r)
            continue
        changed = diff_states(after, before)
        T.check(label + ": changes something", bool(changed))
        undo()
        e = diff_states(state(), before)
        T.check(label + ": undo restores exactly", not e, e)
        redo()
        e = diff_states(state(), after)
        T.check(label + ": redo restores exactly", not e, e)
        yield 0.05
    # ---- the panel's mirror: a click in the list must be exactly one undo step through bfa_layer_set
    flat = bpy.data.images["flat"]
    pops.sync(force=True)
    wm = bpy.context.window_manager
    T.check("mirror has one row per layer", len(wm.bfa_pl_items) == len(describe(flat)["layers"]),
            "%d rows" % len(wm.bfa_pl_items))
    for prop, val in (("visible", False), ("locked", True), ("reference", True), ("name", "ByClick"), ("blend", "13")):
        n0 = undo_step_count()
        before = state()
        row = wm.bfa_pl_items[0]
        setattr(row, prop, val)
        n1 = undo_step_count()
        after = state()
        T.check("panel click %s: stack changed" % prop, bool(diff_states(after, before)))
        T.check("panel click %s: one undo step (2 stack entries: op + memfile)" % prop, n1 - n0 == 2, "%d -> %d" % (n0, n1))
        undo()
        e = diff_states(state(), before)
        T.check("panel click %s: undo restores" % prop, not e, e)
        redo()
        e = diff_states(state(), after)
        T.check("panel click %s: redo restores" % prop, not e, e)
        pops.sync(force=True)
        yield 0.05
    # opacity slider: many updates while dragging -> one undo step
    pops.sync(force=True)
    n0 = undo_step_count()
    before = state()
    flat = bpy.data.images["flat"]
    row = wm.bfa_pl_items[1]
    for v in (0.9, 0.8, 0.7, 0.6, 0.5, 0.45):
        row.opacity = v
    live = round(float(pstack.layer(flat, row.stack_index).opacity), 3)
    T.check("slider drag: value is live in the stack before the commit", live == 0.45, live)
    yield 0.6   # the debounce timer commits
    n1 = undo_step_count()
    T.check("slider drag of 6 updates: one undo step", n1 - n0 == 2, "%d -> %d" % (n0, n1))
    after = state()
    undo()
    e = diff_states(state(), before)
    T.check("slider drag: undo goes back to the value from before the drag", not e, e)
    redo()
    e = diff_states(state(), after)
    T.check("slider drag: redo restores", not e, e)
    # depth row of the Layers panel (native stack key `depth`): a drag is one undo step
    pops.sync(force=True)
    n0 = undo_step_count()
    before = state()
    row = wm.bfa_pl_items[1]
    for v in (1.0, 2.0, 3.5):
        row.depth = v
    yield 0.6
    n1 = undo_step_count()
    flat = bpy.data.images["flat"]
    gkey = flat["bfa_paint"]["layers"]["L%03d" % row.stack_index]
    T.check("depth row drag: the native key depth is 3.5", abs(float(gkey.get("depth", 0)) - 3.5) < 1e-6, gkey.get("depth"))
    T.check("depth row drag of 3 updates: one undo step", n1 - n0 == 2, "%d -> %d" % (n0, n1))
    after = state()
    undo()
    g2 = bpy.data.images["flat"]["bfa_paint"]["layers"]["L%03d" % row.stack_index]
    T.check("depth row: undo goes back to automatic (0)", float(g2.get("depth", 0)) == 0.0, g2.get("depth"))
    redo()
    g3 = bpy.data.images["flat"]["bfa_paint"]["layers"]["L%03d" % row.stack_index]
    T.check("depth row: redo restores 3.5", abs(float(g3.get("depth", 0)) - 3.5) < 1e-6, g3.get("depth"))
    # native key survives a layer operation (stack rewrite keeps unknown and known keys)
    op("bfa_layer_new")
    flat = bpy.data.images["flat"]
    keep = [flat["bfa_paint"]["layers"]["L%03d" % i].get("depth", 0) for i in range(flat["bfa_paint"]["count"])]
    T.check("depth kept when the stack is rewritten by another operator", any(abs(float(k) - 3.5) < 1e-6 for k in keep), keep)
    flat["bfa_paint"]["layers"]["L000"]["bfa_future_key"] = "x"
    op("bfa_layer_set", index=0, opacity=0.9)
    T.check("an unknown key of a layer survives a rewrite by the native writer",
            bpy.data.images["flat"]["bfa_paint"]["layers"]["L000"].get("bfa_future_key") == "x")
    flat = bpy.data.images["flat"]
    flat["bfa_paint"]["bfa_future_root"] = 7
    op("bfa_layer_set", index=0, opacity=0.8)
    T.check("an unknown key of the group survives a rewrite by the native writer",
            bpy.data.images["flat"]["bfa_paint"].get("bfa_future_root") == 7)
    # panel draws without error: redraw with the sidebar open
    S["area"].tag_redraw()
    yield 0.5
    T.check("panel registered with no spike sub-panel",
            hasattr(bpy.types, "IMAGE_PT_bfapl_layers") and not hasattr(bpy.types, "IMAGE_PT_bfapl_spike"))
    T.check("old python operators gone", not hasattr(bpy.types, "BFAPL_OT_paint_toggle") and not hasattr(bpy.types, "BFAPL_OT_new"))


run_gen(T, gen)
