# What it is: compares reruns with the stored bench results: weights entry by entry and every measure (#7356 review).
# usage: same.py <rerun folder> <method> <stored method>
import sys, os, json, glob, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import recount as Q
REV = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); a, m, s = sys.argv[1:]
for f in sorted(glob.glob(os.path.join(REV, a, m, "*.npz"))):
    c = os.path.basename(f)[:-4]; g = os.path.join(Q.R, s, c + ".npz"); x, y = np.load(f), np.load(g)
    same = all(x[k].shape == y[k].shape and (x[k] == y[k]).all() for k in ("vi", "bi", "w"))
    d1, d2 = json.load(open(f[:-4] + ".json")), json.load(open(g[:-4] + ".json"))
    worst = max((abs(p(d1) - p(d2)) for _, p, *_ in Q.M if p(d1) is not None), default=0)
    print("%-24s weights identical %s, largest difference in the 12 measures %.3g, crossing %s, path %s" % (c, same, worst, (d1["method_reply"].get("crossing") or {}).get("places"), d1["method_reply"].get("path")))
