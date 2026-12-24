# What it is: where is the most stretched edge, how long is it at rest, and how many are like it (#7356 review)? Turns every
#   deform bone 90 degrees by itself about its own X, stored weights. Must never: save files.
import os, sys
REV = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FINAL = os.path.dirname(REV)
sys.path.insert(0, os.path.join(FINAL, "..", "bench"))
import numpy as np
from benchlib import cases as C, poses as PS, metrics as M
for case in ("body_female_stylized", "body_male_realistic", "hand_realistic", "head_stylized"):
    c = C.load(case); co = np.vstack([p.co for p in c["pieces"]]); F, b = [], 0
    for p in c["pieces"]: F += [[i + b for i in f] for f in p.faces]; b += len(p.co)
    E = C.edges_of(F); names = [x["name"] for x in c["bones"]]; poses = PS.usable(PS.poses_for(c["kind"]), c["bones"])
    for m in ("native_auto", "volume_weights"):
        z = np.load(os.path.join(FINAL, "bench_results", m, case + ".npz")); w = (z["vi"].astype(int), z["bi"].astype(int), z["w"].astype(float)); L = np.linalg.norm(co[E[:, 0]] - co[E[:, 1]], axis=1); best = np.ones(len(E)); who = [""] * len(E)
        for n, ops in poses.items():
            if n.startswith("stress"): continue
            q = PS.skin(co, w, PS.transforms(c["bones"], ops, 1.0)); r = np.linalg.norm(q[E[:, 0]] - q[E[:, 1]], axis=1) / np.maximum(L, 1e-9)
            for i in np.flatnonzero(r > best): best[i], who[i] = r[i], n
        long = L > 0.002 * c["height"]; o = np.argsort(-np.where(long, best, 0))[:3]
        D = np.zeros((len(co), len(names))); D[w[0], w[1]] = w[2]
        print(case, m, "edges over 2x: %d, over 3x: %d of %d (edges longer than 0.2 %% of the height)" % ((best[long] > 2).sum(), (best[long] > 3).sum(), long.sum()), [(who[i], "%.1f x" % best[i], "%.1f mm" % (1000 * L[i]), names[D[E[i, 0]].argmax()], names[D[E[i, 1]].argmax()]) for i in o], flush=True)
