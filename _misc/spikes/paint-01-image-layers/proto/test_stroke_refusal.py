# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""A layer operator called while a brush stroke runs is refused (poll fails with a message) and nothing
crashes. The stroke is a real one: event_simulate presses, drags and releases the mouse in the Image Editor
and the test calls every layer operator from the timer while the stroke is running. Afterwards the stroke is
in the layer, undo removes exactly it and the operators work again.
Run windowed:  bforartists.exe --factory-startup --enable-event-simulate --python test_stroke_refusal.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("stroke_refusal")


def win_xy(u, v):
    r = S["region"]
    x, y = r.view2d.view_to_region(u, v, clip=False)
    return r.x + x, r.y + y


def ev(t, val, x, y, **kw):
    S["win"].event_simulate(type=t, value=val, x=int(x), y=int(y), **kw)


def gen():
    sp = setup_editor('PAINT', ui=False)
    flat = build_painting("flat", 256, 3)
    sp.image = flat
    setup_paint_brush(30)
    undo_push("state0")
    yield 0.5
    act = int(flat["bfa_paint"]["active"])
    lay = bpy.data.images[describe(flat)["layers"][act][0]]
    before_px = pix(lay).copy()
    before_stack = describe(flat)
    calls = [
        ("bfa_layer_set", dict(index=0, opacity=0.3)),
        ("bfa_layer_new", {}),
        ("bfa_layer_duplicate", dict(index=0)),
        ("bfa_layer_delete", dict(index=0)),
        ("bfa_layer_merge_down", dict(index=1)),
        ("bfa_layer_move", dict(index=0, direction=1)),
        ("bfa_layer_replace_pixels", dict(index=0, source="src_img")),
        ("bfa_layer_new_from_image", dict(source="src_img")),
    ]
    x0, y0 = win_xy(0.2, 0.5)
    ev('MOUSEMOVE', 'NOTHING', x0, y0)
    ev('LEFTMOUSE', 'PRESS', x0, y0)
    refused = {}
    running_seen = False
    for i in range(1, 25):
        x, y = win_xy(0.2 + 0.025 * i, 0.5 + 0.1 * np.sin(i / 3.0))
        ev('MOUSEMOVE', 'NOTHING', x, y)
        yield 0.05
        if i == 12:
            running_seen = any(len(w.modal_operators) for w in bpy.context.window_manager.windows)
            for name, kw in calls:
                try:
                    with ctx():
                        r = getattr(bpy.ops.image, name)(image="flat", **kw)
                    refused[name] = "RAN " + str(r)
                except RuntimeError as e:
                    refused[name] = "refused: " + str(e).strip().splitlines()[-1][:90]
    ev('LEFTMOUSE', 'RELEASE', x, y)
    yield 0.8
    T.check("a stroke was running while the operators were called", running_seen)
    for name, _ in calls:
        T.check("%s refused during the stroke" % name, refused[name].startswith("refused"), refused[name])
    after_px = pix(lay).copy()
    changed = int((np.abs(after_px - before_px).max(axis=2) > 0).sum())
    T.check("the stroke finished and painted the layer", changed > 100, "%d px" % changed)
    d = describe(flat)
    T.check("the stack is unchanged by the refused operators", d == before_stack, "")
    undo()
    yield 0.3
    cur = pix(bpy.data.images[describe(flat)["layers"][act][0]])
    T.check("one Ctrl+Z removes exactly the stroke", int((np.abs(cur - before_px).max(axis=2) > 0).sum()) == 0)
    redo()
    yield 0.3
    # the operators work again after the stroke
    try:
        op("bfa_layer_set", index=0, opacity=0.5)
        ok = True
    except RuntimeError as e:
        ok = False
    T.check("layer operators work again after the stroke", ok)
    # the same through the panel's mirror: the edit stays pending during a stroke and is committed after
    import bfa_paint_layers_spike as addon
    from bfa_paint_layers_spike import ops as pops
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    wm = bpy.context.window_manager
    pops.sync(force=True)
    yield 0.4
    row = next(r for r in wm.bfa_pl_items if r.stack_index == 0)
    ev('MOUSEMOVE', 'NOTHING', x0, y0)
    ev('LEFTMOUSE', 'PRESS', x0, y0)
    for i in range(1, 25):
        x, y = win_xy(0.2 + 0.025 * i, 0.4 + 0.1 * np.sin(i / 3.0))
        ev('MOUSEMOVE', 'NOTHING', x, y)
        yield 0.05
        if i == 8:
            row.opacity = 0.2
            row.blend = "3"
            row.depth = 2.5
    mid = describe(flat)["layers"][0]
    ev('LEFTMOUSE', 'RELEASE', x, y)
    yield 1.2
    end = describe(flat)["layers"][0]
    mid_depth = float(flat["bfa_paint"]["layers"]["L000"].get("depth", 0))
    # (the opacity slider writes the property live, by design; blend and depth go through the operator only)
    T.check("panel edits made during a stroke were not sent to the operator during it", mid[5] == 0 and mid_depth in (0.0, 2.5) , str(mid))
    T.check("panel edits made during a stroke are applied after it", abs(end[4] - 0.2) < 1e-4 and end[5] == 3
            and abs(float(flat["bfa_paint"]["layers"]["L000"].get("depth", 0)) - 2.5) < 1e-5, str(end))


run_gen(T, gen)
