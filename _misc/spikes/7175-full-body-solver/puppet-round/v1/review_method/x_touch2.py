"""Review X3: claims 3 (zero-length drag collapses the pose) and 4 (repeat drag drift), with three solvers:
  rest : the tested solver (posture prior toward the rest pose, mu 0.003)
  mu0  : posture prior off
  press: posture prior toward the pose at press (rv.RefSolver, same mu)
args: <out json> <cycles>"""
import os, sys, json, math, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import bpy
import rv
from rv import pp, rot_angle_deg
from drags_gen import character_frame

A = sys.argv[sys.argv.index("--") + 1:]
OUT = A[0]; CYCLES = int(A[1]) if len(A) > 1 else 50
R = pp.Rig(rv.MAP, os.path.join(HERE, "tmp")); S = R.S
SOLVERS = {"rest": R.make_solver(), "mu0": R.make_solver(mu=0.0), "press": rv.make_ref_solver(R), "press_orient": rv.make_ref_solver(R), "rest_orient": rv.make_ref_solver(R)}
ONLY = A[2].split(",") if len(A) > 2 else list(SOLVERS)
SOLVERS = {k: v for k, v in SOLVERS.items() if k in ONLY}
def set_ref(name, pose):
    s = SOLVERS[name]
    if name.startswith("press"): s.ref = pose.rv.copy()
    if name.endswith("_orient"): s.orient_ref = {j: pose.W[j].copy() for j in (S.idx["foot_L"], S.idx["foot_R"])}
fwd, lat, up = character_frame(S); H = R.height
nz = [i for i in range(S.N) if not S.is_end[i]]

def solve(name, pose, pins, drag):
    set_ref(name, pose)
    return SOLVERS[name].solve(pose, pins, drag)

def maxmove(Pa, Pb): d = np.linalg.norm(Pa - Pb, axis=1) * 1e3; return float(d.max()), S.names[int(d.argmax())]

out = dict(touch=[], repeat={}, quality=[])
# ------------------------------------------------------------- A: touch (zero-length drag) on every joint after a pose
for name in ["reach", "crouch", "step", "twist", "knee"]:
    for mode in ("fk", "ik"):
        R.reset_pose(mode); sc = pp.scenario(R, name, 0.5)
        pose, pins, ms, _ = pp.solve_drag(R, SOLVERS["rest"], sc)
        R.reset_pose(mode); R.fit(pose, mode)
        P_rig, D_rig = R.joint_world()
        prb, _, _ = R.read_pose()
        clamp_loss = float(np.abs(R.read_pose(clamp=False)[0].rv - prb.rv).max())
        pins_rb = R.pins_at(prb)      # pins taken where the feet are now (as the window does)
        row = dict(pose=name, mode=mode, readback_vs_rig_mm=maxmove(prb.P, P_rig)[0], clamp_change_rad_max=clamp_loss, solvers={})
        for sname in SOLVERS:
            per = []
            for j in nz:
                if S.names[j].startswith(("foot_", "toe_")) and S.names[j][-1] in "LR":   # a dragged pinned part is released: skip feet for simplicity
                    continue
                t0 = time.perf_counter(); pt = solve(sname, prb, pins_rb, (j, prb.P[j].copy())); dt = (time.perf_counter() - t0) * 1e3
                mv, wj = maxmove(pt.P, prb.P)
                per.append((S.names[j], mv, wj, pt.iters, dt))
            per.sort(key=lambda x: -x[1])
            # rig change after writing the worst one
            jw = S.idx[per[0][0]]
            pt = solve(sname, prb, pins_rb, (jw, prb.P[jw].copy()))
            snap = R.snapshot([it[0] for it in R.plan(mode)])
            R.fit(pt, mode); P2, _ = R.joint_world(); rig_mv = maxmove(P2, P_rig)
            R.restore(snap); R.fit(pose, mode)
            row["solvers"][sname] = dict(worst_grab=per[0][0], worst_move_mm=per[0][1], worst_moved_joint=per[0][2], median_over_grabs_mm=float(np.median([p[1] for p in per])),
                                         grab_same_joint_mm=[p[1] for p in per if S.idx[p[0]] == sc["drag_joint"]][0] if any(S.idx[p[0]] == sc["drag_joint"] for p in per) else None,
                                         iters_median=float(np.median([p[3] for p in per])), ms_median=float(np.median([p[4] for p in per])), rig_move_after_write_mm=rig_mv[0])
        out["touch"].append(row)
        print("TOUCH %-6s %s rb-vs-rig %.3f clamp %.4f | " % (name, mode, row["readback_vs_rig_mm"], clamp_loss) + " | ".join(
            "%s: worst %s %.1f mm (moves %s) median %.1f same %s rig %.1f it %.0f %.1fms" % (k, v["worst_grab"], v["worst_move_mm"], v["worst_moved_joint"], v["median_over_grabs_mm"],
                                                                  None if v["grab_same_joint_mm"] is None else round(v["grab_same_joint_mm"], 2), v["rig_move_after_write_mm"], v["iters_median"], v["ms_median"]) for k, v in row["solvers"].items()), flush=True)

# ------------------------------------------------------------- B: repeat drags (T5 protocol, FK, re-read at press), longer
for sname in SOLVERS:
    for what in ("hand", "hips", "hand_from_pose"):
        R.clear_animation(); R.reset_pose("fk")
        start = R.rest_pose()
        if what == "hand_from_pose":
            # start from a posed character (crouch 0.5 fitted), drag the hand out and back
            sc = pp.scenario(R, "crouch", 0.5); start, _, _, _ = pp.solve_drag(R, SOLVERS["rest"], sc); R.fit(start, "fk"); start, _, _ = R.read_pose()
        P_init, D_init = R.joint_world()
        pins = R.pins_at(start)
        dj = S.idx["hand_R"] if what.startswith("hand") else 0
        disp = fwd * 0.06 * H if what.startswith("hand") else -up * 0.04 * H
        base_t = start.P[dj].copy(); drift = []; lag_final = []
        pose = start; t_s = []
        for c in range(CYCLES):
            for leg in ("out", "back"):
                pose, _, _ = R.read_pose()
                tg0 = pose.P[dj].copy(); tg1 = (base_t + disp) if leg == "out" else base_t
                set_ref(sname, pose)
                for k in np.linspace(0, 1, 6)[1:]:
                    t0 = time.perf_counter(); pose = SOLVERS[sname].solve(pose, pins, (dj, tg0 + (tg1 - tg0) * k)); t_s.append((time.perf_counter() - t0) * 1e3)
                R.fit(pose, "fk")
            if (c + 1) in (1, 10, 20, 50, 100, 200, 400) or c + 1 == CYCLES:
                P, D = R.joint_world(); d = np.linalg.norm(P - P_init, axis=1) * 1e3
                a = max(rot_angle_deg(D_init[i], D[i]) for i in nz)
                # convergence check: 30 more solves at the last target from the last pose; how far does the skeleton still move?
                more = pose
                for _ in range(30): more = SOLVERS[sname].solve(more, pins, (dj, base_t))
                drift.append(dict(cycle=c + 1, rig_mm=float(d.max()), worst=S.names[int(d.argmax())], deg=float(a), dragged_joint_miss_mm=float(np.linalg.norm(pose.P[dj] - base_t) * 1e3),
                                  after_30_more_solves_mm=float(np.linalg.norm(more.P - S.P0 if what != "hand_from_pose" else more.P - P_init, axis=1).max() * 1e3)))
        out["repeat"]["%s_%s" % (sname, what)] = dict(drift=drift, solve_ms_median=float(np.median(t_s)))
        print("REPEAT %-5s %-14s " % (sname, what) + " ".join("c%d:%.1fmm(%s,%.1fdeg,miss %.1f,+30 %.1f)" % (x["cycle"], x["rig_mm"], x["worst"], x["deg"], x["dragged_joint_miss_mm"], x["after_30_more_solves_mm"]) for x in drift) + " solve %.1f ms" % np.median(t_s), flush=True)

# ------------------------------------------------------------- C: drag quality from a posed start (reach 1.0 held, then crouch / knee / reach back)
def arm_local(pose):
    """right hand position in the hips frame (how much the earlier reach changed)"""
    return pose.W[0].T @ (pose.P[S.idx["hand_R"]] - pose.P[0])
for sname in SOLVERS:
    R.reset_pose("fk"); sc = pp.scenario(R, "reach", 1.0)
    reach, _, _, _ = pp.solve_drag(R, SOLVERS["rest"], sc); R.fit(reach, "fk"); start, _, _ = R.read_pose()
    for second in ("crouch", "knee", "twist"):
        sc2 = pp.scenario(R, second, 0.5, start=start)
        pins = R.pins_at(start, sc2["pinned"])
        set_ref(sname, start)
        pose = start; ms = []; its = []
        for tg in sc2["targets"]:
            t0 = time.perf_counter(); pose = SOLVERS[sname].solve(pose, pins, (sc2["drag_joint"], tg)); ms.append((time.perf_counter() - t0) * 1e3); its.append(pose.iters)
        miss = float(np.linalg.norm(pose.P[sc2["drag_joint"]] - sc2["targets"][-1]) * 1e3)
        pin_err = max(float(np.linalg.norm(pose.P[j] - p) * 1e3) for j, p in pins)
        arm_change = float(np.linalg.norm(arm_local(pose) - arm_local(start)) * 1e3)
        # drag back to the start point in the same drag: does the pose come back?
        back = pose
        for tg in sc2["targets"][::-1]: back = SOLVERS[sname].solve(back, pins, (sc2["drag_joint"], tg))
        ret = float(np.linalg.norm(back.P - start.P, axis=1).max() * 1e3)
        out["quality"].append(dict(solver=sname, first="reach1.0", second=second, drag_miss_mm=miss, pin_err_mm=pin_err, reach_arm_change_in_hips_frame_mm=arm_change,
                                   out_and_back_same_drag_mm=ret, solve_ms_median=float(np.median(ms)), iters_median=float(np.median(its))))
        print("QUALITY %-5s reach then %-6s | miss %.1f mm pins %.3f mm | earlier reach arm changed %.0f mm | out-and-back %.1f mm | %.1f ms, %d it" % (
            sname, second, miss, pin_err, arm_change, ret, np.median(ms), np.median(its)), flush=True)
# from rest the press solver equals the rest solver: check
R.reset_pose("fk")
for name in ["reach", "crouch", "knee"]:
    sc = pp.scenario(R, name, 1.0)
    a, _, _, _ = pp.solve_drag(R, SOLVERS["rest"], sc)
    if "press" not in SOLVERS: break
    SOLVERS["press"].ref = np.zeros((S.N, 3))
    b, _, _, _ = pp.solve_drag(R, SOLVERS["press"], sc)
    print("FROM REST %s: rest vs press solver max joint difference %.3f mm" % (name, np.linalg.norm(a.P - b.P, axis=1).max() * 1e3), flush=True)
    out.setdefault("from_rest_same", []).append((name, float(np.linalg.norm(a.P - b.P, axis=1).max() * 1e3)))
rv.dump(OUT, out)
