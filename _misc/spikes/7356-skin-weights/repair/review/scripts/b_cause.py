# Issue #7356 review B: which part of the ray test makes place and size matter? Independent numpy
# restatement, checked against the native operator, with one thing changed at a time.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
out = {}
VAR = [("today", {}), ("skip own", {"own": "skip"}), ("skip same place", {"own": "skippos"}),
       ("offset 1e-4", {"start_mode": 1e-4}), ("offset 1e-3", {"start_mode": 1e-3}),
       ("double precision", {"ft": np.float64})]
for s in os.environ.get("ONLY", "").split() or ["arm_shape", "arm_inward", "biped_light", "hand_realistic", "quad_dog", "biped_heavy", "head_stylized"]:
    V, P, B = subject(s, quant=True); size = float(np.ptp(V, axis=0).max()); out[s] = {}
    truth = None
    for lab, off, k in (("origin", (0, 0, 0), 1), ("x10", (0, 0, 0), 10), ("ground 8,8,0", (8, 8, 0), 1), ("all axes 8,8,8", (8, 8, 8), 1), ("100,100,0", (100, 100, 0), 1)):
        ob, ao = build(V, P, B, Matrix.Translation(off) @ Matrix.Scale(k, 4)); A = arrays(ob, ao); J = joints(s, ao)
        Wn = native(ob, ao); ref_ob, ref_ao = build(V, P, B)
        if truth is None:
            truth = heat(*A, own="skip", ft=np.float64)[0]
        r = out[s][lab] = {"native vs intended": dict(cmp(Wn, truth), bend_pct=[round(100 * x / size, 3) for x in bend_diff(ref_ob, Wn, truth, ref_ao, J)])}
        for name, kw in VAR:
            W, i = heat(*A, **kw)
            r[name] = dict(cmp(W, truth), own_only=i["own_only"], other=i["other"], cold=i["cold"], bend_max_pct=round(100 * bend_diff(ref_ob, W, truth, ref_ao, J)[0] / size, 3))
            if name == "today":
                r["model vs native"] = cmp(W, Wn)
            if name == "skip own":
                r[name]["other hits nearer than 1% of the way"] = sum(b[2] < .01 * b[3] for b in i["blockers"])
        print("@@", s, lab); [print("     %-20s" % a, b, flush=True) for a, b in r.items()]
    save("b_cause.json", out)
