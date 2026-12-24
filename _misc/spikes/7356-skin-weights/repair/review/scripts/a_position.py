# Issue #7356 review A: native operator only. Same character at many places and sizes, moved on the
# objects and in the data; exact (rounding free) moves; repeat runs. Prints one json line per case.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
tag = sys.argv[-1]
subs = os.environ.get("ONLY", "").split() or ["arm_shape", "arm_inward", "biped_light", "hand_realistic", "quad_dog", "biped_heavy", "head_stylized", "body_male_realistic"]
out = {}
for s in subs:
    V, P, B = subject(s); size = float(np.ptp(V, axis=0).max()); r = out[s] = {"n": len(V), "size": size}
    ob, ao = build(V, P, B); W0 = native(ob, ao); r["empty"] = int((W0.sum(1) <= 0).sum()); J = joints(s, ao); r["joints"] = J
    ob, ao = build(V, P, B); W1 = native(ob, ao); r["repeat"] = float(np.abs(W0 - W1).max())
    np.save(os.path.join(HERE, "tmp", f"W0_{s}_{tag}.npy"), W0)
    if tag == "single":
        continue
    def run(label, off, k, mode, V=V, B=B, ref=None):
        ref = W0 if ref is None else ref
        if mode == "object":
            o, a = build(V, P, B, Matrix.Translation(off) @ Matrix.Scale(k, 4)); W = native(o, a)
        else:
            off = np.array(off); o, a = build(V * k + off, P, [[n, h * k + off, t * k + off, p] for n, h, t, p in B]); W = native(o, a)
        # bend measured on the character at its own place and size
        o, a = build(V, P, B)
        bd = bend_diff(o, W, ref, a, J)
        r[f"{label}|{mode}"] = dict(cmp(W, ref), empty=int((W.sum(1) <= 0).sum()), bend_max_pct=round(100 * bd[0] / size, 3), bend_p99_pct=round(100 * bd[1] / size, 3), bend_mean_pct=round(100 * bd[2] / size, 4))
        return W
    for m in ("object", "data"):
        run("move 10,7,3", (10, 7, 3), 1, m); run("x10", (0, 0, 0), 10, m); run("x8", (0, 0, 0), 8, m)
        run("x2", (0, 0, 0), 2, m)
    for d in (.25, .5, 1, 2, 3, 5, 10, 20, 50, 100, 1000):
        run(f"side {d}", (d, 0, 0), 1, "object")
    Vq, _, Bq = subject(s, quant=True)
    o, a = build(Vq, P, Bq); Wq = native(o, a)
    run("EXACT move 8,8,8", (8, 8, 8), 1, "object", Vq, Bq, Wq); run("quantised vs plain", (0, 0, 0), 1, "object", Vq, Bq)
    print("@@", s, json.dumps(r), flush=True)
save(f"a_position_{tag}.json", out)
