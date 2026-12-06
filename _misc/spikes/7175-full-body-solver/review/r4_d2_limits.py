"""Review: is M2's D2 pin give-way caused by post-step limit clamping? Run D2 with limits relaxed, and with a simple
limit-aware variant (saturated DOFs get heavy damping and the step is re-solved, 'clamping loop')."""
import sys, os, math
import numpy as np
SP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SP)
from drags import *
from solvers import *

def report(name, S, sol, drags=("D1", "D2", "D3", "D5")):
    out = []
    for dn in drags:
        pins, dj, tg, info, times, iters, poses = run_drag(S, sol, dn)
        m, P, ratio = metrics(S, pins, dj, tg, info, times, iters, poses, dn)
        s = "%s pin %.2f tgt %.2f jumps %d deg/step %.2f back %d" % (dn, m["pin_err_mm_max"], m.get("target_err_mm_in_reach_mean", -1), m["jump_steps"], m["max_joint_angle_change_deg_per_step"], m["hinge_backwards_steps"])
        if dn == "D2": s += " hyst %.1f mm" % (np.linalg.norm(P[0] - P[-1], axis=1).max() * 1e3)
        out.append(s)
    print("%-26s %s" % (name, " | ".join(out)), flush=True)

S = Skel()
report("baseline", S, M2DLS(S, vec=True))
S2 = Skel(); S2.lo[:] = -3.14; S2.hi[:] = 3.14
report("3-dof limits off", S2, M2DLS(S2, vec=True), ("D2",))
S3 = Skel(); S3.lo[:] = -3.14; S3.hi[:] = 3.14; S3.hlo[:] = -3.14; S3.hhi[:] = 3.14
report("all limits off", S3, M2DLS(S3, vec=True), ("D2",))

class M2Clamp(M2DLS):
    """Clamping loop: after a step, DOFs whose joint got clamped get damping 1e6 and the step is solved again (max 3 passes)."""
    def solve(self, pose, pins, drag):
        S = self.S; tasks = [(j, np.asarray(p, float), self.w_pin) for j, p in pins]
        if drag is not None: tasks.append((drag[0], np.asarray(drag[1], float), self.w_drag))
        root = pose.root.copy(); rv = pose.rv.copy()
        Tj = np.array([t[0] for t in tasks]); Tt = np.array([t[1] for t in tasks]); Tw = np.sqrt([t[2] for t in tasks])
        c0 = np.array([self.jcol[j][0] for j in S.dof_joints]); kk = np.array([self.jcol[j][1] for j in S.dof_joints])
        it = 0
        for it in range(1, self.max_iter + 1):
            P, W, L = S.fk_vec(root, rv)
            e = Tt - P[Tj]
            if drag is not None and self.drag_clamp:
                n_ = np.linalg.norm(e[-1])
                if n_ > self.drag_clamp: e[-1] *= self.drag_clamp / n_
            J = self._jac(P, W, Tj)
            Jw = J * np.repeat(Tw, 3)[:, None]; ew = (e * Tw[:, None]).reshape(-1)
            A0 = Jw.T @ Jw + self.lam * np.eye(self.ndof); b0 = Jw.T @ ew
            pr = self._prior(W, rv); A0[np.arange(3, self.ndof), np.arange(3, self.ndof)] += self.mu; b0[3:] += self.mu * pr
            extra = np.zeros(self.ndof)
            for _pass in range(4):
                A = A0 + np.diag(extra)
                d = np.linalg.solve(A, b0)
                m = np.abs(d[3:]).max()
                if m > 0.35: d *= 0.35 / m
                r2, rv2 = self._apply(root, rv, W, d)
                # unclamped result for comparison
                rv_raw = rv2  # _apply already clamps; detect clamped joints by re-applying without clamp
                lo_hi_hit = np.zeros(S.N, bool)
                raw = self._apply_raw(rv, W, d)
                diff = np.linalg.norm(raw - rv2, axis=1) > 1e-9
                lo_hi_hit[:] = diff
                newly = [jj for jj, j in enumerate(S.dof_joints) if lo_hi_hit[j] and extra[c0[jj]] == 0]
                if not newly: break
                for jj in newly: extra[c0[jj]:c0[jj] + kk[jj]] = 1e6
            root, rv = r2, rv2
            if np.abs(d).max() < self.tol and it > 1: break
        out = pose.copy(); out.root = root; out.rv = rv
        out.P, out.W, out.L = S.fk_vec(root, rv); out.iters = it
        return out
    def _apply_raw(self, rv, W, d):
        S = self.S; dj = self.dj; hv = S.is_hinge[dj]; rv = rv.copy()
        c0 = np.array([self.jcol[j][0] for j in S.dof_joints])
        w = np.stack([d[c0], d[np.minimum(c0 + 1, self.ndof - 1)], d[np.minimum(c0 + 2, self.ndof - 1)]], 1)
        par = S.parent[dj]; Wp = np.where((par >= 0)[:, None, None], W[np.maximum(par, 0)], I3); Q = S.Q[dj]
        Lj = Q @ exp_b(rv[dj]) @ np.swapaxes(Q, 1, 2)
        wl = (np.swapaxes(Wp, 1, 2) @ w[..., None])[..., 0]
        new = log_b(np.swapaxes(Q, 1, 2) @ (exp_b(wl) @ Lj) @ Q)
        ax = S.hinge_axis_loc[dj]; new[hv] = rv[dj][hv] + d[c0][hv][:, None] * ax[hv]
        rv[dj] = new
        mask = np.zeros(S.N, bool); mask[S.dof_joints] = True; rv[~mask] = 0
        return rv

report("clamping loop", S, M2Clamp(S, vec=True))
report("clamping loop, clamp .02", S, M2Clamp(S, vec=True, drag_clamp=0.02))
