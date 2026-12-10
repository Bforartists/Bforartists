"""Review test 8: is the C4 root-drag shortfall (and the A chest-drag miss) the reach defect 5.12, or the solver rule that the dragged ball joint keeps
its press orientation (hold_dragged, preset press_e)? Same drags with the rule on (default) and off. usage: <C4.blend> -- c4  |  <A.blend> -- chest"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/review/scripts"))
from variants import *
K_ = args()[0]
R, m = build("hold_" + K_); S = R.S; ix = S.idx
if K_ == "c4":
    R.map["pins"]["parts"]["limbB"] = ["B2", "B3", "B3.tip"]; pinned = ["limbB"]; dj = ix["root1"]
    B2 = S.P0[ix["B2"]]; rng = np.random.default_rng(7); T = []
    while len(T) < 12:
        d = rng.normal(size=3); d /= np.linalg.norm(d); p = S.P0[dj] + d * rng.uniform(0.05, 0.25)
        if np.linalg.norm(p - B2) <= 0.98 * 0.5: T.append(("root to %s" % np.round(p, 3).tolist(), p))
    watch = [ix["B2"], ix["B3"], ix["B3.tip"]]
else:
    for k, v in FEET.items(): R.map["pins"]["parts"][k] = list(v)
    R.map["pins"]["orient"] = list(FEET_ORIENT); pinned = ["footL", "footR"]; dj = ix[AJ("Spine2")]; P = S.P0[dj]
    T = [(l, P + np.array(d)) for l, d in (("chest forward 150", (0, -0.15, 0)), ("chest back 100", (0, 0.1, 0)), ("chest sideways 120", (0.12, 0, 0)),
                                           ("chest down 200", (0, 0, -0.2)), ("chest up 50", (0, 0, 0.05)), ("chest bow 250", (0, -0.2, -0.15)))]
    watch = [ix[j] for j in FOOT_JOINTS]
out = dict(kind=K_, rows=[])
for rule, kw in (("default (hold_dragged on)", {}), ("hold_dragged off", dict(hold_dragged=False))):
    solver = R.make_solver(**kw); miss = []
    for label, t in T:
        zero_pose(R); r = drag(R, solver, dj, t, pinned)
        row = dict(rule=rule, target=label, dist_mm=float(np.linalg.norm(t - S.P0[dj]) * 1e3), rig_miss_mm=r["miss"], pinned_moved_mm=mm(r["J1"][watch], r["J0"][watch]))
        if K_ == "c4": row["root_bone_turned_deg"] = bend_change(local_rots(R), {n: np.eye(3) for n in local_rots(R)})["root1"]
        out["rows"].append(row); miss.append(r["miss"])
        print("HOLD", K_, rule, "| %-34s dist %5.0f | miss %7.2f mm | pinned moved %.3f mm %s" % (label[:34], row["dist_mm"], r["miss"], row["pinned_moved_mm"],
              ("| root bone turned %.1f deg" % row["root_bone_turned_deg"]) if K_ == "c4" else ""))
    print("HOLD SUMMARY", K_, rule, "miss max %.2f median %.2f mm" % (max(miss), float(np.median(miss))))
dump(RV + "out/s8_holddrag_%s.json" % K_, out)
