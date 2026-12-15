# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""The native layer tree and the panel widgets driven by REAL mouse events (event_simulate on the drawn widgets).
The widget positions come from a screenshot of the window: the active row of the tree is the first blue band of the
sidebar, the rows below it are one band height apart; the opacity slider is the lowest blue band.
Checks: click activates (one undo step), drag a row onto a group moves it in (one undo step, exact undo/redo), drag a
row between two rows reorders (one undo step), an opacity slider drag with the real mouse is one undo step (exact undo
and redo). env FLOAT=0|1.
Run: bforartists.exe --factory-startup --enable-event-simulate --window-geometry 0 0 1600 900 --python test_tree_ui.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("tree_ui")
SHOT = os.path.join(TMP, "tree_ui_window.png")


def ev(t, val, x, y, **kw):
    S["win"].event_simulate(type=t, value=val, x=int(x), y=int(y), **kw)


def ui_region():
    return next(r for r in S["area"].regions if r.type == 'UI')


def screenshot():
    with ctx():
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
        bpy.ops.screen.screenshot(filepath=SHOT)
    im = bpy.data.images.load(SHOT)
    a = pix(im).copy()
    bpy.data.images.remove(im)
    return a


def blue_bands(a, frac_min=0.6):
    """Bands (y_low, y_high) of the UI region where most of the middle of the width is 'selected blue'."""
    r = ui_region()
    x0, x1 = r.x + 30, r.x + r.width - 70
    reg = a[r.y:r.y + r.height, x0:x1, :3]
    R, G, B = reg[..., 0], reg[..., 1], reg[..., 2]
    mask = (B > 0.45) & (B - R > 0.2) & (B > G)
    frac = mask.mean(axis=1)
    bands, cur = [], None
    for i, f in enumerate(frac):
        if f >= frac_min:
            cur = [i, i] if cur is None else [cur[0], i]
        elif cur is not None:
            bands.append((r.y + cur[0], r.y + cur[1]))
            cur = None
    if cur is not None:
        bands.append((r.y + cur[0], r.y + cur[1]))
    return bands


def drag(x0, y0, x1, y1, steps=10):
    ev('MOUSEMOVE', 'NOTHING', x0, y0)
    yield 0.1
    ev('LEFTMOUSE', 'PRESS', x0, y0)
    yield 0.1
    for i in range(1, steps + 1):
        ev('MOUSEMOVE', 'NOTHING', x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps)
        yield 0.06
    ev('LEFTMOUSE', 'RELEASE', x1, y1)
    yield 0.4


def rows():
    """Window y of the centre of every tree row, top row first, and the x of the name area."""
    flat = bpy.data.images["flat"]
    n = len(flat.bfa_layers.layers)
    flat.bfa_layers.active_index = n - 1           # the top entry is the blue band (no undo step, a quiet write)
    return n


def gen():
    import bfa_paint_layers_spike as addon
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    panel = bpy.types.IMAGE_PT_bfapl_layers          # the sidebar tab cannot be switched from Python: use the open one
    bpy.utils.unregister_class(panel)
    panel.bl_category = "Tool"
    bpy.utils.register_class(panel)
    sp = setup_editor('VIEW', ui=True)
    flat = build_painting("flat", 128, 3)            # Background, src_img, Layer
    sp.image = flat
    op("bfa_layer_group_new")                        # index 3 (active)
    op("bfa_layer_move_to", index=2, target=3, location='INTO')
    flat = bpy.data.images["flat"]
    names = lambda: [(l.name, l.level, l.is_group) for l in bpy.data.images["flat"].bfa_layers.layers]
    T.check("setup: Background, src_img, Layer(1), Group", [n[1:] for n in names()] == [(0, False), (0, False), (1, False), (0, True)], names())
    undo_push("setup")
    yield 1.0
    rows()
    yield 0.8
    a = screenshot()
    bands = blue_bands(a)
    T.check("the active (top) row of the tree is found in the screenshot", len(bands) >= 1, bands)
    if not bands:
        return
    top = bands[-1]                                   # the highest band on screen = the top row
    h = top[1] - top[0] + 1
    yc0 = (top[0] + top[1]) / 2.0
    xname = ui_region().x + 90

    def row_y(k):
        return yc0 - k * (h + 2)                      # the rows are one band plus a 2 px gap apart

    T.log("tree rows: top row y %.1f, row height %d, name x %d" % (yc0, h, xname))

    # ---- click activates: display order Group, Layer, src_img, Background ------------------------------------
    n0 = undo_step_count()
    ev('MOUSEMOVE', 'NOTHING', xname, row_y(2))
    yield 0.2
    ev('LEFTMOUSE', 'PRESS', xname, row_y(2))
    yield 0.1
    ev('LEFTMOUSE', 'RELEASE', xname, row_y(2))
    yield 0.5
    act = bpy.data.images["flat"].bfa_layers.active
    T.check("a click on a row activates that layer", act is not None and act.name == "src_img", act.name if act else None)
    T.check("the click is one undo step", undo_step_count() - n0 == 1, undo_step_count() - n0)

    # ---- drag src_img onto the group: moves it in -------------------------------------------------------------
    # Pressing on a row that is not active activates it first (its own undo step, like the Grease Pencil list), so the
    # dragged row is made active BEFORE the counted drag: then the drop is the only step.
    def make_active(name):
        l = bpy.data.images["flat"].bfa_layers
        l.active_index = next(i for i, x in enumerate(l.layers) if x.name == name)
        undo_push("active " + name)

    make_active("src_img")
    yield 0.8
    before = state()
    n0 = undo_step_count()
    yield from drag(xname, row_y(2), xname, row_y(0))
    sv = names()
    T.check("dropping a row on a group puts it inside (level 1)", dict((n[0], n[1]) for n in sv).get("src_img") == 1, sv)
    n1 = undo_step_count()
    T.check("the drop is one undo step (layer op step + memfile step)", n1 - n0 == 2, "%d -> %d" % (n0, n1))
    after = state()
    undo()
    e = diff_states(state(), before)
    T.check("undo of the drop restores exactly", not e, e)
    redo()
    e = diff_states(state(), after)
    T.check("redo of the drop restores exactly", not e, e)

    # ---- drag Background above the group (reorder at the top level) --------------------------------------------
    make_active("Background")
    yield 0.8
    before = state()
    n0 = undo_step_count()
    nrows = len(names())
    yield from drag(xname, row_y(nrows - 1), xname, row_y(0) + h * 0.35)
    sv = names()
    T.check("dragging the bottom row above the top row moves it to the top", sv[-1][0] == "Background", sv)
    T.check("the reorder is one undo step", undo_step_count() - n0 == 2, undo_step_count() - n0)
    after = state()
    undo()
    e = diff_states(state(), before)
    T.check("undo of the reorder restores exactly", not e, e)
    redo()
    e = diff_states(state(), after)
    T.check("redo of the reorder restores exactly", not e, e)

    # ---- drag a row that is NOT the active one (the second row from the top, a group) above the top row ----------------------
    # The top row is the active one (made active above). The press on another row activates it (the tree's click handler
    # pushes "Active Paint Layer"); the drop takes that step back and makes the node active inside its own step, so the
    # whole drag is ONE user visible undo step (a layer step that is skipped + the memfile step = 2 stack entries).
    flat = bpy.data.images["flat"]
    sv = names()
    top_name, second_name = sv[-1][0], sv[-2][0]
    flat.bfa_layers.active_index = len(sv) - 1
    undo_push("top active")
    yield 0.8
    T.check("a non-active row is dragged: the top row is active, the dragged one is not",
            flat.bfa_layers.active.name == top_name and second_name != top_name, (flat.bfa_layers.active.name, second_name))
    before = state()
    n0 = undo_step_count()
    yield from drag(xname, row_y(1), xname, row_y(0) + h * 0.35)
    sv2 = names()
    T.check("dragging a NON-active row above the top row puts it on top (order %s -> %s)" % ([n[0] for n in sv], [n[0] for n in sv2]),
            sv2[-1][0] == second_name, sv2)
    T.check("the drag of a non-active row is ONE user visible undo step: 2 stack entries (%d -> %d)" % (n0, undo_step_count()),
            undo_step_count() - n0 == 2, undo_step_count() - n0)
    T.check("the dragged row is the active one afterwards", bpy.data.images["flat"].bfa_layers.active.name == second_name,
            bpy.data.images["flat"].bfa_layers.active.name)
    after = state()
    undo()
    e = diff_states(state(), before)
    T.check("ONE undo of the non-active drag restores order and active layer exactly", not e, e)
    redo()
    e = diff_states(state(), after)
    T.check("redo restores the drag exactly", not e, e)

    # ---- real slider drag on the opacity field ------------------------------------------------------------------
    flat = bpy.data.images["flat"]
    leaf = next(i for i, l in enumerate(flat.bfa_layers.layers) if not l.is_group)
    flat.bfa_layers.active_index = leaf
    flat.bfa_layers.layers[leaf].opacity = 0.5
    undo_push("slider setup")
    yield 0.8
    a = screenshot()
    r = ui_region()
    bands = blue_bands(a, 0.3)
    T.check("the opacity slider is found as the lowest blue band", len(bands) >= 2, bands)
    sl = bands[0]                                     # lowest (they are sorted from the bottom up: y grows upwards)
    ys = (sl[0] + sl[1]) / 2.0
    xs0 = r.x + 30 + (r.width - 100) * 0.5
    before = state()
    n0 = undo_step_count()
    v0 = bpy.data.images["flat"].bfa_layers.layers[leaf].opacity
    yield from drag(xs0, ys, xs0 + 40, ys, steps=8)
    v1 = bpy.data.images["flat"].bfa_layers.layers[leaf].opacity
    T.check("a real drag on the opacity slider changes the value", abs(v1 - v0) > 0.02, "%.3f -> %.3f" % (v0, v1))
    T.check("the slider drag is one undo step", undo_step_count() - n0 == 1, undo_step_count() - n0)
    after = state()
    undo()
    e = diff_states(state(), before)
    T.check("undo of the slider drag goes back to the value from before the drag", not e, e)
    redo()
    e = diff_states(state(), after)
    T.check("redo of the slider drag restores exactly", not e, e)


run_gen(T, gen)
