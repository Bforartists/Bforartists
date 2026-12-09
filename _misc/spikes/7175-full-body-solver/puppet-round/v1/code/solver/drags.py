"""Scripted drags and metrics shared by phase B and C. Not run directly."""
import math, time, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from skel import *

STEPS = 300
def smooth(t): return t * t * (3 - 2 * t)
def sm_range(t, a, b): return smooth(np.clip((t - a) / (b - a), 0.0, 1.0))

def make_drag(S, name):
    """Returns (pins, drag_joint, targets (STEPS,3), info). Pins are fixed world positions."""
    ix = S.idx; P0 = S.P0
    feet = [(ix[n], P0[ix[n]].copy()) for n in ("foot_L", "toe_L", "foot_R", "toe_R")]
    hand, sh = ix["hand_R"], ix["uarm_R"]
    arm_len = S.rest_len[(ix["uarm_R"], ix["farm_R"])] + S.rest_len[(ix["farm_R"], ix["hand_R"])]
    leg_len = S.rest_len[(ix["thigh_L"], ix["shin_L"])] + S.rest_len[(ix["shin_L"], ix["foot_L"])]
    t = np.linspace(0, 1, STEPS)
    S0 = P0[sh]; H0 = P0[hand]; u0 = H0 - S0; r0 = np.linalg.norm(u0); u0 = u0 / r0
    info = dict(arm_len=arm_len, leg_len=leg_len, rest_reach=r0)
    if name == "D1":   # arc in front of the body, in reach
        v = unit(np.array([0, -0.7, 0.7]))
        phi = (math.pi / 2) * smooth(t)
        r = r0 * (1 - 0.12 * smooth(t))
        tg = S0 + r[:, None] * (np.cos(phi)[:, None] * u0 + np.sin(phi)[:, None] * v)
        return feet, hand, tg, info
    if name == "D6":   # hysteresis from a NON-rest pose: arc to a pose (first third), excursion away and back (rest), hold same target at the end
        v = unit(np.array([0, -0.7, 0.7])); phi = (math.pi / 2) * smooth(np.clip(t / 0.33, 0, 1)); r = r0 * (1 - 0.12 * smooth(np.clip(t / 0.33, 0, 1)))
        tg = S0 + r[:, None] * (np.cos(phi)[:, None] * u0 + np.sin(phi)[:, None] * v)
        u = np.clip((t - 0.33) / 0.67, 0, 1)
        ex = unit(np.array([-0.5, -0.7, 0.3])) * 0.40
        tg = tg + ex[None] * (np.sin(math.pi * u) ** 2)[:, None]
        info["hysteresis_pair"] = (int(0.33 * (STEPS - 1)), STEPS - 1)
        return feet, hand, tg, info
    if name in ("D2", "D4"):
        o = unit(u0 + np.array([0, -0.5, 0]))
        if name == "D2":
            e = 4.0 * arm_len - r0      # peak 4x arm length from the shoulder: beyond what the whole body can reach with the ankles pinned
            tg = H0 + o[None] * (e * (1 - np.cos(2 * math.pi * t)) / 2)[:, None]
            info["hysteresis_pair"] = (0, STEPS - 1)
        else:
            tg = H0 + o[None] * (1e-4 * np.arange(STEPS))[:, None]
        return feet, hand, tg, info
    if name == "D3":   # hips down and sideways
        hz = -0.35 * sm_range(t, 0, 0.5); hx = 0.18 * sm_range(t, 0.4, 1.0)
        tg = P0[0] + np.stack([hx, np.zeros(STEPS), hz], 1)
        return feet, 0, tg, info
    if name == "D5":   # four pins, hips dragged
        hz = -0.12 * (1 - np.cos(2 * math.pi * t)) / 2; hx = 0.08 * np.sin(2 * math.pi * t)
        tg = P0[0] + np.stack([hx, np.zeros(STEPS), hz], 1)
        hands = [(ix["hand_L"], P0[ix["hand_L"]].copy()), (ix["hand_R"], P0[ix["hand_R"]].copy())]
        return feet + hands, 0, tg, info
    raise ValueError(name)

def rot_angle(Ra, Rb):
    R = Ra.T @ Rb
    v = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) / 2
    return math.atan2(np.linalg.norm(v), (np.trace(R) - 1) / 2)

def run_drag(S, solver, name, record=False):
    pins, dj, tg, info = make_drag(S, name)
    if hasattr(solver, "reset"): solver.reset()
    pose = Pose(S)
    times, iters, poses = [], [], []
    for k in range(STEPS):
        t0 = time.perf_counter()
        pose = solver.solve(pose, pins, (dj, tg[k]))
        times.append((time.perf_counter() - t0) * 1e3)
        iters.append(pose.iters); poses.append(pose)
    return pins, dj, tg, info, np.array(times), np.array(iters), poses

def metrics(S, pins, dj, tg, info, times, iters, poses, name=''):
    ix = S.idx
    P = np.array([p.P for p in poses])                # (T,N,3)
    out = {}
    out["solve_ms"] = dict(mean=times.mean(), median=float(np.median(times)), p95=float(np.percentile(times, 95)), max=float(times.max()))
    out["iters"] = dict(mean=float(iters.mean()), max=int(iters.max()))
    pe = np.array([[np.linalg.norm(P[k, j] - p) for j, p in pins] for k in range(len(P))])
    out["pin_err_mm_max"] = float(pe.max() * 1e3)
    le = np.array([[abs(np.linalg.norm(P[k, b] - P[k, a]) - L) / L for (a, b), L in S.rest_len.items()] for k in range(len(P))])
    out["bone_len_err_pct_max"] = float(le.max() * 100); out["bone_len_err_pct_mean"] = float(le.mean() * 100)
    te = np.linalg.norm(P[:, dj] - tg, axis=1)
    # in reach?
    if dj == 0:
        reach = np.minimum(np.linalg.norm(tg - S.P0[ix["foot_L"]], axis=1), np.linalg.norm(tg - S.P0[ix["foot_R"]], axis=1))
        inr = np.maximum(np.linalg.norm(tg - S.P0[ix["foot_L"]], axis=1), np.linalg.norm(tg - S.P0[ix["foot_R"]], axis=1)) < 0.95 * info["leg_len"] + 0.0 + (S.P0[0][2] - S.P0[ix["foot_L"]][2]) * 0
        # distance hips-ankle at rest is ~0.93 (leg_len 0.9x): use the real limit from the rest hips-ankle chain
        lim = S.rest_len[(ix["hips"], ix["thigh_L"])]
        inr = np.maximum(np.linalg.norm(tg - S.P0[ix["foot_L"]], axis=1), np.linalg.norm(tg - S.P0[ix["foot_R"]], axis=1)) < 0.97 * (info["leg_len"] + lim)
    else:
        inr = np.linalg.norm(tg - S.P0[ix["uarm_R"]], axis=1) <= info["arm_len"]
    out["in_reach_steps"] = int(inr.sum())
    if inr.any():
        out["target_err_mm_in_reach_mean"] = float(te[inr].mean() * 1e3); out["target_err_mm_in_reach_max"] = float(te[inr].max() * 1e3)
    if (~inr).any():
        out["target_err_mm_out_of_reach_max"] = float(te[~inr].max() * 1e3)
    # smoothness
    dP = np.abs(np.linalg.norm(np.diff(P, axis=0), axis=2)).max(1)
    floor = 1e-4 if name == "D4" else 1e-3        # input steps below this are treated as this (turning points of D2 etc.)
    dT = np.maximum(np.linalg.norm(np.diff(tg, axis=0), axis=1), floor)
    ratio = dP / dT
    out["smooth_ratio_max"] = float(ratio.max()); out["smooth_ratio_p95"] = float(np.percentile(ratio, 95))
    out["jump_steps"] = int(((ratio > 10) & (dP > 5e-3)).sum())
    out["max_joint_move_mm_per_step"] = float(dP.max() * 1e3)
    # flips
    flips = {}; back = 0; sign_changes = 0; maxjump = 0.0; jumps30 = 0
    for jn in ("farm_L", "farm_R", "shin_L", "shin_R"):
        j = ix[jn]
        bend = np.array([S.bend0[j] + S.flex_sign[j] * (p.rv[j] @ S.hinge_axis_loc[j]) for p in poses])
        leak = np.array([np.linalg.norm(p.rv[j] - (p.rv[j] @ S.hinge_axis_loc[j]) * S.hinge_axis_loc[j]) for p in poses])
        back += int((bend < -math.radians(1)).sum())
        st = 0
        for b in bend:
            s = 1 if b > math.radians(1) else (-1 if b < -math.radians(1) else 0)
            if s != 0:
                if st != 0 and s != st: sign_changes += 1
                st = s
        flips[jn] = dict(min_bend_deg=float(np.degrees(bend.min())), max_bend_deg=float(np.degrees(bend.max())), max_offaxis_deg=float(np.degrees(leak.max())))
    Lm = np.array([p.rv for p in poses])
    for k in range(1, len(poses)):
        for j in S.dof_joints:
            a = rot_angle(poses[k - 1].L[j], poses[k].L[j])
            maxjump = max(maxjump, a); jumps30 += a > math.radians(30)
    per_step = np.array([[rot_angle(poses[k - 1].L[j], poses[k].L[j]) for j in S.dof_joints] for k in range(1, len(poses))])
    out["joint_angle_step_deg"] = dict(max=float(np.degrees(per_step.max())), p99=float(np.degrees(np.percentile(per_step.max(1), 99))), median_of_step_max=float(np.degrees(np.median(per_step.max(1)))))
    out["capped_steps_pct"] = float(100 * np.mean([bool(p.info.get("capped", False)) for p in poses]))
    out["rejected_steps_mean"] = float(np.mean([p.info.get("rejected", 0) for p in poses]))
    if "particles" in poses[0].info:   # M1: error of the particles themselves, for comparison with the FK-of-rotations numbers above
        Xp = np.array([p.info["particles"] for p in poses])
        out["particles_bone_len_err_pct_max"] = float(np.max([abs(np.linalg.norm(Xp[:, b] - Xp[:, a], axis=1) - L) / L for (a, b), L in S.rest_len.items()]) * 100)
        out["particles_pin_err_mm_max"] = float(max(np.linalg.norm(Xp[:, j] - q, axis=1).max() for j, q in pins) * 1e3)
        out["fk_vs_particles_mm_max"] = float(np.linalg.norm(Xp - P, axis=2).max() * 1e3)
    if "hysteresis_pair" in info:
        k0, k1 = info["hysteresis_pair"]
        out["hysteresis"] = dict(pair=[k0, k1], max_joint_mm=float(np.linalg.norm(P[k0] - P[k1], axis=1).max() * 1e3), hand_or_drag_mm=float(np.linalg.norm(P[k0][dj] - P[k1][dj]) * 1e3),
                                 max_joint_angle_deg=float(max(np.degrees(rot_angle(poses[k0].L[j], poses[k1].L[j])) for j in S.dof_joints)))
    out["hinges"] = flips
    out["hinge_backwards_steps"] = back; out["hinge_sign_changes"] = sign_changes
    out["max_joint_angle_change_deg_per_step"] = float(np.degrees(maxjump)); out["joint_angle_jumps_over_30deg"] = int(jumps30)
    return out, P, ratio
