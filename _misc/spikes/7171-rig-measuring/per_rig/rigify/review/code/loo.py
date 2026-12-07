"""Leave-one-rig-out over rule families, thresholds included. Jack and Jill are one group (left out together): 8 folds, 198 joints.
python loo.py <truth> [families...]   -> results/loo_<truth>.txt / .json

A family is a set of configurations (orders, thresholds). For every fold the configuration(s) with the best training score are taken;
when several tie, the held-out score is the MEAN over the tied ones (expected score of a random pick among them), min and max are kept too."""
import sys, os, json, itertools, time, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv, truths

GROUPS = [["sky"], ["rigify"], ["mixamo"], ["cartoon"], ["bm_jack", "bm_jill"], ["mrb"], ["doll"], ["rain"]]
TAIL = ["nmoved", "nall", "depth", "state", "pivotv", "ratio"]
FEATS = ["ik", "carry", "pivot", "dof", "mixed", "nmoved", "nall", "shape", "depth", "state", "pivotv", "ratio", "present", "carry2"]
FI = {f: i for i, f in enumerate(FEATS)}

_JL = {}
def joint_lists(k, mode, twin, rel_band):
    """per joint: (tracked bone, virtual, feature matrix (n x len(FEATS)), par_ratio vector, carries, n_unlocked, ctrl names)"""
    ck = (k, mode, twin, rel_band)
    if ck in _JL: return _JL[ck]
    S, names, _ = rv.summaries(k, mode=mode, twin=twin, rel_band=rel_band)
    d, _ = rv.load(k); meta = d["meta"]; t = rv.truth_orig(k); ix = {n: i for i, n in enumerate(names)}
    out = []; seen = []
    for j in rv.JOINTS:
        tb = rv.map_truth_bone(meta, t[j]["bone"]); virtual = tb in seen; seen.append(tb)
        L = S[ix[tb]] if tb in ix else []
        F = np.array([[float(s["f"][f]) for f in FEATS] for s in L]) if L else np.zeros((0, len(FEATS)))
        out.append(dict(j=j, tb=tb, virtual=virtual, F=F, par=np.array([s["par_ratio"] for s in L]), carries=np.array([s["carries"] for s in L], bool),
                        nunl=np.array([s["n_unlocked"] for s in L]), ctrl=[s["ctrl"] for s in L]))
    _JL[ck] = out
    return out

def pick(jl, cfg):
    if jl["virtual"] or len(jl["ctrl"]) == 0: return None
    m = np.ones(len(jl["ctrl"]), bool)
    if cfg.get("helper"): m &= ~((~jl["carries"]) & (jl["nunl"] < cfg["helper"]))
    idx = np.where(m)[0]
    if len(idx) == 0: return None
    cols = [jl["F"][:, FI[f]] for f in cfg["order"]]
    if cfg.get("par_t") is not None: cols.insert(cfg.get("par_pos", 0), (jl["par"] > cfg["par_t"]).astype(float))
    for c in cols:
        v = c[idx]; idx = idx[v == v.min()]
        if len(idx) == 1: break
    b = idx[0]
    if cfg.get("excl") and cfg.get("par_t") is not None and jl["par"][b] > cfg["par_t"]: return None
    return jl["ctrl"][b]

def acc_sets(truth, k):
    t = truths.get(truth, k); out = []
    for j in rv.JOINTS:
        c = t[j]["ctrl"]; out.append(c if isinstance(c, (set, frozenset)) else {c})
    return out

def score_cfg(k, cfg, acc):
    jls = joint_lists(k, cfg.get("mode", "abs"), cfg.get("twin", 0.01), cfg.get("rel_band", (0.4, 2.5)))
    return sum(1 for jl, a in zip(jls, acc) if pick(jl, cfg) in a)

def O(s): return s.split(",")
V0 = O(rv.V0); V1 = O(rv.V1)
def perms(feats): return [list(p) + TAIL for p in itertools.permutations(feats)]
PT = [0.2, 0.35, 0.5, 0.65, 0.8, 0.95]
def fam(name):
    if name == "V0": return [dict(order=V0)]
    if name == "V1": return [dict(order=V1)]
    if name == "P":      # the investigator's parent rule on V0 or V1, every threshold
        return [dict(order=b, par_t=p, twin=tw, helper=h, excl=e) for b in (V0, V1) for p in PT for tw in (0.003, 0.01, 0.03) for h in (None, 1, 2, 3) for e in (False, True)]
    if name == "P_fixed1": return [dict(order=V1, par_t=0.5, twin=0.01, helper=2, excl=True)]
    if name == "P_fixed0": return [dict(order=V0, par_t=0.5, twin=0.01, helper=2, excl=True)]
    if name == "C": return [dict(order=["present"] + V0), dict(order=["present"] + V1)]
    if name == "C_fixed": return [dict(order=["present"] + V0)]
    if name == "D": return [dict(order=o) for o in perms(["ik", "carry", "pivot", "mixed", "shape", "dof"])]
    if name == "D_fixed": return [dict(order=O("ik,carry,pivot,mixed,shape,dof") + TAIL)]
    if name == "M": return [dict(order=o, mode="or_rel", rel_band=rb) for rb in ((0.4, 2.5), (0.25, 4.0), (0.5, 2.0)) for o in perms(["carry2", "pivot", "mixed", "shape", "ik", "dof"])]
    if name == "M_fixed": return [dict(order=O("carry2,pivot,mixed,shape,ik,dof") + TAIL, mode="or_rel", rel_band=(0.4, 2.5))]
    if name == "PC": return [dict(order=["present"] + b, par_t=p, par_pos=pos, helper=h, excl=e) for b in (V0, V1) for p in PT for pos in (0, 1) for h in (None, 2) for e in (False, True)]
    if name == "PD": return [dict(order=o, par_t=p, helper=h, excl=e) for o in perms(["ik", "carry", "pivot", "mixed", "shape", "dof"]) for p in (0.5, 0.8) for h in (None, 2) for e in (False, True)]
    if name == "PM": return [dict(order=o, mode="or_rel", rel_band=rb, par_t=p, helper=h, excl=e) for rb in ((0.4, 2.5), (0.25, 4.0)) for o in perms(["carry2", "pivot", "mixed", "shape", "ik", "dof"]) for p in (0.5, 0.8) for h in (None, 2) for e in (False, True)]
    # rules with their order FIXED as proposed, only the thresholds free
    if name == "P1": return [dict(order=V1, par_t=p, twin=tw, helper=h, excl=e) for p in PT for tw in (0.003, 0.01, 0.03) for h in (None, 1, 2, 3) for e in (False, True)]
    if name == "P0": return [dict(order=V0, par_t=p, twin=tw, helper=h, excl=e) for p in PT for tw in (0.003, 0.01, 0.03) for h in (None, 1, 2, 3) for e in (False, True)]
    if name == "M_thr": return [dict(order=O("carry2,pivot,mixed,shape,ik,dof") + TAIL, mode="or_rel", rel_band=rb) for rb in ((0.4, 2.5), (0.25, 4.0), (0.5, 2.0), (0.6, 1.6), (0.3, 3.0))]
    if name == "PC_thr": return [dict(order=["present"] + V0, par_t=p, par_pos=pos, twin=tw, helper=h, excl=e) for p in PT for pos in (0, 1) for tw in (0.003, 0.01, 0.03) for h in (None, 1, 2, 3) for e in (False, True)]
    if name == "PD_thr": return [dict(order=O("ik,carry,pivot,mixed,shape,dof") + TAIL, par_t=p, twin=tw, helper=h, excl=e) for p in PT for tw in (0.003, 0.01, 0.03) for h in (None, 1, 2, 3) for e in (False, True)]
    if name == "PM_thr": return [dict(order=O("carry2,pivot,mixed,shape,ik,dof") + TAIL, mode="or_rel", rel_band=rb, par_t=p, helper=h, excl=e) for rb in ((0.4, 2.5), (0.25, 4.0), (0.5, 2.0), (0.6, 1.6), (0.3, 3.0)) for p in PT for h in (None, 1, 2, 3) for e in (False, True)]
    raise KeyError(name)

def evaluate(fname, truth):
    cfgs = fam(fname); keys = rv.KEYS
    accs = {k: acc_sets(truth, k) for k in keys}
    M = np.array([[score_cfg(k, c, accs[k]) for k in keys] for c in cfgs])     # configs x rigs
    ki = {k: i for i, k in enumerate(keys)}
    folds = []; tot_mean = 0.0; tot_min = 0; tot_max = 0
    for g in GROUPS:
        te = [ki[k] for k in g]; tr = [i for i in range(len(keys)) if i not in te]
        sc = M[:, tr].sum(1); best = np.where(sc == sc.max())[0]
        held = M[best][:, te].sum(1)
        folds.append(dict(group=g, n_tied=int(len(best)), train=int(sc.max()), held_mean=float(held.mean()), held_min=int(held.min()), held_max=int(held.max()), example=cfgs[best[0]]))
        tot_mean += held.mean(); tot_min += held.min(); tot_max += held.max()
    insample = M.sum(1); bi = int(np.argmax(insample))
    return dict(family=fname, n_configs=len(cfgs), insample_best=int(insample.max()), insample_best_cfg=cfgs[bi], insample_best_per_rig=M[bi].tolist(),
                n_insample_best=int((insample == insample.max()).sum()), loo_mean=round(float(tot_mean), 2), loo_min=int(tot_min), loo_max=int(tot_max), folds=folds, M=M)

if __name__ == "__main__":
    truth = sys.argv[1] if len(sys.argv) > 1 else "orig"
    fams = sys.argv[2:] or ["V0", "V1", "P_fixed0", "P_fixed1", "C_fixed", "D_fixed", "M_fixed", "P0", "P1", "P", "C", "M_thr", "PC_thr", "PD_thr", "PM_thr", "D", "M", "PC", "PD", "PM", "ALL"]
    lines = ["truth %s. LOO: 8 folds (Jack+Jill one fold), 198 joints. held = expected score on the held-out rigs (mean over tied best configs), [min..max] over ties" % truth,
             "%-10s %7s %9s %10s %16s   per fold held-out (mean)" % ("family", "configs", "in-sample", "LOO held", "[min..max]")]
    allM = []; allC = []; out = {}
    for f in fams:
        t0 = time.time()
        if f == "ALL":
            # meta-family: every configuration of every family listed before
            class R: pass
            M = np.vstack(allM); cfgs = allC
            ki = {k: i for i, k in enumerate(rv.KEYS)}; tot = 0; mn = 0; mx = 0; folds = []
            for g in GROUPS:
                te = [ki[k] for k in g]; tr = [i for i in range(len(rv.KEYS)) if i not in te]
                sc = M[:, tr].sum(1); best = np.where(sc == sc.max())[0]; held = M[best][:, te].sum(1)
                tot += held.mean(); mn += held.min(); mx += held.max(); folds.append(dict(held_mean=float(held.mean())))
            r = dict(family="ALL", n_configs=len(cfgs), insample_best=int(M.sum(1).max()), loo_mean=round(float(tot), 2), loo_min=int(mn), loo_max=int(mx), folds=folds)
        else:
            r = evaluate(f, truth); allM.append(r["M"]); allC += fam(f)
        lines.append("%-10s %7d %9d %10.2f %16s   %s   (%.0fs)" % (f, r["n_configs"], r["insample_best"], r["loo_mean"], "[%d..%d]" % (r["loo_min"], r["loo_max"]),
                     " ".join("%.1f" % x["held_mean"] for x in r["folds"]), time.time() - t0))
        print(lines[-1], flush=True)
        r.pop("M", None); out[f] = r
    open(rv.REV + "results/loo_%s.txt" % truth, "w").write("\n".join(lines) + "\nfold order: " + " | ".join("+".join(g) for g in GROUPS) + "\n")
    json.dump(out, open(rv.REV + "results/loo_%s.json" % truth, "w"), indent=1, default=str)
