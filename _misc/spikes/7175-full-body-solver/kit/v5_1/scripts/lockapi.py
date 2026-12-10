"""V51 (F7): lock_joint(joint) = LOCK stop + LOCK rotation. The same drag through (a) locks=[dict(stop, rot)] at press, (b) lock_joint at press, (c) toggle_lock twice (on, off), (d) lock_joint in the middle of the drag.
bforartists -b --factory-startup <rig>.blend --python lockapi.py -- <plain|rigify> <out json>"""
import sys, os, json
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_1"); CODE = os.environ.get("PUPPET_CODE", W + "/code")
sys.path[:0] = [W + "/scripts", CODE + "/solver", CODE]
import bpy, numpy as np
import puppet as pp, scen5 as SC, plain5
from skel_gen import rot_angle_deg
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUTF = A[0], A[1]
if KIND == "plain":
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    m = plain5.auto_map(arm, meshes); mp = os.environ["TEMP"] + "/m.json"; json.dump(m, open(mp, "w"))
else: mp = CODE + "/maps/rigify__biped_light.json"
R = pp.Rig(mp, os.environ["TEMP"]); S = R.S; B = SC.Subject(KIND, S, R.fwd, R.up); sol = R.make_solver("puppet")
def reset(): R.clear_animation(); R.reset_pose("fk"); R.vl.update()
feet = [dict(joint=B.n(s), kind=k) for s, k in (("LeftFoot", "both"), ("RightFoot", "both"), ("LeftToeBase", "loc"), ("RightToeBase", "loc"))]
def run(variant):
    reset(); p = R.read_pose()[0]; D0 = R.joint_world()[1]; dj = B.j("Hips"); a = p.P[dj].copy(); path = [a + (t * t * (3 - 2 * t)) * (-0.12 * B.UP + 0.06 * B.FWD) for t in np.linspace(0, 1, 41)[1:]]
    locks = [dict(joint=B.n("Neck"), stop=True, rot=True)] if variant == "explicit" else []
    sess = pp.DragSession(R, sol, "fk", pinned=[]).press(p.copy(), dj, pin_specs=feet, locks=locks, authored=False)
    if variant == "api_press": sess.lock_joint(B.n("Neck"))
    if variant == "toggle": sess.toggle_lock(B.n("Neck")); sess.toggle_lock(B.n("Neck"))
    for k, t in enumerate(path):
        if variant == "api_mid" and k == 20: sess.lock_joint(B.n("Neck"))
        sess.move(t); sess.write_step()
    sess.release(); P, D = R.joint_world(); return P, D, D0
res = {v: run(v) for v in ("none", "explicit", "api_press", "toggle", "api_mid")}
d = lambda a, b: float(np.abs(res[a][0] - res[b][0]).max() / R.K * 1e3)
n, h, c = B.j("Neck"), B.j("Head"), B.j("Spine2")
def rel(D, a, b): return D[b].T @ D[a]
out = dict(kind=KIND, explicit_vs_lock_joint_at_press_mm=d("explicit", "api_press"), toggle_twice_vs_none_mm=d("toggle", "none"), lock_joint_mid_drag_vs_explicit_mm=d("api_mid", "explicit"), none_vs_explicit_mm=d("none", "explicit"))
for v in ("none", "explicit"):
    P, D, D0 = res[v]
    out[v] = dict(neck_vs_chest_deg=float(rot_angle_deg(rel(D, n, c), rel(D0, n, c))), head_vs_neck_deg=float(rot_angle_deg(rel(D, h, n), rel(D0, h, n))), head_in_room_deg=float(rot_angle_deg(D[h], D0[h])))
print("LOCKAPI", json.dumps(out)); json.dump(out, open(OUTF, "w"), indent=1)
