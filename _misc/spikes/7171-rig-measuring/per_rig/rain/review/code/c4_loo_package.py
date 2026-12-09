"""Claim 4: leave-one-rig-out for the investigator's package as on/off switches {gate, lever} on the published order.
On every training set the choice is scored; ties are averaged on the held-out rig."""
import sys, itertools; sys.path.insert(0, ".")
import rv, c2_rescore as C
keys = [k for t, k in rv.RIGS]
combos = {}
for g, l in itertools.product((0, 1), (0, 1)):
    order = C.GATE if g else rv.ORD_V2
    combos[(g, l)] = [rv.score(t, k, C.ranker(order, bool(l)))[0] for t, k in rv.RIGS]
groups = [["mixamo"], ["rigify"], ["sky"], ["bm_jack", "bm_jill"], ["cartoon"], ["doll"], ["mrb"], ["rain"]]
L = ["combo (gate, lever) -> per rig %s" % keys]
for c, v in combos.items(): L.append("  %s %s = %d" % (c, v, sum(v)))
tot = 0
for grp in groups:
    idx = [keys.index(k) for k in grp]; tr = [i for i in range(9) if i not in idx]
    best = max(sum(v[i] for i in tr) for v in combos.values()); ch = [c for c, v in combos.items() if sum(v[i] for i in tr) == best]
    s = sum(sum(combos[c][i] for i in idx) for c in ch) / len(ch); tot += s
    L.append("  fold %-16s chosen %s held-out %.2f" % ("+".join(grp), ch, s))
L.append("LOO total %.2f (in-sample with both on: %d; published order alone: %d)" % (tot, sum(combos[(1, 1)]), sum(combos[(0, 0)])))
open(rv.OUT + "c4_loo_package.txt", "w").write("\n".join(L)); print("\n".join(L))
