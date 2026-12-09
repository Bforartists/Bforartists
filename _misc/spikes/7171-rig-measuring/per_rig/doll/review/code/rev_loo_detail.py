"""REVIEW: details for the doll held out, and the structure claim with and without the doll (grid G6)."""
import sys, os, json, statistics
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rev_loo as L, rev_score as RS
rows = L.grid(L.F6, L.T6)
train = [k for k in RS.RIGS if k != "doll"]
tr = sorted(((sum(s[k] for k in train), o, s) for o, s in rows), key=lambda t: -t[0])
best = tr[0][0]
print("doll held out: best training sum", best)
for t, o, s in tr:
    if t >= best - 1: print("  train %d  doll %2d  cartoon %2d jill %2d mrb %2d  %s" % (t, s["doll"], s["cartoon"], s["bm_jill"], s["mrb"], o))
def pos(o, f): return o.split(",").index(f)
for excl in ([], ["doll"], ["doll", "cartoon"]):
    keep = [k for k in RS.RIGS if k not in excl]
    def tot(s): return sum(s[k] for k in keep)
    A = [tot(s) for o, s in rows if pos(o, "pivot") < pos(o, "shape") and pos(o, "mixed") < pos(o, "shape")]
    B = [tot(s) for o, s in rows if not (pos(o, "pivot") < pos(o, "shape") and pos(o, "mixed") < pos(o, "shape"))]
    C = [tot(s) for o, s in rows if pos(o, "pivot") < pos(o, "shape") and pos(o, "mixed") > pos(o, "shape")]
    print("without %-16s pivot&mixed<shape: n %d mean %.2f max %d | others: n %d mean %.2f max %d | pivot<shape<mixed: mean %.2f max %d" % (excl, len(A), statistics.mean(A), max(A), len(B), statistics.mean(B), max(B), statistics.mean(C), max(C)))
# which joints decide between R and the best order without the doll
o_best = tr[0][1].split(",") + L.T6
for k in RS.RIGS:
    a = RS.score(k, o_best, True)[1]; b = RS.score(k, L.R, True)[1]
    if len(a) != len(b) or a != b: print(k, "best-without-doll misses", a, "\n      R misses", b)
