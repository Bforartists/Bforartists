"""Review: at D2's worst step, does M2 converge to held pins with other damping / step caps? Is it a limit cycle?"""
import sys, os
import numpy as np
SP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SP)
from drags import *
from solvers import *
S = Skel(); ix = S.idx

def solve(self, pose, pins, drag, cap=0.35, iters=400, trace=None):
    S = self.S; tasks = [(j, np.asarray(p, float), self.w_pin) for j, p in pins] + [(drag[0], np.asarray(drag[1], float), self.w_drag)]
    root = pose.root.copy(); rv = pose.rv.copy()
    Tj = np.array([t[0] for t in tasks]); Tt = np.array([t[1] for t in tasks]); Tw = np.sqrt([t[2] for t in tasks])
    for it in range(iters):
        P, W, L = S.fk_vec(root, rv)
        e = Tt - P[Tj]
        n_ = np.linalg.norm(e[-1])
        if self.drag_clamp and n_ > self.drag_clamp: e[-1] *= self.drag_clamp / n_
        J = self._jac(P, W, Tj)
        Jw = J * np.repeat(Tw, 3)[:, None]; ew = (e * Tw[:, None]).reshape(-1)
        A = Jw.T @ Jw + self.lam * np.eye(self.ndof); b = Jw.T @ ew
        pr = self._prior(W, rv); A[np.arange(3, self.ndof), np.arange(3, self.ndof)] += self.mu; b[3:] += self.mu * pr
        d = np.linalg.solve(A, b)
        m = np.abs(d[3:]).max()
        if cap and m > cap: d *= cap / m
        root, rv = self._apply(root, rv, W, d)
        if trace is not None and it >= iters - 4: trace.append((np.abs(d).max(), max(np.linalg.norm(e[i]) for i in range(len(pins))) * 1e3))
    P = S.fk_vec(root, rv)[0]
    return max(np.linalg.norm(P[j] - q) for j, q in pins) * 1e3, np.linalg.norm(P[drag[0]] - drag[1]) * 1e3

sol = M2DLS(S, vec=True)
pins, dj, tg, info, times, iters, poses = run_drag(S, sol, "D2")
k = 125; start = poses[k - 1]
tr = []
print("spike settings, 400 iters: pin %.2f mm, hand-target %.0f mm" % solve(sol, start, pins, (dj, tg[k]), trace=tr), "last |d| and pin err:", [(round(a, 4), round(b, 2)) for a, b in tr])
for cap in (0.35, 0.05, 0.01):
    for lam in (1e-3, 1e-1, 10.0):
        s = M2DLS(S, vec=True, lam=lam)
        print("cap %.2f lam %g : pin %.2f mm, hand-target %.0f mm" % ((cap, lam) + solve(s, start, pins, (dj, tg[k]), cap=cap, iters=1500)))
S3 = Skel(); S3.lo[:] = -3.14; S3.hi[:] = 3.14; S3.hlo[:] = -3.14; S3.hhi[:] = 3.14
s = M2DLS(S3, vec=True)
print("no limits, cap 0.01, 1500 it: pin %.2f mm, hand-target %.0f mm" % solve(s, start, pins, (dj, tg[k]), cap=0.01, iters=1500))
s = M2DLS(S, vec=True, drag_clamp=None)
print("no drag clamp, cap 0.01, 1500 it: pin %.2f mm, hand-target %.0f mm" % solve(s, start, pins, (dj, tg[k]), cap=0.01, iters=1500))
s = M2DLS(S, vec=True, w_pin=3e5)
print("w_pin 3e5, cap 0.01, 1500 it: pin %.2f mm, hand-target %.0f mm" % solve(s, start, pins, (dj, tg[k]), cap=0.01, iters=1500))
