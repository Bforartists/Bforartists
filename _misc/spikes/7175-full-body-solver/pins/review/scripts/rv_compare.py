"""Comparison of approaches on S1..S8 and N1..N10. usage: python rv_compare.py <lim|nolim> <approach,approach,...>
Writes out/cmp_<form>_<approach>.json (numbers) and .npz (joint positions and rotations for the pictures)."""
import sys, os, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import rv_core as C, rv_scen as SC

form = sys.argv[1]; names = sys.argv[2].split(",")
B = C.Body(form)
for name in names:
    t0 = time.time(); recs = []; arr = {k: [] for k in ("P0", "P1", "W0", "W1", "target", "pin_j")}
    def one(sname, lab, dname, tgt, parts, orient, pose):
        sol = C.make(B, name, orient=orient, drag=dname)
        p1, info = C.drag(B, sol, pose, dname, tgt, parts)
        r = C.measure(B, pose, p1, info); r.update(scen=sname, label=lab, drag=dname, parts=parts, orient=orient)
        if hasattr(sol, "stage_used"): r["stages"] = np.bincount(sol.stage_used, minlength=5)[1:].tolist()
        recs.append(r)
        arr["P0"].append(pose.P); arr["P1"].append(p1.P); arr["W0"].append(pose.W); arr["W1"].append(p1.W); arr["target"].append(info["target"])
        pj = [j for j, _ in info["pins"]]; arr["pin_j"].append(np.pad(np.array(pj, int), (0, 16 - len(pj)), constant_values=-1))
        return p1
    for sname, sc in list(SC.s_scen(B).items()) + list(SC.n_scen(B).items()):
        for lab, dname, tgt in sc["drags"]:
            one(sname, lab, dname, tgt, sc["parts"], sc["orient"], C.rest(B))
    pose = C.rest(B)
    for stp in SC.s8_steps(B, pose):
        lab, dname, tgt, parts, orient = stp(pose)
        pose = one("S8", lab, dname, tgt, parts, orient, pose)
    C.dump(C.RW + "out/cmp_%s_%s.json" % (form, name), dict(form=form, approach=name, records=recs, names=B.S.names))
    np.savez_compressed(C.RW + "out/cmp_%s_%s.npz" % (form, name), **{k: np.array(v) for k, v in arr.items()})
    print(form, name, "drags", len(recs), "s %.1f" % (time.time() - t0), flush=True)
