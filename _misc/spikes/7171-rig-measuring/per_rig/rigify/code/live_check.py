"""Live check on the Rigify human (read-only: opened, posed in memory, never saved). For a list of controls: rotate 0.3 rad about each local axis, report angle ratio of tracked bones (DEF-/ORG- spine, limbs).
Also IK/FK flip: move hand_ik / hand_fk and see which one moves the DEF hand, in both switch states."""
import bpy, json, math, numpy as np
from mathutils import Quaternion, Vector, Matrix
bpy.ops.wm.open_mainfile(filepath="D:/bfa_spikes_work/7171-measure/rigs/rigify_human.blend", load_ui=False, use_scripts=False)
rig = bpy.data.objects["rig"]; pb = rig.pose.bones; vl = bpy.context.view_layer
def ev():
    vl.update(); e = rig.evaluated_get(bpy.context.evaluated_depsgraph_get()); return {p.name: np.array(p.matrix) for p in e.pose.bones}
def ang(R1, R0):
    A = R1[:3,:3] @ R0[:3,:3].T; c = (np.trace(A)-1)/2; return math.acos(max(-1,min(1,c)))
def rotate(name, axis, a):
    p = pb[name]; q = Quaternion(Vector([1.0 if i==axis else 0.0 for i in range(3)]), a)
    if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = p.rotation_quaternion @ q
    else:
        e0 = p.rotation_euler; R = e0.to_matrix() @ Matrix.Rotation(a, 3, 'XYZ'[axis]); p.rotation_euler = R.to_euler(e0.order, e0)
def reset(name):
    p = pb[name]; p.rotation_quaternion = (1,0,0,0); p.rotation_euler = (0,0,0); p.location = (0,0,0)
out = {}
BONES = ["ORG-spine","ORG-spine.001","ORG-spine.002","ORG-spine.003","ORG-spine.004","ORG-spine.006","DEF-spine","DEF-spine.001","DEF-spine.002","DEF-spine.003","DEF-spine.004","DEF-spine.006","DEF-shoulder.L","DEF-upper_arm.L","DEF-thigh.L","DEF-thigh.R","DEF-hand.L","DEF-foot.L"]
defs = [p.name for p in pb if p.bone.use_deform]
def run(ctrls, state_name):
    base = ev(); res = {}
    for c in ctrls:
        for ax in range(3):
            rotate(c, ax, 0.3); m = ev(); reset(c)
            moved = [(b, round(ang(m[b], base[b]) / 0.3, 2)) for b in defs if ang(m[b], base[b]) > 0.015]
            res["%s.axis%d" % (c, ax)] = dict(n_def_moved=len(moved), tracked={b: round(ang(m[b], base[b]) / 0.3, 2) for b in BONES if b in m}, n_def_ratio_ge_0p9=sum(1 for _, r in moved if r >= 0.9))
    out[state_name] = res
CT = ["hips","torso","chest","root","spine_fk","spine_fk.001","spine_fk.002","spine_fk.003","neck","head","shoulder.L","upper_arm_fk.L","upper_arm_ik.L","thigh_fk.R","thigh_ik.R"]
run(CT, "default")
# IK/FK: flip all four limb switches to 1 (FK) and torso follow props
for n in ("upper_arm_parent.L","upper_arm_parent.R","thigh_parent.L","thigh_parent.R"): pb[n]["IK_FK"] = 1.0
rig.update_tag(); run(CT, "limbs_FK")
for n in ("upper_arm_parent.L","upper_arm_parent.R","thigh_parent.L","thigh_parent.R"): pb[n]["IK_FK"] = 0.0
rig.update_tag()
# IK/FK liveness: translate a control 0.05 along each axis, how far does DEF-hand.L / DEF-foot.L move
def live(ctrl, target, vec):
    base = ev()
    pb[ctrl].location = vec; m = ev(); pb[ctrl].location = (0,0,0)
    return float(np.linalg.norm(m[target][:3,3] - base[target][:3,3]))
sw = {}
for state in (0.0, 1.0):
    for n in ("upper_arm_parent.L","thigh_parent.L"): pb[n]["IK_FK"] = state
    rig.update_tag(); ev()
    sw[str(state)] = dict(hand_ik_moves_DEF_hand=live("hand_ik.L","DEF-hand.L",(0.05,0,0)), hand_ik_axisZ=live("hand_ik.L","DEF-hand.L",(0,0,0.05)),
        foot_ik_moves_DEF_foot=live("foot_ik.L","DEF-foot.L",(0.05,0,0)), foot_ik_axisY=live("foot_ik.L","DEF-foot.L",(0,0.05,0)),
        torso_moves_DEF_hand=live("torso","DEF-hand.L",(0.05,0,0)))
    # rotation liveness for FK control: rotate hand_fk.L, thigh_fk.L
    base = ev(); rotate("hand_fk.L", 0, 0.3); m = ev(); reset("hand_fk.L"); sw[str(state)]["hand_fk_rotates_DEF_hand_rad"] = ang(m["DEF-hand.L"], base["DEF-hand.L"])
    base = ev(); rotate("thigh_fk.L", 0, 0.3); m = ev(); reset("thigh_fk.L"); sw[str(state)]["thigh_fk_rotates_DEF_thigh_rad"] = ang(m["DEF-thigh.L"], base["DEF-thigh.L"])
    base = ev(); rotate("upper_arm_ik.L", 0, 0.3); m = ev(); reset("upper_arm_ik.L"); sw[str(state)]["upper_arm_ik_rotates_DEF_uarm_rad"] = ang(m["DEF-upper_arm.L"], base["DEF-upper_arm.L"])
out["switch_liveness"] = sw
# defaults of the four switches as saved
out["saved_defaults"] = {n: dict(pb[n].items()) for n in ("upper_arm_parent.L","upper_arm_parent.R","thigh_parent.L","thigh_parent.R","torso")}
out["saved_defaults"] = {k: {a: (b if isinstance(b,(int,float,str,bool)) else str(b)) for a,b in v.items()} for k,v in out["saved_defaults"].items()}
json.dump(out, open("D:/bfa_spikes_work/7171-measure/per_rig/rigify/results/live_check.json","w"), indent=1)
print("LIVE DONE")
