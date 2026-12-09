import sys; sys.path.insert(0,'.')
import orders as O
RULE = "carry2,pivot,mixed,shape".split(",")
V0 = O.FALL
for var in ("base","bothw"):
    t = O.load(var)
    a = O.score(t, V0, detail=True); b = O.score(t, RULE, detail=True)
    print("#### table", var, " (V0 order -> RULE order)")
    for k in O.RIGN:
        ma = {x[0] for x in a[k][1]}; mb = {x[0] for x in b[k][1]}
        gains = sorted(ma - mb, key=lambda j: [x[0] for x in a[k][1]].index(j)); loss = sorted(mb - ma)
        print("  %-8s V0 %2d -> rule %2d | gained %s | lost %s | still missed %s" % (k, a[k][0], b[k][0], gains, loss, sorted(ma & mb)))
    print("  TOTAL V0", O.tot({k: a[k] for k in a}), "rule", O.tot({k: b[k] for k in b}), "held-out(6): V0", O.tot({k:a[k] for k in a}, O.RIGN[3:]), "rule", O.tot({k:b[k] for k in b}, O.RIGN[3:]))
t = O.load("bothw"); b = O.score(t, RULE, detail=True)
print("rule misses mrb:", b["mrb"][1])
