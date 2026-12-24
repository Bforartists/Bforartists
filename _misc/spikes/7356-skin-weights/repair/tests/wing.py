# Issue #7356: the one bench case where solving every piece alone scores worse than today's method.
# Which pieces change, and which weights do they get under both? Read-only.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import native_repaired as nr

objs, arm = load_subject("wing_bird")
names = deform_names(arm)
out = []
for o in objs:
    part = nr._read_mesh(o)
    Wn = native([o], arm)[0][0]
    nr.compute_weights(o, arm)
    W = read_weights(o, names)
    for p in part["pieces"]:
        top = lambda M: {names[i]: round(float(x), 2) for i, x in enumerate(M[p].mean(0)) if x > 0.1}
        r = {"object": o.name, "points": len(p), "max_diff": round(float(np.abs(W[p] - Wn[p]).max()), 3),
             "whole_mesh_solve": top(Wn), "piece_alone": top(W)}
        out.append(r)
        print("@@W", r, flush=True)
save_json("wing.json", out)
