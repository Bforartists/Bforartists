# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Every Layers panel action, then undo and redo: layer pixels, stack and flat must come back exactly.
Also drives the RNA properties of the panel (image.bfa_layers) and counts undo steps.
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
    from bfa_paint_layers_spike import stack as pstack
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
    # ---- the RNA properties of the panel (image.bfa_layers.layers[i]): the path a click or a slider drag takes.
    # A Python property write pushes no undo step by itself; the UI button does it with ED_undo_push (memfile) right
    # after the write (a slider: once, at the end of the drag), which is what `ui_push` below does.
    flat = bpy.data.images["flat"]
    bl = flat.bfa_layers
    T.check("bfa_layers.is_layered", bl.is_layered)
    T.check("one RNA layer per stack entry", len(bl.layers) == len(describe(flat)["layers"]),
            "%d layers" % len(bl.layers))
    T.check("active_index = stack active", bl.active_index == describe(flat)["active"], bl.active_index)
    T.check("layer path resolves", bl.layers[1].path_from_id() == "bfa_layers.layers[1]", bl.layers[1].path_from_id())
    T.check("path_resolve gives the layer back", flat.path_resolve("bfa_layers.layers[1].opacity") ==
            bl.layers[1].opacity)
    T.check("layer.image is the layer image", bl.layers[0].image is not None and bl.layers[0].image.name.startswith(".flat."))

    def ui_push(label):
        undo_push(label)

    for prop, val in (("visible", False), ("locked", True), ("reference", True), ("name", "ByClick"),
                      ("blend_mode", 'SCREEN'), ("opacity", 0.35), ("depth", 2.5), ("scale", 0.9)):
        n0 = undo_step_count()
        before = state()
        cur = getattr(bpy.data.images["flat"].bfa_layers.layers[0], prop)
        if isinstance(val, bool):
            val = not cur                       # the actions above left some flags set: always flip
        setattr(bpy.data.images["flat"].bfa_layers.layers[0], prop, val)
        ui_push("edit " + prop)
        n1 = undo_step_count()
        after = state()
        T.check("property %s: stack changed" % prop, bool(diff_states(after, before)) or prop == "depth")
        T.check("property %s: one undo step (the memfile push of the button)" % prop, n1 - n0 == 1, "%d -> %d" % (n0, n1))
        undo()
        e = diff_states(state(), before)
        T.check("property %s: undo restores exactly" % prop, not e, e)
        redo()
        e = diff_states(state(), after)
        T.check("property %s: redo restores exactly" % prop, not e, e)
        yield 0.05
    # a slider drag = many writes, ONE push at the end
    n0 = undo_step_count()
    before = state()
    lay = bpy.data.images["flat"].bfa_layers.layers[1]
    for v in (0.9, 0.8, 0.7, 0.6, 0.5, 0.45):
        lay.opacity = v
    live = round(float(pstack.layer(bpy.data.images["flat"], 1).opacity), 3)
    T.check("slider drag: the value is in the stack at once (ID property)", live == 0.45, live)
    ui_push("opacity drag")
    n1 = undo_step_count()
    T.check("slider drag of 6 writes: one undo step", n1 - n0 == 1, "%d -> %d" % (n0, n1))
    after = state()
    undo()
    e = diff_states(state(), before)
    T.check("slider drag: undo goes back to the value from before the drag", not e, e)
    redo()
    e = diff_states(state(), after)
    T.check("slider drag: redo restores", not e, e)
    # the stored flat picture follows lazily (no refresh call): out of date at once, refreshed by the timer
    bpy.data.images["flat"].bfa_layers.layers[1].opacity = 0.25
    yield 0.05
    T.check("a property edit makes the stored picture out of date by the signature", is_stale())
    ok = yield from wait_not_stale()
    T.check("the lazy refresh (update callback) catches up by itself", ok)
    # active index and name through RNA
    bpy.data.images["flat"].bfa_layers.active_index = 0
    T.check("active_index write is the stack's active key", int(bpy.data.images["flat"]["bfa_paint"]["active"]) == 0)
    T.check("active layer pointer follows", bpy.data.images["flat"].bfa_layers.active.index == 0)
    # drivers/keyframes: not animatable, a driver on a property must not crash
    try:
        bpy.data.images["flat"].bfa_layers.layers[0].keyframe_insert("opacity")
        kf_ok = False
    except Exception:
        kf_ok = True
    T.check("layer properties are not animatable (keyframe_insert refuses)", kf_ok)
    # depth row of the Layers panel (native stack key `depth`)
    lay = bpy.data.images["flat"].bfa_layers.layers[1]
    lay.depth = 3.5
    gkey = bpy.data.images["flat"]["bfa_paint"]["layers"]["L001"]
    T.check("depth property writes the native key depth", abs(float(gkey.get("depth", 0)) - 3.5) < 1e-6, gkey.get("depth"))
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
