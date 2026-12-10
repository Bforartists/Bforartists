import sys, os
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5/code")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5/code/solver"))
import bpy, numpy as np
import puppet as pp
R = pp.Rig((__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5/code/maps/rigify__biped_light.json"), os.environ["TEMP"])
SLV = R.make_solver(); ob = R.ob; pb = ob.pose.bones
R.reset_pose(None); R.set_mode("fk"); R.vl.update()
j = R.role("hand"); pose = R.read_pose()[0]
def raw():
    return {p.name: np.concatenate([np.array(p.location), np.array(p.rotation_quaternion), np.array(p.rotation_euler), np.array(p.scale)]) for p in pb}
ch0 = raw()
sess = pp.DragSession(R, SLV, "keep", pinned=list(R.map["pins"]["default"])).press(pose.copy(), j); t0 = sess.pose0.P[j].copy()
d = R.fwd * 1e-4 * R.K
sess.move(t0 + d); sess.write_step()
print("changed in session", sorted(R.changed))
fr = sess.release(); print(fr["session"])
ch1 = raw()
for c in ch0:
    df = np.abs(ch0[c] - ch1[c]).max()
    if df > 1e-9: print(c, df, pb[c].rotation_mode, c in R.changed)
