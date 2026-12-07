"""Claim 4: gate rule recomputed with the reviewer's own harness, at every order and every position, plus leave-one-rig-out.
LOO: the rule family is chosen on the training rigs (best training sum), scored on the left-out rig. Ties among chosen candidates are averaged
(expected score of a random pick among equally good choices), so no tie-break can favour the held-out rig. Jack and Jill are left out together."""
import sys, itertools, json
sys.path.insert(0, ".")
import rv
OUT = rv.OUT
keys = [k for t, k in rv.RIGS]
def ins(order, feat, pos):
    ks = order.split(","); ks.insert(pos, feat); return ",".join(ks)
def per_rig(order):
    return [rv.score(t, k, rv.lex(order))[0] for t, k in rv.RIGS]
lines = []
# 1) gate directly before nall in each of the six orders
lines.append("== gate inserted directly before nall, per order (rigs: %s)" % " ".join(keys))
for vn, o in rv.VARS.items():
    base = per_rig(o); g = per_rig(ins(o, "gate", o.split(",").index("nall")))
    lines.append("%-34s base %s =%d | +gate %s =%d | delta %s" % (vn, base, sum(base), g, sum(g), [b - a for a, b in zip(base, g)]))
# 2) candidate family for LOO
fam = {}
for vn, o in rv.VARS.items():
    fam[(vn, None)] = per_rig(o)
    for p in range(len(o.split(",")) + 1):
        fam[(vn, p)] = per_rig(ins(o, "gate", p))
groups = [["mixamo"], ["rigify"], ["sky"], ["bm_jack", "bm_jill"], ["cartoon"], ["doll"], ["mrb"], ["rain"]]
def loo(family, label):
    tot = 0.0; detail = []
    for grp in groups:
        idx = [keys.index(k) for k in grp]; tr = [i for i in range(9) if i not in idx]
        best = max(sum(v[i] for i in tr) for v in family.values())
        chosen = [c for c, v in family.items() if sum(v[i] for i in tr) == best]
        test = sum(sum(family[c][i] for i in idx) for c in chosen) / len(chosen)
        tot += test; detail.append("%s:%.2f(%d tied)" % ("+".join(grp), test, len(chosen)))
    lines.append("LOO %-58s total %.2f  | %s" % (label, tot, " ".join(detail)))
    return tot
lines.append("\n== leave-one-rig-out (Jack+Jill together), held-out score summed over the 8 folds, max 198")
loo({c: v for c, v in fam.items() if c[0] == "V1 shape first (published v2)" and c[1] is None}, "fixed published v2 order (no choice)")
loo({c: v for c, v in fam.items() if c[0] == "V1 shape first (published v2)"}, "published order, gate position (or none) chosen on training")
loo({c: v for c, v in fam.items() if c[1] is None}, "six orders, no gate (order chosen on training)")
loo(fam, "six orders x gate position (or none) chosen on training")
pos_nall = {c: v for c, v in fam.items() if c[1] is None or c[1] == rv.VARS[c[0]].split(",").index("nall")}
loo(pos_nall, "six orders, with/without gate-before-nall chosen on training")
open(OUT + "c4_gate.txt", "w").write("\n".join(lines)); print("\n".join(lines))
json.dump({"%s|%s" % c: v for c, v in fam.items()}, open(OUT + "c4_gate_family.json", "w"), indent=0)
