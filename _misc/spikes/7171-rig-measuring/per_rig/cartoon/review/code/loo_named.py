"""Reviewer: leave-one-rig-out among a few NAMED rules only (choose on 8 rigs, score the 9th; ties -> min/mean/max), and LOO for the body-control gate. Output results/loo_named.txt"""
import numpy as np, rk
lines = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s); lines.append(s)
TAIL = "nall,depth,state,pivotv,ratio"
SETS = {
    "{RC, RD}": {"RC": rk.RC, "RD": rk.RD},
    "{V0, V2, RC, RD}": {"V0": rk.V0, "V2": rk.V2, "RC": rk.RC, "RD": rk.RD},
    "{V0, V2, RC, RD, RDp, RC+mixed<pivot}": {"V0": rk.V0, "V2": rk.V2, "RC": rk.RC, "RD": rk.RD,
        "RDp": "ik,carry,pivot,present,mixed,shape,dof,nmoved," + TAIL, "RCm": "present,ik,carry,mixed,pivot,dof,nmoved,nall,shape,depth,state,pivotv,ratio"},
}
for sn, R in SETS.items():
    M = {n: np.array([rk.score(k, o)[0] for k in rk.RIGS]) for n, o in R.items()}
    P("\n== choose among %s" % sn)
    for n, v in M.items(): P("   %-4s %s  all9 %d" % (n, " ".join("%3d" % x for x in v), v.sum()))
    tot_min = tot_mean = tot_max = 0
    for i, k in enumerate(rk.RIGS):
        tr = {n: v.sum() - v[i] for n, v in M.items()}; b = max(tr.values()); sel = [n for n in tr if tr[n] == b]
        h = [M[n][i] for n in sel]; tot_min += min(h); tot_mean += np.mean(h); tot_max += max(h)
        P("   held %-8s chosen %-16s held-out score %s" % (k, ",".join(sel), h))
    P("   sum held-out: min %d mean %.1f max %d" % (tot_min, tot_mean, tot_max))
# body gate
P("\n== body control gate (fraction of the best coverage a candidate needs; then fewest rig bones dragged)")
G = [0.85, 0.9, 0.93, 0.95, 0.96, 0.97, 0.98, 1.0]
B = {g: np.array([int(rk.body_pick(rk.load(k), g) == rk.load(k)["body_truth"]) for k in rk.RIGS]) for g in G}
for g, v in B.items(): P("   gate %.2f  %s  right %d/9" % (g, " ".join(str(x) for x in v), v.sum()))
tmin = tmean = 0
for i, k in enumerate(rk.RIGS):
    tr = {g: v.sum() - v[i] for g, v in B.items()}; b = max(tr.values()); sel = [g for g in tr if tr[g] == b]
    h = [B[g][i] for g in sel]; tmin += min(h); tmean += np.mean(h)
    P("   held %-8s chosen gates %s -> held-out right %s" % (k, sel, h))
P("   LOO body right: min %d mean %.2f of 9" % (tmin, tmean))
open(rk.OUT + "loo_named.txt", "w").write("\n".join(lines) + "\n")
