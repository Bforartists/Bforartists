# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""g1: an artist's first minutes with the demo (try_it.py): real strokes and real Ctrl+Z / Ctrl+Shift+Z key events
mixed with Layers panel edits (through the panel's own properties, i.e. the same update callbacks a click or a
slider drag fires), layer add / delete / move / hide, View/Paint switch. Then a full undo walk and a redo walk by
key events, each state compared with the state recorded when it was made, and the stored flat compared with a
numpy blend of its stack WITHOUT calling any refresh (the test waits for the lazy refresh only).
Checks the panel edit that is made a moment before a layer button (it must reach its own layer).
Run: run_repro.sh g1_layer_chaos"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvcommon import *

start("g1_layer_chaos")
FN = "Matte_01"


def row(stack_index):
    return layer_rna(stack_index, FN)


def select_row(stack_index):
    select_layer(stack_index, FN)
    with ctx():
        bpy.ops.ed.undo_push(message="Active Layer")       # a click in the layer list is a property edit with its own step


def gen():
    from bfa_paint_layers_spike import ops as pops
    yield 1.0
    flat = bpy.data.images[FN]
    sp = S["space"]
    sp.mode = 'PAINT'
    setup_brush(40, (1, 0, 0))
    with ctx():
        bpy.ops.image.view_all(fit_view=True)
    yield 1.0
    log("modal operators at idle:", [op.bl_idname for w in bpy.context.window_manager.windows for op in w.modal_operators])
    hist = {}

    def rec(label):
        act, lines = undo_steps()
        hist[act] = (label, snapshot([FN]))
        log("rec", act, label, "|", lines[act].split(" name=")[-1] if act >= 0 else "")

    rec("start")
    log("stack", describe(bpy.data.images[FN]))
    # 1. stroke on the active layer (Paint)
    yield from stroke_gen(0.2, 0.5)
    yield 0.8
    rec("stroke 1")
    # 2. quick Ctrl+Z, Ctrl+Shift+Z
    a0, _ = undo_steps()
    key('Z', ctrl=True)
    yield 0.05
    key('Z', ctrl=True, shift=True)
    yield 0.8
    a1, _ = undo_steps()
    check("fast Ctrl+Z, Ctrl+Shift+Z returns to the same state", a1 == a0 and not diff(snapshot([FN]), hist[a0][1]),
          "%d->%d %s" % (a0, a1, diff(snapshot([FN]), hist[a0][1])))
    # 3. opacity drag on Paint, then at once a stroke
    for v in (0.9, 0.8, 0.7, 0.6, 0.5):
        row(stack_index_of('Paint', FN)).opacity = v
        yield 0.03
    yield from stroke_gen(0.2, 0.3)
    yield 1.0
    d = describe(bpy.data.images[FN])
    check("opacity drag then stroke: Paint opacity 0.5 in the stack", abs(d["layers"][stack_index_of("Paint", FN)][4] - 0.5) < 1e-4, d["layers"][stack_index_of("Paint", FN)])
    rec("drag + stroke 2")
    # 4. Trees active, opacity drag, Move Down button within 0.1 s
    select_row(stack_index_of('Trees', FN))
    yield 0.6
    rec("Trees active")
    for v in (0.8, 0.6, 0.4, 0.3):
        row(stack_index_of('Trees', FN)).opacity = v
        yield 0.02
    with ctx():
        r = bpy.ops.image.bfa_layer_move('INVOKE_DEFAULT', image=FN, direction=-1)    # the panel's own button
    log("move down:", r)
    yield 1.0
    d = describe(bpy.data.images[FN])
    names_op = [(t[1], t[4]) for t in d["layers"]]
    log("after drag + move down:", names_op)
    trees = next(t for t in d["layers"] if t[1] == "Trees")
    glow = next(t for t in d["layers"] if t[1] == "Glow")
    check("drag then Move Down: Trees has the dragged opacity 0.3", abs(trees[4] - 0.3) < 1e-4, trees)
    check("drag then Move Down: Glow keeps its opacity 0.7 (the pending edit is not sent to another layer)",
          abs(glow[4] - 0.7) < 1e-4, glow)
    rec("drag + move down")
    # 5. new layer (+ button), stroke on it, hide it, stroke again (refused)
    with ctx():
        bpy.ops.image.bfa_layer_new('INVOKE_DEFAULT', image=FN)
    yield 0.5
    rec("new layer")
    yield from stroke_gen(0.3, 0.6)
    yield 0.8
    rec("stroke on new layer")
    act_idx = describe(bpy.data.images[FN])["active"]
    row(act_idx).visible = False
    yield 0.6
    rec("hide new layer")
    before = h(bpy.data.images[describe(bpy.data.images[FN])["layers"][act_idx][0]])
    yield from stroke_gen(0.3, 0.7)
    yield 0.6
    after = h(bpy.data.images[describe(bpy.data.images[FN])["layers"][act_idx][0]])
    check("stroke on a hidden layer is refused (pixels unchanged)", before == after)
    a, lines = undo_steps()
    log("top step after refused stroke:", lines[a])
    row(act_idx).visible = True
    yield 0.6
    rec("show new layer")
    # 6. stroke and immediately View mode, Paint mode
    yield from stroke_gen(0.25, 0.45)
    sp.mode = 'VIEW'
    yield 0.05
    sp.mode = 'PAINT'
    yield 0.8
    rec("stroke + mode switch")
    # 7. delete Hills (select it, - button)
    select_row(stack_index_of('Hills', FN))
    yield 0.5
    with ctx():
        bpy.ops.image.bfa_layer_delete('INVOKE_DEFAULT', image=FN)
    yield 0.6
    rec("delete Hills")
    # 8. Ctrl+Z x3 fast, Ctrl+Shift+Z once, new stroke (truncates redo)
    for _ in range(3):
        key('Z', ctrl=True)
        yield 0.03
    key('Z', ctrl=True, shift=True)
    yield 0.6
    a, lines = undo_steps()
    if a in hist:
        e = diff(snapshot([FN]), hist[a][1])
        check("3x Ctrl+Z + 1 redo lands on a recorded state (%s)" % hist[a][0], not e, e)
    else:
        log("3x undo + redo landed on unrecorded step", a, lines[a])
    for k in [k for k in hist if k > a]:
        del hist[k]
    yield from stroke_gen(0.15, 0.35)
    yield 0.8
    rec("stroke after undo")
    yield from wait_fresh()
    ref_check(bpy.data.images[FN], "end of actions, +0.8 s")
    # 9. undo walk by key events
    top, lines = undo_steps()
    log("undo stack top", top, "steps", len(lines))
    lo = min(hist)
    bad = 0
    nwalk = 0
    while True:
        a, lines = undo_steps()
        if a <= lo:
            break
        key('Z', ctrl=True)
        yield 0.7
        nwalk += 1
        a2, lines = undo_steps()
        if a2 == a:
            log("undo did not move at", a, lines[a])
            break
        if a2 in hist:
            e = diff(snapshot([FN]), hist[a2][1])
            if e:
                bad += 1
            check("undo walk: state %d '%s' restored" % (a2, hist[a2][0]), not e, e)
            log("  stale at +0.7 s:", stale())
            yield from wait_fresh()
            ref_check(bpy.data.images.get(FN), "undo walk %d" % a2)
            yield 2.0
            log("  stale at +2.7 s:", stale())
            ref_check(bpy.data.images.get(FN), "undo walk %d +2 s" % a2)
        if nwalk > 60:
            break
    while True:
        a, lines = undo_steps()
        if a >= top:
            break
        key('Z', ctrl=True, shift=True)
        yield 0.7
        a2, lines = undo_steps()
        if a2 == a:
            log("redo did not move at", a)
            break
        if a2 in hist:
            e = diff(snapshot([FN]), hist[a2][1])
            check("redo walk: state %d '%s' restored" % (a2, hist[a2][0]), not e, e)
            log("  stale at +0.7 s:", stale())
            yield from wait_fresh()
            ref_check(bpy.data.images.get(FN), "redo walk %d" % a2)
            yield 2.0
            log("  stale at +2.7 s:", stale())
            ref_check(bpy.data.images.get(FN), "redo walk %d +2 s" % a2)
    log("images at end:", sorted(i.name for i in bpy.data.images))


run(gen)
