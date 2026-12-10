"""second sweep: shape of the centre-out table (factors per tier) and the spring weights per tier. S1 T1, S1 T2 (hips pinned) and S6 T1."""
import sys
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/pins/scripts"))
import numpy as np, pinslib as pl, scen as sc
R, m = pl.make_rig(limits=True); S = R.S
SC = sc.scenarios(R); R.map["pins"]["parts"].update(sc.PARTS)
def springv(s, fac):
    w = np.zeros(S.N)
    for n, t in pl.TIER.items(): w[S.idx[pl.mx(n)]] = s * fac[t]
    return w
FACS = {"A(1,.1,.03,.01)": (1, .1, .03, .01), "B(1,.03,.01,.003)": (1, .03, .01, .003), "C(1,.01,.003,.001)": (1, .01, .003, .001), "D(1,.003,.001,.0003)": (1, .003, .001, .0003)}
cfgs = []
for fn, f in FACS.items():
    for k0 in (1000, 3000, 10000, 30000, 100000):
        cfgs.append(("rot k0=%g %s" % (k0, fn), (lambda o, k0=k0, f=f: pl.make_solver(R, o, k=pl.kvec(R, k0, f)))))
for fn, f in {"s(1,.3,.1,.03)": (1, .3, .1, .03), "s(1,.1,.03,.01)": (1, .1, .03, .01), "s(1,.1,0,0)": (1, .1, 0, 0), "s(1,1,.1,0)": (1, 1, .1, 0)}.items():
    for s in (0.3, 1, 3, 10, 30):
        cfgs.append(("spring s=%g %s" % (s, fn), (lambda o, s=s, f=f: pl.make_solver_x(R, o, spring=springv(s, f)))))
out = []
for sn, ti in (("S1", 0), ("S1", 1), ("S6", 0)):
    spec = SC[sn]; lab, dn, tgt = spec["targets"][ti]
    print("== %s %s ==" % (sn, lab))
    for cn, fn in cfgs:
        solver = fn(spec["orient"]); pl.reset(R)
        rec, _, ar = pl.run_drag(R, solver, R.rest_pose(), S.idx[dn], tgt, spec["pinned"], undo_check=False)
        nm = rec["named_move_mm"]
        out.append(dict(scenario=sn, target=lab, config=cn, miss=rec["target_miss_mm"], **{k: nm[k] for k in ("head", "chest", "hips", "handL", "footL", "footR")}))
        print("%-40s miss %6.1f | head %4.0f chest %4.0f hips %4.0f handL %4.0f feet %4.0f/%4.0f" % (cn, rec["target_miss_mm"], nm["head"], nm["chest"], nm["hips"], nm["handL"], nm["footL"], nm["footR"]), flush=True)
pl.dump(pl.W + "results/sweep_stiffness2.json", out)
