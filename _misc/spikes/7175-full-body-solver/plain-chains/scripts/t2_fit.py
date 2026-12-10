"""Test 2: drag fit. Drag the chain end to 12 targets inside reach from rest (anchor pinned, and root free). Mesh and joints measured on the rig after write-back."""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/scripts"))
import plain as pl, subjects as sj, numpy as np, json
AA = sys.argv[sys.argv.index("--") + 1:]; subj = AA[0]; strict = len(AA) > 1 and AA[1] == "strict"; cfg = sj.CFG[subj]
R, m, g, p = pl.make_rig(subj, merged_root=not strict, tag="_fit"); solver = sj.setup(R, cfg)
S = R.S; rng = np.random.default_rng(11)
end = cfg.get("hand", cfg.get("end")); mount = cfg["mount"]; L = sj.path_len(R, mount, end)
targets = pl.reach_targets(S.P0[S.idx[mount]], L, 12, rng, 0.25, 0.92)
out = dict(subject=subj, end=end, mount=mount, reach_m=L, n_targets=len(targets), runs={})
def run(label, pinned):
    rows = []
    pl.reset(R)
    for t in targets:
        pl.reset(R); pose = R.rest_pose()
        P_mesh0 = pl.mesh_pts(R)
        r = pl.drag(R, solver, pose, S.idx[end], t, pinned)
        # real mesh vs puppet-skinned mesh is not part of this test; keep: miss, fit
        rows.append(dict(target_from_mount_mm=float(np.linalg.norm(t - S.P0[S.idx[mount]]) * 1e3), **{k: v for k, v in r.items() if k not in ("puppet_pose", "rig_P", "pins")}))
    keys = ["puppet_miss_mm", "rig_miss_mm", "fit_joint_mm", "fit_angle_deg", "puppet_pin_max_mm", "rig_pin_move_mm", "ms_per_move"]
    summ = {k: pl.stats([r[k] for r in rows if k in r]) for k in keys}
    summ["n_fit_not_settled"] = sum(1 for r in rows if not r["fit_settled"])
    out["runs"][label] = dict(rows=rows, summary=summ)
run("anchor_pinned", cfg["anchor"])
run("nothing_pinned", [])
out["map"] = "strict" if strict else "merged"
pl.dump(pl.W + "results/t2_fit_%s%s.json" % (subj, "_strict" if strict else ""), out)
for k, v in out["runs"].items(): print(subj, k, json.dumps({kk: (round(vv["max"], 3), round(vv["median"], 3)) if isinstance(vv, dict) and vv else vv for kk, vv in v["summary"].items()}))
