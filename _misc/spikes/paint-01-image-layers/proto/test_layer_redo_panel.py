# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""A layer Move driven with REAL events (modal translate, typed value, Enter), then the redo panel's path (Adjust Last
Operation: `ed.undo_redo`, called with undo=True like the panel's button, in the Image Editor context), then Ctrl+Z twice.
Each layer transform is ONE visible step, named like the operator ("Move"), the older history (a cube Move in the 3D View,
a marker) stays, the cube is untouched, the layer ends at start + the NEW value (not applied twice).

    bforartists.exe --factory-startup --enable-event-simulate --python test_layer_redo_panel.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("layer_redo_panel")


def setup_two(mode='VIEW'):
    win = bpy.context.window_manager.windows[0]
    v3d = next(a for a in win.screen.areas if a.type == 'VIEW_3D')
    area = next(a for a in win.screen.areas if a.type == 'PROPERTIES')
    area.type = 'IMAGE_EDITOR'
    sp = area.spaces.active
    sp.mode = mode
    sp.cursor_location = (-5000.0, -5000.0)
    S.update(win=win, area=area, space=sp, region=next(r for r in area.regions if r.type == 'WINDOW'))
    S.update(v3d=v3d, v3d_region=next(r for r in v3d.regions if r.type == 'WINDOW'))
    return sp


def ctx3d():
    return bpy.context.temp_override(window=S["win"], area=S["v3d"], region=S["v3d_region"])


def names():
    path = os.environ["BFA_LAYERS_LOG"]
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="names", filepath=path)
    lines = open(path).read().splitlines()
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    return [l.split(" name=")[-1] + ("*" if " active=1 " in l else "") for l in lines[start + 1:]
            if l.startswith("UNDOSTEP") and " skip=0 " in l]


def ox():
    return round(bpy.data.images["w"].bfa_layers.layers[1].offset[0], 3)


UNI = {'ZERO': '0', 'ONE': '1', 'TWO': '2', 'PERIOD': '.'}


def key(win, t, x, y):
    win.event_simulate(type=t, value='PRESS', unicode=UNI.get(t, ""), x=x, y=y)


def gen():
    import bfa_paint_layers_spike as addon
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    sp = setup_two('VIEW')
    yield 0.5
    from rv_helpers import hand_stack
    sp.image = hand_stack("w", 128, 96, 64, 48, dict(offset_x=10.0, offset_y=6.0))
    with ctx3d():
        bpy.ops.mesh.primitive_cube_add()
    undo_push("start")
    yield 0.3
    with ctx3d():
        bpy.ops.transform.translate('EXEC_DEFAULT', True, value=(1.0, 0.0, 0.0))
    undo_push("marker")
    yield 0.3
    def cube():
        return bpy.data.objects["Cube"]

    cx = round(cube().location.x, 3)
    names0 = names()
    win = S["win"]
    region = S["region"]
    x, y = int(region.x + region.width // 2), int(region.y + region.height // 2)
    with ctx():
        bpy.ops.transform.translate('INVOKE_DEFAULT')
    yield 0.3
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x + 5, y=y)
    yield 0.2
    for t in ('ZERO', 'PERIOD', 'ONE'):
        key(win, t, x + 5, y)
        yield 0.1
    key(win, 'RET', x + 5, y)
    yield 0.6
    nm = names()
    T.check("modal Move with a typed value 0.1: one visible step 'Move' on top (%s)" % nm[-3:], len(nm) == len(names0) + 1 and nm[-1] == "Move*")
    ox_modal = ox()
    T.check("the typed value moved the layer (ox %s)" % ox_modal, ox_modal > 10.5)
    last = bpy.context.window_manager.operators[-1]
    T.check("the last operator is the transform (redo panel has it)", last.bl_idname == "TRANSFORM_OT_translate", last.bl_idname)
    T.log("INFO saved value of the modal run:", tuple(last.properties.value), "layer moved", ox_modal - 10.0, "px")
    # the redo panel without changing anything must give the very same result as the modal run
    with ctx():
        r0 = bpy.ops.ed.undo_redo('EXEC_DEFAULT', True)
    yield 0.4
    T.check("Adjust Last Operation without a change reproduces the modal result (ox %s vs %s)" % (ox(), ox_modal), "FINISHED" in r0 and abs(ox() - ox_modal) < 1e-2)
    last = bpy.context.window_manager.operators[-1]
    last.properties.value = (0.2, 0.0, 0.0)
    with ctx():
        r = bpy.ops.ed.undo_redo('EXEC_DEFAULT', True)
    yield 0.4
    nm2 = names()
    T.check("Adjust Last Operation (value 0.2) works (%s)" % r, "FINISHED" in r)
    T.check("the layer is at start + 0.2 x 96 = 29.2, not applied twice (ox %s)" % ox(), abs(ox() - 29.2) < 1e-2)
    T.check("older history intact: still one new visible step named 'Move' on top, the marker and the cube Move are there (%s)" % nm2[-4:],
            nm2[-1] == "Move*" and "marker" in nm2 and len(nm2) == len(names0) + 1 and abs(cube().location.x - cx) < 1e-4)
    last = bpy.context.window_manager.operators[-1]
    last.properties.value = (0.05, 0.0, 0.0)
    with ctx():
        r = bpy.ops.ed.undo_redo('EXEC_DEFAULT', True)
    yield 0.4
    T.check("a SECOND Adjust Last Operation works too (the step is still named like the operator) (%s, ox %s)" % (r, ox()),
            "FINISHED" in r and abs(ox() - 14.8) < 1e-2)
    undo(); yield 0.4
    T.check("Ctrl+Z #1: the layer is back at its start (ox %s)" % ox(), abs(ox() - 10.0) < 1e-2)
    undo(); yield 0.4
    T.check("Ctrl+Z #2: the marker step is undone, the cube Move stays (cube x %s)" % round(cube().location.x, 3),
            abs(cube().location.x - cx) < 1e-4 and abs(ox() - 10.0) < 1e-2)
    undo(); yield 0.4
    T.check("Ctrl+Z #3: the cube Move is undone, the layer untouched", abs(cube().location.x) < 1e-4 and abs(ox() - 10.0) < 1e-2)
    T.done()


run_gen(T, gen)
