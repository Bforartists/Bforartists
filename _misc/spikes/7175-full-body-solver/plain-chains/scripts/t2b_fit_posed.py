"""Test 2b: the same drag from user-made start poses (rotations only), pose read from the rig first, relative write."""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/scripts"))
import plain as pl, subjects as sj, numpy as np, json
subj = sys.argv[sys.argv.index("--") + 1]; cfg = sj.CFG[subj]
R, m, g, p = pl.make_rig(subj, tag="_fitposed"); solver = sj.setup(R, cfg); S = R.S
rng = np.random.default_rng(77)
starts = [s for s in pl.user_starts(R, rng, n_rot=8, n_multi=6, n_loc=0, n_over=0) if s[0] != "rest" and not s[0].startswith("root")]
end = cfg.get("hand", cfg.get("end")); mount = cfg["mount"]; L = sj.path_len(R, mount, end); rows = []
for label, setter in starts:
    pl.reset(R); setter(); R.vl.update()
    pose = R.read_pose()[0]; Pm = pose.P[S.idx[mount]]
    t = pl.reach_targets(Pm, L, 1, rng, 0.3, 0.85)[0]
    r = pl.drag(R, solver, pose, S.idx[end], t, cfg["anchor"])
    rows.append(dict(start=label, **{k: v for k, v in r.items() if k not in ("puppet_pose", "rig_P", "pins")}))
keys = ["puppet_miss_mm", "rig_miss_mm", "fit_joint_mm", "fit_angle_deg", "rig_pin_move_mm"]
summ = {k: pl.stats([r[k] for r in rows if k in r]) for k in keys}
pl.dump(pl.W + "results/t2b_fit_posed_%s.json" % subj, dict(subject=subj, rows=rows, summary=summ))
print(subj, "posed starts", len(rows), {k: (round(v["max"], 3), round(v["median"], 3)) for k, v in summ.items() if v})
