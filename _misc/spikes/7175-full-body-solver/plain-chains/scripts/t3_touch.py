"""Test 3: touch. A press with no movement on every joint, from user-style start poses. Max mesh vertex move (mm).
usage: -- <subject> [strict]"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/scripts"))
import plain as pl, subjects as sj, rigtools as rt, puppet as pp, numpy as np, json
A = sys.argv[sys.argv.index("--") + 1:]; subj = A[0]; strict = len(A) > 1 and A[1] == "strict"; cfg = sj.CFG[subj]
R, m, g, p = pl.make_rig(subj, merged_root=not strict, tag="_touch"); solver = sj.setup(R, cfg); S = R.S
rng = np.random.default_rng(5); starts = pl.user_starts(R, rng)
out = dict(subject=subj, map="strict (frozen format: fk root + translate)" if strict else "merged root (my plan override)", variants={})
for vname, pinned in (("nothing_pinned", []), ("anchor_pinned", cfg["anchor"])):
    rows = []
    for label, setter in starts:
        pl.reset(R); setter(); R.vl.update()
        snap = rt.snap_all(R); mesh0 = pl.mesh_pts(R); J0 = pl.joints(R)
        worst = 0.0; worst_j = None; jw = 0.0; per = []
        pose0 = R.read_pose()[0]
        clamp_deg = float(max(rot_ for rot_ in [0.0]))
        for j in range(S.N):
            rt.restore_all(R, snap)
            pose = R.read_pose()[0]
            sess = pp.DragSession(R, solver, "fk", pinned=pinned).press(pose, j)
            sess.move(pose.P[j].copy()); sess.release()
            mm = pl.maxmm(pl.mesh_pts(R), mesh0); jm = pl.maxmm(pl.joints(R), J0)
            per.append(mm)
            if mm > worst: worst, worst_j = mm, S.names[j]
            jw = max(jw, jm)
        rt.restore_all(R, snap)
        # what the plain read of this start loses (no drag at all): read pose, write pose, no solver
        pose = R.read_pose()[0]; sess = pp.DragSession(R, solver, "fk", pinned=[]).press(pose, 0); sess.pose = pose; sess.release()
        readwrite = pl.maxmm(pl.mesh_pts(R), mesh0); rt.restore_all(R, snap)
        rows.append(dict(start=label, worst_mesh_mm=worst, worst_joint=worst_j, median_mesh_mm=float(np.median(per)), worst_joint_move_mm=jw, read_write_only_mesh_mm=readwrite))
    out["variants"][vname] = dict(rows=rows, worst_overall_mm=max(r["worst_mesh_mm"] for r in rows), n_starts=len(rows),
                                  n_over_1mm=sum(1 for r in rows if r["worst_mesh_mm"] > 1.0), n_over_0p1mm=sum(1 for r in rows if r["worst_mesh_mm"] > 0.1))
tagn = "strict" if strict else "merged"
pl.dump(pl.W + "results/t3_touch_%s_%s.json" % (subj, tagn), out)
for k, v in out["variants"].items():
    print(subj, tagn, k, "worst %.3f mm" % v["worst_overall_mm"], "starts >1mm: %d/%d" % (v["n_over_1mm"], v["n_starts"]))
    for r in v["rows"]:
        if r["worst_mesh_mm"] > 0.05: print("   ", r["start"], "%.3f" % r["worst_mesh_mm"], r["worst_joint"], "readwrite %.3f" % r["read_write_only_mesh_mm"])
