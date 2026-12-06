"""Review probe (offline, numpy+scipy): the least ankle dorsiflexion (anatomical measure of skel2's rule) with which the
D3 / D3s hips target can be met EXACTLY with all four foot pins exact and every other solver limit respected.
Variants: point pins (foot roll free, as the spike), foot orientation fixed (orientation pin), and hips free to move
fore/aft (only height + lateral constrained: what a person does in a squat).
usage: python feas_d3.py  -> prints a table, writes out/feas_d3.json"""
import os, sys, json, math
import numpy as np
from scipy.optimize import minimize
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.join(HERE, "..", "code")
sys.path.insert(0, CODE); sys.path.insert(0, os.path.join(CODE, "p2"))
import lab
from skel import log_b
from drags2 import make_drag_gen2
from drags_gen import character_frame

def setup(S):
    dj = S.dof_joints; cols = []; c = 3
    for j in dj:
        k = 1 if S.is_hinge[j] else 3; cols.append((j, c, k)); c += k
    return cols, c

def unpack(S, cols, x):
    rv = np.zeros((S.N, 3))
    for j, c, k in cols:
        rv[j] = x[c] * S.hinge_axis_loc[j] if k == 1 else x[c:c + 3]
    return x[:3], rv

def pack(S, cols, n, root, rv):
    x = np.zeros(n); x[:3] = root
    for j, c, k in cols:
        if k == 1: x[c] = rv[j] @ S.hinge_axis_loc[j]
        else: x[c:c + 3] = rv[j]
    return x

def run(name, dname, variant, dorsi_cap=None):
    S = lab.load(name, mode="anat_ankle", ankle_dorsi=45.0)
    cols, n = setup(S)
    pins, dj, tg, info = make_drag_gen2(S, dname)
    fwd, lat, up = character_frame(S)
    target = tg[-1]                          # deepest + full lateral shift (hardest point of the drag)
    fj = [S.idx["foot_L"], S.idx["foot_R"]]
    rules = {j: S.rules[j] for j in fj}
    # linear limit constraints: rest-frame box on every component, except the ankle's flexion axis (ruled)
    lb = np.full(n, -np.inf); ub = np.full(n, np.inf)
    for j, c, k in cols:
        if k == 1: lb[c], ub[c] = S.hlo[j], S.hhi[j]
        else: lb[c:c + 3], ub[c:c + 3] = S.lo[j], S.hi[j]
    def dorsi(x):
        root, rv = unpack(S, cols, x)
        out = []
        for j in fj:
            A, lo, hi, act, inf = rules[j]
            out.append(math.degrees((A @ (S.Q[j] @ rv[j]))[0]) + inf["rest_flex_deg"])
        return np.array(out)
    def plantar_ok(x): return dorsi(x) + 50.0     # >= 0
    def eq(x):
        root, rv = unpack(S, cols, x)
        P, W, L = S.fk(root, rv)
        e = [P[j] - p for j, p in pins]
        if variant == "hips_free_fore_aft":
            d = P[0] - target; e.append(np.array([d @ up, d @ lat]))
        else:
            e.append(P[0] - target)
        if variant == "orient":
            for j in fj: e.append(log_b(W[j]))
        return np.concatenate(e) / info["drag_scale"]
    # start: rest69 DLS solution of the whole drag (reaches the target)
    S69 = lab.load(name, mode="rest90")
    _, poses, _ = lab.run_case(S69, dname, dict(scheme="soft", w_pin=3000.0, w_drag=30.0))
    x0 = pack(S, cols, n, poses[-1].root, poses[-1].rv)
    x0 = np.clip(x0, lb + 1e-9, ub - 1e-9)
    z0 = np.append(x0, max(dorsi(x0)))
    cons = [dict(type="eq", fun=lambda z: eq(z[:-1])),
            dict(type="ineq", fun=lambda z: z[-1] - dorsi(z[:-1])),
            dict(type="ineq", fun=lambda z: plantar_ok(z[:-1]))]
    bnds = list(zip(lb, ub)) + [(-90, 120)]
    best = None
    for trial in range(3):
        zz = z0.copy()
        if trial: zz[:-1] += np.random.default_rng(trial).normal(0, 0.05, n); zz[:-1] = np.clip(zz[:-1], lb, ub)
        r = minimize(lambda z: z[-1], zz, method="SLSQP", constraints=cons, bounds=bnds, options=dict(maxiter=500, ftol=1e-9))
        viol = float(np.abs(eq(r.x[:-1])).max() * info["drag_scale"] * 1e3)
        if viol < 0.5 and (best is None or r.x[-1] < best[0]): best = (float(max(dorsi(r.x[:-1]))), viol, r.x)
    if best is None: return dict(rig=name, drag=dname, variant=variant, min_dorsi=None)
    x = best[2][:-1]; root, rv = unpack(S, cols, x); P, W, L = S.fk(root, rv)
    knee_out = [float((P[S.idx["shin_" + s]] - S.P0[S.idx["shin_" + s]]) @ (lat * (1 if (S.P0[S.idx["shin_" + s]] - S.P0[0]) @ lat > 0 else -1))) * 1e3 for s in "LR"]
    hips_back = float((P[0] - target) @ (-fwd)) * 1e3
    return dict(rig=name, drag=dname, variant=variant, min_dorsi=round(best[0], 1), viol_mm=round(best[1], 3), knee_out_mm=[round(k) for k in knee_out], hips_moved_back_mm=round(hips_back),
                hips_drop_m=round(0.35 * info["drag_scale"] if dname == "D3" else 0.22 * info["drag_scale"], 3), rest_flex_deg=round(rules[fj[0]][4]["rest_flex_deg"], 1))

if __name__ == "__main__":
    out = []
    rigs = sys.argv[1].split(",") if len(sys.argv) > 1 else list(lab.SKELS)
    for name in rigs:
        for dname in ("D3", "D3s"):
            for variant in ("point", "orient", "hips_free_fore_aft"):
                r = run(name, dname, variant); out.append(r); print(json.dumps(r), flush=True)
    json.dump(out, open(os.path.join(HERE, "..", "out", "feas_d3.json"), "w"), indent=1)
