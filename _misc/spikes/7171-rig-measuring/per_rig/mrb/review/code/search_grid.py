"""Exhaustive order search (orders of up to 4 of the investigator's 18 features, then a fixed tail) for every threshold configuration,
so that leave-one-rig-out can choose the thresholds too. Writes tmp/grid_scores.npz: scores[cfg, tail, order, rig] (A strict per rig).
usage: python search_grid.py [maxlen=4]"""
import sys, os, itertools, time, pickle
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import myrank as M
MAXLEN = int(sys.argv[1]) if len(sys.argv) > 1 else 4
F18 = ["ik", "carry", "carry2", "pivot", "dof", "mixed", "nmoved", "nall", "shape", "depth", "nout", "nout0", "nextra", "state", "pivotv", "ratio", "nkidsfrac", "anc"]
ALLF = F18 + ["present"]
CFGS = [dict(relband=rb, pivot_good=pg, carry2_frac=cf) for rb in (None, (0.5, 2.0), (0.4, 2.5), (0.3, 3.0), (0.25, 4.0)) for pg in (0.005, 0.01, 0.02) for cf in (0.5,)]
TAILS = {"old": M.TAIL_OLD, "new": M.TAIL_NEW}
ORDERS = [()] + [o for l in range(1, MAXLEN + 1) for o in itertools.permutations(F18, l)]
rigs = [M.Rig(tag, k, with_guess=False) for tag, k in M.RIGS]
RIGN = [r.k for r in rigs]

def tensor(cfg):
    rows = []
    for ri, r in enumerate(rigs):
        F = r.features(**cfg); idx = {n: i for i, n in enumerate(r.names)}
        for jr in r.joint_rows:
            L = [] if (jr["virtual"] or not jr["tb"] or jr["tb"] not in idx) else F.get(idx[jr["tb"]], [])
            rows.append((ri, L, jr["tc"]))
    J = len(rows); C = max(1, max(len(L) for _, L, _ in rows))
    X = np.full((J, C, len(ALLF)), np.inf); T = np.zeros((J, C), bool); V = np.zeros((J, C), bool)
    has = np.zeros(J, bool); empty_ok = np.zeros(J, bool); rig = np.zeros(J, int)
    for j, (ri, L, tc) in enumerate(rows):
        rig[j] = ri; has[j] = len(L) > 0; empty_ok[j] = (tc is None)
        for c, f in enumerate(L):
            X[j, c] = [f[n] for n in ALLF]; T[j, c] = f["ctrl"] == tc; V[j, c] = True
    return X, T, V, has, empty_ok, rig

def evaluate(X, T, V, has, empty_ok, rig, cols):
    mask = V.copy()
    for n, c in enumerate(cols):
        col = np.where(mask, X[:, :, c], np.inf)
        mask &= col == col.min(1, keepdims=True)
        if n % 3 == 2 and (mask.sum(1) <= 1).all(): break
    pick = mask.argmax(1)
    ok = np.where(has, T[np.arange(len(pick)), pick], empty_ok)
    return np.bincount(rig, weights=ok, minlength=len(rigs)).astype(np.int8)

if __name__ == "__main__":
    fi = {f: i for i, f in enumerate(ALLF)}
    S = np.zeros((len(CFGS), len(TAILS), len(ORDERS), len(rigs)), np.int8)
    t0 = time.time()
    for ci, cfg in enumerate(CFGS):
        X, T, V, has, empty_ok, rig = tensor(cfg)
        for ti, (tn, tail) in enumerate(TAILS.items()):
            for oi, o in enumerate(ORDERS):
                full = list(o) + [f for f in tail if f not in o]
                S[ci, ti, oi] = evaluate(X, T, V, has, empty_ok, rig, [fi[f] for f in full])
        print("cfg", ci, cfg, "done %.0fs" % (time.time() - t0), "best total", int(S[ci].sum(-1).max()), flush=True)
    np.savez_compressed(os.path.join(os.path.dirname(__file__), "..", "tmp", "grid_scores_L%d.npz" % MAXLEN), S=S)
    pickle.dump(dict(CFGS=CFGS, TAILS=list(TAILS), ORDERS=ORDERS, RIGN=RIGN), open(os.path.join(os.path.dirname(__file__), "..", "tmp", "grid_index_L%d.pkl" % MAXLEN), "wb"))
    print("saved")
