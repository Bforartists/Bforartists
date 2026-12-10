"""Test 7 facts: what a bare chain cannot give. (a) knee direction when hips go down with feet pinned (no pole), (b) elbow / buckle direction and the straight-chain stall
(c) hyperextension (joint bent backward) (d) lamp: off-plane targets with ball joints and with a hand-supplied hinge description."""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/scripts"))
import plain as pl, subjects as sj, numpy as np, json, math
subj = sys.argv[sys.argv.index("--") + 1]; cfg = sj.CFG[subj]
def unit(v): return v / np.linalg.norm(v)
out = dict(subject=subj)
if subj in ("A", "B"):
    R, m, g, p = pl.make_rig(subj, tag="_facts"); solver = sj.setup(R, cfg); S = R.S; fwd = np.array([0, -1.0, 0]); up = np.array([0, 0, 1.0])
    # (a) knee direction, hips down with both feet pinned; left leg joints: thigh (hip), knee, ankle
    thigh, knee, ankle = cfg["thigh"], cfg["knee"], cfg["ankle"]
    def bend_info(P, a, b, c):
        """offset of b from line a-c, signed along forward (+ = knee in front), bend angle between segments (deg)"""
        ac = unit(P[c] - P[a]); off = P[b] - (P[a] + ((P[b] - P[a]) @ ac) * ac)
        d1 = unit(P[b] - P[a]); d2 = unit(P[c] - P[b]); ang = math.degrees(math.acos(np.clip(d1 @ d2, -1, 1)))
        return float(off @ fwd * 1e3), float(np.linalg.norm(off) * 1e3), ang
    rows = []
    rng = np.random.default_rng(3)
    for k, (dz, dy, dx) in enumerate([(-0.05, 0, 0), (-0.10, 0, 0), (-0.15, 0, 0), (-0.20, 0, 0), (-0.25, 0, 0), (-0.15, 0.03, 0), (-0.15, -0.03, 0), (-0.15, 0, 0.03), (-0.15, 0, -0.03), (-0.10, 0.05, 0.02), (-0.20, -0.05, -0.02), (-0.15, 0.02, 0.02)]):
        pl.reset(R); pose = R.rest_pose(); dj = S.idx[cfg["hips"]]; t = pose.P[dj] + np.array([dx, dy, dz])
        r = pl.drag(R, solver, pose, dj, t, cfg["anchor"]); P = r["rig_P"]
        kl = bend_info(P, S.idx[thigh], S.idx[knee], S.idx[ankle])
        # right leg: same joint names with Left -> Right (A) or .L -> .R (B)
        rn = lambda n: n.replace("Left", "Right") if subj == "A" else n.replace(".L", ".R")
        kr = bend_info(P, S.idx[rn(thigh)], S.idx[rn(knee)], S.idx[rn(ankle)])
        rows.append(dict(hips_move_m=[dx, dy, dz], miss_mm=r["rig_miss_mm"], knee_L_forward_offset_mm=kl[0], knee_L_bend_deg=kl[2], knee_R_forward_offset_mm=kr[0], knee_R_bend_deg=kr[2]))
    rest = [bend_info(R.S.P0, S.idx[thigh], S.idx[knee], S.idx[ankle])]
    out["knee_rest_forward_offset_mm_bend_deg"] = (rest[0][0], rest[0][2])
    out["knee_hips_down"] = rows
    out["knees_bent_backward_count"] = sum(1 for r in rows for s in ("knee_L_forward_offset_mm", "knee_R_forward_offset_mm") if r[s] < -1.0)
    out["knees_bent_forward_count"] = sum(1 for r in rows for s in ("knee_L_forward_offset_mm", "knee_R_forward_offset_mm") if r[s] > 1.0)
    print(subj, "knee at rest: forward offset %.1f mm bend %.1f deg" % out["knee_rest_forward_offset_mm_bend_deg"])
    for r in rows: print("   hips move", r["hips_move_m"], "miss %.1f" % r["miss_mm"], "knee L fwd %.0f mm bend %.0f deg | R fwd %.0f mm bend %.0f deg" % (r["knee_L_forward_offset_mm"], r["knee_L_bend_deg"], r["knee_R_forward_offset_mm"], r["knee_R_bend_deg"]))
    # (b) arm: straight at rest. Drag the hand inward by 0.15 m along the arm axis, then off-axis by 12 degrees at 8 azimuths. Elbow direction = angle of the elbow offset around the arm axis.
    hand = cfg["hand"]; sh = cfg["mount"]; el = cfg["elbow"]
    Ps = S.P0[S.idx[sh]]; Ph = S.P0[S.idx[hand]]; ax = unit(Ph - Ps); L = np.linalg.norm(Ph - Ps)
    u1 = unit(np.cross(ax, up)); u2 = unit(np.cross(ax, u1))
    arm_rows = []
    for az in range(0, 360, 45):
        for off_deg in (0.0, 3.0, 12.0):
            side = math.cos(math.radians(az)) * u1 + math.sin(math.radians(az)) * u2
            d = unit(ax * math.cos(math.radians(off_deg)) + side * math.sin(math.radians(off_deg)))
            t = Ps + d * (0.80 * L)
            pl.reset(R); r = pl.drag(R, solver, R.rest_pose(), S.idx[hand], t, cfg["anchor"]); P = r["rig_P"]
            a_, b_, c_ = S.idx[sh], S.idx[el], S.idx[hand]; acx = unit(P[c_] - P[a_]); off = P[b_] - (P[a_] + ((P[b_] - P[a_]) @ acx) * acx)
            ang_el = math.degrees(math.atan2(off @ unit(np.cross(acx, up)) if np.linalg.norm(np.cross(acx, up)) > 1e-6 else 0, off @ up)) if np.linalg.norm(off) > 1e-4 else None
            arm_rows.append(dict(azimuth_deg=az, off_axis_deg=off_deg, miss_mm=r["rig_miss_mm"], elbow_offset_mm=float(np.linalg.norm(off) * 1e3), elbow_offset_forward_mm=float(off @ fwd * 1e3), elbow_offset_up_mm=float(off @ up * 1e3)))
    out["arm_straight_drag"] = arm_rows
    stalled = [r for r in arm_rows if r["miss_mm"] > 20]
    out["arm_stall_count_over_20mm"] = len(stalled)
    print(subj, "arm straight-at-rest drags inward to 0.8 reach: %d, stalled (miss > 20 mm): %d; by off-axis angle:" % (len(arm_rows), len(stalled)),
          {o: (sum(1 for r in arm_rows if r["off_axis_deg"] == o and r["miss_mm"] > 20), sum(1 for r in arm_rows if r["off_axis_deg"] == o)) for o in (0.0, 3.0, 12.0)})
    back = [r for r in arm_rows if r["elbow_offset_mm"] > 5 and r["elbow_offset_forward_mm"] < -5]    # forward = -y : positive forward offset means bends forward
    out["arm_elbow_directions"] = dict(forward=sum(1 for r in arm_rows if r["elbow_offset_forward_mm"] > 5), backward=sum(1 for r in arm_rows if r["elbow_offset_forward_mm"] < -5), n=len(arm_rows))
    print("   elbow bent forward (human direction) / backward (hyperextended) counts:", out["arm_elbow_directions"])
else:
    R, m, g, p = pl.make_rig(subj, tag="_facts"); solver = sj.setup(R, cfg); S = R.S
    end, mount = cfg["end"], cfg["mount"]; Ps = S.P0[S.idx[mount]]; Pe = S.P0[S.idx[end]]; ax = unit(Pe - Ps); L = np.linalg.norm(Pe - Ps)
    # straight-chain stall: drag the tip inward to 0.7 of the length at off-axis angles, root pinned
    u1 = unit(np.cross(ax, np.array([0, 0, 1.0]) if abs(ax[2]) < 0.9 else np.array([1.0, 0, 0]))); rows = []
    for off in (0.0, 0.5, 1, 2, 5, 10, 20, 45):
        res = []
        for az in (0, 90):
            u = u1 if az == 0 else unit(np.cross(ax, u1))
            d = unit(ax * math.cos(math.radians(off)) + u * math.sin(math.radians(off))); t = Ps + d * 0.7 * L
            pl.reset(R); r = pl.drag(R, solver, R.rest_pose(), S.idx[end], t, cfg["anchor"]); res.append(r["rig_miss_mm"])
        rows.append(dict(off_axis_deg=off, miss_mm=res))
    out["straight_stall_sweep"] = rows
    print(subj, "tip dragged to 0.7 of chain length, base pinned; miss (mm) at off-axis angle:", [(r["off_axis_deg"], [round(x, 1) for x in r["miss_mm"]]) for r in rows])
    if subj in ("C1", "C2"):
        mid = cfg["mid"]; sw = []
        for az in range(0, 360, 45):
            u = math.cos(math.radians(az)) * u1 + math.sin(math.radians(az)) * unit(np.cross(ax, u1))
            d = unit(ax * math.cos(math.radians(12)) + u * math.sin(math.radians(12))); t = Ps + d * 0.7 * L
            pl.reset(R); r = pl.drag(R, solver, R.rest_pose(), S.idx[end], t, cfg["anchor"]); P = r["rig_P"]
            a_, b_, c_ = S.idx[mount], S.idx[mid], S.idx[end]; acx = unit(P[c_] - P[a_]); off = P[b_] - (P[a_] + ((P[b_] - P[a_]) @ acx) * acx)
            # direction of the mid-joint offset around the base-to-tip axis, measured against the side of the drag (0 = same side as the drag, 180 = opposite side)
            e1 = unit(u1 - (u1 @ acx) * acx); e2 = np.cross(acx, e1); angoff = math.degrees(math.atan2(off @ e2, off @ e1))
            dside = unit(u - (u @ acx) * acx); angd = math.degrees(math.atan2(dside @ e2, dside @ e1))
            sw.append(dict(azimuth_deg=az, miss_mm=r["rig_miss_mm"], mid_offset_mm=float(np.linalg.norm(off) * 1e3), mid_offset_dir_minus_drag_side_deg=float((angoff - angd + 180) % 360 - 180)))
        out["bend_side_sweep"] = sw
        print(subj, "bend side vs drag side (12 deg off-axis, 8 azimuths): difference of directions (deg)", [round(r["mid_offset_dir_minus_drag_side_deg"]) for r in sw])
    if subj == "C3":
        # lamp: bend plane is y-z (x = 0). In-plane and off-plane targets; ball joints vs hand-supplied hinge description
        import copy
        def run_targets(label):
            pts = []; rng = np.random.default_rng(2)
            res = {"in_plane": [], "off_plane": []}
            for k in range(8):
                r_ = float(rng.uniform(0.35, 0.65)); a_ = float(rng.uniform(0.2, 2.6)); inplane = Ps + np.array([0, r_ * math.cos(a_), r_ * math.sin(a_)])
                pl.reset(R); rr = pl.drag(R, solver, R.rest_pose(), S.idx[end], inplane, cfg["anchor"]); res["in_plane"].append(rr["rig_miss_mm"])
                off = inplane + np.array([float(rng.choice([-1, 1]) * rng.uniform(0.08, 0.2)), 0, 0])
                pl.reset(R); rr = pl.drag(R, solver, R.rest_pose(), S.idx[end], off, cfg["anchor"]); res["off_plane"].append(rr["rig_miss_mm"])
            return res
        out["lamp_ball"] = run_targets("ball")
        print("C3 ball joints: in-plane miss", [round(x, 1) for x in out["lamp_ball"]["in_plane"]], "off-plane (x offset 80-200 mm) miss", [round(x, 1) for x in out["lamp_ball"]["off_plane"]])
        pl.dump(pl.W + "results/t7_facts_%s.json" % subj, out)
    pl.dump(pl.W + "results/t7_facts_%s.json" % subj, out)
if subj in ("A", "B"): pl.dump(pl.W + "results/t7_facts_%s.json" % subj, out)
