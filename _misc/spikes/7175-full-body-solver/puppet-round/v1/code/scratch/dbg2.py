import sys, os, time, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import puppet as pp
W = os.path.dirname(HERE)
R = pp.Rig(os.path.join(HERE, "maps", "rigify__biped_light.json"), os.path.join(W, "tmp"))
S = R.S; pb = R.pb
solver = R.make_solver()
R.reset_pose("ik")
sc = pp.scenario(R, "reach", 0.5)
pose, pins, ms, _ = pp.solve_drag(R, solver, sc)
fit = R.fit(pose, "ik")
d, a = R.shift(pose)
for n in ("hand_R", "farm_R", "uarm_R", "clav_R", "hand_L", "farm_L", "spine3", "hips"):
    i = S.idx[n]; print(n, "shift mm", round(d[i]*1e3, 1), "puppet", np.round(pose.P[i], 3), "rig", np.round(R.joint_world()[0][i], 3))
for c in ("hand_ik.R", "upper_arm_ik_target.R", "hand_ik.L"):
    p = pb[c]; print(c, "loc", np.round(p.location[:], 3), "rot", np.round(p.rotation_quaternion[:], 3), "head", np.round(p.head[:], 3), "world head", np.round(R.Mw[:3,:3] @ np.array(p.head) + R.Mw[:3,3],3))
print("chain MCH", [(n, np.round(pb[n].head[:],3).tolist()) for n in ("MCH-forearm_ik.R","MCH-upper_arm_ik_target.R", "ORG-upper_arm.R", "ORG-forearm.R","ORG-hand.R")])
print({k: pb["upper_arm_parent.R"][k] for k in pb["upper_arm_parent.R"].keys()})
for c in pb["MCH-forearm_ik.R"].constraints: print(c.name, c.mute, c.influence, c.pole_angle if hasattr(c,'pole_angle') else '')
print("MCH-forearm_ik ik_stretch", pb["MCH-forearm_ik.R"].ik_stretch, "limits", pb["MCH-forearm_ik.R"].use_ik_limit_x, pb["MCH-forearm_ik.R"].lock_ik_x)
print("pole writes", R.pole_pos(pose, "arm_R"), "pole head rig", np.array(pb["upper_arm_ik_target.R"].head))
print("limit dist distance", [ (c.type, c.distance, c.influence) for c in pb["MCH-upper_arm_ik_target.R"].constraints])
