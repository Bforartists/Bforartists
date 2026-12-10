"""Prepare the Rigify quadruped working copy: FK mode. Sets IK_FK = 1 (FK) on the four limb parent bones (thigh_parent.L/R, front_thigh_parent.L/R), nothing else. Scripts stay disabled.
usage: -- <out blend>"""
import bpy, sys
A = sys.argv[sys.argv.index("--") + 1:]
rig = bpy.data.objects["RIG QUAD Dog"]; log = []
for n in ("thigh_parent.L", "thigh_parent.R", "front_thigh_parent.L", "front_thigh_parent.R"):
    pb = rig.pose.bones[n]; log.append((n, "IK_FK", pb["IK_FK"], "->", 1.0)); pb["IK_FK"] = 1.0
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=A[0], check_existing=False)
print("PREP", log)
