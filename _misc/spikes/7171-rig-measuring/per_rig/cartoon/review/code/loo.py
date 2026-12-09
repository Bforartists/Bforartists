"""Reviewer: leave-one-rig-out for rule families. A rule = (order of 8 prefix features, pivot_good). Tail fixed: nall,depth,state,pivotv,ratio, then insertion order.
Families:
  C  : 'present' first, the other 7 in any order            (the cartoon rule's family; RC is one member)
  D  : no 'present' feature, the other 7 in any order       (the doll rule's family; RD is one member)
  CD : 'present' anywhere among the 8                       (union)
For each held-out rig: pick the rules with the best A-strict sum on the other 8 (ties kept), score the held-out rig with each tied rule: min / mean / max.
Also leave-one-GROUP-out with Jack+Jill as one group (same rig design). Output results/loo.txt, results/loo.json"""
import itertools, json, sys, time
import numpy as np
import rk
PREFIX = ["present", "ik", "carry", "pivot", "dof", "mixed", "shape", "nmoved"]
TAIL = ["nall", "depth", "state", "pivotv", "ratio"]
ALLF = PREFIX + TAIL
PGS = [0.005, 0.01, 0.02, 0.04]

def build(k, pg, scen=None):
    """per rig: matrix of features for every candidate of every scored bone, + bone id + insertion index; truth index per bone"""
    f = rk.load(k); rows = []; bid = []; ins = []; ctrls = []; jb = []
    p = dict(pivot_good=pg)
    for j, m in f["jm"].items():
        if m["virtual"] or m["bone"] is None:
            jb.append((j, None, m["truth"])); continue
        b = len(jb); jb.append((j, b, m["truth"]))
        for i, s in enumerate(f["allq"].get(m["bone"]) or []):
            ft = rk.feats(f, m["bone"], s, p, scen)
            rows.append([ft[x] for x in ALLF]); bid.append(b); ins.append(i); ctrls.append(s["ctrl"])
    return dict(X=np.array(rows, float), bid=np.array(bid), ins=np.array(ins), ctrls=ctrls, jb=jb)

def score_order(B, cols):
    """cols: list of column indices (priority order). Returns A strict."""
    X = B["X"]
    if len(X) == 0: keys = []
    keys = [B["ins"]] + [X[:, c] for c in reversed(cols)] + [B["bid"]]
    idx = np.lexsort(keys)
    bsorted = B["bid"][idx]
    first = idx[np.r_[True, bsorted[1:] != bsorted[:-1]]]
    win = {int(B["bid"][i]): B["ctrls"][i] for i in first}
    A = 0
    for j, b, t in B["jb"]:
        mc = win.get(b) if b is not None else None
        A += (mc == t)
    return A

def all_scores(fam, scen=None, rigs=rk.RIGS):
    tailc = [ALLF.index(x) for x in TAIL]
    orders = []
    if fam == "C": orders = [("present",) + o for o in itertools.permutations(PREFIX[1:])]
    elif fam == "D": orders = list(itertools.permutations(PREFIX[1:]))
    elif fam == "CD": orders = list(itertools.permutations(PREFIX))
    S = {}
    for pg in PGS:
        Bs = {k: build(k, pg, scen) for k in rigs}
        for o in orders:
            cols = [ALLF.index(x) for x in o] + tailc
            S[(o, pg)] = np.array([score_order(Bs[k], cols) for k in rigs])
    return S

def loo(S, rigs=rk.RIGS, groups=None):
    keys = list(S); M = np.array([S[x] for x in keys])        # rules x rigs
    groups = groups or [[k] for k in rigs]
    out = []
    for g in groups:
        hi = [rigs.index(k) for k in g]; tr = [i for i in range(len(rigs)) if i not in hi]
        tsum = M[:, tr].sum(1); best = tsum.max(); sel = np.where(tsum == best)[0]
        h = M[sel][:, hi].sum(1)
        out.append(dict(held=g, train_best=int(best), n_tied=int(len(sel)), held_min=int(h.min()), held_mean=float(h.mean()), held_max=int(h.max()),
                        in_sample_best=int(M[:, hi].sum(1).max()), example=[list(keys[sel[0]][0]), keys[sel[0]][1]]))
    return out

if __name__ == "__main__":
    lines = []
    def P(*a):
        s = " ".join(str(x) for x in a); print(s, flush=True); lines.append(s)
    res = {}
    for fam in ("C", "D", "CD"):
        t0 = time.time(); S = all_scores(fam)
        tot = np.array([v.sum() for v in S.values()])
        P("\n== family %s: %d rules (orders x pivot_good %s), all-9 sum: best %d, median %d, worst %d  (%.0fs)" % (fam, len(S), PGS, tot.max(), np.median(tot), tot.min(), time.time() - t0))
        for name, grp in (("leave-one-rig-out", None), ("leave-one-group-out (Jack+Jill one group)", [["sky"], ["rigify"], ["mixamo"], ["cartoon"], ["bm_jack", "bm_jill"], ["mrb"], ["doll"], ["rain"]])):
            L = loo(S, groups=grp); res[(fam, name)] = L
            P("  %s" % name)
            P("    %-16s %6s %6s %8s %8s %8s %9s  example chosen rule" % ("held out", "train", "tied", "held min", "mean", "max", "in-sample"))
            for x in L:
                P("    %-16s %6d %6d %8d %8.2f %8d %9d  %s pg=%s" % ("+".join(x["held"]), x["train_best"], x["n_tied"], x["held_min"], x["held_mean"], x["held_max"], x["in_sample_best"], ",".join(x["example"][0]), x["example"][1]))
            P("    sum held-out: min %d  mean %.1f  max %d   (in-sample best per rig summed: %d; best single rule all 9: %d)" % (sum(x["held_min"] for x in L), sum(x["held_mean"] for x in L), sum(x["held_max"] for x in L), sum(x["in_sample_best"] for x in L), tot.max()))
        # where do RC and RD sit
        for nm, o in (("RC", rk.RC), ("RD", rk.RD)):
            pre = tuple(x for x in o.split(",") if x in PREFIX)
            if (pre, 0.01) in S: P("  %s in this family: all-9 %d, rank %d of %d" % (nm, S[(pre, 0.01)].sum(), int((tot > S[(pre, 0.01)].sum()).sum()) + 1, len(S)))
    json.dump({"%s|%s" % k: v for k, v in res.items()}, open(rk.OUT + "loo.json", "w"), indent=1)
    open(rk.OUT + "loo.txt", "w").write("\n".join(lines) + "\n")
