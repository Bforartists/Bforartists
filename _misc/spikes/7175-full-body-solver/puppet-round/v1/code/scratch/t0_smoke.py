import sys, os, time, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import puppet as pp
W = os.path.dirname(HERE)
R = pp.Rig(os.path.join(HERE, "maps", "rigify__biped_light.json"), os.path.join(W, "tmp"))
S = R.S
print("height", R.height, "scale", R.scale, "K", R.K, "hinge", {k: np.round(v, 2).tolist() for k, v in zip(S.names, S.hinge_axis_loc) if S.is_hinge[S.idx[k]]} if False else "")
# rest check: puppet joints vs deform bones at rest
dist, ang = R.shift(R.rest_pose())
print("rest shift max mm", dist.max() * 1e3, "ang max", ang.max())
probe = pp.MeshProbe(R); probe.set_rest()
print("probe verts", sum(len(i["dom_j"]) for i in probe.items), "unmapped", sum(int((i["dom_j"] < 0).sum()) for i in probe.items))
print("rest mesh meas", probe.measure(R.rest_pose()))
solver = R.make_solver()
for name in ("reach", "crouch", "step", "twist", "knee"):
    for mode in ("fk", "ik"):
        R.reset_pose(mode)
        sc = pp.scenario(R, name, 0.5)
        t0 = time.perf_counter(); pose, pins, ms, _ = pp.solve_drag(R, solver, sc); t1 = time.perf_counter()
        rep = pp.solver_report(R, pose, pins, sc)
        fit = R.fit(pose, mode)
        dist, ang = R.shift(pose)
        mm = probe.measure(pose)
        nz = [i for i in range(S.N) if not S.is_end[i]]
        print("%-7s %s solver ms med %.1f | %s" % (name, mode, np.median(ms), {k: round(v, 2) for k, v in rep.items()}))
        print("    fit updates %d settled %s change %s ms/upd %.1f" % (fit["updates"], fit["settled"], [round(x, 3) for x in fit["change_mm"]], np.mean(fit["ms_update"])))
        worst = np.argsort(-dist)[:4]
        print("    joint shift max %.2f mm med %.2f | angle max %.1f med %.1f | worst %s | mesh puppet max %.1f p95 %.1f floor max %.1f" % (dist.max() * 1e3, np.median(dist) * 1e3, ang[nz].max(), np.median(ang[nz]), [(S.names[i], round(dist[i] * 1e3, 1)) for i in worst], mm["puppet_vs_rig"]["max"], mm["puppet_vs_rig"]["p95"], mm["bone_rigid_vs_rig"]["max"]))
