"""Round 2, review defect 5 (and the inferred point 8): which bones does Convert take?
  a) Pose Mode, pose selection = Tail.005 + Tail.006 while the EDIT-bone flags select everything: only the two selected bones are converted
     (round 1 converted the edit-bone selection: Tail.001, Tail.005, Tail.006 in the review's run).
  b) Pose Mode, X-Mirror (pose option) on, only the left arm selected: both arms are converted, names keep .L / .R.
  c) Edit Mode: Blender's own rule, a bone with both joints selected counts as selected: documented by a case.
  d) Pose Mode with nothing selected: refused with a message, nothing changed.
All operator calls pass undo=True. Run: run_bfa.sh - tests/t_pose_convert.py     Writes results/t_pose_convert.json"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
qb = load_addon(); qb.register()
out = {}
BASE = dict(units='PER_BONE', unit_count=3, segments_mode='FIXED', segments=8, segment_length=0.0, ease_in=1.0, ease_out=1.0, handle_type='TANGENT',
            controls=True, control_length=0.15, stretch=True, keep_volume=False, keep_weights=True, action='CONVERT', fit_curve=True)


def pose_select(arm, names, active=None):
    to_mode(arm, 'POSE')
    for pb in arm.pose.bones:
        pb.select = pb.name in names
    if active:
        arm.data.bones.active = arm.data.bones[active]


def names_now(arm):
    to_mode(arm, 'OBJECT')
    return sorted(b.name for b in arm.data.bones)


def call(**kw):
    try:
        return str(bpy.ops.armature.bfa_quick_bendy_bone('EXEC_DEFAULT', True, **{**BASE, **kw}))
    except RuntimeError as e:
        return "RuntimeError: " + str(e).strip()[:160]


# ---- a) pose selection decides
bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "straight6.blend"))
arm = bpy.data.objects["Rig"]
to_mode(arm, 'EDIT'); select_edit(arm, {b.name for b in arm.data.edit_bones})        # edit-bone flags: everything
pose_select(arm, {"Tail.005", "Tail.006"}, active="Tail.006")
to_mode(arm, 'EDIT')
flags = {eb.name: eb.select for eb in arm.data.edit_bones}
stale = sorted(eb.name for eb in arm.data.edit_bones if eb.select_head and eb.select_tail and not eb.select)   # joint flags left over: round 1 counted these bones as selected
to_mode(arm, 'POSE')
sel_pose_before = sorted(pb.name for pb in arm.pose.bones if pb.select)
r = call()
after = names_now(arm)
out["a_pose_selection"] = dict(edit_flags_selected_before=sum(flags.values()), stale_joint_flags_on_unselected_bones=stale, pose_selected_before=sel_pose_before, result=r, bones_after=after,
                               plain_bones_left=[n for n in after if n.startswith("Tail.0")], bendy=[n for n in after if "bendy" in n], controls=[n for n in after if "ctrl" in n],
                               ok=(len([n for n in after if "bendy" in n]) == 2 and sorted(n for n in after if n.startswith("Tail.0")) == ["Tail.001", "Tail.002", "Tail.003", "Tail.004"]))
print("a", out["a_pose_selection"])
# the bones that were converted must be the LAST two along the chain: their controls start at Tail.005's old head (z = 2.0 m)
to_mode(arm, 'OBJECT')
zs = sorted(round(b.head_local.z, 3) for b in arm.data.bones if "bendy" in b.name)
out["a_pose_selection"]["bendy_heads_z"] = zs
out["a_pose_selection"]["ok"] = out["a_pose_selection"]["ok"] and zs == [2.0, 2.5]

# ---- b) X-mirror in Pose Mode
bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "arms.blend"))
arm = bpy.data.objects["Rig"]
arm.data.use_mirror_x = False; arm.pose.use_mirror_x = True
pose_select(arm, {"upper_arm.L", "forearm.L", "hand.L"}, active="upper_arm.L")
r = call()
after = names_now(arm)
out["b_pose_mirror"] = dict(result=r, bendy=[n for n in after if "bendy" in n], plain_left=[n for n in after if n in ("upper_arm.L", "upper_arm.R", "forearm.L", "forearm.R", "hand.L", "hand.R")])
out["b_pose_mirror"]["ok"] = (sorted(out["b_pose_mirror"]["bendy"]) == sorted(["upper_arm.bendy.L", "forearm.bendy.L", "hand.bendy.L", "upper_arm.bendy.R", "forearm.bendy.R", "hand.bendy.R"]) and not out["b_pose_mirror"]["plain_left"])
print("b", out["b_pose_mirror"])

# ---- b2) the same without the mirror option: only the left arm
bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "arms.blend"))
arm = bpy.data.objects["Rig"]
arm.data.use_mirror_x = False; arm.pose.use_mirror_x = False
pose_select(arm, {"upper_arm.L", "forearm.L", "hand.L"}, active="upper_arm.L")
r = call()
after = names_now(arm)
out["b2_pose_no_mirror"] = dict(result=r, bendy=[n for n in after if "bendy" in n], right_arm_untouched=all(n in after for n in ("upper_arm.R", "forearm.R", "hand.R")))
out["b2_pose_no_mirror"]["ok"] = len(out["b2_pose_no_mirror"]["bendy"]) == 3 and out["b2_pose_no_mirror"]["right_arm_untouched"]
print("b2", out["b2_pose_no_mirror"])

# ---- c) Edit Mode: both joints of an unselected bone selected -> Blender's rule says it is selected
bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "straight6.blend"))
arm = bpy.data.objects["Rig"]
to_mode(arm, 'EDIT')
for eb in arm.data.edit_bones:
    eb.select = eb.select_head = eb.select_tail = False
ebs = arm.data.edit_bones
ebs["Tail.002"].select_head = ebs["Tail.002"].select_tail = True        # joints only, the bone's own flag stays off
ebs["Tail.003"].select = ebs["Tail.003"].select_head = ebs["Tail.003"].select_tail = True
ebs["Tail.004"].select = ebs["Tail.004"].select_head = ebs["Tail.004"].select_tail = True
r = call()
after = names_now(arm)
out["c_edit_two_joints"] = dict(result=r, plain_left=[n for n in after if n.startswith("Tail.0")], bendy=[n for n in after if "bendy" in n],
                                note="Tail.002 has both joints selected but not the bone flag: it is converted too (Blender's own selection rule), Tail.001 stays")
out["c_edit_two_joints"]["ok"] = len(out["c_edit_two_joints"]["bendy"]) == 3 and "Tail.001" in after
print("c", out["c_edit_two_joints"])

# ---- d) nothing selected in Pose Mode
bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, "straight6.blend"))
arm = bpy.data.objects["Rig"]
before = names_now(arm)
pose_select(arm, set())
r = call()
out["d_pose_nothing_selected"] = dict(result=r, unchanged=names_now(arm) == before)
out["d_pose_nothing_selected"]["ok"] = out["d_pose_nothing_selected"]["unchanged"] and ("CANCELLED" in r or "RuntimeError" in r)
print("d", out["d_pose_nothing_selected"])
out["all_ok"] = all(v.get("ok") for v in out.values() if isinstance(v, dict))
print("ALL OK", out["all_ok"])
save_json("t_pose_convert.json", out)
