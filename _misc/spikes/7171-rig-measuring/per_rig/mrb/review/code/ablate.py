"""Ablations and simpler rules, with the reviewer's own ranking code. Output: results/ablate.txt (stdout)."""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import myrank as M
rigs = [M.Rig(tag, k) for tag, k in M.RIGS]
TN, TO = M.TAIL_NEW, M.TAIL_OLD
def order(prefix, tail): return list(prefix) + [f for f in tail if f not in prefix]
R = dict(relband=(0.4, 2.5)); A0 = dict(relband=None)
tests = [
 ("MrB rule", R, order(["carry2", "pivot", "mixed", "shape"], TN)),
 ("  - without carry2", R, order(["pivot", "mixed", "shape"], TN)),
 ("  - without pivot", R, order(["carry2", "mixed", "shape"], TN)),
 ("  - without mixed", R, order(["carry2", "pivot", "shape"], TN)),
 ("  - without shape", R, order(["carry2", "pivot", "mixed"], TN)),
 ("  - relative test off (abs only)", A0, order(["carry2", "pivot", "mixed", "shape"], TN)),
 ("  - old tail (rigid carry kept)", R, order(["carry2", "pivot", "mixed", "shape"], TO)),
 ("  - band 0.5-2.0", dict(relband=(0.5, 2.0)), order(["carry2", "pivot", "mixed", "shape"], TN)),
 ("  - band 0.3-3.0", dict(relband=(0.3, 3.0)), order(["carry2", "pivot", "mixed", "shape"], TN)),
 ("  - band 0.25-4.0", dict(relband=(0.25, 4.0)), order(["carry2", "pivot", "mixed", "shape"], TN)),
 ("  - pivot 0.5 %", dict(relband=(0.4, 2.5), pivot_good=0.005), order(["carry2", "pivot", "mixed", "shape"], TN)),
 ("  - pivot 2 %", dict(relband=(0.4, 2.5), pivot_good=0.02), order(["carry2", "pivot", "mixed", "shape"], TN)),
 ("  - carry2 0.3", dict(relband=(0.4, 2.5), carry2_frac=0.3), order(["carry2", "pivot", "mixed", "shape"], TN)),
 ("  - carry2 0.9", dict(relband=(0.4, 2.5), carry2_frac=0.9), order(["carry2", "pivot", "mixed", "shape"], TN)),
 ("  - shape -> present", R, order(["carry2", "pivot", "mixed", "present"], TN)),
 ("  + present first", R, order(["present", "carry2", "pivot", "mixed", "shape"], TN)),
 ("doll rule R", A0, order(["ik", "carry", "pivot", "mixed", "shape", "dof"], TO)),
 ("doll rule R + relative test", R, order(["ik", "carry", "pivot", "mixed", "shape", "dof"], TO)),
 ("doll rule R + relative test, carry->carry2", R, order(["ik", "carry2", "pivot", "mixed", "shape", "dof"], TN)),
 ("cartoon rule R", A0, order(["present"], TO)),
 ("cartoon rule R + relative test", R, order(["present"], TO)),
 ("cartoon rule R + relative test, carry->carry2", R, order(["present"], TN[:1] + ["carry2"] + TN[1:])),
 ("simple S1: rel|abs; pivot, mixed, shape; rest frozen without rigid carry", R, order(["pivot", "mixed", "shape"], TN)),
 ("simple S2: rel|abs; pivot, mixed, present; rest frozen without rigid carry", R, order(["pivot", "mixed", "present"], TN)),
 ("simple S3: rel|abs; present, pivot, mixed, shape; rest", R, order(["present", "pivot", "mixed", "shape"], TN)),
 ("simple S4: rel|abs; carry2, pivot, mixed, present, shape; rest", R, order(["carry2", "pivot", "mixed", "present", "shape"], TN)),
 ("simple S5: abs only; carry2, pivot, mixed, shape; rest", A0, order(["carry2", "pivot", "mixed", "shape"], TN)),
]
base = None
for name, kw, o in tests:
    per = []; rows_all = {}
    for r in rigs:
        A, B, rows = M.score(r, r.features(**kw), o); per.append((r.k, A, B)); rows_all[r.k] = rows
    if base is None: base = rows_all
    tot = sum(x[1] for x in per); totB = sum(x[2] for x in per)
    held = sum(x[1] for x in per if x[0] not in ("sky", "rigify", "mixamo"))
    gl = []
    for k in rows_all:
        for a, b in zip(base[k], rows_all[k]):
            if a["A"] != b["A"]: gl.append(("+" if b["A"] else "-") + k + ":" + a["joint"])
    print("%-75s A %3d (held-out %3d) B %3d | %s | vs MrB rule: %s" % (name, tot, held, totB, " ".join("%d" % x[1] for x in per), " ".join(gl) if gl else "same joints"))
