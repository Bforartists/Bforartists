import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mxlib import *
mode, out = sys.argv[sys.argv.index("--")+1:][:2]
CFG = json.load(open("<work>/engines/mixamo/configs/mixamo__biped_light.json"))
if mode == "on": enable_addon()
rig = get_rig(); activate(rig); DEF = deform_names(rig)
bpy.ops.object.mode_set(mode='POSE')
zero_pose(rig)
for s in CFG["variants"][0]["controls"]: apply_control(rig, s, 1.0)
bpy.context.view_layer.update()
def rec(): 
    bpy.context.view_layer.update(); return {1: {n: [list(r) for r in (rig.matrix_world @ rig.pose.bones[n].matrix)] for n in DEF}}
A = rec()
res = {}
for step in (0.0, 0.0):  # warm the handler state
    for n in SWITCH_BONES: rig.pose.bones[n]["ik_fk_switch"] = step
    rec()
for k, v in enumerate((0.3, 1.0)):
    for n in SWITCH_BONES: rig.pose.bones[n]["ik_fk_switch"] = v
    rig.update_tag(); B = rec(); B = rec()
    res["switch_to_%.1f" % v] = diff(A, B)
res["fk_controls_after_switch_to_1_nonzero"] = {n: [round(x, 3) for x in rig.pose.bones[n].rotation_euler] for n in ("Ctrl_UpLeg_FK_Left", "Ctrl_Leg_FK_Left", "Ctrl_Arm_FK_Left") if any(abs(x) > 1e-4 for x in rig.pose.bones[n].rotation_euler)}
json.dump({"mode": mode, "res": res}, open(out, "w"), indent=1); print("DONE", res)
