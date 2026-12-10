"""V54: a hand edit of a Rigify control (what the Move tool does) -> how far is the solver's start pose (read from the rig) from the rig, per joint, with and without clamp"""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
exec(open(os.path.join(HERE, "tests_headless.py")).read().split("# ---- 1. toggles")[0])
exec(open(os.path.join(HERE, "tests_v54_body.py")).read())
from mathutils import Vector
reset(); R.reset_pose("fk"); R.vl.update()
for ctl, vec_ in (("hips", (0.1, 0, 0.0)), ("hips", (0, 0, -0.15)), ("torso", (0.1, 0, -0.1)), ("hand_fk.R", None)):
    reset(); R.reset_pose("fk"); R.vl.update(); R.rebind()
    if ctl not in R.pb: print("no", ctl); continue
    pb = R.pb[ctl]
    if vec_ is None: continue
    pb.location = Vector(vec_); R.vl.update(); R.rebind(); P, D = R.joint_world()
    for clamp in (True, False):
        pose = R.read_pose(clamp=clamp)[0]; d = np.linalg.norm(R.to_world(pose.P) - R.to_world(P), axis=1) * 1e3
        print(ctl, vec_, "clamp" if clamp else "noclamp", "worst %.1f" % d.max(), "at", S.names[int(d.argmax())], {S.names[i]: round(float(d[i]), 0) for i in np.argsort(-d)[:4]})
bpy.ops.wm.quit_blender()
