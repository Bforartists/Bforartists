"""stiffness analysis: which setting controls how much the un-pinned body trails. Cases: S1 T1 (hips pinned), S6 T1 (nothing pinned). Prints and saves a table."""
import sys
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/pins/scripts"))
import numpy as np, pinslib as pl, scen as sc
R, m = pl.make_rig(limits=True); S = R.S
SC = sc.scenarios(R); R.map["pins"]["parts"].update(sc.PARTS)
def springv(s, fac=(1, .3, .1, .03)):
    w = np.zeros(S.N)
    for n, t in pl.TIER.items(): w[S.idx[pl.mx(n)]] = s * fac[t]
    return w
def flat(k):
    v = np.ones(S.N); v[S.dof_joints] = k; return v
cfgs = []
cfgs.append(("D kit default (stiff off)", lambda o: pl.make_solver(R, o)))
for k in (1, 10, 100, 1e3, 1e4, 1e5, 1e6): cfgs.append(("flat stiff table k=%g, stiff on" % k, (lambda o, k=k: pl.make_solver(R, o, k=flat(k)))))
for k0 in (30, 300, 3000, 30000, 3e5, 3e6): cfgs.append(("centre-out k0=%g (x1,.3,.1,.03)" % k0, (lambda o, k0=k0: pl.make_solver(R, o, k=pl.kvec(R, k0)))))
for k0 in (3000, 3e5): cfgs.append(("centre-out k0=%g, stiff OFF (table ignored)" % k0, (lambda o, k0=k0: pl.make_solver(R, o, k=pl.kvec(R, k0), stiff=False))))
cfgs.append(("mu x100 (0.3), stiff off", lambda o: pl.make_solver(R, o, mu=0.3)))
cfgs.append(("w_drag 3 (x0.1), stiff off", lambda o: pl.make_solver(R, o, w_drag=3.0)))
cfgs.append(("root_w 300", lambda o: pl.make_solver(R, o, root_w=300.0)))
cfgs.append(("hold_orientation hips+spine w3000", lambda o: pl.make_solver(R, o, hold_joints=[S.idx[pl.mx(n)] for n in ("Hips", "Spine", "Spine1", "Spine2")], hold_w=3000.0)))
cfgs.append(("share group spine w3000", lambda o: pl.make_solver(R, o, share_groups=[[S.idx[pl.mx(n)] for n in ("Spine", "Spine1", "Spine2")]], share_w=3000.0)))
cfgs.append(("preset press_c (stiff on, no rules) k0=3000", lambda o: pl.make_solver(R, o, k=pl.kvec(R, 3000.0), preset="press_c")))
cfgs.append(("preset press_eh (hpos_w 3)", lambda o: pl.make_solver(R, o, preset="press_eh")))
for s in (1, 10, 100, 1e3, 1e4, 1e5): cfgs.append(("SPRING (copy) pos springs s=%g (x1,.3,.1,.03)" % s, (lambda o, s=s: pl.make_solver_x(R, o, spring=springv(s)))))
out = []
for sn, ti in (("S1", 0), ("S6", 0), ("S1", 1)):
    spec = SC[sn]; lab, dn, tgt = spec["targets"][ti]
    print("== %s target %s ==" % (sn, lab))
    for cn, fn in cfgs:
        solver = fn(spec["orient"]); pl.reset(R)
        rec, _, ar = pl.run_drag(R, solver, R.rest_pose(), S.idx[dn], tgt, spec["pinned"], undo_check=False)
        nm = rec["named_move_mm"]
        row = dict(scenario=sn, target=lab, config=cn, miss=rec["target_miss_mm"], head=nm["head"], chest=nm["chest"], hips=nm["hips"], handL=nm["handL"], footL=nm["footL"], footR=nm["footR"],
                   pin=rec["pin_move_max_mm"], exc=rec["limit_excess_max_deg"], nmoved=rec["n_joints_moved_over_5mm"], settled=rec["fit_settled"])
        out.append(row)
        print("%-52s miss %7.1f | head %5.0f chest %5.0f hips %4.0f handL %5.0f feet %4.0f/%4.0f | pin %.2f exc %.1f nmoved %d" % (cn, row["miss"], row["head"], row["chest"], row["hips"], row["handL"], row["footL"], row["footR"], row["pin"], row["exc"], row["nmoved"]), flush=True)
pl.dump(pl.W + "results/sweep_stiffness.json", out)
