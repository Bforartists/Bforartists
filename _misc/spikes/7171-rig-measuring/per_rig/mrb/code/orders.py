import pickle, itertools, sys
RIGN = ["sky","rigify","mixamo","cartoon","bm_jack","bm_jill","mrb","doll","rain"]
def load(v): return pickle.load(open("D:/bfa_spikes_work/7171-measure/per_rig/mrb/results/table_%s.pkl" % v,"rb"))
FALL = "ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio".split(",")
def score(tab, order, rigs=RIGN, detail=False):
    full = list(order) + [f for f in FALL if f not in order]
    res = {}
    for k in rigs:
        n = 0; miss = []
        for r in tab[k]:
            if r['virtual']: mc = None
            elif r['cands']:
                best = min(r['cands'], key=lambda c: tuple(c['f'][o] for o in full)); mc = best['ctrl']
            else: mc = None
            ok = (mc == r['tc']); n += ok
            if not ok: miss.append((r['joint'], r['tc'], mc))
        res[k] = (n, miss) if detail else n
    return res
def tot(res, keys=RIGN): return sum((v[0] if isinstance(v, tuple) else v) for k, v in res.items() if k in keys)
if __name__ == "__main__":
    for v in ("base","rel","relw"):
        t = load(v); r = score(t, FALL); print(v, r, tot(r))
