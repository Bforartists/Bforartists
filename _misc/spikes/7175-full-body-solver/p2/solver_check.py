"""numpy only: run the part 1 solver on a skeleton json written by run_rig.py. Usage: python solver_check.py skel_<key>.json D3"""
import sys, os, numpy as np, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
from skel import Skel, Pose
from solvers import M2DLS
from drags_gen import make_drag_gen, STEPS
S = Skel(sys.argv[1]); dn = sys.argv[2]
pins, dj, tg, info = make_drag_gen(S, dn)
sol = M2DLS(S, vec=True, drag_clamp=0.10 * info["drag_scale"]); pose = Pose(S)
errs = []
for k in range(STEPS):
    pose = sol.solve(pose, pins, (dj, tg[k])); errs.append(np.linalg.norm(pose.P[dj] - tg[k]))
print("drag", dn, "scale %.2f" % info["drag_scale"], "err mm mean %.1f max %.1f final %.1f" % (np.mean(errs) * 1e3, np.max(errs) * 1e3, errs[-1] * 1e3), "pins max %.2f mm" % (max(np.linalg.norm(pose.P[j] - p) for j, p in pins) * 1e3))
for j in ("shin_L", "shin_R", "thigh_L", "thigh_R", "spine1", "spine2", "spine3"):
    i = S.idx[j]; print(j, "rv deg", np.degrees(pose.rv[i]).round(1), "hinge" if S.is_hinge[i] else "", "lo/hi", (np.degrees(S.hlo[i]).round(0), np.degrees(S.hhi[i]).round(0)) if S.is_hinge[i] else "")
print("bend0", {n: round(math.degrees(S.bend0[S.idx[n]]), 1) for n in ("shin_L", "shin_R", "farm_L")}, "flex_sign", {n: S.flex_sign[S.idx[n]] for n in ("shin_L", "shin_R")})
print("hips target final", tg[-1].round(3), "hips solver", pose.P[0].round(3), "feet", S.P0[S.idx["foot_L"]].round(3))
