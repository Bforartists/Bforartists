# Issue #7356 review F: edge cases of the repairs, split seams, what is left after "skip own", and
# how much "skip own" changes a character that stands at the origin.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
H0 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(H0), "methods"))
from rlib import *
import native_repaired as nr
out = {}
def put(k, v): out[k] = v; print("@@", k, v, flush=True)
V, P, B = arm_shape(); n = len(V)
ob, ao = build(V, P, B); W0 = native(ob, ao)
# stale group
ob, ao = build(V, P, B); g = ob.vertex_groups.new(name="fore"); g.add(list(range(n)), .9, "REPLACE")
before = weights(ob, ao)[:, 1].min(); nr.compute_weights(ob, ao); put("stale group kept", dict(before=before, **cmp(weights(ob, ao), W0)))
# a stray, very small triangle: does it hurt the healthy arm?
for e in (1e-3, 1e-6, 1e-9, 1e-12, 1e-14, 1e-16):
    V2 = np.vstack([V, [[e, 0, 0], [0, e, 0], [0, 0, e]]]); P2 = P + [[n, n + 1, n + 2]]
    ob, ao = build(V2, P2, B); Wn = native(ob, ao)
    ob, ao = build(V2, P2, B); r = nr.compute_weights(ob, ao); W = weights(ob, ao)
    put(f"stray triangle {e:g}", dict(today_empty=int((Wn.sum(1) <= 0).sum()), arm=cmp(W[:n], W0), msg=r["message"]))
# subdivision: triangles judged on the cage, solved on the limit surface
for k in (1, .1, .05, .03, .02, .015, .01, .005):
    res = {}
    for lab in ("today", "method"):
        ob, ao = build(V, P, B, Matrix.Scale(k, 4)); ob.modifiers.new("s", "SUBSURF")
        if lab == "today": W = native(ob, ao)
        else: r = nr.compute_weights(ob, ao); W = weights(ob, ao); res["f"] = r["scale_factor"]
        if k == 1 and lab == "today": Ws = W
        res[lab] = cmp(W, np.minimum(Ws, 1)); res[lab + " empty"] = int((W.sum(1) <= 0).sum())
    put(f"subdivided arm x{k}", res)
# fully covered arm: capped sleeve, all repair switches
c = np.repeat(V.reshape(-1, 16, 3).mean(1), 16, 0); SV = np.vstack([V, c + (V - c) * 1.3]); SV[n:, 0] = (SV[n:, 0] - .35) * 1.05 + .35
SP = P + [[i + n for i in p] for p in P]
for o in (dict(), dict(pieces=False), dict(fill=False), dict(scale=False, fill=False), dict(pieces=False, fill=False)):
    ob, ao = build(SV, SP, B); r = nr.compute_weights(ob, ao, o); W = weights(ob, ao)
    put(f"covered arm {o}", dict(msg=r["message"], arm=cmp(W[:n], W0), sleeve=cmp(W[n:], W0), empty=int((W.sum(1) <= 0).sum())))
# split seams: a hand cut along every third face group
V, P, B = subject("hand_realistic", quant=True); size = float(np.ptp(V, axis=0).max())
VS, PS, new = V.tolist(), [], {}
half = [np.mean([V[i][0] for i in p]) * 40 // 1 % 2 for p in P]
for h, p in zip(half, P):
    if h: p = [new.setdefault(i, len(V) + len(new)) for i in p]
    PS.append(p)
VS = np.array(V.tolist() + [V[i].tolist() for i in new]); used = sorted({i for p in PS for i in p}); m = {i: k for k, i in enumerate(used)}
VS = VS[used]; PS = [[m[i] for i in p] for p in PS]
truth = None
for lab, off in (("origin", (0, 0, 0)), ("ground 8,8,0", (8, 8, 0)), ("8,8,8", (8, 8, 8))):
    ob, ao = build(VS, PS, B, Matrix.Translation(off)); A = arrays(ob, ao)
    if truth is None: truth = heat(*A, own="skippos", ft=np.float64)[0]
    r = {}
    for nme, kw in (("today", {}), ("skip own", dict(own="skip")), ("skip same place", dict(own="skippos"))):
        W, i = heat(*A, **kw); r[nme] = dict(cmp(W, truth), cold=i["cold"], singular=i.get("singular", False), empty=int((W.sum(1) <= 0).sum()))
    r["native"] = cmp(native(ob, ao), truth)
    put(f"split seams hand {lab}", r)
# what remains after skip own: bones that tie
for s, off in (("hand_realistic", (8, 8, 0)), ("biped_heavy", (8, 8, 0)), ("biped_heavy", (100, 100, 0))):
    V, P, B = subject(s, quant=True)
    ob, ao = build(V, P, B); a = heat(*arrays(ob, ao), own="skip", ft=np.float64, solve=False)[1]
    ob, ao = build(V, P, B, Matrix.Translation(off)); b = heat(*arrays(ob, ao), own="skip", solve=False)[1]
    d = (a["S"] != b["S"]).any(1); put(f"left after skip own {s} {off}", dict(points_with_other_heating_bones=int(d.sum()), of_those_tied=int(((a["S"].sum(1) > 1) | (b["S"].sum(1) > 1))[d].sum()), cold=(a["cold"], b["cold"])))
# how much does change 1 alter a character at the origin?
for s in ("body_male_realistic",):
    V, P, B = subject(s); size = float(np.ptp(V, axis=0).max())
    ob, ao = build(V, P, B); W, i = heat(*arrays(ob, ao), own="skip"); Wn = native(ob, ao)
    ob, ao = build(V, P, B); bd = bend_diff(ob, W, Wn, ao, joints(s, ao)); put(f"change 1 at the origin {s}", dict(cmp(W, Wn), bend_pct=[round(100 * x / size, 3) for x in bd]))
save("f_edges_%s.json" % ("patched" if "patched" in sys.argv else "delivered"), out)
