# What it is: the blend at branching joints measured without the division noise of the earlier tests (#7356 review):
#   values below 0 are cut and cubes where the pair owns under 2 % are left out. Must never: save files.
import os, sys
REV = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FINAL = os.path.dirname(REV)
sys.path.insert(0, os.path.join(FINAL, "methods")); import controls, volume_weights as VW
sys.path.insert(1, os.path.join(FINAL, "..", "bench")); sys.path.insert(2, os.path.join(FINAL, "tests"))
import numpy as np
from benchlib import cases as C
import worker_shim
for case, names in (("biped_light", "DEF-forearm.L,DEF-upper_arm.L,DEF-thigh.L,DEF-shin.L"), ("hand_realistic", "DEF-f_index.02.L,DEF-palm.01.L,DEF-f_index.01.L,DEF-thumb.01.L")):
    arm, ms = worker_shim.scene(C.load(case)); s = controls.Session(ms, arm, VW.DEFAULTS); F0, R0, w0 = s.field.copy(), list(s.radii), s.weights()
    for name in names.split(","):
        j = next((x for x in s.joints if x["name"] == name), None)
        if j is None: print("no joint", name); continue
        J = s.joints.index(j); p, c = j["parent"], j["child"]; near = np.linalg.norm(s.centres - j["centre"], axis=1) < 8 * j["body"]; k = s.h**3 / (np.pi * j["body"]**3)
        def pair(f, floor):
            a, b = f[near, p].astype(float), f[near, c].astype(float)
            if floor: a, b = np.maximum(a, 0), np.maximum(b, 0)
            t = a + b; v = 4*a*b/np.maximum(t, 1e-9); return float(v[t > floor].sum() * k) if floor else float(v.sum() * k)
        def child(f): b = np.clip(f[near, c].astype(float), 0, 1); return float((4*b*(1-b)).sum() * k)
        row = []
        for f in (.25, .5, 1, 2, 4):
            s.field, s.radii = F0.copy(), list(R0); s.radii[J] = f * j["body"]; s.resolve(); w = s.weights(); row.append((pair(s.field, 0), pair(s.field, .02), child(s.field), int((np.abs(w - w0).sum(1)/2 > .1).sum())))
        print("%s %s (parent %s): x0.25 0.5 1 2 4 | old measure %s | robust pair %s | child against all %s | points moved over 0.1 %s" % (case, name, s.names[p], *[" ".join("%.2f" % r[i] for r in row) for i in range(3)], [r[3] for r in row]), flush=True)
