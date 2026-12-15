"""T5 undo and redo: one undo step restores bones, names, constraints, vertex groups, bone collections and objects exactly
(full dump compared before and after); the redo panel (undo + run again with other options) does not stack duplicates.
Run: run_bfa.sh - tests/t5_undo.py [start_mode]   start_mode = EDIT (default) or POSE for the grow case"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
qb = load_addon(); qb.register()
out = {}


def diff(a, b, path=""):
    d = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a: d.append("added " + path + "/" + str(k))
            elif k not in b: d.append("removed " + path + "/" + str(k))
            else: d += diff(a[k], b[k], path + "/" + str(k))
    elif a != b:
        d.append("changed " + path)
    return d


def setup(fix="s12"):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, fix + ".blend"))
    arm = bpy.data.objects["Rig"]; tube = bpy.data.objects["Tube"]
    bpy.ops.ed.undo_push(message="init")      # background mode starts without an undo system
    return arm, tube


def push_mode(arm, mode):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set('EXEC_DEFAULT', True, mode=mode)


def run(label, fn):
    arm, tube = setup()
    before = dump_state(arm, [tube])
    push_mode(arm, 'EDIT')
    select_edit(arm, {b.name for b in arm.data.edit_bones})
    bpy.ops.ed.undo_push(message="select")     # a selection is an undo step in the UI too
    n_steps_before = len(bpy.context.window_manager.operators)
    fn(arm)
    after = dump_state(arm, [tube])
    changed = diff(before, after)
    # now undo ONE step. Edit mode: back in edit mode first, as a user would be
    mode_after = arm.mode
    r = bpy.ops.ed.undo()
    arm = bpy.data.objects["Rig"]; tube = bpy.data.objects["Tube"]      # undo reloads the data: old references are dead
    undone = dump_state(arm, [tube])
    d = diff(before, undone)
    res = dict(label=label, mode_after_op=mode_after, undo_result=str(r), changed_by_op=len(changed), differences_after_undo=d[:12], n_differences=len(d))
    out[label] = res
    print(label, {k: v for k, v in res.items() if k != 'label'})
    return arm, tube, before


BASE = dict(units='ALL', unit_count=3, segments_mode='AUTO', segments=8, segment_length=0.0, ease_in=1.0, ease_out=1.0, handle_type='TANGENT',
            controls=True, control_length=0.15, stretch=True, keep_volume=False, keep_weights=True, action='CONVERT')   # operators remember their last settings: set all


def op_convert(arm, **kw):
    kw = {**BASE, **kw}
    r = bpy.ops.armature.bfa_quick_bendy_bone('EXEC_DEFAULT', True, **kw)
    assert 'FINISHED' in r, r

run("convert, one unit", lambda a: op_convert(a, units='ALL'))
run("convert, 4 units, per bone off", lambda a: op_convert(a, units='COUNT', unit_count=4))
run("convert, per bone, keep_weights off", lambda a: op_convert(a, units='PER_BONE', keep_weights=False))

# ---- redo panel: undo + run again with other options, three times: the result must equal a single clean run
arm, tube = setup()
push_mode(arm, 'EDIT'); select_edit(arm, {b.name for b in arm.data.edit_bones}); bpy.ops.ed.undo_push(message="select")
op_convert(arm, units='ALL')
for opts in (dict(units='COUNT', unit_count=3), dict(units='COUNT', unit_count=2, segments_mode='FIXED', segments=6), dict(units='PER_BONE')):
    bpy.ops.ed.undo()
    arm2 = bpy.data.objects["Rig"]
    if arm2.mode != 'EDIT':
        push_mode(arm2, 'EDIT')
    # after the undo the user is back in Edit Mode with the old chain still selected
    op_convert(arm2, **opts)
arm = bpy.data.objects["Rig"]; tube = bpy.data.objects["Tube"]
final = dump_state(arm, [tube])
names_redo = sorted(final["bones"])
# a clean single run with the last options
arm, tube = setup()
push_mode(arm, 'EDIT'); select_edit(arm, {b.name for b in arm.data.edit_bones}); bpy.ops.ed.undo_push(message="select")
op_convert(arm, units='PER_BONE')
clean = dump_state(arm, [tube])
dd = diff(clean, final)
out["redo panel x3"] = dict(bones_redo=len(final["bones"]), bones_clean=len(clean["bones"]), differences=dd[:10], n_differences=len(dd),
                            objects=final["objects"], collections=sorted(final["colls"]))
print("redo x3", out["redo panel x3"])

# ---- grow (Edit and Pose Mode) and remove: one undo step each
def scenario(label, prep, op, start_mode):
    arm, tube = setup()
    prep(arm)
    arm = bpy.data.objects["Rig"]; tube = bpy.data.objects["Tube"]
    before = dump_state(arm, [tube])
    push_mode(arm, start_mode)
    if start_mode == 'EDIT':
        eb = arm.data.edit_bones
        select_edit(arm, {"Snake.012"}, active="Snake.012")
    else:
        for pb in arm.pose.bones:
            pb.select = (pb.name == "Snake.012")
        arm.data.bones.active = arm.data.bones["Snake.012"]
    bpy.ops.ed.undo_push(message="select")
    op(arm)
    after = dump_state(arm, [tube])
    r = bpy.ops.ed.undo()
    arm = bpy.data.objects["Rig"]; tube = bpy.data.objects["Tube"]
    undone = dump_state(arm, [tube])
    d = diff(before, undone)
    res = dict(label=label, changed_by_op=len(diff(before, after)), n_differences=len(d), differences_after_undo=d[:10], new_bones=sorted(set(after["bones"]) - set(before["bones"]))[:6])
    out[label] = res
    print(label, res)

def grow_op(arm):
    r = bpy.ops.armature.bfa_quick_bendy_bone('EXEC_DEFAULT', True, **{**BASE, 'action': 'GROW'})
    assert 'FINISHED' in r, r

scenario("grow in Edit Mode from a plain bone", lambda a: None, grow_op, 'EDIT')
scenario("grow in Pose Mode from a plain bone", lambda a: None, grow_op, 'POSE')

def prep_conv(arm):
    push_mode(arm, 'EDIT'); select_edit(arm, {b.name for b in arm.data.edit_bones}); bpy.ops.ed.undo_push(message="select")
    op_convert(arm, units='COUNT', unit_count=3)
    # the new bones are now selected and the add-on leaves Edit Mode as it started: Edit Mode
    bpy.ops.ed.undo_push(message="converted")

def remove_op(arm):
    # leave Edit Mode state as the operator expects: select the first bendy bone only
    arm = bpy.data.objects["Rig"]
    eb = arm.data.edit_bones
    nm = sorted(b.name for b in eb if b.bbone_segments > 1)[0]
    select_edit(arm, {nm}, active=nm)
    r = bpy.ops.armature.bfa_quick_bendy_remove('EXEC_DEFAULT', True)
    assert 'FINISHED' in r, r

def scenario_remove():
    arm, tube = setup()
    prep_conv(arm)
    arm = bpy.data.objects["Rig"]; tube = bpy.data.objects["Tube"]
    push_mode(arm, 'EDIT')
    nm = sorted(b.name for b in arm.data.edit_bones if b.bbone_segments > 1)[0]
    select_edit(arm, {nm}, active=nm)
    bpy.ops.ed.undo_push(message="select")
    before = dump_state(arm, [tube])
    push_mode(arm, 'EDIT'); select_edit(arm, {nm}, active=nm)
    r = bpy.ops.armature.bfa_quick_bendy_remove('EXEC_DEFAULT', True)
    assert 'FINISHED' in r, r
    after = dump_state(arm, [tube])
    r = bpy.ops.ed.undo()
    arm = bpy.data.objects["Rig"]; tube = bpy.data.objects["Tube"]
    undone = dump_state(arm, [tube])
    d = diff(before, undone)
    res = dict(label="remove one unit", changed_by_op=len(diff(before, after)), n_differences=len(d), differences_after_undo=d[:10])
    out["remove one unit"] = res
    print("remove one unit", res)
scenario_remove()
save_json("t5_undo.json", out)
