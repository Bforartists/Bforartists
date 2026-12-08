import sys, os, time, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import puppet as pp
W = os.path.dirname(HERE)
R = pp.Rig(os.path.join(HERE, "maps", "rigify__biped_light.json"), os.path.join(W, "tmp"))
S = R.S
R.reset_pose("ik")
pose = R.rest_pose()
fit = R.fit(pose, "ik")
d, a = R.shift(pose)
print("rest IK write: max shift", d.max()*1e3, [(S.names[i], round(d[i]*1e3,1)) for i in np.argsort(-d)[:5]])
for c in ("hand_ik.L","upper_arm_ik_target.L","foot_ik.L","thigh_ik_target.L"):
    p = R.pb[c]; print(c, "loc", np.round(p.location[:],4), "rot", np.round(p.rotation_quaternion[:],4), "head", np.round(p.head[:],4))
pbn = R.pb
print("hand_ik rest head", np.array(R.bones["hand_ik.L"].head_local), "ORG-hand head posed", np.array(pbn["ORG-hand.L"].head), "DEF-hand", np.array(pbn["DEF-hand.L"].head))
print("props", {k: pbn["upper_arm_parent.L"][k] for k in pbn["upper_arm_parent.L"].keys()})
# nudge: move hand_ik by +0.1 in x loc and see hand moves
pbn["hand_ik.L"].location = (0.0, 0.1, 0.0); R.vl.update()
print("after loc y +0.1: hand_ik head", np.round(pbn["hand_ik.L"].head[:],4), "DEF-hand head", np.round(pbn["DEF-hand.L"].head[:],4), "MCH-upper_arm_ik_target", np.round(pbn["MCH-upper_arm_ik_target.L"].head[:],4))
