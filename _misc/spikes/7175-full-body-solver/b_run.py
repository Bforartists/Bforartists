"""Phase B: run solvers M1 (position based) and M2 (damped least squares), loop and numpy-batched variants,
on drags D1..D5 and write the metrics into results.json under "B".
Run: bforartists.exe -b --factory-startup --python b_run.py -- [fast]
"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from drags import *
from solvers import *
HERE = os.path.dirname(os.path.abspath(__file__))
fast = "fast" in sys.argv
S = Skel()
methods = {"M1_PBD_loop": lambda: M1PBD(S, vec=False), "M1_PBD_vec": lambda: M1PBD(S, vec=True),
           "M2_DLS_loop": lambda: M2DLS(S, vec=False), "M2_DLS_vec": lambda: M2DLS(S, vec=True),
           # damping variants of M2 (the chosen setting is M2_DLS_*: Levenberg-Marquardt, lambda 0.01..10, drag clamp 0.10 m)
           "M2_vec_fixed_lam1e-3": lambda: M2DLS(S, vec=True, lm=False, lam=1e-3, tol=2e-5),
           "M2_vec_fixed_lam0.1": lambda: M2DLS(S, vec=True, lm=False, lam=0.1, tol=2e-5),
           "M2_vec_LM_lam1e-3": lambda: M2DLS(S, vec=True, lm=True, lam_min=1e-3, tol=2e-5)}
DRAGS = ("D1", "D2", "D3", "D4", "D5", "D6")
res = {"skeleton": dict(joints=S.N, rotational_joints=len(S.dof_joints), dof=S.total_dof, mapping={n: (S.org[i], S.ctrl[i]) for i, n in enumerate(S.names)})}
keep = {}
for mn, mk in methods.items():
    res[mn] = {}
    for dn in DRAGS:
        sol = mk()
        pins, dj, tg, info, times, iters, poses = run_drag(S, sol, dn)
        m, P, ratio = metrics(S, pins, dj, tg, info, times, iters, poses, dn)
        keep[(mn, dn)] = P
        if dn == "D4":
            step_out = np.linalg.norm(np.diff(P[:, dj], axis=0), axis=1) / 1e-4    # output hand move per 0.1 mm input
            allj = np.linalg.norm(np.diff(P, axis=0), axis=2).max(1) / 1e-4
            m["d4_hand_out_per_in"] = dict(median=float(np.median(step_out)), min=float(step_out.min()), max=float(step_out.max()),
                                           dead_steps=int((step_out < 0.1).sum()), jump_steps=int((step_out > 10).sum()))
            m["d4_any_joint_out_per_in"] = dict(median=float(np.median(allj)), max=float(allj.max()), jump_steps=int((allj > 10).sum()))
            m["d4_total_hand_move_mm"] = float(np.linalg.norm(P[-1][dj] - P[0][dj]) * 1e3)
        res[mn][dn] = m
        print(mn, dn, "ms med %.2f p95 %.2f max %.2f it %.1f | pin %.3f mm len %.3f%% tgt %.2f/%.2f mm | back %d flips %d jump30 %d ratio %.1f cap %.0f%%" % (
            m["solve_ms"]["median"], m["solve_ms"]["p95"], m["solve_ms"]["max"], m["iters"]["mean"], m["pin_err_mm_max"], m["bone_len_err_pct_max"],
            m.get("target_err_mm_in_reach_mean", -1), m.get("target_err_mm_out_of_reach_max", -1),
            m["hinge_backwards_steps"], m["hinge_sign_changes"], m["joint_angle_jumps_over_30deg"], m["smooth_ratio_max"], m["capped_steps_pct"]), flush=True)
# loop vs vec agreement
res["loop_vs_vec_max_joint_diff_mm"] = {dn: {"M1": float(np.abs(keep[("M1_PBD_loop", dn)] - keep[("M1_PBD_vec", dn)]).max() * 1e3),
                                             "M2": float(np.abs(keep[("M2_DLS_loop", dn)] - keep[("M2_DLS_vec", dn)]).max() * 1e3)} for dn in DRAGS}
# solver core only vs extraction (M1) timing on D1
sol = M1PBD(S, vec=False); pins, dj, tg, info = make_drag(S, "D1")
pose = Pose(S); tc, te = [], []
for k in range(100):
    X = pose.info.get("particles", pose.P).copy()
    for j, p in pins: X[j] = p
    t0 = time.perf_counter(); Xn, it = sol.core(X, [j for j, _ in pins], (dj, tg[k])); t1 = time.perf_counter()
    W, rv = sol.extract(Xn, pose); t2 = time.perf_counter()
    pose = sol.solve(pose, pins, (dj, tg[k]))
    tc.append((t1 - t0) * 1e3); te.append((t2 - t1) * 1e3)
res["M1_core_vs_extract_ms_D1_first100"] = dict(core_median=float(np.median(tc)), extract_median=float(np.median(te)))
# FK cost loop vs vec
rv = np.random.RandomState(0).randn(S.N, 3) * 0.2
for nm, f in (("fk_loop", S.fk), ("fk_vec", S.fk_vec)):
    ts = []
    for _ in range(300):
        t0 = time.perf_counter(); f(S.P0[0], rv); ts.append((time.perf_counter() - t0) * 1e3)
    res[nm + "_ms_median"] = float(np.median(ts))
from common import save_result
save_result("B_solvers", json.loads(json.dumps(res, default=float)))
print("wrote results.json key B_solvers")
