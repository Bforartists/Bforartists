# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 10, step 2 (windowed): the keys of the layer list with REAL key events over the image: Ctrl+G group, Ctrl+J merge selected,
# Shift+D duplicate, Delete delete, A select all, Alt+A select none; in Paint and View mode of a layered image; pass-through on
# a plain image, in UV and Mask mode (the layers are not touched, the poll of image.bfa_layer_key is false).
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *      # noqa: E402,F401,F403

T = Test("w3_selection_keys")


def vdepth():
    """Visible undo steps up to and including the active one (steps marked `skip` are not visible; the redo side is not counted)."""
    path = os.environ["BFA_LAYERS_LOG"]
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="n", filepath=path)
    lines = open(path).read().splitlines()
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    nm = [(" active=1 " in l) for l in lines[start + 1:] if l.startswith("UNDOSTEP") and " skip=0 " in l]
    return next((i + 1 for i, a in enumerate(nm) if a), len(nm))


def press(k, ctrl=False, shift=False, alt=False):
    win = S["win"]
    r = next(r for r in S["area"].regions if r.type == 'WINDOW')
    x, y = r.x + r.width // 2, r.y + r.height // 2
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    yield 0.25
    win.event_simulate(type=k, value='PRESS', x=x, y=y, ctrl=ctrl, shift=shift, alt=alt)
    yield 0.05
    win.event_simulate(type=k, value='RELEASE', x=x, y=y, ctrl=ctrl, shift=shift, alt=alt)
    yield 0.4


def dismiss():
    win = S["win"]
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=10, y=10)
    yield 0.4
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=400, y=400)
    yield 0.4


KF = ["kf"]


def fl():
    return bpy.data.images[KF[0]]


def names():
    return [l.name for l in fl().bfa_layers.layers]


def selected():
    return [i for i, l in enumerate(fl().bfa_layers.layers) if l.select]


def select(idx, active):
    for i, l in enumerate(fl().bfa_layers.layers):
        l.select = i in idx
    fl().bfa_layers.active_index = active
    undo_push("set-up selection")


def fresh(n=5):
    KF[0] = "kf%d" % (len([i for i in bpy.data.images if i.name.startswith("kf") and not i.name.startswith("kf.")]) + 1)
    f = bpy.data.images.new(KF[0], 96, 96)
    S["space"].image = f
    with ctx():
        bpy.ops.image.bfa_make_layered(image=KF[0])
        for _ in range(n - 1):
            bpy.ops.image.bfa_layer_new(image=KF[0])
    for i, l in enumerate(fl().bfa_layers.layers):
        l.name = "ABCDEFG"[i]
    undo_push("fresh")


depth = vdepth


def gen():
    win, ie, v3 = yield from setup_ui_window()
    sd = S["space"]
    bpy.context.preferences.edit.undo_steps = 200
    for mode in os.environ.get("MODES", "PAINT,VIEW").split(","):
        sd.mode = mode
        sd.ui_mode = 'VIEW' if hasattr(sd, "ui_mode") else None
        fresh()
        yield 0.5
        tag = mode + ": "
        with ctx():
            T.check(tag + "the poll of image.bfa_layer_key is true on a layered image", bpy.ops.image.bfa_layer_key.poll())
        select([2], 2)
        yield 0.3
        yield from press('A')
        T.log(tag + "DIAG modal operators:", [m.bl_idname for m in bpy.context.window.modal_operators], "popups/regions:", [(r.type, r.x, r.y, r.width, r.height) for r in S["area"].regions])
        T.check(tag + "A selects every layer (%s)" % selected(), selected() == [0, 1, 2, 3, 4])
        yield from press('A', alt=True)
        T.check(tag + "Alt+A selects none (%s), the active layer stays" % selected(), selected() == [] and fl().bfa_layers.active_index == 2)
        select([1, 3], 3)
        yield 0.3
        d0 = depth()
        yield from press('D', shift=True)
        T.check(tag + "Shift+D duplicates the selected layers (%s)" % names(), names() == ["A", "B", "B copy", "C", "D", "D copy", "E"])
        T.check(tag + "... in ONE visible undo step", depth() - d0 == 1, "%d" % (depth() - d0))
        undo(); yield 0.4
        T.check(tag + "Ctrl+Z restores the five layers", names() == ["A", "B", "C", "D", "E"], names())
        select([0, 1], 1)
        yield 0.3
        yield from press('G', ctrl=True)
        gl = [l for l in fl().bfa_layers.layers if l.is_group]
        T.check(tag + "Ctrl+G groups the two selected layers (%s)" % names(), len(gl) == 1 and len(names()) == 6)
        undo(); yield 0.4
        select([1, 2], 2)
        yield 0.3
        yield from press('J', ctrl=True)
        T.check(tag + "Ctrl+J merges the two selected layers into the lower one (%s)" % names(), names() == ["A", "B", "D", "E"], names())
        undo(); yield 0.4
        select([3], 3)
        yield 0.3
        yield from press('DEL')
        T.check(tag + "Delete deletes the selected layer (%s)" % names(), names() == ["A", "B", "C", "E"], names())
        undo(); yield 0.4

    # pass-through: a plain image
    sd.mode = 'VIEW'
    plain = bpy.data.images.new("plain", 64, 64)
    sd.image = plain
    yield 0.4
    with ctx():
        T.check("plain image: the poll of image.bfa_layer_key is false", not bpy.ops.image.bfa_layer_key.poll())
    n_img = len(bpy.data.images)
    for k, kw in (('DEL', {}), ('G', {"ctrl": True}), ('J', {"ctrl": True}), ('D', {"shift": True}), ('A', {})):
        yield from press(k, **kw)
    T.check("plain image: the keys did nothing to the data", len(bpy.data.images) == n_img and "bfa_paint" not in plain)
    # UV and Mask mode with the layered image shown
    sd.image = fl()
    for mname, setter in (("UV", lambda: setattr(sd, "mode", "UV")), ("Mask", lambda: (setattr(sd, "mode", "VIEW"), setattr(sd, "ui_mode", "MASK")))):
        setter()
        yield 0.4
        with ctx():
            T.check("%s mode: the poll of image.bfa_layer_key is false" % mname, not bpy.ops.image.bfa_layer_key.poll())
        before = (names(), selected())
        for k, kw in (('DEL', {}), ('G', {"ctrl": True}), ('J', {"ctrl": True}), ('D', {"shift": True}), ('A', {}), ('A', {"alt": True})):
            yield from press(k, **kw)
        T.check("%s mode: the keys did not touch the layers (%s)" % (mname, names()), (names(), selected()) == before)
    sd.mode = 'VIEW'
    sd.ui_mode = 'VIEW'
    fresh()
    yield 0.4
    # positive control first, so that "nothing deleted" below cannot be a swallowed key: the same selection unlocked deletes
    select([1, 2], 2)
    yield 0.3
    yield from press('DEL')
    T.check("VIEW: control: Delete on {B, C} unlocked deletes both (%s)" % names(), names() == ["A", "D", "E"], names())
    undo(); yield 0.4
    # a locked layer in the selection: the operator refuses, nothing changes
    fl().bfa_layers.layers[1].locked = True
    undo_push("lock B")
    select([1, 2], 2)
    yield 0.3
    yield from press('DEL')
    T.check("VIEW: " + "Delete with a locked layer in the selection: refused, nothing deleted (%s)" % names(), names() == ["A", "B", "C", "D", "E"])
    fl().bfa_layers.layers[1].locked = False
    # last on purpose: the refusal is an error report, its popup swallows later keys (a harness matter, the same in plain Blender)



run_gen(T, gen)
