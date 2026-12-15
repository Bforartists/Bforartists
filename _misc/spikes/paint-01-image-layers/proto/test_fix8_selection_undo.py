# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Fix round 8, item 3: the selection is consistent with undo, in both Global Undo modes (GOFF=1 = off, asserted) and in Object
and Edit Mode (WALK=OBJECT|EDIT). The selection is set WITHOUT an undo step in between (as a click, Shift+click, A, Alt+A or a
script does), then an operator acts on it; Ctrl+Z must give back the selection the operator acted on and a repeat of the operator
must hit the same layers; redo gives the selection of the state after. NO masking undo marker between the selection and the
operator (the earlier `case()` helpers pushed one, which hid the problem). The active undo step is never a skip step.
env FLOAT=0|1.
Run: bforartists.exe --factory-startup --enable-event-simulate --python test_fix8_selection_undo.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv8 import *

GOFF = os.environ.get("GOFF") == "1"
WALK = os.environ.get("WALK", "OBJECT")
T = Test("fix8_selection_undo_%s%s" % (WALK, "_goff" if GOFF else ""))


def active_ok():
    dl = dump_lines()
    act = [l for l in dl if " active=1 " in l]
    return bool(act) and " skip=0 " in act[0], act[0] if act else "none"


def selv():
    return [bool(l.select) for l in LS()]


def effective():
    """selected or active: what the operators act on"""
    a = fl().bfa_layers.active_index
    return [bool(l.select) or i == a for i, l in enumerate(LS())]


def key(action):
    with ctx():
        return bpy.ops.image.bfa_layer_key(action=action)


def moved(v_before, v_after, idx):
    return [i for i in idx if v_after[i]["ox"] != v_before[i]["ox"]]


def gen():
    setup_editor('VIEW')
    yield 0.5
    T.check("Global Undo as asked", bpy.context.preferences.edit.use_global_undo == (not GOFF), bpy.context.preferences.edit.use_global_undo)
    if WALK == "EDIT":
        import bmesh
        me = bpy.data.meshes.new("CubeSel")
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=2.0); bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new("CubeSel", me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        with ctx():
            bpy.ops.object.mode_set(mode='EDIT')
        yield 0.4

    def scenario(label, set_selection, expect_eff):
        """set_selection(): the way the selection is made (no undo step). Then Move, Ctrl+Z, Move again, undo, redo."""
        fresh(4)
        if WALK == "EDIT":
            with ctx():
                bpy.ops.object.mode_set(mode='EDIT')
        setl(1, offset_x=2.0)                  # a layer step: the last undo step BEFORE the selection
        undo_push("base " + label)
        yield 0.3
        set_selection()
        yield 0.2
        e0 = effective()
        T.check("%s: set-up selection is %s" % (label, expect_eff), e0 == expect_eff, e0)
        idx = [i for i, e in enumerate(e0) if e]
        v0 = [vals(i) for i in range(4)]
        r, m = xf(bpy.ops.transform.translate, value=(0.1, 0.0, 0.0), orient_type='GLOBAL')
        yield 0.4
        v1 = [vals(i) for i in range(4)]
        T.check("%s: the Move changed exactly the selected layers %s" % (label, idx), moved(v0, v1, range(4)) == idx, (r, m, moved(v0, v1, range(4))))
        ok, a = active_ok()
        T.check("%s: active step is not a skip step after the Move" % label, ok, a)
        undo(); yield 0.5
        v2 = [vals(i) for i in range(4)]
        T.check("%s: Ctrl+Z puts the layers back" % label, v2 == v0, (v0, v2))
        e2 = effective()
        T.check("%s: Ctrl+Z gives back the selection the Move acted on" % label, e2 == e0, "%s != %s" % (e2, e0))
        ok, a = active_ok()
        T.check("%s: active step is not a skip step after Ctrl+Z" % label, ok, a)
        xf(bpy.ops.transform.translate, value=(0.1, 0.0, 0.0), orient_type='GLOBAL')
        yield 0.4
        v3 = [vals(i) for i in range(4)]
        T.check("%s: the repeated Move hits the same layers" % label, moved(v2, v3, range(4)) == idx, moved(v2, v3, range(4)))
        undo(); yield 0.4
        redo(); yield 0.4
        T.check("%s: undo + redo keeps the selection" % label, effective() == e0, effective())
        ok, a = active_ok()
        T.check("%s: active step is not a skip step after redo" % label, ok, a)

    def by_script():
        sel([1, 2, 3], active=3)

    def by_select_all():
        sel([0], active=0)
        key('SELECT_ALL')

    def by_deselect_all():
        sel([1, 2], active=2)
        key('DESELECT_ALL')              # Alt+A: only the active layer stays

    def by_toggle():
        sel([0, 2], active=2)

    yield from scenario("script-set selection {B,C,D}", by_script, [False, True, True, True])
    yield from scenario("A (select all)", by_select_all, [True, True, True, True])
    yield from scenario("Alt+A (deselect all keeps the active layer)", by_deselect_all, [False, False, True, False])
    yield from scenario("selection {A,C}", by_toggle, [True, False, True, False])

    # a selection operator that changes the selection, with the set-up before it: Delete of the selection
    fresh(5)
    if WALK == "EDIT":
        with ctx():
            bpy.ops.object.mode_set(mode='EDIT')
    undo_push("base delete")
    yield 0.3
    sel([1, 3], active=3)
    names0 = [l.image.name for l in LS()]       # the image names: a rename by RNA between steps is a display write (not undone, in Edit Mode not even kept)
    e0 = effective()
    r, m = call(bpy.ops.image.bfa_layer_delete, image="flat")
    yield 0.4
    T.check("Delete of {B, D} ran", len(LS()) == 3, (r, m, [l.name for l in LS()]))
    undo(); yield 0.5
    T.check("Delete: Ctrl+Z gives back the layers and the selection", [l.image.name for l in LS()] == names0 and effective() == e0, ([l.image.name for l in LS()], effective()))
    r, m = call(bpy.ops.image.bfa_layer_delete, image="flat")
    yield 0.4
    T.check("Delete repeated after Ctrl+Z deletes the same two layers (indices 1 and 3)", [l.image.name for l in LS()] == [names0[0], names0[2], names0[4]], [l.image.name for l in LS()])
    ok, a = active_ok()
    T.check("active step is not a skip step at the end", ok, a)


run_gen(T, gen)
