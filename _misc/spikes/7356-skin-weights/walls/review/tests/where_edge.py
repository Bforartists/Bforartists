# What it is: where the worst stretched edges of core and core+walls are, from the prototype's stored weights (issue #7356).
# Must never: change stored results.
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); REV = os.path.dirname(HERE); WALLS = os.path.dirname(REV)
sys.path.insert(0, os.path.join(WALLS, "..", "bench"))
from benchlib import cases as C, poses as PS, metrics as M
RES = os.path.join(WALLS, "bench", "results")
def load(m, name, n, nb):
    z = np.load(os.path.join(RES, m, name + ".npz"))
    return (z["vi"].astype(np.int64), z["bi"].astype(np.int64), z["w"].astype(np.float64))
for name in sys.argv[sys.argv.index("--") + 1:]:
    case = C.load(name); bones = case["bones"]; names = [b["name"] for b in bones]
    co = np.vstack([p.co for p in case["pieces"]]); faces, base = [], 0
    for p in case["pieces"]:
        faces += [[i + base for i in f] for f in p.faces]; base += len(p.co)
    home = np.concatenate([p.home for p in case["pieces"]])
    e = C.edges_of(faces); L = np.linalg.norm(co[e[:, 0]] - co[e[:, 1]], axis=1); ok = L > 1e-5 * case["height"]; e, L = e[ok], L[ok]
    poses = PS.usable(PS.poses_for(case["kind"]), bones)
    print("R ==", name, "med edge mm %.1f" % (1000 * np.median(L) / case["extra"].get("scale", 1)))
    for m in ("native_auto", "v_core", "v_surf"):
        wt = load(m, name, len(co), len(bones)); w = M.dense(wt, len(co), len(bones))
        rows = []; allr = []
        for pn, ops in poses.items():
            if pn == "rest": continue
            q = PS.skin(co, wt, PS.transforms(bones, ops, case["extra"].get("scale", 1.0), case["extra"].get("frame")))
            r = np.linalg.norm(q[e[:, 0]] - q[e[:, 1]], axis=1) / L; allr.append(r); k = r.argmax(); rows.append((r[k], pn, k))
        allr = np.array(allr); per = allr.max(0)
        print("R  ", m, "edges over 2x in any pose: %d of %d, over 3x %d" % ((per > 2).sum(), len(e), (per > 3).sum()))
        cnt = {}
        for k in np.flatnonzero(per > 3):
            key = "/".join(sorted({case["part_names"][home[e[k, 0]]], case["part_names"][home[e[k, 1]]]})); cnt[key] = cnt.get(key, 0) + 1
        print("R     over 3x by part", dict(sorted(cnt.items(), key=lambda x: -x[1])[:8]))
        for k in np.argsort(-per)[:3]:
            a, b = e[k]; top = lambda i: " ".join("%s:%.2f" % (names[j].replace("DEF-", ""), w[i, j]) for j in np.argsort(-w[i])[:3])
            print("R     %.1fx %s len %.1fmm %s/%s | %s | %s" % (per[k], list(p for p in poses if p != "rest")[allr[:, k].argmax()], 1000 * L[k], case["part_names"][home[a]], case["part_names"][home[b]], top(a), top(b)))
