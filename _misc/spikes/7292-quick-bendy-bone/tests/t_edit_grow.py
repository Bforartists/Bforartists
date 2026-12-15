"""Round 2 rewrite. Sidebar rows (the active bendy bone's own Segments / Ease In / Ease Out) and Copy to Selected (armature.bfa_quick_bendy_edit) on
all selected bendy bones, in Edit and Pose Mode, with one undo step; Grow Unit from a plain bone and from a control (Edit and Pose Mode),
handle types in a bent pose. Operator calls pass undo=True as the interface does. Run: run_bfa.sh - tests/t_edit_grow.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
qb = load_addon(); qb.register()
res = {}
BASE = dict(units='ALL', unit_count=3, segments_mode='AUTO', segments=8, segment_length=0.0, ease_in=1.0, ease_out=1.0, handle_type='TANGENT',
            controls=True, control_length=0.15, stretch=True, keep_volume=False, keep_weights=True, action='CONVERT', grow_from='TAIL', grow_length=0.0, fit_curve=True)

# ---- sidebar rows and Copy to Selected (round 2: the rows are the ACTIVE bone's own properties, Copy to Selected is armature.bfa_quick_bendy_edit)
# What the UI does: a row writes bone.bbone_segments / bbone_easein / bbone_easeout of the active bone only (one undo step, like any bone property);
# "Copy to Selected" runs the edit operator with the active bone's three values. The operator pushes an undo step (undo=True).
def bone_of(arm, name):
    return arm.data.edit_bones[name] if arm.mode == 'EDIT' else arm.data.bones[name]


def vals(arm, names):
    to_mode(arm, 'OBJECT')
    return {n: (arm.data.bones[n].bbone_segments, round(arm.data.bones[n].bbone_easein, 4), round(arm.data.bones[n].bbone_easeout, 4)) for n in names}


bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "s12.blend"))
arm = bpy.data.objects["Rig"]
bpy.ops.ed.undo_push(message="init")
convert(arm, **{**BASE, 'units': 'PER_BONE'})
bendy = sorted([b.name for b in arm.data.bones if b.use_deform], key=lambda n: arm.data.bones[n].head_local.z)
sel3 = bendy[:3]
start = vals(arm, bendy)
res["sidebar rows: start values (segments, ease in, ease out)"] = start[bendy[0]]
for mode in ('EDIT', 'POSE'):
    to_mode(arm, mode)
    if mode == 'EDIT':
        select_edit(arm, set(sel3), active=sel3[0])
    else:
        for pb in arm.pose.bones:
            pb.select = pb.name in sel3
        arm.data.bones.active = arm.data.bones[sel3[0]]
    bpy.ops.ed.undo_push(message="select")
    act = sel3[0]
    # row 1: only Ease In of the active bone moves. Round 1 wrote the slider's stale Segments into every selected bone here.
    seg0 = bone_of(arm, act).bbone_segments
    bone_of(arm, act).bbone_easein = 0.4
    after_row = vals(arm, bendy); to_mode(arm, mode)
    only_active_ease = all(after_row[n][1] == (0.4 if n == act else start[n][1]) for n in bendy)
    segments_untouched = all(after_row[n][0] == start[n][0] for n in bendy)
    # row 2 and 3 on the active bone, then Copy to Selected with the active bone's values (what the button passes)
    seg = 14 if mode == 'EDIT' else 6
    bone_of(arm, act).bbone_segments = seg
    bone_of(arm, act).bbone_easeout = 1.7
    a = bone_of(arm, act)
    seg_v, ein_v, eout_v = a.bbone_segments, a.bbone_easein, a.bbone_easeout
    only_active = vals(arm, bendy); to_mode(arm, mode)
    r = bpy.ops.armature.bfa_quick_bendy_edit('EXEC_DEFAULT', True, segments=seg_v, ease_in=ein_v, ease_out=eout_v)
    arm = bpy.data.objects["Rig"]
    copied = vals(arm, bendy)
    changed = sorted(n for n in bendy if copied[n] == (seg, 0.4, 1.7))
    # one undo step takes the copy back (the active bone keeps its own row values: those were separate steps in the UI, not pushed here)
    ru = bpy.ops.ed.undo()
    arm = bpy.data.objects["Rig"]
    after_undo = vals(arm, bendy)
    res["sidebar rows + Copy to Selected, " + mode] = dict(
        selected=sel3, only_active_bone_changed_by_rows=sorted(n for n in bendy if only_active[n] != start[n]) == [act], ease_row_left_segments_alone=segments_untouched,
        ease_row_changed_only_active=only_active_ease, copy_result=str(r), copied_to=changed, copy_only_selected=(changed == sorted(sel3)),
        undo_result=str(ru), others_back_after_undo=all(after_undo[n] == only_active[n] for n in bendy if n != act and n not in sel3[1:]) and all(after_undo[n] == only_active[n] for n in sel3[1:]),
        copied_bones_back_after_undo=all(after_undo[n] == only_active[n] for n in sel3[1:]))
    print("sidebar", mode, res["sidebar rows + Copy to Selected, " + mode])
    arm = bpy.data.objects["Rig"]
r = None
to_mode(arm, 'EDIT'); select_edit(arm, set(bendy[3:5]), active=bendy[3])
r = bpy.ops.armature.bfa_quick_bendy_edit('EXEC_DEFAULT', True, segments=3, ease_in=0.2, ease_out=0.3)
to_mode(arm, 'OBJECT')
res["edit operator in Edit Mode"] = dict(result=str(r), segs=[arm.data.bones[n].bbone_segments for n in bendy[3:6]])
print(res["edit operator in Edit Mode"])

# ---- grow
def grow_state(arm):
    to_mode(arm, 'OBJECT')
    return {b.name: dict(parent=b.parent.name if b.parent else None, connect=b.use_connect, head=tuple(round(x, 4) for x in b.head_local), tail=tuple(round(x, 4) for x in b.tail_local),
                         seg=b.bbone_segments, handle=(b.bbone_custom_handle_start.name if b.bbone_custom_handle_start else None, b.bbone_custom_handle_end.name if b.bbone_custom_handle_end else None))
            for b in arm.data.bones}

for start in ('EDIT', 'POSE'):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "straight6.blend"))
    arm = bpy.data.objects["Rig"]
    old = grow_state(arm)
    # unit 1: from the tail of the last plain bone
    to_mode(arm, start)
    if start == 'EDIT':
        select_edit(arm, {"Tail.006"}, active="Tail.006")
    else:
        for pb in arm.pose.bones:
            pb.select = pb.name == "Tail.006"
        arm.data.bones.active = arm.data.bones["Tail.006"]
    r1 = bpy.ops.armature.bfa_quick_bendy_bone('EXEC_DEFAULT', True, **{**BASE, 'action': 'GROW'})
    s1 = grow_state(arm)
    new1 = sorted(set(s1) - set(old))
    # unit 2 and 3: active = the new tail control (selected by the operator): action Automatic must grow, not convert
    steps = []
    for k in range(2):
        to_mode(arm, start)
        r = bpy.ops.armature.bfa_quick_bendy_bone('EXEC_DEFAULT', True, **{**BASE, 'action': 'AUTO'})
        steps.append(str(r))
    s3 = grow_state(arm)
    new3 = sorted(set(s3) - set(old))
    ctrls = sorted(n for n in new3 if 'ctrl' in n); bends = sorted(n for n in new3 if 'bendy' in n)
    chk = dict(result=[str(r1)] + steps, new_after_1=new1, new_after_3=new3, n_ctrls=len(ctrls), n_bendy=len(bends),
               first_ctrl_parent=s1[ctrls[0]]['parent'], first_ctrl_connected=s1[ctrls[0]]['connect'],
               first_ctrl_head=s1[ctrls[0]]['head'], parent_tail=old["Tail.006"]['tail'],
               bendy_chain=[(b, s3[b]['head'], s3[b]['tail'], s3[b]['parent'], s3[b]['handle']) for b in bends],
               ctrl_parents=[(c, s3[c]['parent']) for c in ctrls])
    res["grow, start in " + start] = chk
    print("grow", start, chk)
    to_mode(arm, 'POSE')
    cons = [(pb.name, [(c.name, c.subtarget) for c in pb.constraints]) for pb in arm.pose.bones if pb.constraints]
    res["grow, start in " + start]["constraints"] = cons
save_json("t_edit_grow.json", res)

# ---- handle types in a bent pose (3 units on the 6-bone tail, same bend as T2)
out = {}
for ht in ('TANGENT', 'ABSOLUTE', 'AUTOMATIC'):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "straight6.blend"))
    arm = bpy.data.objects["Rig"]; tube = bpy.data.objects["Tube"]
    names = [b.name for b in arm.data.bones]
    pos, jrot = bend_plain(arm, names, math.radians(60))
    Vp = eval_verts(tube); reset_pose(arm)
    convert(arm, **{**BASE, 'units': 'COUNT', 'unit_count': 3, 'handle_type': ht})
    cs = sorted([b for b in arm.data.bones if not b.use_deform], key=lambda b: b.head_local.z)
    pose_controls(arm, [c.name for c in cs], [0, 2, 4, 6], pos, jrot)
    Vb = eval_verts(tube)
    ab = ring_angles(Vb, 60, 8); ap = ring_angles(Vp, 60, 8)
    dev = np.linalg.norm(ring_centres(Vp, 60, 8) - ring_centres(Vb, 60, 8), axis=1)
    out[ht] = dict(max_section_angle_deg=float(ab.max()), plain_max_deg=float(ap.max()), centre_dev_mean_m=float(dev.mean()), centre_dev_max_m=float(dev.max()))
    print("handle", ht, out[ht])
res["handle types, 3 units, 60 degree bend"] = out
save_json("t_edit_grow.json", res)

# ---- verdict (the file exits non-zero when a check fails, so run_all.sh shows it)
bad = []
for mode in ('EDIT', 'POSE'):
    r = res["sidebar rows + Copy to Selected, " + mode]
    for k in ('only_active_bone_changed_by_rows', 'ease_row_left_segments_alone', 'ease_row_changed_only_active', 'copy_only_selected', 'copied_bones_back_after_undo'):
        if not r[k]:
            bad.append((mode, k))
if res["edit operator in Edit Mode"]["segs"] != [3, 3, 3]:
    bad.append("edit operator")
for start in ('EDIT', 'POSE'):
    g = res["grow, start in " + start]
    if not (g["n_ctrls"] == 4 and g["n_bendy"] == 3 and g["first_ctrl_connected"] is False and g["first_ctrl_parent"] == "Tail.006"):
        bad.append(("grow", start))
res["all_ok"] = not bad
save_json("t_edit_grow.json", res)
print("ALL OK" if not bad else "FAILED %s" % bad)
if bad:
    sys.exit(1)
