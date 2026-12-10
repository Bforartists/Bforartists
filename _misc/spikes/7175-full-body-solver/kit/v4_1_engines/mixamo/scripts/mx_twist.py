"""Does any deform bone hide twist? Every written FK control is turned 40 deg about each free axis (one at a time, FK, rest elsewhere). The pose the tool reads (limits OFF)
is compared joint by joint with the deform bones' own orientation: angle, twist about the bone's long axis, swing. If a deform bone hid twist, the twist would show here
and the joint would need a `read` bone. Also run with the switch in IK for the IK chains (IK controls turned 40 deg)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mxlib import *
from puppet import twist_swing_deg, rot_angle_deg
rows = []; worst = dict(angle=0.0, twist=0.0, swing=0.0)
fk_controls = []
for j, e in R.map["fk"].items():
    if e["control"] not in fk_controls: fk_controls.append(e["control"])
def measure(label):
    pose = R.read_pose(clamp=False)[0]; P, D = R.joint_world(); w = (0.0, 0.0, 0.0, None)
    for i in range(S.N):
        if S.is_end[i]: continue
        a = rot_angle_deg(D[i], pose.W[i]); y0 = R.Rn @ R.R3[R.rorg[i]][:, 1]; tw, sw = twist_swing_deg(pose.W[i] @ D[i].T, D[i] @ y0)
        if a > w[0]: w = (a, tw, sw, S.names[i])
    return w
for sw_val, label in ((1.0, "FK"), (0.0, "IK")):
    ctls = fk_controls if sw_val == 1.0 else ["Ctrl_Hand_IK_Left", "Ctrl_Hand_IK_Right", "Ctrl_Foot_IK_Left", "Ctrl_Foot_IK_Right"]
    for c in ctls:
        for a in rt.free_rot_axes(R, c):
            for deg in (40.0, -40.0):
                zero(sw_val); rot(c, a, deg)
                w = measure(label)
                rows.append(dict(mode=label, control=c, axis="XYZ"[a], deg=deg, worst_joint_angle_err_deg=w[0], twist_deg=w[1], swing_deg=w[2], worst_joint=w[3]))
                worst["angle"] = max(worst["angle"], w[0]); worst["twist"] = max(worst["twist"], w[1]); worst["swing"] = max(worst["swing"], w[2])
zero(1.0)
by = {}
for r in rows:
    k = (r["mode"], r["control"]); by[k] = max(by.get(k, 0.0), r["worst_joint_angle_err_deg"])
top = sorted(by.items(), key=lambda kv: -kv[1])[:8]
log("TWIST worst over %d single-control turns: angle error %.4f deg, twist %.4f deg, swing %.4f deg" % (len(rows), worst["angle"], worst["twist"], worst["swing"]))
log("TWIST controls with the largest error:", top)
dump("twist.json", dict(rows=rows, worst=worst, top=top))
