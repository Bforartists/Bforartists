import sys, os
src = open((__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/quadruped/scripts/qvw.py")).read().split(chr(10) + "T = dict(tasks=")[0]
exec(compile(src, "qvw_head", "exec"))
# Q02 drags 1-2 equivalent: chest down with 4 paws pinned
four = pw("HL", "HR", "FL", "FR")
reset(); dj = B.j("chest"); a = R.joint_world()[0][dj]; m = MM * 1000
rng = np.random.default_rng(1)
ev = evs(smooth(a, a + (-0.30 * UP + 0.10 * FWD) * m, 40), 300)
rec = run_drag("chest", ev, pins=pinspec(four + [("hips", "loc")]), exact=False, cap_ms=250.0)
P = R.joint_world()[0]; Ps = np.asarray(rec["sess"].pose.P)
for s in ("fpaw_L", "fpaw_end_L", "fwr_L", "fel_L", "hpaw_end_L", "hpaw_L"):
    j = B.j(s); log("DBG", s, "rig-solver mm", round(float(np.linalg.norm(P[j] - Ps[j]) / MM), 1))
pb = R.pb["front_toe.L"]; log("DBG front_toe.L basis rot", tuple(round(x, 3) for x in pb.rotation_quaternion), "loc", tuple(round(x, 4) for x in pb.location))
for n in ("DEF-front_toe.L", "DEF-front_foot.L.001", "front_foot_fk.L", "MCH-front_toe.L"):
    b = R.pb[n]; log("DBG", n, "scale", tuple(round(x, 3) for x in b.scale), "len", round(b.length, 3), "head", tuple(round(x, 3) for x in b.head), "tail", tuple(round(x, 3) for x in b.tail))
log("DBG solver toe rv", np.round(rec["sess"].pose.rv[B.j("fpaw_L")], 3), "lo/hi", np.round(S.hlo[B.j("fpaw_L")], 2), np.round(S.hhi[B.j("fpaw_L")], 2))
log("DBG constraints on front_toe.L:", [(c.type, c.name, round(c.influence, 2)) for c in pb.constraints], "MCH:", [(c.type, round(c.influence, 2), getattr(c, "subtarget", "")) for c in R.pb["MCH-front_toe.L"].constraints])
log("DBG constraints on ORG/DEF toe:", [(c.type, getattr(c, "subtarget", ""), round(c.influence, 2)) for c in R.pb["DEF-front_toe.L"].constraints], [(c.type, getattr(c, "subtarget", "")) for c in R.pb["ORG-front_toe.L"].constraints])
