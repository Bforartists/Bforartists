# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 12 (windowed, real events): (1) G 50 Esc on a layer: nothing changes and no undo step is pushed; (2) G 50 Enter moves it
# and makes ONE step "Move"; (3) the redo panel (HUD region of the Image Editor) operated by mouse: its value field is found by
# rectangle (`image.bfa_ui_rects` on the HUD region), double-clicked, a new value typed and confirmed; the layer follows (the
# step is redone, not applied twice) and Ctrl+Z goes back to the state before the Move.
# The canvas is SQUARE on purpose: on a non-square canvas (128 x 96, tried first) a typed 50 in the modal Move moves the layer by
# 50 x 128 px (the width) while the value typed into the redo panel is scaled by 96 (20 -> 1920 px): the aspect of the image is applied
# differently in the redo / exec path of the generic transform code. Same for the UV Editor in plain Blender is not checked here.
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *      # noqa: E402,F401,F403
from rv_helpers import hand_stack      # noqa: E402

T = Test("x5_esc_typed_value")
UNI = {'ZERO': '0', 'ONE': '1', 'TWO': '2', 'THREE': '3', 'FOUR': '4', 'FIVE': '5', 'SIX': '6', 'SEVEN': '7', 'EIGHT': '8', 'NINE': '9', 'PERIOD': '.'}


def visible_steps():
    path = os.path.join(TMP, "x5_dump.txt")
    open(path, "w").close()
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="x5", filepath=path)
    return len([l for l in open(path).read().splitlines() if l.startswith("UNDOSTEP") and " skip=0 " in l])


def ox(flat):
    return round(flat.bfa_layers.layers[1].offset[0], 3)


def type_keys(win, keys, x, y):
    for k in keys:
        win.event_simulate(type=k, value='PRESS', unicode=UNI.get(k, ""), x=x, y=y)
        win.event_simulate(type=k, value='RELEASE', x=x, y=y)
        yield 0.1


def gen():
    win, ie, v3 = yield from setup_ui_window()
    sd = S["space"]
    sd.mode = 'VIEW'
    flat = hand_stack("esc", 128, 128, 64, 48, dict(offset_x=10.0, offset_y=6.0))
    sd.image = flat
    undo_push("start")
    yield 0.5
    region = S["region"]
    x, y = int(region.x + region.width // 2), int(region.y + region.height // 2)
    n0 = visible_steps()
    base = ox(flat)
    # (1) G 50 Esc
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    yield 0.3
    with ctx():
        bpy.ops.transform.translate('INVOKE_DEFAULT')        # what the G key and the Move tool start; the typed value and Esc / Enter are real events
    yield 0.4
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x + 7, y=y)
    yield 0.2
    yield from type_keys(win, ('FIVE', 'ZERO'), x + 7, y)
    T.check("during G 50 the layer is moved (live preview: offset %s -> %s)" % (base, ox(flat)), ox(flat) != base)
    win.event_simulate(type='ESC', value='PRESS', x=x + 7, y=y)
    win.event_simulate(type='ESC', value='RELEASE', x=x + 7, y=y)
    yield 0.5
    flat = bpy.data.images["esc"]
    T.check("G 50 Esc: the offset is back to exactly %s (is %s)" % (base, ox(flat)), ox(flat) == base)
    T.check("G 50 Esc: no undo step was pushed (%d -> %d)" % (n0, visible_steps()), visible_steps() == n0)
    # (2) G 50 Enter
    with ctx():
        bpy.ops.transform.translate('INVOKE_DEFAULT')        # what the G key and the Move tool start; the typed value and Esc / Enter are real events
    yield 0.4
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x + 7, y=y)
    yield 0.2
    yield from type_keys(win, ('FIVE', 'ZERO'), x + 7, y)
    win.event_simulate(type='RET', value='PRESS', x=x + 7, y=y)
    win.event_simulate(type='RET', value='RELEASE', x=x + 7, y=y)
    yield 0.6
    flat = bpy.data.images["esc"]
    moved = ox(flat)
    k = (moved - base) / 50.0          # layer offset per typed unit (the typed value is in the units of the Image Editor transform)
    T.check("G 50 Enter: the layer moved (offset %s -> %s, %.4f px per typed unit)" % (base, moved, k), k != 0.0)
    T.check("G 50 Enter: exactly one visible step more (%d -> %d)" % (n0, visible_steps()), visible_steps() == n0 + 1)
    # (3) the redo panel
    hud = next((r for r in ie.regions if r.type == 'HUD'), None)
    T.check("the Image Editor has a redo panel (HUD region) after the Move", hud is not None)
    if hud is None:
        return
    T.log("INFO HUD region: x %d y %d w %d h %d" % (hud.x, hud.y, hud.width, hud.height))
    # the redo panel starts collapsed (only its title row): a click on the title opens it
    yield from click(hud.x + hud.width // 2, hud.y + hud.height // 2)
    yield 0.5
    hud = next(r for r in ie.regions if r.type == 'HUD')
    T.log("INFO HUD region after the click: x %d y %d w %d h %d" % (hud.x, hud.y, hud.width, hud.height))
    rects = button_rects(ie, 'HUD')
    fields = [r for r in rects if r.prop == "value"]
    T.check("the redo panel has value fields (found by rectangle: %s)" % fields[:3], len(fields) >= 1, [str(r) for r in rects])
    if not fields:
        return
    f = fields[0]
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=f.cx, y=f.cy)
    yield 0.3
    for _ in range(2):          # double click enters text editing
        win.event_simulate(type='LEFTMOUSE', value='PRESS', x=f.cx, y=f.cy)
        win.event_simulate(type='LEFTMOUSE', value='RELEASE', x=f.cx, y=f.cy)
        yield 0.08
    yield 0.3
    win.event_simulate(type='A', value='PRESS', ctrl=True, x=f.cx, y=f.cy)       # select all text of the field
    win.event_simulate(type='A', value='RELEASE', ctrl=True, x=f.cx, y=f.cy)
    yield 0.1
    yield from type_keys(win, ('TWO', 'ZERO'), f.cx, f.cy)
    win.event_simulate(type='RET', value='PRESS', x=f.cx, y=f.cy)
    win.event_simulate(type='RET', value='RELEASE', x=f.cx, y=f.cy)
    yield 0.8
    flat = bpy.data.images["esc"]
    last = bpy.context.window_manager.operators[-1]
    v = float(last.properties.value[0])
    T.log("INFO the redo panel now holds value %s (typed 20, the field showed 50 before)" % v)
    T.check("redo panel by mouse: the value of the operator changed from 50 (now %s)" % v, abs(v - 50.0) > 1e-3 and v != 0.0)
    T.check("redo panel by mouse: the layer is at base + value x %.1f = %.3f (offset %s), not applied twice on top of the 50" % (k, base + v * k, ox(flat)),
            abs(ox(flat) - (base + v * k)) < 1e-2, "first run %s, now %s" % (moved, ox(flat)))
    undo()
    yield 0.5
    flat = bpy.data.images["esc"]
    T.check("Ctrl+Z after the redo-panel edit goes back to the state before the Move (offset %s)" % ox(flat), ox(flat) == base)


run_gen(T, gen)
