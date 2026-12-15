# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""g6: very fast sequences: Ctrl+Z pressed while the mouse button is still down, Ctrl+Z in the same tick as the release
followed at once by a new stroke, a layer button in the same tick as the release, Paint Over Render called while a
stroke runs (must be refused and leave no image behind).
Run: run_repro.sh g6_fast_sequences"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvcommon import *

start("g6_fast_sequences")
FN = "Matte_01"


def gen():
    yield 1.0
    sp = S["space"]
    sp.mode = 'PAINT'
    setup_brush(40, (1, 0.5, 0))
    with ctx():
        bpy.ops.image.view_all(fit_view=True)
    yield 0.5
    lay = lambda: bpy.data.images[describe(bpy.data.images[FN])["layers"][describe(bpy.data.images[FN])["active"]][0]]
    h0 = h(lay())
    a0, _ = undo_steps()
    # 1. Ctrl+Z while the button is held
    x, y = win_xy(0.2, 0.5)
    ev('MOUSEMOVE', 'NOTHING', x, y)
    ev('LEFTMOUSE', 'PRESS', x, y)
    for i in range(1, 10):
        x, y = win_xy(0.2 + 0.03 * i, 0.5)
        ev('MOUSEMOVE', 'NOTHING', x, y)
        yield 0.03
        if i == 5:
            ev('Z', 'PRESS', x, y, ctrl=True)
            ev('Z', 'RELEASE', x, y, ctrl=True)
    ev('LEFTMOUSE', 'RELEASE', x, y)
    yield 1.0
    a1, lines = undo_steps()
    log("1: Ctrl+Z during the stroke: undo index %d -> %d, top %s; layer changed %s" % (a0, a1, lines[a1].split("name=")[-1], h(lay()) != h0))
    yield from wait_fresh()
    ref_check(bpy.data.images[FN], "1 +1 s")
    check("1: the undo stack and the layer agree (stroke kept and undoable, or not made)", (a1 == a0) == (h(lay()) == h0), "%d -> %d" % (a0, a1))
    # 2. release + Ctrl+Z in the same tick, then a new stroke at once
    h1 = h(lay())
    x, y = win_xy(0.2, 0.3)
    ev('MOUSEMOVE', 'NOTHING', x, y)
    ev('LEFTMOUSE', 'PRESS', x, y)
    for i in range(1, 8):
        x, y = win_xy(0.2 + 0.03 * i, 0.3)
        ev('MOUSEMOVE', 'NOTHING', x, y)
        yield 0.03
    ev('LEFTMOUSE', 'RELEASE', x, y)
    ev('Z', 'PRESS', x, y, ctrl=True)
    ev('Z', 'RELEASE', x, y, ctrl=True)
    yield from stroke_gen(0.2, 0.7, n=8)
    yield 1.0
    a2, lines = undo_steps()
    log("2: release+Ctrl+Z same tick, then stroke: index %d top %s" % (a2, lines[a2].split("name=")[-1]))
    key('Z', ctrl=True)
    yield 1.0
    check("2: after undoing the last stroke the layer is as before both strokes", h(lay()) == h1, "")
    yield from wait_fresh()
    ref_check(bpy.data.images[FN], "2 +1 s")
    # 3. a layer button (+) in the same tick as the release
    x, y = win_xy(0.2, 0.6)
    ev('MOUSEMOVE', 'NOTHING', x, y)
    ev('LEFTMOUSE', 'PRESS', x, y)
    for i in range(1, 8):
        x, y = win_xy(0.2 + 0.03 * i, 0.6)
        ev('MOUSEMOVE', 'NOTHING', x, y)
        yield 0.03
    ev('LEFTMOUSE', 'RELEASE', x, y)
    try:
        with ctx():
            r = bpy.ops.image.bfa_layer_new('INVOKE_DEFAULT', True, image=FN)
    except RuntimeError as e:
        r = "refused: " + str(e).strip().splitlines()[-1]
    log("3: + in the same tick as the release:", r)
    yield 1.0
    a3, lines = undo_steps()
    log("3: steps on top:", [l.split("name=")[-1] for l in lines[max(0, a3 - 3):a3 + 1]])
    yield from wait_fresh()
    ref_check(bpy.data.images[FN], "3")
    # 4. Paint Over Render while a stroke runs
    n_images = len(bpy.data.images)
    x, y = win_xy(0.2, 0.4)
    ev('MOUSEMOVE', 'NOTHING', x, y)
    ev('LEFTMOUSE', 'PRESS', x, y)
    for i in range(1, 10):
        x, y = win_xy(0.2 + 0.03 * i, 0.4)
        ev('MOUSEMOVE', 'NOTHING', x, y)
        yield 0.03
        if i == 5:
            try:
                with ctx():
                    r = bpy.ops.bfa_paint.paint_over_render('INVOKE_DEFAULT', True)
            except Exception as e:
                r = "error: " + str(e).strip().splitlines()[-1][:120]
            log("4: Paint Over Render during a stroke:", r)
            check("4: Paint Over Render is refused while a stroke runs (poll false)", isinstance(r, str) and "poll()" in r, r)
    ev('LEFTMOUSE', 'RELEASE', x, y)
    yield 1.0
    log("4: images added:", sorted(i.name for i in bpy.data.images)[:], "count %d -> %d" % (n_images, len(bpy.data.images)))
    check("4: no orphan image was left by the refused Paint Over Render", len(bpy.data.images) == n_images,
          "%d -> %d" % (n_images, len(bpy.data.images)))


run(gen)
