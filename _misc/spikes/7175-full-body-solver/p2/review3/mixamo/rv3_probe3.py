"""Review 3, third probe: which foot limit stops the D3 crouch, and is it the same on plainskel.
Run: python rv3_probe3.py <skel json>"""
import sys, os, math, copy
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from rv3_solver_probe import run, Skel

path = sys.argv[1]; S = Skel(path); ix = S.idx
r = run(S, "D3", log_limits=True)
print(os.path.basename(path), "D3 baseline drag", r["drag"], "feet", r["feet"], "limit hits", r["limit_hits"])
p = r["pose"]
for s in "LR":
    j = ix["foot_" + s]; Q = S.Q[j]
    print("  foot_%s end rv (frame x,y,z) %s  lo %s hi %s ; frame axes world: x %s y %s z %s" % (s, np.round(p.rv[j], 3), S.lo[j], S.hi[j], np.round(Q[:, 0], 2), np.round(Q[:, 1], 2), np.round(Q[:, 2], 2)))
    print("  thigh_%s end rv %s, shin flex %.1f deg, spine1..3 rv %s" % (s, np.round(p.rv[ix["thigh_" + s]], 3), math.degrees(p.rv[ix["shin_" + s]] @ S.hinge_axis_loc[ix["shin_" + s]]),
          [np.round(p.rv[ix[n]], 2).tolist() for n in ("hips", "spine1")]))
    # shin tilt from vertical at the end pose
    d = p.P[ix["foot_" + s]] - p.P[ix["shin_" + s]]; print("  shin_%s tilt from vertical at end %.1f deg (rest %.1f)" % (s, math.degrees(math.acos(-d[2] / np.linalg.norm(d))),
          math.degrees(math.acos(-(S.P0[ix["foot_" + s]] - S.P0[ix["shin_" + s]])[2] / np.linalg.norm(S.P0[ix["foot_" + s]] - S.P0[ix["shin_" + s]])))))
def foot_lim(S, axis, val):
    S = copy.deepcopy(S)
    for s in "LR":
        j = ix["foot_" + s]; S.lo[j][axis] = -val; S.hi[j][axis] = val
    return S
for axis in (0, 1, 2):
    for val in (1.2, 3.14):
        r2 = run(foot_lim(S, axis, val), "D3")
        print("  foot limit axis %d widened to +-%.2f: D3 drag %s feet %s last %s" % (axis, val, r2["drag"], r2["feet"], r2["last"]))
