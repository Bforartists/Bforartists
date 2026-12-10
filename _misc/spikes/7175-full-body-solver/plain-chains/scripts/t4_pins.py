"""Test 4: pins while dragging (A, B, C4). Pin one end (a foot / limb B), drag another end (hand) and the root (hips). Pinned point movement on the puppet and on the rig."""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/scripts"))
import plain as pl, subjects as sj, numpy as np, json
subj = sys.argv[sys.argv.index("--") + 1]; cfg = sj.CFG[subj]
R, m, g, p = pl.make_rig(subj, tag="_pins"); solver = sj.setup(R, cfg); S = R.S
rng = np.random.default_rng(23)
if subj in ("A", "B"):
    jobs = [("pin one foot, drag other hand", cfg["pin_one"], cfg["hand2"], cfg["mount2"], "reach"),
            ("pin one foot, drag hips", cfg["pin_one"], cfg["hips"], None, "body"),
            ("pin both feet, drag hand", cfg["anchor"], cfg["hand"], cfg["mount"], "reach"),
            ("pin both feet, drag hips", cfg["anchor"], cfg["hips"], None, "body")]
else:  # C4
    jobs = [("pin limb B, drag limb A end", cfg["pin_one"], cfg["end"], cfg["mount"], "reach"),
            ("pin limb B, drag root", cfg["pin_one"], cfg["root"], None, "body")]
out = dict(subject=subj, jobs={})
for name, pinned, dragged, mount, kind in jobs:
    dj = S.idx[dragged]; rows = []
    if kind == "reach":
        L = sj.path_len(R, mount, dragged); tg = pl.reach_targets(S.P0[S.idx[mount]], L, 12, rng, 0.25, 0.9)
    else:
        tg = []
        for i in range(12):
            d = rng.normal(size=3); d /= np.linalg.norm(d); d[2] = -abs(d[2]) * 0.8   # mostly down, as a crouch
            tg.append(S.P0[dj] + d * float(rng.uniform(0.04, 0.14)))
    for t in tg:
        pl.reset(R); r = pl.drag(R, solver, R.rest_pose(), dj, t, pinned)
        row = {k: v for k, v in r.items() if k not in ("puppet_pose", "rig_P", "pins")}
        row["target_mm_from_press"] = float(np.linalg.norm(t - S.P0[dj]) * 1e3)
        if subj == "C4" and kind == "body":
            row["target_to_pinned_B2_mm"] = float(np.linalg.norm(t - S.P0[S.idx["B2"]]) * 1e3); row["geometrically_reachable"] = bool(row["target_to_pinned_B2_mm"] <= 0.98 * 500.0)
        rows.append(row)
    summ = {k: pl.stats([r[k] for r in rows]) for k in ("puppet_miss_mm", "rig_miss_mm", "puppet_pin_max_mm", "rig_pin_move_mm", "fit_joint_mm")}
    if subj == "C4" and kind == "body":
        rr = [r for r in rows if r["geometrically_reachable"]]
        print("   C4 root drag: reachable targets %d/12 (distance to pinned B2 head <= 0.98 x (root1 + B1 length = 500 mm)); miss on those: max %.2f median %.2f" % (len(rr), max([r["rig_miss_mm"] for r in rr] or [0]), float(np.median([r["rig_miss_mm"] for r in rr] or [0]))))
        out["c4_root_reachable_subset"] = dict(n=len(rr), miss_mm=pl.stats([r["rig_miss_mm"] for r in rr]), pin_move_mm=pl.stats([r["rig_pin_move_mm"] for r in rr]))
    out["jobs"][name] = dict(dragged=dragged, pinned_parts=pinned, rows=rows, summary=summ, n_miss_over_5mm=sum(1 for r in rows if r["rig_miss_mm"] > 5))
    print(subj, name, "pin move puppet max %.3f rig max %.3f | miss max %.1f median %.1f | n miss>5mm: %d/12" % (summ["puppet_pin_max_mm"]["max"], summ["rig_pin_move_mm"]["max"], summ["rig_miss_mm"]["max"], summ["rig_miss_mm"]["median"], out["jobs"][name]["n_miss_over_5mm"]))
pl.dump(pl.W + "results/t4_pins_%s.json" % subj, out)
