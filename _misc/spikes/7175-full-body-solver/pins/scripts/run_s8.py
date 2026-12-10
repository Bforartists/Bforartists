"""S8: the animator's sequence. step 1: S6 big move (nothing pinned); step 2: pin both shoulders (where they are now) and sweep the right hand (3 waypoints, one drag each);
step 3: pin the right elbow (where it is now) and place the hand (2 targets). Every drag starts from the pose the rig has after the one before."""
import sys
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/pins/scripts"))
import numpy as np, pinslib as pl, scen as sc
a = sys.argv[sys.argv.index("--") + 1:]
vars_ = (a[a.index("--var") + 1] if "--var" in a else "D").split(",")
R, m = pl.make_rig(limits=True); S = R.S; ix = S.idx; mx = pl.mx
R.map["pins"]["parts"].update(sc.PARTS)
SC = sc.scenarios(R); T1 = SC["S6"]["targets"][0]
armL = float(np.linalg.norm(S.P0[ix[mx("RightHand.tip")]] - S.P0[ix[mx("RightArm")]])); fl = float(np.linalg.norm(S.P0[ix[mx("RightHand.tip")]] - S.P0[ix[mx("RightForeArm")]]))
dirs2 = [("sweep a: fwd", (0.8, 0.0, 0.6)), ("sweep b: fwd-up", (0.6, 0.7, 0.35)), ("sweep c: across", (0.7, 0.2, -0.5))]
dirs3 = [("place: elbow-up", (0, 1, 0.3)), ("place: elbow-fwd", (1, 0, 0.2))]
for vn in vars_:
    pl.reset(R); pose = R.rest_pose(); recs = []; arrs = {k: [] for k in ("P0", "P1", "M0", "M1", "target", "start", "pin_j")}; steps = []; labels = []
    def do(label, step, dname, tgt, pinned):
        global pose
        solver = sc.build_variant(R, vn, [])
        rec, pose, ar = pl.run_drag(R, solver, pose, S.idx[dname], tgt, pinned)
        rec["label"] = label; rec["step"] = step; rec["pinned_parts"] = pinned; recs.append(rec); steps.append(step)
        for k in arrs: arrs[k].append(ar[k] if k != "pin_j" else np.pad(ar[k], (0, 12 - len(ar[k])), constant_values=-1))
        nm = rec["named_move_mm"]
        print("S8", vn, step, label, "miss %.1f | pin %.2f | head %.0f chest %.0f hips %.0f handL %.0f footL %.0f footR %.0f | exc %.2f undo %.1e" % (
            rec["target_miss_mm"], rec["pin_move_max_mm"], nm["head"], nm["chest"], nm["hips"], nm["handL"], nm["footL"], nm["footR"], rec["limit_excess_max_deg"], rec["undo_joint_diff_mm"]), flush=True)
    do(T1[0], 1, T1[1], T1[2], [])
    P = pose.P
    for lab, (f, u, o) in dirs2:
        sh = pose.P[ix[mx("RightArm")]]
        do(lab, 2, mx("RightHand.tip"), sh + 0.8 * armL * sc.unit(f * sc.FWD + u * sc.UP + o * sc.OUTR), ["shR", "shL"])
    for lab, (f, u, o) in dirs3:
        el = pose.P[ix[mx("RightForeArm")]]
        do(lab, 3, mx("RightHand.tip"), el + 0.9 * fl * sc.unit(f * sc.FWD + u * sc.UP + o * sc.OUTR), ["elbR"])
    meta = dict(scenario="S8", variant=vn, note="sequence: big move, pin shoulders and sweep, pin elbow and place", steps=steps, targets=[r["label"] for r in recs],
                pin_labels={p: [sc.PART_LABEL[p][0], sc.PART_LABEL[p][1]] for p in ("shR", "shL", "elbR")}, pinned_per_drag=[r["pinned_parts"] for r in recs], joint_names=S.names, records=recs)
    pl.dump(pl.W + "results/S8_%s.json" % vn, meta)
    np.savez_compressed(pl.W + "results/npz/S8_%s.npz" % vn, **{k: np.array(v) for k, v in arrs.items()})
