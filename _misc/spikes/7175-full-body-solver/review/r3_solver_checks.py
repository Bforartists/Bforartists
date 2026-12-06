"""Review: (1) M1 angle metrics use pose.L, which M1.solve never updates -> check and recompute.
(2) M2 D2 over-reach: is the pin give-way a tuning/implementation property? Try smaller drag clamp / stronger pins.
Run: bforartists.exe -b --factory-startup --python r3_solver_checks.py
"""
import sys, os, math
import numpy as np
SP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SP)
from drags import *
from solvers import *
S = Skel(); ix = S.idx

print("== (1) M1: is pose.L ever updated?")
for dn in ("D1", "D2", "D3", "D5"):
    sol = M1PBD(S, vec=False)
    pins, dj, tg, info, times, iters, poses = run_drag(S, sol, dn)
    Lchg = max(np.abs(p.L - poses[0].L).max() for p in poses)
    Lid = np.abs(poses[0].L - np.eye(3)).max()
    # recompute L from the extracted rotations
    Ls = [S.fk(p.root, p.rv)[2] for p in poses]
    mx = 0.0; j30 = 0; worst = None
    for k in range(1, len(poses)):
        for j in S.dof_joints:
            a = rot_angle(Ls[k - 1][j], Ls[k][j])
            if a > mx: mx = a; worst = (k, S.names[j])
            j30 += a > math.radians(30)
    hyst = max(np.degrees(rot_angle(Ls[0][j], Ls[-1][j])) for j in S.dof_joints) if dn == "D2" else float("nan")
    # also: FK of the extracted rotations vs the particle positions the metrics use
    fkerr = max(np.linalg.norm(S.fk(p.root, p.rv)[0] - p.P, axis=1).max() for p in poses)
    pinfk = max(max(np.linalg.norm(S.fk(p.root, p.rv)[0][j] - q) for j, q in pins) for p in poses)
    print("%s: max|L_k - L_0| = %.2e (L_0 - I = %.2e) | recomputed: max joint angle change %.2f deg/step at %s, jumps>30deg %d, D2 hysteresis angle %.1f deg | FK(rv) vs particles max %.1f mm, pins via FK(rv) max %.1f mm" % (
        dn, Lchg, Lid, math.degrees(mx), worst, j30, hyst, fkerr * 1e3, pinfk * 1e3))

print("== (2) M2 D2 variants")
def summarize(name, sol):
    out = []
    for dn in ("D1", "D2"):
        pins, dj, tg, info, times, iters, poses = run_drag(S, sol, dn)
        m, P, ratio = metrics(S, pins, dj, tg, info, times, iters, poses, dn)
        hy = float(np.linalg.norm(P[0] - P[-1], axis=1).max() * 1e3)
        out.append("%s pin max %.2f mm, tgt in reach mean %.2f, jumps %d, max deg/step %.2f, smooth max %.1f, iters %.1f, hyst %.1f mm, med %.2f ms" % (
            dn, m["pin_err_mm_max"], m.get("target_err_mm_in_reach_mean", -1), m["jump_steps"], m["max_joint_angle_change_deg_per_step"], m["smooth_ratio_max"], m["iters"]["mean"], hy, m["solve_ms"]["median"]))
    print("%-28s %s" % (name, " || ".join(out)))
summarize("baseline (spike)", M2DLS(S, vec=True))
summarize("drag_clamp 0.02", M2DLS(S, vec=True, drag_clamp=0.02))
summarize("drag_clamp 0.005", M2DLS(S, vec=True, drag_clamp=0.005))
summarize("w_pin 3e4", M2DLS(S, vec=True, w_pin=3e4))
summarize("w_pin 3e4, clamp 0.02", M2DLS(S, vec=True, w_pin=3e4, drag_clamp=0.02))
summarize("w_pin 3e5, clamp 0.02", M2DLS(S, vec=True, w_pin=3e5, drag_clamp=0.02))
summarize("max_iter 40", M2DLS(S, vec=True, max_iter=40))
