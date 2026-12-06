"""Review probe (offline): drag/pin weights. (a) rerun of two trade-off points on all rigs, (b) fast drags (the 300-step
paths subsampled to 30 and 10 steps), (c) a long drag (D1 there and back 10 times, 6000 steps): drift and stability,
(d) size dependence: the same skeleton scaled by s (positions only), errors reported divided by s."""
import os, sys, json, math, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.join(HERE, "..", "code")
sys.path.insert(0, CODE); sys.path.insert(0, os.path.join(CODE, "p2"))
import lab
from skel import Pose
from solver2 import M2DLS2
from drags2 import make_drag_gen2

def scaled(S, s):
    S.P0 = S.P0 * s; S.off = S.off * s
    S.rest_len = {e: v * s for e, v in S.rest_len.items()}
    return S

def run(S, dname, kw, sub=1, path=None, s=1.0):
    pins, dj, tg, info = make_drag_gen2(S, dname)
    if path is not None: tg = path(tg)
    tg = tg[::sub] if sub > 1 else tg
    if sub > 1 and not np.allclose(tg[-1], make_drag_gen2(S, dname)[2][-1]): tg = np.vstack([tg, make_drag_gen2(S, dname)[2][-1]])
    sol = M2DLS2(S, vec=True, drag_clamp=0.10 * info["drag_scale"], **kw); pose = Pose(S)
    de, fs, hs, jumps, it, cap = [], [], [], [], [], []
    prev = pose
    for k in range(len(tg)):
        pose = sol.solve(pose, pins, (dj, tg[k]))
        de.append(np.linalg.norm(pose.P[dj] - tg[k]) / s * 1e3)
        fs.append(max(np.linalg.norm(pose.P[j] - p) for j, p in pins if S.names[j].startswith(("foot", "toe"))) / s * 1e3)
        hp = [np.linalg.norm(pose.P[j] - p) for j, p in pins if S.names[j].startswith("hand")]
        if hp: hs.append(max(hp) / s * 1e3)
        jumps.append(max(lab.ang(prev.L[j], pose.L[j]) for j in S.dof_joints)); prev = pose
        it.append(pose.iters); cap.append(pose.info.get("capped", False))
    return dict(drag=dname, steps=len(tg), drag_mean=float(np.mean(de)), drag_max=float(np.max(de)), drag_final=float(de[-1]), foot_max=float(np.max(fs)),
                hand_max=float(np.max(hs)) if hs else None, jump_max_deg=float(np.degrees(np.max(jumps))), iters_mean=float(np.mean(it)), capped_pct=100 * float(np.mean(cap))), pose

if __name__ == "__main__":
    part = sys.argv[1]
    out = {}
    W = {"300/3": dict(scheme="soft", w_pin=300.0, w_drag=3.0), "3000/30": dict(scheme="soft", w_pin=3000.0, w_drag=30.0), "3000/100": dict(scheme="soft", w_pin=3000.0, w_drag=100.0)}
    rigs = list(lab.SKELS)
    if part == "a":
        for name in rigs:
            for wl, kw in W.items():
                for d in ("D1", "D3", "D5", "D2"):
                    S = lab.load(name, mode="rest69"); r, _ = run(S, d, kw); out.setdefault(name, {}).setdefault(wl, {})[d] = r
                    print(name, wl, d, json.dumps({k: round(v, 3) if isinstance(v, float) else v for k, v in r.items()}), flush=True)
    if part == "b":
        for name in rigs:
            for wl in ("300/3", "3000/30"):
                for sub in (1, 10, 30):
                    for d in ("D1", "D3s", "D5"):
                        S = lab.load(name, mode="rest69"); r, _ = run(S, d, W[wl], sub=sub); out.setdefault(name, {}).setdefault(wl, {})["%s/%d" % (d, sub)] = r
                        print(name, wl, d, "sub", sub, json.dumps({k: round(v, 3) if isinstance(v, float) else v for k, v in r.items()}), flush=True)
    if part == "c":
        def there_and_back(tg):
            return np.vstack([np.vstack([tg, tg[::-1]]) for _ in range(10)])
        for name in rigs:
            for wl in ("300/3", "3000/30"):
                S = lab.load(name, mode="rest69")
                pins, dj, tg, info = make_drag_gen2(S, "D1")
                sol = M2DLS2(S, vec=True, drag_clamp=0.10 * info["drag_scale"], **W[wl]); pose = Pose(S)
                path = there_and_back(tg); ends = []; jumps = []; prev = pose; de = []
                for k in range(len(path)):
                    pose = sol.solve(pose, pins, (dj, path[k])); de.append(np.linalg.norm(pose.P[dj] - path[k]) * 1e3)
                    jumps.append(max(lab.ang(prev.L[j], pose.L[j]) for j in S.dof_joints)); prev = pose
                    if (k + 1) % 600 == 0: ends.append(pose.P.copy())
                drift = [float(np.abs(e - ends[0]).max() * 1e3) for e in ends]
                start_dev = float(np.abs(ends[-1] - Pose(S).P).max() * 1e3)
                r = dict(drift_vs_first_cycle_mm=[round(x, 3) for x in drift], end_vs_rest_mm=round(start_dev, 2), jump_max_deg=round(float(np.degrees(max(jumps))), 2), drag_max=round(float(max(de)), 2))
                out.setdefault(name, {})[wl] = r; print(name, wl, json.dumps(r), flush=True)
    if part == "d":
        for name in ("Rigify human (part 1)", "Mixamo X Bot", "MrBHead", "wooden doll"):
            for s in (0.01, 0.1, 1.0, 10.0):
                for d in ("D1", "D3", "D5"):
                    S = scaled(lab.load(name, mode="rest69"), s); r, _ = run(S, d, W["3000/30"], s=s)
                    out.setdefault(name, {}).setdefault(str(s), {})[d] = r
                    print(name, "scale", s, d, json.dumps({k: round(v, 3) if isinstance(v, float) else v for k, v in r.items()}), flush=True)
    json.dump(out, open(os.path.join(HERE, "..", "out", "weights_%s.json" % part), "w"), indent=1)
