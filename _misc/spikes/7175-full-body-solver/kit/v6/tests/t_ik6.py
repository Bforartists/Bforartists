"""V6 item 7: a pinned IK foot on a stretched leg (v5.5 review finding 4): Rigify IK legs, foot_ik.R pulled down 0 / 50 / 100 / 150 mm, both feet pinned by location, hips dragged 100 mm down: how far does the pinned stretched foot slide.
bforartists -b <rigify blend> --python t_ik6.py -- <out json> map=<map> [kind=loc|both]"""
import sys, os, json, math
HERE6 = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
CODE = os.environ.get("PUPPET_CODE", HERE6 + "/../code").replace("\\", "/")
for p_ in (HERE6, CODE + "/solver", CODE):
    if p_ not in sys.path: sys.path.insert(0, p_)
import bpy, numpy as np
from mathutils import Matrix, Vector
import puppet as pp
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; OPT = dict(a.split("=", 1) for a in A[1:] if "=" in a)
R = pp.Rig(OPT["map"], os.environ.get("TEMP", ".")); S = R.S; K = R.K; MM = K * 1e-3; SOLV = R.make_solver("puppet"); Mo = np.array(R.ob.matrix_world)[:3, :3]
def move(ctrl, wv):
    pb = R.pb[ctrl]; PM = np.array(pb.matrix)[:3, :3]; B = np.array(pb.matrix_basis)[:3, :3]
    base = (PM / np.linalg.norm(PM, axis=0)) @ np.linalg.inv(B / np.linalg.norm(B, axis=0)); ld = np.linalg.inv(base) @ np.linalg.inv(Mo) @ np.asarray(wv, float)
    pb.location = tuple(np.array(pb.location) + ld * (1.0 / np.cbrt(abs(np.linalg.det(Mo))))); R.vl.update()
rows = {}
for kind in OPT.get("kind", "loc,both").split(","):
    for dpull in (0, 50, 100, 150):
        R.clear_animation(); R.reset_pose("ik"); R.vl.update(); move("foot_ik.R", -R.up * dpull * 1e-3); R.rebind()
        pose = R.read_pose()[0]; P0 = R.joint_world()[0].copy(); hips = S.idx["hips"]
        pins = [dict(joint=n, kind=kind) for n in ("foot_L", "foot_R")]
        sess = pp.DragSession(R, SOLV, "keep", pinned=[]).press(pose.copy(), hips, pin_specs=pins, locks=[], authored=False)
        a = np.asarray(sess.pose0.P[hips], float)
        for k in range(1, 17): sess.step(R.to_world(a - R.up * 0.10 * K * k / 16))
        res = sess.release(); P1 = R.joint_world()[0]
        slide = {n: round(float(np.linalg.norm(P1[S.idx[n]] - P0[S.idx[n]]) / MM), 1) for n in ("foot_L", "foot_R")}
        rows["%s_pull%d" % (kind, dpull)] = dict(foot_slide_mm=slide, hips_moved_mm=round(float(np.linalg.norm(P1[hips] - P0[hips]) / MM), 1), unfollowed=[(u["joint"], round(u["mm"], 1)) for u in (res.get("unfollowed") or [])][:3])
        print("ROW", kind, dpull, json.dumps(rows["%s_pull%d" % (kind, dpull)]), flush=True)
json.dump(rows, open(OUT, "w"), indent=1)
