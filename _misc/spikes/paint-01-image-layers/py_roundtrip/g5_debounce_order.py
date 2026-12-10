# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""g5: the order of undo steps when a Layers panel slider drag meets a stroke or Ctrl+Z.
A: drag (mirror opacity updates), then at once a real mouse stroke. The stroke owns the undo step, the native operator
   refuses meanwhile, so the edit is applied right after the stroke. Documented window: the stroke is recorded
   BEFORE the slider change in that case. Checked: no edit is lost, panel and stack agree, three Ctrl+Z take
   everything back exactly.
A2: drag, wait 0.4 s, stroke: the edit is its own step BEFORE the stroke (one Ctrl+Z removes only the stroke).
B: drag, then at once a real Ctrl+Z: the drag is committed first, so the undo removes the drag and not the action before.
Run: run_repro.sh g5_debounce_order"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvcommon import *

start("g5_debounce_order")
FN = "Matte_01"


def row(stack_index):
    return next(r for r in bpy.context.window_manager.bfa_pl_items if r.stack_index == stack_index)


def layer(i):
    return describe(bpy.data.images[FN])["layers"][i]


def active_pixels():
    d = describe(bpy.data.images[FN])
    return pix(bpy.data.images[d["layers"][d["active"]][0]]).copy()


def gen():
    from bfa_paint_layers_spike import ops as pops
    yield 1.0
    sp = S["space"]
    sp.mode = 'PAINT'
    setup_brush(40, (1, 0, 0))
    with ctx():
        bpy.ops.image.view_all(fit_view=True)
    with ctx():
        bpy.ops.ed.undo_push(message="state0")
    yield 0.5
    # a distinctive previous action: rename layer 0
    with ctx():
        bpy.ops.image.bfa_layer_set(image=FN, index=0, name="PREVIOUS ACTION")
    yield 0.6
    pops.sync(force=True)
    base_px = active_pixels()
    # ---- A
    a_before, _ = undo_steps()
    for v in (0.9, 0.8, 0.6, 0.4):
        row(0).opacity = v
    yield from stroke_gen(0.2, 0.5, n=24, wait=0.05)
    yield 1.0
    check("A: the edit was not lost (opacity 0.4 in the stack)", abs(layer(0)[4] - 0.4) < 1e-4, layer(0))
    check("A: the stroke painted", int((np.abs(active_pixels() - base_px).max(axis=2) > 0).sum()) > 100)
    check("A: nothing stays queued, the panel shows the stack", not pops._state["pending"] and abs(row(0).opacity - 0.4) < 1e-4,
          pops._state["pending"])
    a_after, lines = undo_steps()
    check("A: two undo steps, a stroke (1 stack entry) and the edit (2 entries)", a_after - a_before == 3, "%d -> %d" % (a_before, a_after))
    log("A: steps", [l.split("name=")[-1] for l in lines[a_before:a_after + 1]])
    for _ in range(2):
        key('Z', ctrl=True)
        yield 0.7
    check("A: two Ctrl+Z take the stroke and the edit back exactly", abs(layer(0)[4] - 1.0) < 1e-4 and layer(0)[1] == "PREVIOUS ACTION"
          and not (np.abs(active_pixels() - base_px).max(axis=2) > 0).any(), layer(0))
    yield from wait_fresh()
    # ---- A2
    a_before, _ = undo_steps()
    for v in (0.9, 0.8, 0.6, 0.4):
        row(0).opacity = v
    yield 0.4
    yield from stroke_gen(0.2, 0.3, n=16, wait=0.05)
    yield 1.0
    a_after, lines = undo_steps()
    log("A2: steps", [l.split("name=")[-1] for l in lines[a_before:a_after + 1]])
    check("A2: edit (2 stack entries) then stroke (1 entry) are two steps", a_after - a_before == 3, "%d -> %d" % (a_before, a_after))
    key('Z', ctrl=True)
    yield 0.8
    check("A2: one Ctrl+Z removes the stroke only, the edit stays", abs(layer(0)[4] - 0.4) < 1e-4
          and not (np.abs(active_pixels() - base_px).max(axis=2) > 0).any(), layer(0))
    key('Z', ctrl=True)
    yield 0.8
    check("A2: the next Ctrl+Z removes the edit", abs(layer(0)[4] - 1.0) < 1e-4 and layer(0)[1] == "PREVIOUS ACTION", layer(0))
    # ---- B
    for v in (0.9, 0.8, 0.6, 0.4):
        row(0).opacity = v
    key('Z', ctrl=True)
    yield 1.0
    check("B: drag then Ctrl+Z at once: the drag is undone, the action before it stays",
          abs(layer(0)[4] - 1.0) < 1e-4 and layer(0)[1] == "PREVIOUS ACTION", layer(0))
    check("B: the panel shows the stack", abs(row(0).opacity - layer(0)[4]) < 1e-4)
    yield from wait_fresh()
    ref_check(bpy.data.images[FN], "end")


run(gen)
