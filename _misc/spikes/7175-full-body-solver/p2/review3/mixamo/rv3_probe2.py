"""Review 3, second probe: D5 hand pins at full arm reach, and a scale/reach comparison of the drags.
Run: python rv3_probe2.py <skel json>"""
import sys, os, json, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from rv3_solver_probe import run, prebend, Skel, make_drag_gen

path = sys.argv[1]; S = Skel(path)
pins, dj, tgs, info = make_drag_gen(S, "D3")
ix = S.idx
leg = info["leg_len"]
hip_th = np.linalg.norm(S.P0[ix["thigh_L"]] - S.P0[ix["foot_L"]])
print("%s: leg %.3f, thigh-foot rest distance %.3f (slack %.1f mm), arm %.3f, shoulder-hand rest %.3f (slack %.1f mm), drag_scale %.3f" % (
    os.path.basename(path), leg, hip_th, (leg - hip_th) * 1e3, info["arm_len"], info["rest_reach"], (info["arm_len"] - info["rest_reach"]) * 1e3, info["drag_scale"]))
d3 = tgs[-1] - S.P0[0]
print("  D3 final hips offset (m): down %.3f, lateral %.3f; as fraction of leg: %.3f / %.3f" % (-d3[2], np.linalg.norm(d3[:2]), -d3[2] / leg, np.linalg.norm(d3[:2]) / leg))
# reach of the final D3 target, ignoring the pelvis rotation: thigh joints translated with the hips
for s in "LR":
    th = S.P0[ix["thigh_" + s]] + d3; print("  D3 end: thigh_%s to foot distance %.3f (leg %.3f)" % (s, np.linalg.norm(th - S.P0[ix["foot_" + s]]), leg))
for deg in (0, 10, 20, 30):
    p = path if deg == 0 else prebend(path, deg, joints=("farm_L", "farm_R"))
    S2 = Skel(p)
    r = run(S2, "D5")
    print("  D5 elbows pre-bent +%2d deg: drag mean/max %s, hands max %s, feet %s" % (deg, r["drag"], r["hands"], r["feet"]))
for deg in (10, 20):
    p = prebend(path, deg, joints=("farm_L", "farm_R", "shin_L", "shin_R"))
    r = run(Skel(p), "D5"); r3 = run(Skel(p), "D3")
    print("  knees and elbows +%2d deg: D5 drag %s hands %s | D3 drag %s feet %s" % (deg, r["drag"], r["hands"], r3["drag"], r3["feet"]))
