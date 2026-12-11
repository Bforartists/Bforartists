# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""g5: the order of undo steps when a Layers panel property edit meets a stroke or Ctrl+Z (no debounce, no queue: the edit
is a normal property edit, one undo step of its own, written at once).
A: opacity edit, then at once a real mouse stroke: the edit is its own step BEFORE the stroke, one Ctrl+Z removes only
   the stroke, the next removes the edit (this is the order the old queue could not guarantee).
B: edit, then at once a real Ctrl+Z: the undo removes the edit and not the action before it.
Run: run_repro.sh g5_debounce_order"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvcommon import *

start("g5_debounce_order")
FN = "Matte_01"


def row(stack_index):
    return layer_rna(stack_index, FN)


def edit_prop(setter):
    """A property edit as the UI does it: the write, then its own undo step (a Python write pushes none)."""
    setter()
    with ctx():
        bpy.ops.ed.undo_push(message="Edit Layer Property")


def layer(i):
    return describe(bpy.data.images[FN])["layers"][i]


def active_pixels():
    d = describe(bpy.data.images[FN])
    return pix(bpy.data.images[d["layers"][d["active"]][0]]).copy()


def gen():
    yield 1.0
    sp = S["space"]
    sp.mode = 'PAINT'
    setup_brush(40, (1, 0, 0))
    with ctx():
        bpy.ops.image.view_all(fit_view=True)
    with ctx():
        bpy.ops.ed.undo_push(message="state0")
    yield 0.5
    with ctx():
        bpy.ops.image.bfa_layer_set(image=FN, index=0, name="PREVIOUS ACTION")
    yield 0.6
    base_px = active_pixels()
    # ---- A: edit, stroke at once
    a_before, _ = undo_steps()
    edit_prop(lambda: setattr(row(0), 'opacity', 0.4))
    yield from stroke_gen(0.2, 0.5, n=24, wait=0.05)
    yield 1.0
    check("A: the edit is in the stack (opacity 0.4)", abs(layer(0)[4] - 0.4) < 1e-4, layer(0))
    check("A: the stroke painted", int((np.abs(active_pixels() - base_px).max(axis=2) > 0).sum()) > 100)
    check("A: the panel property shows the stack", abs(row(0).opacity - 0.4) < 1e-4)
    a_after, lines = undo_steps()
    log("A: steps", [l.split("name=")[-1] for l in lines[a_before:a_after + 1]])
    key('Z', ctrl=True)
    yield 0.8
    check("A: one Ctrl+Z removes the stroke only, the edit stays (the edit is BEFORE the stroke now)",
          abs(layer(0)[4] - 0.4) < 1e-4 and not (np.abs(active_pixels() - base_px).max(axis=2) > 0).any(), layer(0))
    key('Z', ctrl=True)
    yield 0.8
    check("A: the next Ctrl+Z removes the edit, the previous action stays", abs(layer(0)[4] - 1.0) < 1e-4 and layer(0)[1] == "PREVIOUS ACTION", layer(0))
    yield from wait_fresh()
    # ---- B: edit, Ctrl+Z at once
    edit_prop(lambda: setattr(row(0), 'opacity', 0.4))
    key('Z', ctrl=True)
    yield 1.0
    check("B: edit then Ctrl+Z at once: the edit is undone, the action before it stays",
          abs(layer(0)[4] - 1.0) < 1e-4 and layer(0)[1] == "PREVIOUS ACTION", layer(0))
    check("B: the panel property shows the stack", abs(row(0).opacity - layer(0)[4]) < 1e-4)
    yield from wait_fresh()
    ref_check(bpy.data.images[FN], "end")


run(gen)
