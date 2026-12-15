"""Review 2: TRY_ME step 9 as written, headless (the operator called as the menu entries call it, with undo pushes).
  a) arms: Edit Mode, left arm selected, Armature menu entry (Action not set): both arms convert?
  b) then, as the step goes on: Pose Mode, X-Mirror on, the left arm selected, Pose menu entry (Action Convert)
  c) the same Pose Mode convert after Ctrl+Z back to the plain arms
Run with QB_DIR=...  Writes results/r2_tryme9_<tag>.json"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from r2common import *
qb = load_addon()
out = {}
arm = open_fix("arms")
L = ["upper_arm.L", "forearm.L", "hand.L"]
select_edit(arm, set(L), "upper_arm.L"); push("left arm")
ra = op()
to_mode(arm, 'OBJECT')
out["a_edit_left_arm"] = dict(result=ra, bones=sorted(b.name for b in arm.data.bones), mirror_edit=arm.data.use_mirror_x)
print("a", out["a_edit_left_arm"])
to_mode(arm, 'POSE')
arm.pose.use_mirror_x = True
left_now = [b.name for b in arm.data.bones if b.name.endswith(".L")]
select_pose(arm, set(left_now), left_now[0]); push("pose left")
rb = op(action='CONVERT')
to_mode(arm, 'OBJECT')
out["b_pose_convert_on_converted_arm"] = dict(result=rb, bones_after=len(arm.data.bones))
print("b", out["b_pose_convert_on_converted_arm"])
# c) back to the plain arms
for _ in range(2):
    bpy.ops.ed.undo()
arm = bpy.data.objects["Rig"]
to_mode(arm, 'POSE')
arm.pose.use_mirror_x = True
names_now = sorted(b.name for b in arm.data.bones)
select_pose(arm, set(L), L[0]); push("pose left plain")
rc = op(action='CONVERT')
to_mode(arm, 'OBJECT')
out["c_pose_convert_plain"] = dict(names_before=names_now, result=rc, bones=sorted(b.name for b in arm.data.bones))
print("c", out["c_pose_convert_plain"])
save("r2_tryme9", out)
