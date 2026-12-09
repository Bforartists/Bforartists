import sys, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import puppet as pp
W = os.path.dirname(HERE)
R = pp.Rig(os.path.join(HERE, "maps", "rigify__biped_light.json"), os.path.join(W, "tmp"))
S = R.S; pb = R.pb
np.set_printoptions(precision=4, suppress=True)
solver = R.make_solver()
R.reset_pose("ik")
sc = pp.scenario(R, "crouch", 0.5)
pose, pins, ms, _ = pp.solve_drag(R, solver, sc)
fit = R.fit(pose, "ik")
P, D = R.joint_world()
for s in "LR":
    t, m, f = S.idx["thigh_" + s], S.idx["shin_" + s], S.idx["foot_" + s]
    print(s, "puppet hip/knee/ankle", pose.P[t], pose.P[m], pose.P[f])
    print(s, "rig    hip/knee/ankle", P[t], P[m], P[f])
    print("   len thigh puppet %.4f rig %.4f ; shin puppet %.4f rig %.4f" % (np.linalg.norm(pose.P[m]-pose.P[t]), np.linalg.norm(P[m]-P[t]), np.linalg.norm(pose.P[f]-pose.P[m]), np.linalg.norm(P[f]-P[m])))
    print("   rest lens", np.linalg.norm(S.P0[m]-S.P0[t]), np.linalg.norm(S.P0[f]-S.P0[m]))
    for n in ("ORG-thigh.%s" % s, "ORG-shin.%s" % s, "MCH-shin_ik.%s" % s, "MCH-thigh_ik_target.%s"%s, "thigh_ik.%s"%s, "MCH-thigh_ik_swing.%s" % s):
        if n in pb: print("   ", n, "head", np.array(pb[n].head), "tail", np.array(pb[n].tail), "len", pb[n].length, "scale", np.array(pb[n].scale))
    print("   pole ctrl head", np.array(pb["thigh_ik_target.%s" % s].head), "corr", fit["items"][0][0])
print("MCH-shin_ik ik settings", pb["MCH-shin_ik.L"].ik_stretch, pb["MCH-shin_ik.L"].lock_ik_x, pb["MCH-shin_ik.L"].lock_ik_y, pb["MCH-shin_ik.L"].lock_ik_z)
for c in pb["MCH-shin_ik.L"].constraints: print(c.name, c.type, c.mute, getattr(c,'use_stretch',None), getattr(c,'use_tail',None), c.chain_count, c.iterations if hasattr(c,'iterations') else '', c.pole_angle)
print("ORG chain", [ (n, c.name, c.influence) for n in ("ORG-thigh.L","ORG-shin.L") for c in pb[n].constraints])
