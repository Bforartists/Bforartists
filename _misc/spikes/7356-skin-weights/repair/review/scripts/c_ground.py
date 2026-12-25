# Issue #7356 review C: how far away on the ground (sideways and forward, feet at height 0) before
# it shows? Native operator only. Also the same with the points in another order.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
out = {}
for s in os.environ.get("ONLY", "").split() or ["arm_shape", "arm_inward", "biped_light", "hand_realistic", "quad_dog", "biped_heavy", "head_stylized", "body_male_realistic"]:
    V, P, B = subject(s); size = float(np.ptp(V, axis=0).max()); r = out[s] = {}
    ob, ao = build(V, P, B); W0 = native(ob, ao); J = joints(s, ao)
    o0, a0 = None, None
    def rec(lab, W):
        o, a = build(V, P, B); d = bend_diff(o, W, W0, a, J)
        r[lab] = dict(cmp(W, W0), bend_max_pct=round(100 * d[0] / size, 3), bend_p99_pct=round(100 * d[1] / size, 3), empty=int((W.sum(1) <= 0).sum()))
        print("@@ %-20s %-14s" % (s, lab), r[lab], flush=True)
    for d in (.5, 1, 2, 4.1, 5, 10, 20, 50, 100):
        ob, ao = build(V, P, B, Matrix.Translation((d, d * .8, 0))); rec("ground %g" % d, native(ob, ao))
    perm = np.random.default_rng(1).permutation(len(V)); inv = np.argsort(perm)
    order = np.random.default_rng(2).permutation(len(P))
    ob, ao = build(V[perm], [[int(inv[i]) for i in P[k]] for k in order], B); rec("shuffled order", native(ob, ao)[inv])
save("c_ground.json", out)
