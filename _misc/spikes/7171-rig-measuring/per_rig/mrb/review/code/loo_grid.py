"""Leave-one-rig-out over the exhaustive grid (thresholds x tail x order). Jack and Jill form one fold. Output: results/loo.txt (stdout)."""
import sys, os, pickle
import numpy as np
T = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tmp")
L = sys.argv[1] if len(sys.argv) > 1 else "4"
S = np.load(os.path.join(T, "grid_scores_L%s.npz" % L))["S"].astype(np.int32)
I = pickle.load(open(os.path.join(T, "grid_index_L%s.pkl" % L), "rb"))
CF, TL, OR, RN = I["CFGS"], I["TAILS"], I["ORDERS"], I["RIGN"]
nC, nT, nO, nR = S.shape
olen = np.array([len(o) for o in OR])
FOLDS9 = [[r] for r in RN]
FOLDS8 = [["sky"], ["rigify"], ["mixamo"], ["cartoon"], ["bm_jack", "bm_jill"], ["mrb"], ["doll"], ["rain"]]
def cfgname(c): return "rel %s piv %.3f" % (("off" if c["relband"] is None else "%.2g-%.2g" % c["relband"]), c["pivot_good"])
def loo(folds, cmask, tmask, label):
    """cmask/tmask: which configurations / tails are in the search space"""
    print("\n## %s  (search space: %d threshold configs x %d tails x %d orders)" % (label, cmask.sum(), tmask.sum(), nO))
    tot_pick = tot_min = tot_max = 0; tot_mean = 0.0; den = 0
    for f in folds:
        ri = [RN.index(r) for r in f]; tr = [i for i in range(nR) if i not in ri]
        train = S[:, :, :, tr].sum(-1); test = S[:, :, :, ri].sum(-1)
        train = np.where(cmask[:, None, None] & tmask[None, :, None], train, -1)
        mx = train.max(); tied = np.argwhere(train == mx)
        # deterministic pick: shortest order, then first threshold config, then first tail, then first order
        key = sorted(tied.tolist(), key=lambda t: (olen[t[2]], t[0], t[1], t[2]))[0]
        tv = test[tuple(np.array(tied).T)]
        pv = int(test[tuple(key)])
        tot_pick += pv; tot_min += int(tv.min()); tot_max += int(tv.max()); tot_mean += float(tv.mean()); den += 22 * len(f)
        print("  hold out %-16s train best %3d (%5d tied) -> test picked %2d / %2d  [tied range %d..%d, mean %.1f]  picked: %s, tail %s, order %s" % (
            "+".join(f), mx, len(tied), pv, 22 * len(f), tv.min(), tv.max(), tv.mean(), cfgname(CF[key[0]]), TL[key[1]], ",".join(OR[key[2]]) or "(frozen)"))
    print("  LOO total: picked %d / %d; over tied choices min %d, mean %.1f, max %d" % (tot_pick, den, tot_min, tot_mean, tot_max))
    return tot_pick
allC = np.ones(nC, bool); allT = np.ones(nT, bool)
inv_c = np.array([(c["relband"] == (0.4, 2.5) and c["pivot_good"] == 0.01) for c in CF]); old_t = np.array([t == "old" for t in TL]); new_t = ~old_t
print("in-sample check: MrB rule", S[np.argmax(inv_c), TL.index("new"), OR.index(("carry2", "pivot", "mixed", "shape"))].tolist(), "sum", S[np.argmax(inv_c), TL.index("new"), OR.index(("carry2", "pivot", "mixed", "shape"))].sum())
print("in-sample best of whole grid:", S.sum(-1).max(), "; number of (cfg,tail,order) reaching it:", int((S.sum(-1) == S.sum(-1).max()).sum()))
loo(FOLDS9, inv_c, old_t, "A. investigator's setting: thresholds fixed (rel 0.4-2.5, pivot 1%), old tail, 9 folds (Jack and Jill separate)")
loo(FOLDS8, inv_c, old_t, "B. same, Jack+Jill one fold")
loo(FOLDS8, inv_c, allT, "C. thresholds fixed, tail chosen too, Jack+Jill one fold")
loo(FOLDS8, allC, allT, "D. thresholds, tail and order all chosen on the training rigs, Jack+Jill one fold  <== the honest number")
loo(FOLDS9, allC, allT, "E. as D but 9 folds (Jack and Jill separate, leaks)")
# dev-trained -> held-out
tr = [RN.index(r) for r in ("sky", "rigify", "mixamo")]; te = [i for i in range(nR) if i not in tr]
train = S[:, :, :, tr].sum(-1); test = S[:, :, :, te].sum(-1); mx = train.max(); tied = np.argwhere(train == mx); tv = test[tuple(np.array(tied).T)]
print("\n## F. trained on the 3 development rigs only, tested on the 6 held-out rigs: train best %d (%d tied), held-out test range %d..%d, mean %.1f of 132 (frozen 92, MrB rule 117)" % (mx, len(tied), tv.min(), tv.max(), tv.mean()))
