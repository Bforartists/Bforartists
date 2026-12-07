import sys, os, time; sys.dont_write_bytecode=True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import search_grid as G, myrank as M
fi = {f: i for i, f in enumerate(G.ALLF)}
for cfg, tail, o, expect in ((dict(relband=None, pivot_good=0.01, carry2_frac=0.5), M.TAIL_OLD, (), 153), (dict(relband=(0.4,2.5), pivot_good=0.01, carry2_frac=0.5), M.TAIL_NEW, ("carry2","pivot","mixed","shape"), 178),
                              (dict(relband=(0.4,2.5), pivot_good=0.01, carry2_frac=0.5), M.TAIL_OLD, ("carry2","pivot","mixed","shape"), 176), (dict(relband=None, pivot_good=0.01, carry2_frac=0.5), M.TAIL_OLD, ("present",), 169)):
    X,T,V,h,e,r = G.tensor(cfg); full = list(o)+[f for f in tail if f not in o]
    t0=time.time()
    for _ in range(200): s = G.evaluate(X,T,V,h,e,r,[fi[f] for f in full])
    print(cfg, o, s.tolist(), int(s.sum()), "expect", expect, "ms/order %.2f" % ((time.time()-t0)/200*1000), "J,C", X.shape)
