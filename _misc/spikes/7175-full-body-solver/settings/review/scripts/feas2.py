"""Review probe (offline, numpy + scipy least_squares, independent of the DLS solver under review).
Question: what is the least ankle dorsiflexion (skel2 rule's anatomical measure) with which a hips target is met exactly
(<= 0.5 mm) with the four foot pins exact (<= 0.5 mm) and every other solver limit respected (<= 0.1 deg)?
Bisection on the dorsiflexion cap; feasibility by penalty least squares from several starts.
Targets: 'down' (full depth, no lateral shift), 'final' (full depth + full lateral shift = end of the drag).
Variants: point = point pins (foot roll free), orient = foot world orientation fixed, back = hips may move fore/aft
(only height and lateral constrained: what a person does)."""
import os, sys, json, math
import numpy as np
from scipy.optimize import least_squares
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.join(HERE, "..", "code")
sys.path.insert(0, CODE); sys.path.insert(0, os.path.join(CODE, "p2"))
import lab
from skel import log_b
from drags2 import make_drag_gen2
from drags_gen import character_frame

class Prob:
    def __init__(self, name, dname, variant, where):
        S = self.S = lab.load(name, mode="anat_ankle", ankle_dorsi=45.0)
        self.cols = []; c = 3
        for j in S.dof_joints:
            k = 1 if S.is_hinge[j] else 3; self.cols.append((j, c, k)); c += k
        self.n = c
        self.pins, dj, tg, info = make_drag_gen2(S, dname)
        self.sc = info["drag_scale"]
        self.fwd, self.lat, self.up = character_frame(S)
        depth = (0.35 if dname == "D3" else 0.22) * self.sc
        self.target = S.P0[0] - depth * self.up + (0.18 * self.sc * self.lat if where == "final" else 0)
        self.variant = variant
        self.fj = [S.idx["foot_L"], S.idx["foot_R"]]
    def unpack(self, x):
        S = self.S; rv = np.zeros((S.N, 3))
        for j, c, k in self.cols: rv[j] = x[c] * S.hinge_axis_loc[j] if k == 1 else x[c:c + 3]
        return x[:3], rv
    def dorsi(self, rv):
        S = self.S; o = []
        for j in self.fj:
            A, lo, hi, act, inf = S.rules[j]; o.append(math.degrees((A @ (S.Q[j] @ rv[j]))[0]) + inf["rest_flex_deg"])
        return np.array(o)
    def limit_viol(self, x):
        S = self.S; v = []
        for j, c, k in self.cols:
            if k == 1: lo, hi, val = np.array([S.hlo[j]]), np.array([S.hhi[j]]), x[c:c + 1]
            else: lo, hi, val = S.lo[j], S.hi[j], x[c:c + 3]
            v.append(np.maximum(val - hi, 0) + np.maximum(lo - val, 0))
        return np.concatenate(v)
    def res(self, x, cap):
        S = self.S; root, rv = self.unpack(x); P, W, L = S.fk_vec(root, rv)
        e = [(P[j] - p) * 1e3 for j, p in self.pins]          # mm
        d = (P[0] - self.target) * 1e3
        e.append(np.array([d @ self.up, d @ self.lat]) if "back" in self.variant else d)
        if "p20" in self.variant: e.append(np.array([max(math.degrees(np.linalg.norm(log_b(W[0]))) - 20.0, 0.0) * 10]))
        if "orient" in self.variant or "back" in self.variant:
            for j in self.fj: e.append(np.degrees(log_b(W[j])) * 10)   # 0.1 deg ~ 1
        dd = self.dorsi(rv)
        e.append(np.maximum(dd - cap, 0) * 10); e.append(np.maximum(-50 - dd, 0) * 10)
        e.append(np.degrees(self.limit_viol(x)) * 10)
        e.append(1e-3 * x[3:])                                 # tiny regulariser
        return np.concatenate(e)
    def feasible(self, cap, starts):
        best = None
        for x0 in starts:
            r = least_squares(self.res, x0, args=(cap,), method="trf", xtol=1e-12, ftol=1e-12, gtol=1e-12, max_nfev=4000)
            root, rv = self.unpack(r.x); P, W, L = self.S.fk_vec(root, rv)
            pin = max(np.linalg.norm(P[j] - p) for j, p in self.pins) * 1e3
            d = (P[0] - self.target) * 1e3
            hip = float(np.linalg.norm([d @ self.up, d @ self.lat]) if "back" in self.variant else np.linalg.norm(d))
            lim = float(np.degrees(self.limit_viol(r.x)).max())
            dv = float(self.dorsi(rv).max() - cap)
            ori = max(np.degrees(np.linalg.norm(log_b(W[j]))) for j in self.fj) if ("orient" in self.variant or "back" in self.variant) else 0.0
            if "p20" in self.variant: ori = max(ori, np.degrees(np.linalg.norm(log_b(W[0]))) - 20.0)
            ok = pin < 0.5 and hip < 0.5 and lim < 0.1 and dv < 0.1 and ori < 0.1
            sol = dict(ok=ok, pin=pin, hip=hip, lim=lim, dorsi=self.dorsi(rv).tolist(), x=r.x, back_mm=float((P[0] - self.target) @ (-self.fwd) * 1e3), ori=ori)
            if ok: return sol
            if best is None or (pin + hip) < (best["pin"] + best["hip"]): best = sol
        return best

def starts_for(p, prev=None):
    S = p.S; st = []
    if prev is not None: st.append(prev)
    for back in (0.0, 0.12, 0.25):
        x = np.zeros(p.n); x[:3] = p.target - back * p.sc * p.fwd; st.append(x)
    return st

def min_dorsi(name, dname, variant, where):
    p = Prob(name, dname, variant, where)
    hi_cap = 90.0; sol_hi = p.feasible(hi_cap, starts_for(p))
    if not sol_hi["ok"]: return dict(rig=name, drag=dname, variant=variant, where=where, min_dorsi=">90 or infeasible", pin=round(sol_hi["pin"], 2), hip=round(sol_hi["hip"], 2), lim=round(sol_hi["lim"], 2))
    lo_cap = -30.0; best = sol_hi
    while hi_cap - lo_cap > 1.0:
        mid = (hi_cap + lo_cap) / 2
        s = p.feasible(mid, starts_for(p, best["x"]))
        if s["ok"]: hi_cap = mid; best = s
        else: lo_cap = mid
    root, rv = p.unpack(best["x"]); P, W, L = p.S.fk_vec(root, rv); S = p.S
    foot_rot = [round(math.degrees(np.linalg.norm(log_b(W[j]))), 1) for j in p.fj]
    knee_lat = [round(float((P[S.idx["shin_" + s]] - S.P0[S.idx["shin_" + s]]) @ p.lat) * 1e3) for s in "LR"]
    knee_fwd = [round(float((P[S.idx["shin_" + s]] - S.P0[S.idx["shin_" + s]]) @ p.fwd) * 1e3) for s in "LR"]
    pelvis_deg = round(math.degrees(np.linalg.norm(log_b(W[0]))), 1)
    # active limits at the solution (component within 0.5 deg of a bound)
    act = []
    for j, c, k in p.cols:
        if k == 1: lo, hi, val = [S.hlo[j]], [S.hhi[j]], best["x"][c:c + 1]
        else: lo, hi, val = S.lo[j], S.hi[j], best["x"][c:c + 3]
        for a_ in range(len(val)):
            if abs(val[a_] - lo[a_]) < 0.009 or abs(val[a_] - hi[a_]) < 0.009: act.append("%s[%d]" % (S.names[j], a_))
    return dict(rig=name, drag=dname, variant=variant, where=where, min_dorsi=round(hi_cap, 1), dorsi_LR=[round(v, 1) for v in best["dorsi"]], hips_back_mm=round(best["back_mm"]),
                foot_rot_deg=foot_rot, knee_lat_mm=knee_lat, knee_fwd_mm=knee_fwd, pelvis_rot_deg=pelvis_deg, active_limits=act)

if __name__ == "__main__":
    rigs = sys.argv[1].split(",") if len(sys.argv) > 1 and sys.argv[1] else list(lab.SKELS)
    drags = sys.argv[2].split(",") if len(sys.argv) > 2 else ["D3", "D3s"]
    variants = sys.argv[3].split(",") if len(sys.argv) > 3 else ["point", "orient", "back"]
    wheres = sys.argv[4].split(",") if len(sys.argv) > 4 else ["down", "final"]
    tag = sys.argv[5] if len(sys.argv) > 5 else "all"
    out = []
    for name in rigs:
        for d in drags:
            for v in variants:
                for w in wheres:
                    r = min_dorsi(name, d, v, w); out.append(r); print(json.dumps(r), flush=True)
    json.dump(out, open(os.path.join(HERE, "..", "out", "feas2_%s.json" % tag), "w"), indent=1)
