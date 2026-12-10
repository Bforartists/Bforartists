"""Test 5: drag the middle of a chain (elbow, mid tail) and the root. Does the rest follow? End point movement, root movement, bend per joint."""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/scripts"))
import plain as pl, subjects as sj, numpy as np, json
subj = sys.argv[sys.argv.index("--") + 1]; cfg = sj.CFG[subj]
R, m, g, p = pl.make_rig(subj, tag="_pp"); solver = sj.setup(R, cfg); S = R.S
dirs = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}
if subj in ("A", "B"): mid, root, end = cfg["elbow"], cfg["hips"], cfg["hand"]; anchors = {"feet pinned": cfg["anchor"], "nothing pinned": []}; amp = 0.08
else: mid, root, end = cfg["mid"], cfg["root"], cfg["end"]; anchors = {"root pinned": cfg["anchor"], "nothing pinned": []}; amp = 0.10 if subj != "C3" else 0.08
leaves = [j for j in S.names if j.endswith(".tip")]
out = dict(subject=subj, mid=mid, root=root, end=end, amplitude_m=amp, jobs={})
def rot_deg(pose): return np.degrees(np.linalg.norm(pose.rv, axis=1))
def unit(v): return v / np.linalg.norm(v)
def perp_dirs(v):
    a = unit(v); ref = np.array([0, 0, 1.0]) if abs(a[2]) < 0.9 else np.array([1.0, 0, 0]); u1 = unit(np.cross(a, ref)); u2 = unit(np.cross(a, u1)); return [u1, -u1, u2, -u2]
tip_part = None
if subj not in ("A", "B"):
    leafj = S.names[S.idx[end]-1]; R.map["pins"]["parts"]["endpin"] = [end]
for what, dname in (("mid", mid), ("root", root), ("end", end)):
    for aname, pinned in list(anchors.items()) + ([("end pinned", ["endpin"])] if (what == "root" and subj not in ("A", "B")) else []):
        if what == "root" and aname == "root pinned": continue
        if what == "end" and subj in ("A", "B"): continue
        rows = []
        dj = S.idx[dname]
        if what == "mid":
            Pp = S.P0[S.parent[dj]]; v = S.P0[dj] - Pp; l = np.linalg.norm(v)
            cands = [("arc%d" % k, Pp + l * (unit(v) * np.cos(np.radians(35)) + u * np.sin(np.radians(35)))) for k, u in enumerate(perp_dirs(v))]
        elif what == "root" and aname == "end pinned":
            toward = unit(S.P0[S.idx[end]] - S.P0[dj]); cands = [("toward end 0.10", S.P0[dj] + toward * 0.10)]
            for k, u in enumerate(perp_dirs(toward)[:2]): cands.append(("toward end 0.10 + side 0.03", S.P0[dj] + toward * 0.10 + u * 0.03))
        elif what == "root":
            ds = {k: d for k, d in dirs.items() if not (subj in ("A", "B") and k == "+z")}
            cands = [(k, S.P0[dj] + np.array(d, float) * amp) for k, d in ds.items()]
        else:
            Pp = S.P0[S.idx[mount0]] if False else S.P0[0]
            cands = [(k, S.P0[dj] + np.array(d, float) * amp) for k, d in dirs.items()]
        for dn, t in cands:
            pl.reset(R); pose = R.rest_pose()
            r = pl.drag(R, solver, pose, dj, t, pinned)
            pz = r["puppet_pose"]; Pr = r["rig_P"]
            disp = np.linalg.norm(Pr - S.P0, axis=1) * 1e3
            rd = rot_deg(pz)
            changed = {S.names[i]: round(float(rd[i]), 2) for i in range(S.N) if rd[i] > 0.3 and not S.is_end[i]}
            rows.append(dict(dir=dn, target_moved_mm=float(np.linalg.norm(t - S.P0[dj]) * 1e3), rig_miss_mm=r["rig_miss_mm"], end_moved_mm=float(disp[S.idx[end]]), root_moved_mm=float(disp[0]),
                             max_leaf_moved_mm=float(max(disp[S.idx[l]] for l in leaves)), n_joints_moved_over_1mm=int((disp > 1).sum()), n_joints=S.N,
                             bend_deg=changed, fit_joint_mm=r["fit_joint_mm"], pin_move_mm=r.get("rig_pin_move_mm")))
        key = "drag %s (%s) | %s" % (what, dname, aname)
        out["jobs"][key] = rows
        print(subj, key, "miss max %.2f median %.2f | end moved %.0f..%.0f | root moved %.0f..%.0f | joints moved >1mm %d..%d of %d | pin move max %s" % (
            max(r["rig_miss_mm"] for r in rows), float(np.median([r["rig_miss_mm"] for r in rows])), min(r["end_moved_mm"] for r in rows), max(r["end_moved_mm"] for r in rows), min(r["root_moved_mm"] for r in rows), max(r["root_moved_mm"] for r in rows),
            min(r["n_joints_moved_over_1mm"] for r in rows), max(r["n_joints_moved_over_1mm"] for r in rows), S.N, "%.3f" % max((r["pin_move_mm"] or 0) for r in rows)))
pl.dump(pl.W + "results/t5_pushpull_%s.json" % subj, out)
