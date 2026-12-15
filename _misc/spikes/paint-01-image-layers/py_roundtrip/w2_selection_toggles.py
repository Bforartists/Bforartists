# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 10, step 1 (windowed): the eye and the lock of a SELECTED row of the layer tree set the state of every selected row,
# in one undo step; on a row that is not selected only that row changes. REAL mouse clicks. The x of the buttons is found
# first on a probe row (clicks from the right edge leftwards until a toggle changes), the rows by plain clicks down the panel
# like w1_selection.py.
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *      # noqa: E402,F401,F403

T = Test("w2_selection_toggles")


def vdepth():
    """Visible undo steps up to and including the active one (steps marked `skip` are not visible; the redo side is not counted)."""
    path = os.environ["BFA_LAYERS_LOG"]
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="n", filepath=path)
    lines = open(path).read().splitlines()
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    nm = [(" active=1 " in l) for l in lines[start + 1:] if l.startswith("UNDOSTEP") and " skip=0 " in l]
    return next((i + 1 for i, a in enumerate(nm) if a), len(nm))


def mclick(x, y, ctrl=False, shift=False):
    win = S["win"]
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y + 1)
    yield 0.25
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    yield 0.25
    win.event_simulate(type='LEFTMOUSE', value='PRESS', x=x, y=y, ctrl=ctrl, shift=shift)
    yield 0.05
    win.event_simulate(type='LEFTMOUSE', value='RELEASE', x=x, y=y, ctrl=ctrl, shift=shift)
    yield 0.3
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x - 90, y=y)
    yield 0.3


def F():
    """The painting by name: an undo re-creates the datablock, a reference taken before it is stale."""
    return bpy.data.images["tg_src"]


def flags(flat, key):
    return [int(getattr(l, key)) for l in F().bfa_layers.layers]


def gen():
    win, ie, v3 = yield from setup_ui_window()
    sd = S["space"]
    bpy.context.preferences.edit.undo_steps = 200
    src = bpy.data.images.new("tg_src", 128, 128)
    sd.image = src
    with ctx():
        bpy.ops.image.bfa_make_layered(image=src.name)
        for _ in range(4):
            bpy.ops.image.bfa_layer_new(image=src.name)
    flat = src
    sd.show_region_ui = True
    yield 0.5
    ui = next(r for r in ie.regions if r.type == 'UI')
    ui.active_panel_category = "Layers"
    ie.tag_redraw()
    yield 0.6
    n = len(F().bfa_layers.layers)
    T.check("5 layers", n == 5, str(n))
    x = ui.x + 120
    rows = {}
    last_new = None
    for y in range(ie.y + ie.height - 60, ie.y + 60, -6):
        yield from mclick(x, y)
        a = F().bfa_layers.active_index
        if a not in rows:
            last_new = y
        rows.setdefault(a, []).append(y)
        # round 14 (test tier time): stop 60 px below the row where the LAST new layer was found (the empty panel below the rows
        # is not scanned all the way down any more: the editor is 900 px tall, the sweep was 140 clicks)
        if len(rows) >= n and last_new - y > 60:
            break
    T.check("every layer row was hit (%s)" % sorted(rows), len(rows) == n)
    ys = {i: sorted(v)[len(v) // 2] for i, v in rows.items()}
    ys[0] = rows[0][2]
    # the buttons on the probe row (the top layer): from the right edge leftwards, one click per position, put back at once
    probe = ys[n - 1]
    xs = {}
    xx = ui.x + ui.width - 60          # left of the button column (add, group, ... ), which sits at the right edge
    while xx > ui.x + ui.width // 2 and len(xs) < 3:
        if len(F().bfa_layers.layers) != n:
            break      # a click hit the button column: stop, the check below fails
        before = {k: flags(flat, k) for k in ("reference", "visible", "locked")}
        yield from mclick(xx, probe)
        after = {k: flags(flat, k) for k in before}
        hit = [k for k in before if before[k] != after[k]]
        if hit:
            xs[hit[0]] = xx - 2
            yield from mclick(xx, probe)      # put it back
            xx -= 14                          # past this button (about 20 px wide)
        else:
            xx -= 3
    T.check("found the three toggle buttons by clicking (%s)" % xs, set(xs) == {"reference", "visible", "locked"})
    T.check("probe clicks left everything as it was", flags(flat, "visible") == [1] * 5 and flags(flat, "locked") == [0] * 5 and flags(flat, "reference") == [0] * 5)
    bpy.context.view_layer.update()

    depth = vdepth

    def select(idx, active):
        for i, l in enumerate(F().bfa_layers.layers):
            l.select = i in idx
        F().bfa_layers.active_index = active
        undo_push("set-up selection")

    # selected rows 1, 2, 3 (active 3): the eye of row 2 hides all three
    select([1, 2, 3], 3)
    yield 0.3
    d0 = depth()
    yield from mclick(xs["visible"], ys[2])
    T.check("eye on selected row 2: layers 1, 2, 3 are hidden, 0 and 4 stay visible (%s)" % flags(flat, "visible"), flags(flat, "visible") == [1, 0, 0, 0, 1])
    T.check("... and the selection is still rows 1, 2, 3", [i for i, l in enumerate(F().bfa_layers.layers) if l.select or i == F().bfa_layers.active_index] == [1, 2, 3],
            str([l.select for l in F().bfa_layers.layers]))
    T.check("... in ONE undo step (%d -> %d)" % (d0, depth()), depth() - d0 == 1)
    undo(); yield 0.4
    T.check("undo shows all five layers again", flags(bpy.data.images["tg_src"], "visible") == [1] * 5, flags(bpy.data.images["tg_src"], "visible"))
    redo(); yield 0.4
    T.check("redo hides the three again", flags(bpy.data.images["tg_src"], "visible") == [1, 0, 0, 0, 1])
    yield from mclick(xs["visible"], ys[2])
    T.check("a second click on the same eye shows the three again", flags(bpy.data.images["tg_src"], "visible") == [1] * 5, flags(bpy.data.images["tg_src"], "visible"))

    # the eye of row 4 (not selected): that row only
    yield from mclick(xs["visible"], ys[4])
    T.check("eye on the not selected row 4: only row 4 is hidden (%s)" % flags(flat, "visible"), flags(flat, "visible") == [1, 1, 1, 1, 0])
    yield from mclick(xs["visible"], ys[4])

    # the lock of a selected row
    select([1, 2, 3], 3)
    yield 0.3
    d0 = depth()
    yield from mclick(xs["locked"], ys[1])
    T.check("lock on selected row 1: layers 1, 2, 3 are locked (%s)" % flags(flat, "locked"), flags(flat, "locked") == [0, 1, 1, 1, 0])
    T.check("... in ONE undo step", depth() - d0 == 1, "%d" % (depth() - d0))
    # a selected row that is hidden/locked differently: clicking unlock on row 1 (locked) unlocks all selected
    yield from mclick(xs["locked"], ys[1])
    T.check("a second click unlocks the three", flags(flat, "locked") == [0] * 5, flags(flat, "locked"))
    # mixed state: lock only row 2 by selecting it alone, then select 1..3 and click the lock of row 1 (unlocked): all become locked
    select([2], 2)
    yield 0.2
    yield from mclick(xs["locked"], ys[2])
    T.check("row 2 alone locked", flags(flat, "locked") == [0, 0, 1, 0, 0], flags(flat, "locked"))
    select([1, 2, 3], 3)
    yield 0.2
    yield from mclick(xs["locked"], ys[1])
    T.check("mixed selection: the clicked row's NEW state (locked) is given to all selected", flags(flat, "locked") == [0, 1, 1, 1, 0], flags(flat, "locked"))
    # ---- fix round 9 item 10 (user decision): the Reference column acts on the CLICKED layer ONLY, also on a selected row (the eye and the lock above
    # keep sharing the selection). Off unlocks that one layer, on leaves the lock alone. Three selected layers with mixed states:
    # row 1: reference off, locked, visible   row 2: reference off, unlocked, hidden   row 3: reference ON, locked, visible
    L = F().bfa_layers.layers
    for i, (r_, lk, vs) in enumerate([(0, 0, 1), (0, 1, 1), (0, 0, 0), (1, 1, 1), (0, 0, 1)]):
        L[i].reference, L[i].locked, L[i].visible = bool(r_), bool(lk), bool(vs)
    select([1, 2, 3], 3)
    undo_push("mixed states for the reference click")
    yield 0.4

    def snap():
        return [(flags(flat, "reference")[i], flags(flat, "locked")[i], flags(flat, "visible")[i]) for i in range(5)]

    def sel_rows():
        return [i for i, l in enumerate(F().bfa_layers.layers) if l.select or i == F().bfa_layers.active_index]
    s0 = snap()
    T.check("set-up: three selected rows with mixed states (%s)" % s0, s0 == [(0, 0, 1), (0, 1, 1), (0, 0, 0), (1, 1, 1), (0, 0, 1)] and sel_rows() == [1, 2, 3])
    d0 = depth()
    yield from mclick(xs["reference"], ys[2])
    s1 = snap()
    T.check("reference ON on selected row 2: ONLY row 2 changed, its lock and visibility too stay (%s)" % s1, s1 == [s0[0], s0[1], (1, 0, 0), s0[3], s0[4]])
    T.check("the other two selected rows are bit for bit unchanged (reference, lock, visibility)", s1[1] == s0[1] and s1[3] == s0[3])
    T.check("... in ONE undo step (%d -> %d), selection and active layer unchanged (%s, active %d)" % (d0, depth(), sel_rows(), F().bfa_layers.active_index),
            depth() - d0 == 1 and sel_rows() == [1, 2, 3] and F().bfa_layers.active_index == 3)
    undo(); yield 0.4
    T.check("undo restores the three rows exactly", snap() == s0, snap())
    redo(); yield 0.4
    T.check("redo applies it again", snap() == s1, snap())
    # Reference OFF on the selected, locked reference row 3: that layer only is unlocked
    yield from mclick(xs["reference"], ys[3])
    s2 = snap()
    T.check("reference OFF on selected row 3 (was reference + locked): row 3 is a normal, UNLOCKED layer, rows 1 and 2 unchanged (%s)" % s2,
            s2 == [s1[0], s1[1], s1[2], (0, 0, 1), s1[4]])
    undo(); yield 0.4
    T.check("undo of the OFF click restores row 3 (reference + locked) and leaves the others", snap() == s1, snap())
    redo(); yield 0.4
    T.check("redo of the OFF click", snap() == s2, snap())
    # a row that is NOT selected: the same, only that row
    yield from mclick(xs["reference"], ys[4])
    T.check("reference ON on the not selected row 4: only row 4 changes (%s)" % snap(), snap() == [s2[0], s2[1], s2[2], s2[3], (1, 0, 1)])
    yield from mclick(xs["reference"], ys[4])
    T.check("... and back", snap() == s2, snap())
    shot("w2_selection_toggles.png", box=(ui.x, ie.y, ie.x + ie.width, ie.y + ie.height))


run_gen(T, gen)
