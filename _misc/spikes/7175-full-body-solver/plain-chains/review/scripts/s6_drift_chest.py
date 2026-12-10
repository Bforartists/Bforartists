"""Review test 6: (drift) 50 out-and-back drags, each a separate press/release with the pose re-read from the rig; (chest) drag the chest of the
biped with both feet pinned. usage: <A.blend> -- drift|chest   or <C2.blend> -- drift"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/review/scripts"))
from variants import *
K_ = args()[0]
S_ = "A" if AJ("Hips") in arm_ob().pose.bones else "C2"
R, m = build("%s_%s" % (S_, K_)); S = R.S; ix = S.idx
if S_ == "A":
    for k, v in FEET.items(): R.map["pins"]["parts"][k] = list(v)
    R.map["pins"]["orient"] = list(FEET_ORIENT); pinned = ["footL", "footR"]
else:
    R.map["pins"]["parts"]["base"] = ["tail1"]; pinned = ["base"]
solver = R.make_solver()
out = dict(subject=S_, kind=K_)
if K_ == "drift":
    cases = ([("hand out front and back", AJ("LeftHand") + ".tip", (0.45, -0.35, 1.20)), ("hand across the body and back", AJ("LeftHand") + ".tip", (-0.20, -0.15, 1.30)),
              ("hips down and back", AJ("Hips"), (0.0, -0.05, 0.80))] if S_ == "A" else [("tail tip out and back", "tail6.tip", (0.4, 0.5, 1.3)), ("tail tip curl and back", "tail6.tip", (0.0, 0.3, 1.4))])
    out["cases"] = []
    for label, jn, t in cases:
        zero_pose(R); dj = ix[jn]; Jst = J(R); home = Jst[dj].copy(); per = []; miss_back = []
        for c in range(50):
            drag(R, solver, dj, np.array(t), pinned, steps=20)
            r = drag(R, solver, dj, home, pinned, steps=20); miss_back.append(r["miss"])
            Jn = J(R); d = np.linalg.norm(Jn - Jst, axis=1) * 1e3
            per.append(dict(cycle=c + 1, max_joint_mm=float(d.max()), worst_joint=S.names[int(d.argmax())], dragged_joint_mm=float(d[dj])))
        out["cases"].append(dict(case=label, joint=jn, target=t, per_cycle=per, back_miss_max_mm=max(miss_back)))
        print("DRIFT", S_, label, "| max joint drift after 1, 10, 50 cycles: %.1f, %.1f, %.1f mm (worst joint %s) | dragged joint back miss max %.2f mm" % (
            per[0]["max_joint_mm"], per[9]["max_joint_mm"], per[49]["max_joint_mm"], per[49]["worst_joint"].replace("mixamorig:", ""), max(miss_back)))
else:
    dj = ix[AJ("Spine2")]; P = S.P0[dj]
    T = [("chest forward 150 mm", (0, -0.15, 0)), ("chest forward-down (bow) 250 mm", (0, -0.2, -0.15)), ("chest back 100 mm", (0, 0.1, 0)),
         ("chest sideways 120 mm", (0.12, 0, 0)), ("chest down 200 mm", (0, 0, -0.2)), ("chest up 50 mm", (0, 0, 0.05))]
    out["rows"] = []
    for label, d in T:
        zero_pose(R); lr0 = local_rots(R)
        r = drag(R, solver, dj, P + np.array(d), pinned)
        bc = bend_change(lr0, local_rots(R)); top = sorted(bc.items(), key=lambda kv: -kv[1])[:6]
        row = dict(target=label, rig_miss_mm=r["miss"], puppet_miss_mm=r["puppet_miss"], feet_moved_mm=mm(r["J1"][[ix[j] for j in FOOT_JOINTS]], r["J0"][[ix[j] for j in FOOT_JOINTS]]),
                   hips_moved_mm=mm(r["J1"][[ix[AJ("Hips")]]], r["J0"][[ix[AJ("Hips")]]]), head_moved_mm=mm(r["J1"][[ix[AJ("Head")]]], r["J0"][[ix[AJ("Head")]]]),
                   hands_moved_mm=mm(r["J1"][[ix[AJ("LeftHand")], ix[AJ("RightHand")]]], r["J0"][[ix[AJ("LeftHand")], ix[AJ("RightHand")]]]),
                   knees_moved_mm=mm(r["J1"][[ix[AJ("LeftLeg")], ix[AJ("RightLeg")]]], r["J0"][[ix[AJ("LeftLeg")], ix[AJ("RightLeg")]]]), bends_deg={k: round(v, 1) for k, v in top})
        out["rows"].append(row)
        print("CHEST", label, "| miss %.2f mm | feet %.3f hips %.1f knees %.1f head %.1f hands %.1f mm | bends %s" % (row["rig_miss_mm"], row["feet_moved_mm"], row["hips_moved_mm"], row["knees_moved_mm"],
              row["head_moved_mm"], row["hands_moved_mm"], ", ".join("%s %.0f" % (k.replace("mixamorig:", ""), v) for k, v in top)))
dump(RV + "out/s6_%s_%s.json" % (K_, S_), out)
