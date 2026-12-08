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
items = R.plan("ik")
print([ (c,k,j) for c,k,j,g in items][:40])
tgt = (R.Minv @ np.append(pose.P[S.idx["hand_R"]], 1.0))[:3]
print("target arm space", tgt)
for it in range(3):
    st = R.write(pose, items)
    print("it", it, "hand_ik.R loc", np.round(pb["hand_ik.R"].location[:], 4), "rot", np.round(pb["hand_ik.R"].rotation_quaternion[:],3))
    par = R.bones["hand_ik.R"].parent.name
    print("   parent", par, "pred matrix trans", np.round(R.predicted(par, {}, {})[:3, 3], 4), "rest", np.round(R.R4[par][:3,3],4))
    R.update()
    print("   head after", np.round(pb["hand_ik.R"].head[:], 4), "parent matrix", np.round(np.array(pb[par].matrix)[:3, 3], 4))
