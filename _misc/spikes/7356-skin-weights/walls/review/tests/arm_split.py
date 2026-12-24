# What it is: arm weight on the torso of the pressed arm case, split at armpit height (issue #7356). Must never: change bench data.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
sys.path.insert(0, os.path.join(WALLS, "..", "bench"))
from benchlib import cases as C, metrics as M
c = C.load("heavy_arm_touch"); p = c["pieces"][0]; nm = [b["name"] for b in c["bones"]]; T = p.home == c["part_names"].index("torso")
for m, root in (("native_auto", "../bench/results"), ("v_core", "../bench/results"), ("v_surf", "../bench/results"), ("r_gate", "bench/results"), ("v_both", "bench/results")):
    z = np.load(os.path.join(REV, root, m, "heavy_arm_touch.npz")); w = M.dense((z["vi"].astype(int), z["bi"].astype(int), z["w"].astype(float)), len(p.co), len(nm))
    a = w[:, [i for i, n in enumerate(nm) if n.startswith(("DEF-upper_arm", "DEF-forearm"))]].sum(1)
    for t, s in (("below armpit", T & (p.co[:, 2] < 1.25)), ("armpit and shoulder", T & (p.co[:, 2] >= 1.25))): say(method=m, zone=t, points=int(s.sum()), arm_weight_pct=100 * float(a[s].mean()), over_half=int((a[s] > .5).sum()), over_10=int((a[s] > .1).sum()))
