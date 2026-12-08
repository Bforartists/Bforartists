"""E5: keep mode over keys made with the rig's own FK controls (spine included). Hand drag 0.06 H at frame 11 between keys at 1 and 21,
keyed like the operator. Movement split into: the dragged arm (shoulder to hand tip), the rest of the body. Own measurement.
usage: ... -- <code dir> <map> <out json>"""
import sys, os, json, math
A = sys.argv[sys.argv.index("--") + 1:]
CODE, MAP, OUT = A[0], A[1], A[2]
sys.path.insert(0, CODE); sys.path.insert(0, CODE + "/solver")
import bpy
import numpy as np
from mathutils import Matrix
import puppet as pp
ob = bpy.data.objects['CLOUD RIG BIPED Light']; pb = ob.pose.bones; vl = bpy.context.view_layer; sc = bpy.context.scene
R = pp.Rig(MAP, os.path.dirname(OUT) + "/../tmp"); S = R.S; H = R.height; SLV = R.make_solver()
def jp():
    Mw = np.array(ob.matrix_world); o = []
    for n in S.names:
        e = R.map["joints"][n]; p = pb[e["bone"]]; v = p.head if e["end"] == "head" else p.tail; o.append(Mw[:3, :3] @ np.array(v) + Mw[:3, 3])
    return np.array(o)
DEFB = [b.name for b in ob.data.bones if b.use_deform]
ARM = ["DEF-Shoulder.R", "DEF-UpperArm_1.R", "DEF-UpperArm_2.R", "DEF-Forearm_1.R", "DEF-Forearm_2.R", "DEF-Hand.R"]
def defp(names):
    Mw = np.array(ob.matrix_world); return np.array([Mw[:3, :3] @ np.array(v) + Mw[:3, 3] for n in names for v in (pb[n].head, pb[n].tail)])
REST = [n for n in DEFB if n not in ARM]
def zero():
    for p in pb: p.location = (0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.scale = (1, 1, 1)
def rot(c, ax, deg):
    p = pb[c]; m = Matrix.Rotation(math.radians(deg), 3, "XYZ"[ax]); p.rotation_euler = (p.rotation_euler.to_matrix() @ m).to_euler(p.rotation_mode, p.rotation_euler)
K1 = [("FK-Spine", 0, 10), ("FK-Spine", 1, 8), ("FK-Chest", 2, -8), ("HipsLower-Spine", 0, 6), ("FK-Neck", 0, 10), ("FK-UpperArm.R", 0, 20), ("FK-Forearm.R", 0, 25), ("FK-Thigh.L", 0, 15), ("FK-Knee.L", 0, 20)]
K21 = [("FK-Spine", 0, -6), ("FK-Spine", 2, 10), ("FK-Chest", 0, 12), ("HipsLower-Spine", 2, -6), ("FK-Neck", 1, 15), ("FK-UpperArm.R", 2, -25), ("FK-Forearm.R", 0, 45), ("FK-Thigh.R", 0, 20), ("FK-Knee.R", 0, 25)]
res = {}
R.clear_animation(); zero(); R.set_mode("fk"); sc.frame_set(1)
names = list(dict.fromkeys([c for c, _, _ in K1 + K21] + [it[0] for it in R.plan("fk")]))
for c, a, d in K1: rot(c, a, d)
vl.update(); R.key_controls(names, 1, switch_props=False)
zero(); R.set_mode("fk")
for c, a, d in K21: rot(c, a, d)
vl.update(); R.key_controls(names, 21, switch_props=False)
before = {}
for f in (5, 11, 16): sc.frame_set(f); before[f] = (defp(ARM).copy(), defp(REST).copy(), jp().copy())
sc.frame_set(11); vl.update(); pose = R.read_pose()[0]; j = R.role("hand"); disp = R.fwd * 0.06 * H
sess = pp.DragSession(R, SLV, "keep").press(pose.copy(), j); t0 = pose.P[j].copy()
for k in np.linspace(0, 1, 11)[1:]: sess.move(t0 + disp * k); sess.write_step()
sess.release(); Pr = jp(); res["rig_vs_puppet_after_release_mm"] = float(np.linalg.norm(Pr * R.K - sess.pose.P, axis=1).max() * 1e3); res["puppet_rest_of_body_moved_mm"] = float(max(np.linalg.norm(sess.pose.P[i] - pose.P[i]) for i in range(S.N) if S.names[i] not in ("clav_R","uarm_R","farm_R","hand_R","hand_end_R")) * 1e3)
R.key_controls(sess.controls, 11, switch_props=False)
for f in (5, 11, 16):
    sc.frame_set(f); a = defp(ARM); r = defp(REST); J = jp()
    res["frame%d" % f] = dict(dragged_arm_mm=float(np.linalg.norm(a - before[f][0], axis=1).max() * 1e3), rest_of_body_mm=float(np.linalg.norm(r - before[f][1], axis=1).max() * 1e3),
                              hand_joint_mm=float(np.linalg.norm(J[j] - before[f][2][j]) * 1e3))
res["drag_length_mm"] = float(np.linalg.norm(disp) * 1e3)
sc.frame_set(11); P1 = jp(); res["hand_miss_frame11_mm"] = float(np.linalg.norm(P1[j] * R.K - (before[11][2][j] * R.K + disp)) * 1e3)
print("KEEP", json.dumps(res)); json.dump(res, open(OUT, "w"), indent=1)
