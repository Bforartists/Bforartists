"""Fix round 8, items 2 + 17 (from the reviewer's s4): undo of transforms of SEVERAL layers in modes (WALK=OBJECT|EDIT|SCULPT) and with Global Undo off (GOFF=1, asserted):
top level exec, undo=False, nested twice in a Python operator with UNDO, a Python operator WITHOUT undo flag, Auto Apply,
colour step and a selection operator in between. After every action: the active step is not a `skip` step, the step count is
what is expected, undo walks back to the exact recorded state, redo forward."""
# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv8 import *

WALK = os.environ.get("WALK", "OBJECT")
GOFF = os.environ.get("GOFF") == "1"
T = Test("multi_undo_walk_%s%s" % (WALK, "_goff" if GOFF else ""))


INNER = []


class R8_OT_nested(bpy.types.Operator):
    bl_idname = "r8.nested"
    bl_label = "R8 Nested"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        bpy.ops.transform.translate(value=(0.05, 0.0, 0.0), orient_type='GLOBAL')
        INNER.append(snap())      # the real state between the two layer transforms (item 17)
        bpy.ops.transform.rotate(value=0.3, orient_axis='Z')
        return {'FINISHED'}


class R8_OT_noundo(bpy.types.Operator):
    bl_idname = "r8.noundo"
    bl_label = "R8 No Undo"
    bl_options = {'REGISTER'}

    def execute(self, context):
        bpy.ops.transform.resize(value=(1.3, 1.3, 1.3))
        return {'FINISHED'}


bpy.utils.register_class(R8_OT_nested)
bpy.utils.register_class(R8_OT_noundo)


def snap():
    out = []
    for i, l in enumerate(LS()):
        out.append((l.name, round(l.offset[0], 3), round(l.offset[1], 3), round(l.scale[0], 4), round(l.scale[1], 4),
                    round(l.rotation, 4), l.image.name if l.image else None, tuple(l.image.size) if l.image else None,
                    hsh(l.image)))
    return (fl().bfa_layers.active_index, tuple(out), tuple(sorted(colstate().items())))


def active_ok():
    dl = dump_lines()
    act = [l for l in dl if " active=1 " in l]
    return bool(act) and " skip=0 " in act[0], act[0] if act else "none"


def gen():
    setup_editor('VIEW')
    yield 0.5
    T.check("Global Undo as asked", bpy.context.preferences.edit.use_global_undo == (not GOFF), bpy.context.preferences.edit.use_global_undo)
    fresh(4)
    setl(1, offset_x=4.0, rotation=0.2)
    setl(2, offset_x=-3.0, rotation=-0.4, scale=0.8)
    setl(3, offset_y=5.0)
    sel([1, 2, 3], active=3)
    # a mesh object for the modes
    import bmesh
    me = bpy.data.meshes.new("CubeR8")
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=2.0); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new("CubeR8", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    if WALK != "OBJECT":
        with ctx():
            bpy.ops.object.mode_set(mode=WALK)
        yield 0.5
    T.log("mode", ob.mode)
    undo_push("start"); yield 0.3
    states = [snap()]
    labels = ["start"]

    def act(label, fn):
        INNER.clear()
        r = fn()
        for st in INNER:
            states.append(st)
            labels.append(label + " (between the two transforms)")
        states.append(snap())
        labels.append(label)
        ok, a = active_ok()
        T.check("%s: ran (%s), changed, active step not skip" % (label, r), states[-1] != states[-2] and ok, a)

    act("multi translate exec", lambda: xf(bpy.ops.transform.translate, value=(0.1, 0.05, 0.0), orient_type='GLOBAL'))
    yield 0.3
    act("multi rotate undo=False", lambda: call(lambda: bpy.ops.transform.rotate('EXEC_DEFAULT', False, value=0.4, orient_axis='Z')))
    yield 0.3
    act("nested 2 in UNDO op", lambda: call(bpy.ops.r8.nested))
    yield 0.3
    act("multi resize in op without UNDO", lambda: call(bpy.ops.r8.noundo))
    yield 0.3
    act("colour space", lambda: setattr(fl().bfa_layers, "colorspace", "Non-Color") if True else None)
    yield 0.3
    bpy.context.scene.bfa_layer_auto_apply = True
    act("multi translate Auto Apply", lambda: xf(bpy.ops.transform.translate, value=(-0.05, 0.02, 0.0), orient_type='GLOBAL'))
    bpy.context.scene.bfa_layer_auto_apply = False
    yield 0.3
    sel([1, 3], active=3)
    states[-1] = snap()  # selection is display state, written without a step
    act("duplicate selection", lambda: call(bpy.ops.image.bfa_layer_duplicate, image="flat"))
    yield 0.3
    T.log("visible steps:", names()[-14:])
    # undo walk: every undo lands on the previous recorded state, in order, none skipped, none repeated, and the
    # last one (the "start" undo push) lands on the first state. An operator with UNDO that calls two layer transforms makes
    # one undo step per transform (the intermediate state exists), item 17: the doc said "two steps, same state".
    n = len(states)
    walk = []
    for k in range(n - 1):
        undo(); yield 0.4
        s_ = snap()
        ok, a_ = active_ok()
        walk.append((s_ == states[n - 2 - k], ok))
    T.log("undo walk (state matches the recorded one, active step valid):", walk, "labels", labels)
    T.check("every undo lands exactly on the previous recorded state", all(w[0] for w in walk), walk)
    T.check("active step never a skip step during the walk", all(w[1] for w in walk))
    T.check("the walk reached the start state", walk and walk[-1][0] and snap() == states[0])
    rwalk = []
    for k in range(n - 1):
        redo(); yield 0.4
        ok, a_ = active_ok()
        rwalk.append((snap() == states[k + 1], ok))
    T.check("every redo lands exactly on the next recorded state, the active step is never a skip step", all(w[0] and w[1] for w in rwalk), rwalk)
    T.check("redo all returns to the last state", snap() == states[-1])


run_gen(T, gen)
