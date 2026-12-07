import sys, itertools, pickle, numpy as np, time
sys.path.insert(0,'.')
import orders as O
variant = sys.argv[1] if len(sys.argv) > 1 else "base"; L = int(sys.argv[2]) if len(sys.argv) > 2 else 4
tab = O.load(variant)
FEATS = ["ik","carry","carry2","pivot","dof","mixed","nmoved","nall","shape","depth","nout","nout0","nextra","state","pivotv","ratio","nkidsfrac","anc"]
BASEFALL = ["ik","carry","pivot","dof","mixed","nmoved","nall","shape","depth","state","pivotv","ratio"]
data = {}
for k in O.RIGN:
    js = []
    for r in tab[k]:
        if r['virtual'] or not r['cands']:
            js.append((None, r['tc'] is None or r['virtual'])); continue
        F = np.array([[c['f'][f] for f in FEATS] for c in r['cands']], float)
        T = np.array([c['ctrl'] == r['tc'] for c in r['cands']])
        js.append((F, T))
    data[k] = js
idx = {f: i for i, f in enumerate(FEATS)}
def evalorder(order):
    full = list(order) + [f for f in BASEFALL if f not in order]
    cols = [idx[f] for f in full][::-1]
    out = []
    for k in O.RIGN:
        n = 0
        for F, T in data[k]:
            if F is None: n += int(T); continue
            if len(F) == 1: n += int(T[0]); continue
            o = np.lexsort(tuple(F[:, c] for c in cols))
            n += int(T[o[0]])
        out.append(n)
    return out
if __name__ == "__main__":
    res = {}
    t0 = time.time()
    for l in range(1, L + 1):
        for order in itertools.permutations(FEATS, l):
            res[order] = evalorder(order)
        print("len", l, "done", time.time() - t0, flush=True)
    pickle.dump(res, open("D:/bfa_spikes_work/7171-measure/per_rig/mrb/results/search_%s_L%d.pkl" % (variant, L), "wb"))
    best = sorted(res.items(), key=lambda kv: -sum(kv[1]))[:15]
    for o, v in best: print(sum(v), v, o)
