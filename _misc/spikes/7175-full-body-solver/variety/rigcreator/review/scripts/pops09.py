"""T09-type analysis from raw_*.npz (rvc/rvr/rvw harness): per drag, pops (review rule), their joints, the elbow bend, the hand miss, and the mouse step at each pop.
python pops09.py <raw.npz> <r.json> [task prefix, default T09]"""
import sys, json
import numpy as np
z = np.load(sys.argv[1]); r = json.load(open(sys.argv[2])); task = sys.argv[3] if len(sys.argv) > 3 else "T09"
keys = sorted(set(k.split("##")[0] for k in z.files if k.startswith(task + "|")))
summ = {}
for t in r["tasks"]:
    if not t["task"].startswith(task): continue
    for d in t["drags"]:
        summ["%s|%s|%d" % (task, t["route"], d["drag"])] = d
for k in keys:
    g = lambda f: z[k + "##" + f] if (k + "##" + f) in z.files else None
    kind = g("kind"); jump = g("jump"); deg = g("deg"); mouse = g("mouse"); miss = g("miss"); dj = g("djmove"); pend = g("pending"); elb = g("elbb")
    n = len(kind); pops = []
    for f in range(n):
        if kind[f] != 1: m = dj[f]; bad = (jump[f] > max(5 * m, 3.0)) or (m <= 10 and deg[f] > 4.0)
        else: m = mouse[f]; bad = (m <= 50 and jump[f] > max(5 * m, 3.0)) or (m <= 10 and deg[f] > 4.0)
        if bad: pops.append(f)
    inr = [f for f in pops if miss[f] < 10.0]
    s = summ.get(k, {})
    print("%s frames %d pops %d (in reach %d) | jump mm at pops: med %.1f max %.1f | deg at pops med %.1f max %.1f | mouse step at pops med %.1f | elbow bend at pops %s | miss med %.1f p95 %.1f end %.1f | pop joints %s" % (
        k, n, len(pops), len(inr), float(np.median(jump[pops])) if pops else 0, float(jump[pops].max()) if pops else 0, float(np.median(deg[pops])) if pops else 0, float(deg[pops].max()) if pops else 0,
        float(np.median(mouse[pops])) if pops else 0, (np.round(np.percentile(elb[pops], [0, 50, 100]), 0).tolist() if pops and elb is not None else None), float(np.median(miss)), float(np.percentile(miss, 95)), float(miss[-1]),
        sorted(set((p["joint"], p["deg_joint"]) for p in s.get("pop_list", [])))[:6]))
