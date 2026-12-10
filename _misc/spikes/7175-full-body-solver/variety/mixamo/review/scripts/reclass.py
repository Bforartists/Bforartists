"""Q5: pops of the window run re-classified by the SOLVER's miss instead of the rig's: python reclass.py raw.npz"""
import sys, numpy as np
z = np.load(sys.argv[1]); keys = sorted(set(k.split("##")[0] for k in z.files))
tot = dict(n=0, in_rig=0, in_sol=0, out_rig=0, lag=0)
per = {}
for k in keys:
    g = lambda f: z[k + "##" + f]
    kind, jump, deg, mouse, djm, miss, pend, tk, djP, evP = g("kind"), g("jump"), g("deg"), g("mouse"), g("djmove"), g("miss"), g("pending"), g("tk"), g("djP"), g("ev_P")
    smiss = np.linalg.norm(djP - evP[tk], axis=1)
    for f in range(len(kind)):
        j, dg = jump[f], deg[f]
        if kind[f] != 1: m = djm[f]; bad = (j > max(5 * m, 3.0)) or (m <= 10 and dg > 4.0)
        else: m = mouse[f]; bad = (m <= 50 and j > max(5 * m, 3.0)) or (m <= 10 and dg > 4.0)
        if not bad: continue
        lag = pend[f] or kind[f] != 1
        tot["n"] += 1; t = k.split("|")[0]; per.setdefault(t, [0, 0, 0])
        per[t][0] += 1
        if miss[f] < 10.0: tot["in_rig"] += 1; per[t][1] += 1
        elif lag: tot["lag"] += 1
        else: tot["out_rig"] += 1
        if smiss[f] < 10.0: tot["in_sol"] += 1; per[t][2] += 1
print(sys.argv[1].split("/")[-1], tot)
print("per task (pops, in reach by rig miss, in reach by solver miss):", {t: v for t, v in per.items() if v[1] != v[2]})
