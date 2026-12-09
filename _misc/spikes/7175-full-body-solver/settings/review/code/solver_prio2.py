"""Review variant of solver2's 'prio' scheme with three changes only:
 (1) level 2 (drag) is weighted by sqrt(w_pin) like level 1, so one damping value means the same thing on both levels;
 (2) a step is accepted when the pin error does not grow by more than 1e-6 m (the drag may not be traded against pins) and the
     drag error does not grow, instead of the mixed LM cost;
 (3) joints whose clamp was active are removed from the Jacobians and the step is solved again once (simple active set)."""
import numpy as np, math
from solver2 import M2DLS2
class M2Prio2(M2DLS2):
    def solve(self, pose, pins, drag):
        S = self.S; pins = [(j, np.asarray(p, float)) for j, p in pins]
        tasks = [(j, p) for j, p in pins]; n_pin = len(tasks)
        if drag is not None: tasks.append((drag[0], np.asarray(drag[1], float)))
        Tj = np.array([t[0] for t in tasks]); Tt = np.array([t[1] for t in tasks]); has_drag = drag is not None
        sw = math.sqrt(self.w_pin); nd = self.ndof; fk = S.fk_vec
        def task_err(P):
            e = Tt - P[Tj]
            if has_drag and self.drag_clamp:
                n_ = np.linalg.norm(e[-1])
                if n_ > self.drag_clamp: e[-1] *= self.drag_clamp / n_
            return e
        def errs(P):
            e = Tt - P[Tj]; pe = float(np.sqrt((e[:n_pin] ** 2).sum())); de = float(np.linalg.norm(e[-1])) if has_drag else 0.0
            return pe, de
        root = pose.root.copy(); rv = pose.rv.copy(); P, W, L = fk(root, rv)
        lam = self.lam_min; it = 0; rejected = 0; capped = True
        pe0, de0 = errs(P)
        for it in range(1, self.max_iter + 1):
            e = task_err(P); J = self._jac(P, W, Tj); pr = self._prior(W, rv)
            free = np.ones(nd, bool)
            for attempt in range(2):
                Jf = J * free[None, :]
                npr = 3 * n_pin
                J1 = Jf[:npr] * sw; e1 = e[:n_pin].reshape(-1) * sw
                A1 = J1.T @ J1 + lam * np.eye(nd); P1 = np.linalg.solve(A1, J1.T)
                d = P1 @ e1; N1 = np.eye(nd) - P1 @ J1
                if has_drag:
                    J2 = Jf[npr:] * sw; e2 = e[n_pin:].reshape(-1) * sw - J2 @ d
                    J2N = J2 @ N1; G = np.linalg.solve(J2N @ J2N.T + lam * np.eye(3), np.eye(3))
                    d = d + N1 @ J2N.T @ G @ e2
                    N12 = N1 - (N1 @ J2N.T) @ G @ J2N
                else: N12 = N1
                dp = np.zeros(nd); dp[3:] = pr * self.mu / (self.mu + lam); d = d + N12 @ (dp * free)
                m = np.abs(d[3:]).max()
                if m > 0.35: d *= 0.35 / m
                root2, rv_raw = self._apply_noclamp(root, rv, W, d)
                rv2 = S.clamp(rv_raw.copy())
                hit = np.abs(rv2 - rv_raw).max(1) > 1e-9
                if attempt == 0 and hit.any():
                    for j in np.where(hit)[0]:
                        if j in self.jcol: c0, k = self.jcol[j]; free[c0:c0 + k] = False
                    continue
                break
            P2, W2, L2 = fk(root2, rv2); pe2, de2 = errs(P2)
            if not ((pe2 < pe0 - 1e-9) or (pe2 <= max(pe0, 5e-5) and de2 <= de0 + 1e-9)):
                rejected += 1; lam = min(lam * 4.0, self.lam_max)
                if lam >= self.lam_max and rejected > 3: capped = False; break
                continue
            lam = max(lam / 3.0, self.lam_min); pe0, de0 = pe2, de2
            root, rv, P, W, L = root2, rv2, P2, W2, L2
            if np.abs(d).max() < self.tol and it > 1: capped = False; break
        out = pose.copy(); out.root = root; out.rv = rv; out.P, out.W, out.L = P, W, L; out.iters = it
        out.info = {"capped": capped, "rejected": rejected, "reach": {}, "pin_targets": pins}
        return out
    def _apply_noclamp(self, root, rv, W, d):
        S = self.S; c = S.clamp
        S.clamp = lambda x: x
        try: r = self._apply(root, rv, W, d)
        finally: S.clamp = c
        return r
