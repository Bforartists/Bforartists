"""Offline (numpy, run inside Bforartists headless) experiment library: load stored rig skeletons, run drags with a chosen
solver setting, return the metrics. Joint-level only (no rig, no mesh)."""
import os, sys, json, time, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "p2"))
from skel import Pose
from skel2 import Skel2
from solver2 import M2DLS2
from drags2 import make_drag_gen2, STEPS

RES = os.path.join(HERE, "p2", "results")
SKELS = {   # published rig names -> (skeleton json, run json for locked joints)
    "Rigify human (part 1)": (os.path.join(HERE, "skeleton.json"), None),
    "sky": ("skel_sky.json", "run_sky.json"),
    "cartoon character": ("skel_cartoon.json", "run_cartoon.json"),
    "Rain v2": ("skel_rain.json", "run_rain.json"),
    "MrBHead": ("skel_mrb.json", "run_mrb.json"),
    "Mixamo X Bot": ("skel_mixamo.json", "run_mixamo.json"),
    "Body Mechanics metarig": ("skel_bodymech2.json", "run_bodymech2.json"),
    "Body Mechanics Jack": ("skel_bodymech.json", "run_bodymech.json"),
    "Body Mechanics Jill": ("skel_bodymech3.json", "run_bodymech3.json"),
    "wooden doll": ("skel_woodendoll.json", "run_woodendoll.json"),
}
def load(name, mode="rest46", **kw):
    sk, rj = SKELS[name]
    path = sk if os.path.isabs(sk) else os.path.join(RES, sk)
    locked = []
    if rj:
        d = json.load(open(os.path.join(RES, rj)))
        locked = [j for j, v in d["final"]["bone"].items() if v[1] == "mid"]
    return Skel2(path, locked=locked, mode=mode, **kw)

def ang(Ra, Rb):
    R = Ra.T @ Rb
    v = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) / 2
    return math.atan2(np.linalg.norm(v), (np.trace(R) - 1) / 2)

def ankle_hit(S, rv):
    n = 0
    for s in "LR":
        j = S.idx["foot_" + s]
        if j in S.rules:
            A, lo, hi, act, _ = S.rules[j]; c = (A @ (S.Q[j] @ rv[j]))[0]
            n += int(c <= lo[0] + 1e-5 or c >= hi[0] - 1e-5)
        else:
            n += int(abs(rv[j, 0]) >= S.hi[j, 0] - 1e-5)
    return n

def run_case(S, dname, solver_kw=None, repeats=1, solver_cls=M2DLS2):
    solver_kw = dict(solver_kw or {})
    pins, dj, tg, info = make_drag_gen2(S, dname)
    best_ms = None
    for rep in range(repeats):
        sol = solver_cls(S, vec=True, drag_clamp=0.10 * info["drag_scale"], **solver_kw); pose = Pose(S)
        poses = []; ms = []
        for k in range(STEPS):
            t0 = time.perf_counter(); pose = sol.solve(pose, pins, (dj, tg[k])); ms.append((time.perf_counter() - t0) * 1e3); poses.append(pose)
        med = float(np.median(ms))
        if best_ms is None or med < best_ms[0]: best_ms = (med, float(np.mean(ms)), float(np.max(ms)))
    P = np.array([p.P for p in poses])
    drag_e = np.linalg.norm(P[:, dj] - tg, axis=1) * 1e3
    foot_pins = [(j, p) for j, p in pins if S.names[j].startswith(("foot", "toe"))]
    hand_pins = [(j, p) for j, p in pins if S.names[j].startswith("hand")]
    fe = np.array([[np.linalg.norm(P[k, j] - p) for j, p in foot_pins] for k in range(STEPS)]) * 1e3
    out = dict(drag=dname, drag_err_mm=dict(mean=float(drag_e.mean()), p95=float(np.percentile(drag_e, 95)), max=float(drag_e.max()), final=float(drag_e[-1])),
               foot_slip_mm=dict(mean=float(fe.max(1).mean()), max=float(fe.max())),
               iters=dict(mean=float(np.mean([p.iters for p in poses])), max=int(max(p.iters for p in poses))),
               rejected_mean=float(np.mean([p.info.get("rejected", 0) for p in poses])), capped_pct=float(100 * np.mean([p.info.get("capped", False) for p in poses])),
               ms_per_solve=dict(median=best_ms[0], mean=best_ms[1], max=best_ms[2]))
    if hand_pins:
        he = np.array([[np.linalg.norm(P[k, j] - p) for j, p in hand_pins] for k in range(STEPS)]) * 1e3
        out["hand_slip_mm"] = dict(mean=float(he.max(1).mean()), max=float(he.max()))
        reach = [max(p.info["reach"].get(n, 0) for n in ("hand_L", "hand_R")) for p in poses]
        out["hand_reach_ratio_max"] = float(max(reach))
    per = np.array([[ang(poses[k - 1].L[j], poses[k].L[j]) for j in S.dof_joints] for k in range(1, STEPS)])
    out["joint_step_deg"] = dict(max=float(np.degrees(per.max())), p99=float(np.degrees(np.percentile(per.max(1), 99))))
    out["steps_over_10deg"] = int((np.degrees(per.max(1)) > 10).sum())
    out["ankle_at_limit_steps"] = int(sum(ankle_hit(S, p.rv) > 0 for p in poses))
    # rest-pose chain reach ratio (before any move)
    return out, poses, tg

def rest_reach(S):
    r = {}
    for e, (u, m) in {"hand_L": ("uarm_L", "farm_L"), "hand_R": ("uarm_R", "farm_R")}.items():
        L = S.rest_len[(S.idx[u], S.idx[m])] + S.rest_len[(S.idx[m], S.idx[e])]
        r[e] = float(np.linalg.norm(S.P0[S.idx[e]] - S.P0[S.idx[u]]) / L)
    for e, (u, m) in {"foot_L": ("thigh_L", "shin_L")}.items():
        L = S.rest_len[(S.idx[u], S.idx[m])] + S.rest_len[(S.idx[m], S.idx[e])]
        r[e] = float(np.linalg.norm(S.P0[S.idx[e]] - S.P0[S.idx[u]]) / L)
    return r
