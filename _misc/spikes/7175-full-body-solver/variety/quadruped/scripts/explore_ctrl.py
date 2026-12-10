"""Which deform joints does each candidate control move? Each control is turned 0.3 rad about each local axis (rest pose, one at a time); prints the deform bones whose head moved > 1 mm or whose
rotation changed > 1 deg. usage: -- <out json>"""
import bpy, sys, json, math, numpy as np
from mathutils import Quaternion, Euler, Vector
A = sys.argv[sys.argv.index("--") + 1:]
rig = bpy.data.objects["RIG QUAD Dog"]; pb = rig.pose.bones
CTRL = ["torso", "hips", "chest", "spine_fk.004", "spine_fk.005", "spine_fk.006", "spine_fk.007", "spine_fk.008", "neck", "head", "spine_master.003", "spine.003", "spine.002", "spine.001", "spine",
        "shoulder.L", "thigh_fk.L", "shin_fk.L", "foot_fk.L", "toe.L", "front_thigh_fk.L", "front_shin_fk.L", "front_foot_fk.L", "front_toe.L", "breast.L"]
DEF = [b.name for b in rig.data.bones if b.use_deform]
def state():
    bpy.context.view_layer.update(); return {n: (np.array(pb[n].head), np.array(pb[n].matrix)[:3, :3]) for n in DEF}
def rot_angle(Ra, Rb):
    R = Ra.T @ Rb; return math.degrees(math.acos(max(-1, min(1, (np.trace(R) - 1) / 2))))
base = state(); out = {}
for c in CTRL:
    p = pb[c]; res = {}
    for ax in range(3):
        v = [0, 0, 0]; v[ax] = 1
        old = (p.rotation_quaternion.copy(), p.rotation_euler.copy())
        if p.rotation_mode == 'QUATERNION': p.rotation_quaternion = Quaternion(v, 0.3)
        else: e = Euler((0, 0, 0), p.rotation_mode); e[ax] = 0.3; p.rotation_euler = e
        s = state(); moved = []
        for n in DEF:
            dm = float(np.linalg.norm(s[n][0] - base[n][0]) * 1e3); da = rot_angle(base[n][1], s[n][1])
            if dm > 1.0 or da > 1.0: moved.append("%s(%.0fmm,%.0fdeg)" % (n.replace("DEF-", ""), dm, da))
        res["xyz"[ax]] = moved
        p.rotation_quaternion = old[0]; p.rotation_euler = old[1]
    out[c] = res
    print("CTRL", c, p.rotation_mode, "|", "; ".join("%s: %s" % (k, ",".join(v[:14]) + (" ...+%d" % (len(v) - 14) if len(v) > 14 else "")) for k, v in res.items() if k == "x"))
json.dump(out, open(A[0], "w"), indent=1)
