# SPDX-License-Identifier: GPL-2.0-or-later
"""The join round's data path, headless: waiting assets saved / loaded / undone, a failed Build and Remove leave the scene as it was (and Ctrl+Z after them does not crash),
Remove of the last asset leaves nothing.  run_bfa.sh - tests/t_join.py [section ...]"""
import sys, os, json
HERE_ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE_)
exec(open(os.path.join(HERE_, "t_tool.py")).read().split("@section")[0])
from bfa_rigging import keep, restore


def shot():
    """everything the kit can touch, by name"""
    if bpy.context.edit_object is not None:
        bpy.context.edit_object.update_from_editmode()
    out = dict(objects=sorted(o.name for o in bpy.data.objects), armatures=sorted(a.name for a in bpy.data.armatures), meshes=sorted(m.name for m in bpy.data.meshes))
    for o in bpy.data.objects:
        d = dict(parent=o.parent.name if o.parent else None, ptype=o.parent_type, pbone=o.parent_bone, mods=[m.name for m in o.modifiers],
                 world=[round(x, 4) for r in o.matrix_world for x in r], props=sorted(k for k in o.keys() if k not in (keep.KEY, "bfa_rig_resume_edit")))
        if o.type == 'MESH':
            d["groups"] = sorted(g.name for g in o.vertex_groups)
            names = [g.name for g in o.vertex_groups]
            d["weights"] = sorted((v.index, names[g.group], round(g.weight, 3)) for v in o.data.vertices for g in v.groups)
        if o.type == 'ARMATURE':
            a = o.data
            d["bones"] = sorted(a.bones.keys())
            d["colls"] = sorted(c.name for c in a.collections_all)
            d["data_props"] = sorted(a.keys())
            d["drivers"] = len(a.animation_data.drivers) if a.animation_data else 0
            d["odrivers"] = len(o.animation_data.drivers) if o.animation_data else 0
        out[o.name] = d
    return out


def diff(a, b):
    out = []
    for k in sorted(set(a) | set(b)):
        x, y = a.get(k), b.get(k)
        if x != y:
            if isinstance(x, dict) and isinstance(y, dict):
                out += ["%s.%s %s -> %s" % (k, kk, str(x.get(kk))[:80], str(y.get(kk))[:80]) for kk in set(x) | set(y) if x.get(kk) != y.get(kk)]
            else:
                out.append("%s %s -> %s" % (k, str(x)[:80], str(y)[:80]))
    return out


def step(redo=False):
    with bpy.context.temp_override(window=bpy.context.window_manager.windows[0]):
        op = bpy.ops.ed.redo if redo else bpy.ops.ed.undo
        if op.poll():
            op()
    tool._resume(); tool.sync(force=True)


def waiting():
    return sorted((p["label"], tuple(sorted((n, tuple(round(c, 4) for c in v)) for n, v in p["pos"].items())), tuple(sorted(p["moved"]))) for p in A.pending())


def start(case="flat_image", limbs=("spine", "arm.L", "leg.L")):
    FLAT_CASE[0] = case != "body3d"
    T = open_case("simple", case)
    rig = new_armature()
    tool.activate(bpy.context); tool.sync(force=True)
    for l in limbs:
        add(T, l)
    return T


def ready():
    """answer the open questions of the flat limbs, so that Build is offered"""
    from bfa_rigging import flat_ui
    A.ADJ["replace_parents"] = True


def move_one():
    p = A.pending_new()[-1]
    n = p["joint_names"][1]
    A.push_history()
    A.move_anchor(p["uid"], n, p["pos"][n] + Vector((0.013, 0.0, 0.021)))
    return p["label"], n


@section
def save_load():
    start()
    move_one()
    tool.sync()
    was = waiting()
    rig = bpy.context.edit_object
    check("record written", keep.KEY in rig, size=len(rig.get(keep.KEY, "")), dirty=bpy.data.is_dirty)
    path = os.path.join(W, "tmp", "keep.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path)
    check("session gone at load", not A.ADJ)
    tool.sync(force=True)
    if not tool.tool_on(bpy.context):
        tool.activate(bpy.context)
    tool.sync(force=True)
    check("loaded as saved", waiting() == was, n=len(A.pending()), was=len(was), diff=[x for x in waiting() if x not in was][:1])
    r = bpy.ops.bfa_rig.adjust_apply(parents='REPLACE')
    back_to_edit()
    check("loaded assets build", r == {'FINISHED'} and len(A.asset_colls(bpy.context.edit_object)) == len(was), r=str(r), colls=len(A.asset_colls(bpy.context.edit_object)))
    check("record gone after Build", keep.KEY not in bpy.context.edit_object)


@section
def undo_build():
    start()
    move_one()
    tool.sync()
    was = waiting()
    before = shot()
    r = bpy.ops.bfa_rig.adjust_apply(parents='REPLACE')
    check("built", r == {'FINISHED'}, r=str(r))
    built = shot()
    step()
    check("Ctrl+Z: scene as before", not diff(before, shot()), d=diff(before, shot())[:6])
    check("Ctrl+Z: waiting assets and handles back", waiting() == was, n=len(A.pending()))
    step(True)
    check("Ctrl+Shift+Z: built, nothing waits", not diff(built, shot()) and not A.pending(), d=diff(built, shot())[:6], n=len(A.pending()))
    for _ in range(3):
        step()
    check("three more undos, no crash", True)


def failing(after):
    """make the Build raise after `after` assets were built"""
    from bfa_rigging import drop
    real = drop._build_from_state
    count = [0]

    def boom(*a, **k):
        rep = real(*a, **k)
        count[0] += 1
        if count[0] >= after:
            raise KeyError("test failure")
        return rep
    drop._build_from_state = boom
    return lambda: setattr(drop, "_build_from_state", real)


@section
def failed_build():
    for after in (1, 2, 3):
        start()
        move_one()
        tool.sync()
        was = waiting()
        before = shot()
        undo = failing(after)
        try:
            r = bpy.ops.bfa_rig.adjust_apply(parents='REPLACE')
            back_to_edit()
        except RuntimeError as ex:
            r = str(ex)[:120]
        undo()
        tool.sync(force=True)
        check("fail at asset %d: one sentence" % after, "nothing was changed" in str(r), r=str(r))
        check("fail at asset %d: scene as before" % after, not diff(before, shot()), d=diff(before, shot())[:6])
        check("fail at asset %d: still waiting" % after, waiting() == was, n=len(A.pending()))
        for _ in range(3):
            step()
        for _ in range(3):
            step(True)
        check("fail at asset %d: undo and redo, no crash" % after, True, n=len(A.pending()))


@section
def remove_all():
    for case, limbs in (("flat_image", ("spine", "arm.L", "leg.L")), ("flat_mesh", ("arm.L",))):
        start(case, limbs)
        tool.sync()
        rig = bpy.context.edit_object
        before = shot()
        r = bpy.ops.bfa_rig.adjust_apply(parents='REPLACE')
        back_to_edit()
        tool.sync(force=True)
        order = [p["uid"] for p in A.parts() if p["kind"] == "built"]
        while any(p["kind"] == "built" for p in A.parts()):
            A.select([p["uid"] for p in A.parts() if p["kind"] == "built"][-1])
            bpy.ops.bfa_rig.asset_remove()
        after = shot()
        check("%s: remove all leaves nothing" % case, not diff(before, after), d=diff(before, after)[:10], built=len(order))
        for _ in range(4):
            step()
        check("%s: undo over Remove, no crash" % case, True)


dump("t_join.json", CHECKS)
print("RES total", sum(c["ok"] for c in CHECKS), "/", len(CHECKS))
