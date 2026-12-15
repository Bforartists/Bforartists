# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Fix round 8 (windowed, REAL mouse events on the rows of the layer tree):
#  (1) Shift+click range over a COLLAPSED group: the rows hidden in the group are not selected one by one, the group row is (a
#      collapsed group in a range counts as the group, acting once with all its layers: the transform targets include B and C),
#  (2) item 3: a Shift+click range selection, then Move, Ctrl+Z gives back the selection the Move acted on and a repeated Move hits
#      the same layers (no undo step between the click and the Move; GOFF=1 = Global Undo off profile, asserted).
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "proto"))
import gui_common      # noqa: E402
from ui_common import *      # noqa: E402,F401,F403

GOFF = os.environ.get("GOFF") == "1"
T = Test("w5_range_collapsed" + ("_goff" if GOFF else ""))


def L(flat):
    return flat.bfa_layers.layers


def eff(flat):
    a = flat.bfa_layers.active_index
    return {i for i, l in enumerate(L(flat)) if l.select or i == a}


def mclick(x, y, ctrl=False, shift=False):
    win = S["win"]
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y + 1)
    yield 0.3
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    yield 0.3
    win.event_simulate(type='LEFTMOUSE', value='PRESS', x=x, y=y, ctrl=ctrl, shift=shift)
    yield 0.05
    win.event_simulate(type='LEFTMOUSE', value='RELEASE', x=x, y=y, ctrl=ctrl, shift=shift)
    yield 0.3
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x - 90, y=y)
    yield 0.4


def active_ok():
    path = os.path.join(gui_common.TMP, "w5_dump.txt")
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="w5", filepath=path)
    lines = open(path).read().splitlines()
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    act = [l for l in lines[start:] if " active=1 " in l]
    return bool(act) and " skip=0 " in act[0]


def gen():
    win, ie, v3 = yield from setup_ui_window()
    T.check("Global Undo as asked", bpy.context.preferences.edit.use_global_undo == (not GOFF))
    bpy.context.preferences.edit.undo_steps = 200
    sd = S["space"]
    src = bpy.data.images.new("rng", 128, 128)
    sd.image = src
    with ctx():
        bpy.ops.image.bfa_make_layered(image=src.name)
        for _ in range(3):
            bpy.ops.image.bfa_layer_new(image=src.name)
    flat = src
    names = ["A", "B", "C", "D"]
    for i, n in enumerate(names):
        L(flat)[i].name = n
    sd.show_region_ui = True
    ie.tag_redraw()
    yield 0.8
    ui = next(r for r in ie.regions if r.type == 'UI')
    ui.active_panel_category = "Layers"
    ie.tag_redraw()
    yield 0.6
    x = ui.x + 120
    rows_all = {}

    def sweep():
        rows = {}
        last_new = None
        n_rows = len(flat.bfa_layers.layers)
        for y in range(ie.y + ie.height - 60, ie.y + 60, -6):
            yield from mclick(x, y)
            a = flat.bfa_layers.active_index
            if a not in rows:
                last_new = y
            rows.setdefault(a, []).append(y)
            # round 14 (test tier time): stop 60 px below the row where the LAST new layer was found (the empty panel below the rows
            # is not scanned all the way down any more: the editor is 900 px tall, the sweep was 140 clicks)
            if len(rows) >= n_rows and last_new - y > 60:
                break
        rows_all.clear()
        rows_all.update({i: sorted(v) for i, v in rows.items()})
        return {i: sorted(v)[len(v) // 2] for i, v in rows.items()}

    def plain_click_row(i):
        """A plain click that is VERIFIED (the active layer becomes i). The sweep lists, per row, every y that gave that active layer,
        which includes the empty panel below the last row, so the median y of the LAST row lies outside it (w1_selection takes
        a point near the top of the last row for the same reason): the candidates are the 3rd highest y, the highest, the 2nd
        highest, then the median. If row i is active already another row is clicked first, so the click cannot pass by luck."""
        if flat.bfa_layers.active_index == i:
            other = next(j for j in rows_all if j != i)
            yo = sorted(rows_all[other], reverse=True)
            yield from mclick(x, yo[len(yo) // 2])
        desc = sorted(rows_all[i], reverse=True)
        cands = [desc[min(2, len(desc) - 1)], desc[0], desc[min(1, len(desc) - 1)], desc[len(desc) // 2]]
        for y in cands:
            yield from mclick(x, y)
            if flat.bfa_layers.active_index == i:
                return y
        return None

    def idx(n):
        return next(i for i, l in enumerate(L(flat)) if l.name == n)

    # ---- control without a group: the same clicks as w1_selection (Shift+click range C .. A over two rows)
    rows = yield from sweep()
    yA0 = yield from plain_click_row(0)
    yC0 = yield from plain_click_row(2)
    yA0 = yield from plain_click_row(0)
    T.log("control: row y", {"A": yA0, "C": yC0})
    yield from mclick(x, yC0, shift=True)
    T.check("control (no group): Shift+click from A to C selects A, B, C", eff(flat) == {0, 1, 2}, (sorted(eff(flat)), flat.bfa_layers.active_index))
    # group of B and C
    for i, l in enumerate(L(flat)):
        l.select = i in (1, 2)
    flat.bfa_layers.active_index = 2
    with ctx():
        bpy.ops.image.bfa_layer_group_new(image=src.name)
    yield 0.4
    gi = next(i for i, l in enumerate(L(flat)) if l.is_group)
    L(flat)[gi].name = "G"
    T.log("stack", [(i, l.name, l.is_group, l.level) for i, l in enumerate(L(flat))])
    ie.tag_redraw(); yield 0.5
    # ---- (1) collapsed group
    L(flat)[gi].expanded = False
    ie.tag_redraw(); yield 0.5
    rows = yield from sweep()
    T.log("rows reached by clicks (index -> y), group collapsed", rows)
    T.check("collapsed: the rows of B and C are not reachable, A, D and G are", idx("B") not in rows and idx("C") not in rows and {idx("A"), idx("D"), gi} <= set(rows), sorted(rows))
    yA = yield from plain_click_row(idx("A"))      # a y that really hits row A (the median of the last row can be below it)
    T.check("a click position that hits row A was found", yA is not None, yA)
    yD = yield from plain_click_row(idx("D"))
    T.check("the plain click on D activated D", yD is not None, flat.bfa_layers.active_index)
    T.log("after the plain click on D: selected", sorted(eff(flat)), "active", flat.bfa_layers.active_index)
    yield from mclick(x, yA, shift=True)
    T.log("after the Shift+click on A: selected", sorted(eff(flat)), "active", flat.bfa_layers.active_index, "select flags", [bool(l.select) for l in L(flat)])
    s = eff(flat)
    T.log("selection after the range D .. A over the collapsed group", sorted(s))
    T.check("the range selected D, the group G and A", {idx("D"), gi, idx("A")} <= s, sorted(s))
    T.check("the hidden rows B and C are NOT selected one by one", idx("B") not in s and idx("C") not in s, sorted(s))
    with ctx():
        bpy.ops.image.bfa_layer_info(filepath=os.path.join(gui_common.TMP, "w5_info.txt"))
    info = open(os.path.join(gui_common.TMP, "w5_info.txt")).read().splitlines()[0]
    got = sorted(int(v) for v in info.split("targets=")[1].split(",") if v)
    T.check("the group counts as ONE selected node that acts with all its layers: the transform targets are A, B, C, D (%s)" % got,
            got == sorted([idx("A"), idx("B"), idx("C"), idx("D")]), info)
    # ---- (2) expanded: range, Move, Ctrl+Z (item 3)
    L(flat)[gi].expanded = True
    ie.tag_redraw(); yield 0.5
    rows = yield from sweep()
    T.check("expanded: every row is reachable", set(rows) >= {idx(n) for n in names} | {gi}, sorted(rows))
    for l in L(flat):
        l.locked = False
    undo_push("w5 base")
    yield 0.3
    yA = yield from plain_click_row(idx("A"))
    T.check("the plain click on A activated A", yA is not None, flat.bfa_layers.active_index)
    yB = yield from plain_click_row(idx("B"))      # B is a row inside the open group
    yield from plain_click_row(idx("A"))
    yield from mclick(x, yB, shift=True)
    e0 = eff(flat)
    T.check("Shift+click range A .. B (neighbours, B inside the open group) selected exactly A and B", e0 == {idx("A"), idx("B")}, sorted(e0))
    v0 = {n: tuple(round(v, 4) for v in L(flat)[idx(n)].offset) for n in names}
    with ctx():
        bpy.ops.transform.translate('EXEC_DEFAULT', True, value=(0.1, 0.0, 0.0), orient_type='GLOBAL')
    yield 0.4
    v1 = {n: tuple(round(v, 4) for v in L(flat)[idx(n)].offset) for n in names}
    moved = sorted(n for n in names if v1[n] != v0[n])
    T.check("the Move changed exactly A and B", moved == ["A", "B"], moved)
    with ctx():
        bpy.ops.ed.undo()
    yield 0.5
    flat = bpy.data.images["rng"]      # a memfile undo makes the datablock again (the Python reference is stale)
    T.check("Ctrl+Z gives back the layers and the selection the Move acted on", eff(flat) == e0 and
            {n: tuple(round(v, 4) for v in L(flat)[idx(n)].offset) for n in names} == v0, (sorted(eff(flat)), sorted(e0)))
    T.check("the undo stack is valid (the active step is not a skip step)", active_ok())
    with ctx():
        bpy.ops.transform.translate('EXEC_DEFAULT', True, value=(0.1, 0.0, 0.0), orient_type='GLOBAL')
    yield 0.4
    v2 = {n: tuple(round(v, 4) for v in L(flat)[idx(n)].offset) for n in names}
    T.check("a repeated Move hits A and B again", sorted(n for n in names if v2[n] != v0[n]) == ["A", "B"], v2)
    shot("w5_range_collapsed.png", box=(ui.x, ie.y, ie.x + ie.width, ie.y + ie.height))


run_gen(T, gen)
