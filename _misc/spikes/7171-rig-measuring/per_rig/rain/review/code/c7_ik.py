"""Claim 7: IK ends with a geometric deform parent (own implementation: a deform bone without deform parent gets as parent the deform bone whose rest tail
is within 1 % of height of its head, nearest first). Published measure_v2.analyse is then run unchanged on the modified tree; only ik_candidates are read.
Prints, per rig, the ik_end controls before and after, with and without an end-ratio >= 0.9 filter."""
import sys, copy, numpy as np
sys.path.insert(0, "."); import rv
def geo(meta):
    m = copy.deepcopy(meta); D = m["deform"]; H = m["height"]
    T = np.array([d["tail"] for d in D]); n_set = 0
    for i, d in enumerate(D):
        if d["parent"] >= 0: continue
        dist = np.linalg.norm(T - np.array(d["head"]), axis=1); dist[i] = 1e9
        j = int(np.argmin(dist))
        if dist[j] < 0.01 * H:
            # avoid cycles
            k = j; cyc = False
            while k >= 0:
                if k == i: cyc = True; break
                k = D[k]["parent"]
            if not cyc: d["parent"] = j; n_set += 1
    return m, n_set
def ends(a, thr=None):
    return sorted({(i["ctrl"]) for i in a["ik_candidates"] if i["kind"] == "ik_end" and (thr is None or i["end_ratio"] >= thr)})
lines = []
for t, k in rv.RIGS:
    d, arr = rv.load(t, k); meta = d["meta"]
    a0 = rv.M2.analyse(meta, arr, list_cap=5); m2, ns = geo(meta); a1 = rv.M2.analyse(m2, arr, list_cap=5)
    e0, e1, e1f, e0f = ends(a0), ends(a1), ends(a1, 0.9), ends(a0, 0.9)
    nroot = sum(1 for x in meta["deform"] if x["parent"] < 0)
    lines.append("== %s: deform bones %d, without deform parent %d, geometric parent set for %d" % (k, len(meta["deform"]), nroot, ns))
    lines.append("   ik_end controls: tree %d, tree+ratio>=0.9 %d, geometric %d, geometric+ratio>=0.9 %d" % (len(e0), len(e0f), len(e1), len(e1f)))
    lines.append("   tree: %s" % e0)
    lines.append("   geometric, ratio>=0.9: %s" % e1f)
    if k == "rain":
        rs = sorted({(round(i["end_ratio"], 2), i["ctrl"], i["end"]) for i in a1["ik_candidates"] if i["kind"] == "ik_end"})
        lines.append("   rain geometric, all ik_end (ratio, ctrl, end): %s" % rs)
        lines.append("   rain tree, all ik_end (ratio, ctrl, end): %s" % sorted({(round(i["end_ratio"], 2), i["ctrl"], i["end"]) for i in a0["ik_candidates"] if i["kind"] == "ik_end"}))
open(rv.OUT + "c7_ik.txt", "w").write("\n".join(lines)); print("\n".join(lines))
