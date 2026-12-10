"""Tests 4 (keys between poses) and 6 (keys): make two poses by dragging, key them (frame 1 and 21), measure pinned-point slip at in-between frames,
save the .blend and the measured positions. A second process (t6_check.py) reloads the file with no tool and compares."""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/scripts"))
import plain as pl, subjects as sj, numpy as np, json, bpy
AA = sys.argv[sys.argv.index("--") + 1:]; subj = AA[0]; big = len(AA) > 1 and AA[1] == "big"; SUF = "_big" if big else ""; cfg = sj.CFG[subj]
R, m, g, p = pl.make_rig(subj, tag="_keys"); solver = sj.setup(R, cfg); S = R.S
rng = np.random.default_rng(31)
pinned = cfg.get("pin_one") if subj in ("A", "B", "C4") else cfg["anchor"]
if subj in ("A", "B"): end1, end2_kind = cfg["hand2"], "hips"; mount1 = cfg["mount2"]
else: end1, mount1 = cfg.get("end"), cfg["mount"]
controls = [it[0] for it in R.plan("fk")]
sc = bpy.context.scene; sc.frame_start = 1; sc.frame_end = 21
out = dict(subject=subj, pinned_parts=pinned, controls=len(controls))
# pose 1 at frame 1
sc.frame_set(1); pl.reset(R)
L = sj.path_len(R, mount1, end1); t1 = pl.reach_targets(S.P0[S.idx[mount1]], L, 1, rng, 0.5, 0.8)[0]
pin_js = [S.idx[j] for pid in pinned for j in R.map["pins"]["parts"][pid]]
r1 = pl.drag(R, solver, R.rest_pose(), S.idx[end1], t1, pinned)
Pin_press = pl.joints(R)[pin_js].copy()      # note: after drag, pins are where the first drag left them (= rest place within fit error)
R.key_controls(controls, 1, switch_props=False)
J1 = pl.joints(R).copy()
# pose 2 at frame 21: a second drag from the keyed pose (re-read from the rig as the tool would)
sc.frame_set(21)
pose = R.read_pose()[0]
if subj in ("A", "B"):
    dj2 = S.idx[cfg["hips"] if subj in ("A", "B") else cfg["root"]]; t2 = pose.P[dj2] + (np.array([0.0, 0.0, -0.287]) if big else np.array([0.03, -0.04, -0.10]))
else:
    dj2 = S.idx[end1]; t2 = pl.reach_targets(S.P0[S.idx[mount1]], L, 1, rng, 0.5, 0.8)[0]
r2 = pl.drag(R, solver, pose, dj2, t2, pinned)
R.key_controls(controls, 21, switch_props=False)
J21 = pl.joints(R).copy()
out["pose1"] = dict(drag=end1, rig_miss_mm=r1["rig_miss_mm"], fit_joint_mm=r1["fit_joint_mm"], pin_move_mm=r1.get("rig_pin_move_mm"))
out["pose2"] = dict(drag=S.names[dj2], rig_miss_mm=r2["rig_miss_mm"], fit_joint_mm=r2["fit_joint_mm"], pin_move_mm=r2.get("rig_pin_move_mm"))
out["pose_distance_mm"] = dict(max_joint_between_pose1_and_pose2=float(np.linalg.norm(J21 - J1, axis=1).max() * 1e3), end_joint=float(np.linalg.norm(J21[S.idx[end1]] - J1[S.idx[end1]]) * 1e3))
# evaluate every frame
Jf = []; Mf = []
for f in range(1, 22):
    sc.frame_set(f); Jf.append(pl.joints(R).copy()); Mf.append(pl.mesh_pts(R).copy())
Jf = np.array(Jf); Mf = np.array(Mf)
ref = Jf[0][pin_js]
slip = [float(np.linalg.norm(Jf[i][pin_js] - ref, axis=1).max() * 1e3) for i in range(21)]
out["pinned_point_slip_mm_by_frame"] = slip
out["pinned_slip_in_between_max_mm"] = max(slip[1:20]); out["pinned_slip_at_key21_mm"] = slip[20]
# which pinned joint slips most
i_worst = int(np.argmax(slip[1:20])) + 1
per = np.linalg.norm(Jf[i_worst][pin_js] - ref, axis=1) * 1e3
out["worst_frame"] = i_worst + 1; out["worst_joint"] = S.names[pin_js[int(np.argmax(per))]]
# mesh move of the pinned region is not isolated; the pinned joints are the measure.
# keys exist on which channels
ad = R.ob.animation_data; out["fcurves"] = len(R._fcurves()); out["keys"] = R.count_keys()
np.savez(pl.W + "results/keys_%s%s.npz" % (subj, SUF), Jf=Jf, Mf=Mf)
json.dump(dict(names=S.names), open(pl.W + "results/keys_%s%s_names.json" % (subj, SUF), "w"))
sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=pl.W + "blends/keyed_%s%s.blend" % (subj, SUF), check_existing=False)
pl.dump(pl.W + "results/t6_keys_write_%s%s.json" % (subj, SUF), out)
print(subj + SUF, "slip in-between max %.2f mm (worst frame %d, joint %s) | slip at key 21: %.3f | poses differ by %.0f mm (end %.0f mm) | fit pose1 %.4f pose2 %.4f mm | keys %d on %d curves" % (
    out["pinned_slip_in_between_max_mm"], out["worst_frame"], out["worst_joint"], out["pinned_slip_at_key21_mm"], out["pose_distance_mm"]["max_joint_between_pose1_and_pose2"], out["pose_distance_mm"]["end_joint"], r1["fit_joint_mm"], r2["fit_joint_mm"], out["keys"], out["fcurves"]))
