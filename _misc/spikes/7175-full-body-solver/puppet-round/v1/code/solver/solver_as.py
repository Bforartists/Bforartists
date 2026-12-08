"""Review copy of solver2.M2DLS2 (soft scheme only) with a one-pass active set: when the step drives a joint into its limit
(clamp), that joint's columns are removed and the step is solved again, so the other joints take the motion instead of the
clamped joint absorbing it. Nothing else changed."""
import numpy as np, math
from solver2 import M2DLS2
class M2DLS2AS(M2DLS2):
    def _apply_raw(self, root, rv, W, d):
        S = self.S; c = S.clamp; S.clamp = lambda x: x
        try: return self._apply(root, rv, W, d)
        finally: S.clamp = c
    def solve(self, pose, pins, drag):
        S = self.S
        pins = [(j, np.asarray(p, float)) for j, p in pins]
        ratios = {}
        w_pins = []
        prevP = pose.P
        for k, (j, p) in enumerate(pins):
            w = self.w_pin
            if j in self.chain_len:
                root = prevP[self.chain_root[j]]; L = self.chain_len[j]
                v = p - root; dist = np.linalg.norm(v); ratios[S.names[j]] = float(dist / L)
                if self.reach == "margin" and dist > (1 - self.reach_margin) * L:
                    pins[k] = (j, root + v / dist * (1 - self.reach_margin) * L)
                elif self.reach == "relax" and dist > (1 - self.reach_margin) * L:
                    w = self.w_pin * self.relax_factor
            w_pins.append(w)
        tasks = [(j, p, w) for (j, p), w in zip(pins, w_pins)]
        n_pin = len(tasks)
        if drag is not None: tasks.append((drag[0], np.asarray(drag[1], float), self.w_drag))
        root = pose.root.copy(); rv = pose.rv.copy(); fk = S.fk_vec if self.vec else S.fk
        Tj = np.array([t[0] for t in tasks]); Tt = np.array([t[1] for t in tasks]); Tw = np.sqrt([t[2] for t in tasks])
        has_drag = drag is not None
        def task_err(P):
            e = Tt - P[Tj]
            if has_drag and self.drag_clamp:
                n_ = np.linalg.norm(e[-1])
                if n_ > self.drag_clamp: e[-1] *= self.drag_clamp / n_
            return e
        prio = self.scheme == "prio"
        wc = Tw.copy()
        if prio and has_drag: wc[-1] = math.sqrt(self.w_pin)     # cost used to accept a step: drag counts as much as a pin
        from skel import log_b
        oj = [j for j, _ in pins if S.names[j].startswith(("foot", "hand_") if self.orient_hands else ("foot",))] if self.orient_w is not None else []
        use_or = bool(oj) and not prio
        def rot_err(W_):
            return np.concatenate([log_b(W_[j].T) for j in oj])
        def cost(P, rv_, W_=None):
            e = task_err(P)
            c = float(np.sum((e * wc[:, None]) ** 2) + self.mu * np.sum(rv_[self.dj] ** 2))
            if use_or and W_ is not None: c += self.orient_w * float(np.sum(rot_err(W_) ** 2))
            return c
        lam = self.lam_min
        P, W, L = fk(root, rv); c0 = cost(P, rv, W)
        it = 0; capped = True; rejected = 0
        nd = self.ndof
        for it in range(1, self.max_iter + 1):
            e = task_err(P)
            J = self._jac(P, W, Tj)
            pr = self._prior(W, rv)
            if not prio:
                Jw = J * np.repeat(Tw, 3)[:, None]; ew = (e * Tw[:, None]).reshape(-1)
                if use_or:
                    Jr = np.zeros((3 * len(oj), nd))
                    for k_, jt in enumerate(oj):
                        for j_ in S.dof_joints:
                            if j_ == jt or S.anc[jt, j_]:
                                c0_, kk = self.jcol[j_]
                                if S.is_hinge[j_]: Jr[3*k_:3*k_+3, c0_] = self._axis_w(W, j_)
                                else: Jr[3*k_:3*k_+3, c0_:c0_+3] = np.eye(3)
                    sw = math.sqrt(self.orient_w)
                    Jw = np.vstack([Jw, Jr * sw]); ew = np.concatenate([ew, rot_err(W) * sw])
                free = np.ones(nd, bool)
                for attempt in range(2):
                    Jf = Jw * free[None, :]
                    A = Jf.T @ Jf + lam * np.eye(nd); b = Jf.T @ ew
                    A[np.arange(3, nd), np.arange(3, nd)] += self.mu; b[3:] += self.mu * pr * free[3:]
                    d = np.linalg.solve(A, b) * free
                    if attempt == 1: break
                    mm_ = np.abs(d[3:]).max(); dd_ = d * (0.35 / mm_ if mm_ > 0.35 else 1.0)
                    _, raw = self._apply_raw(root, rv, W, dd_); cl = S.clamp(raw.copy())
                    hit = [j for j in S.dof_joints if np.abs(cl[j] - raw[j]).max() > 1e-9]
                    if not hit: break
                    for j in hit:
                        c0_, kk_ = self.jcol[j]; free[c0_:c0_ + kk_] = False
                    self.n_as = getattr(self, 'n_as', 0) + 1
            else:
                npr = 3 * n_pin
                J1 = J[:npr] * np.repeat(Tw[:n_pin], 3)[:, None]; e1 = (e[:n_pin] * Tw[:n_pin, None]).reshape(-1)
                A1 = J1.T @ J1 + lam * np.eye(nd)
                P1 = np.linalg.solve(A1, J1.T)                 # damped pseudo inverse of the pins
                d1 = P1 @ e1; N1 = np.eye(nd) - P1 @ J1
                d = d1
                if has_drag:
                    J2 = J[npr:]; e2 = e[n_pin:].reshape(-1) - J2 @ d1
                    J2N = J2 @ N1
                    d2 = N1 @ (J2N.T @ np.linalg.solve(J2N @ J2N.T + lam * np.eye(3), e2))
                    d = d + d2
                    N12 = N1 - (N1 @ J2N.T) @ np.linalg.solve(J2N @ J2N.T + lam * np.eye(3), J2N)
                else: N12 = N1
                dp = np.zeros(nd); dp[3:] = pr * self.mu / (self.mu + lam)
                d = d + N12 @ dp
            m = np.abs(d[3:]).max()
            if m > 0.35: d *= 0.35 / m
            root2, rv2 = self._apply(root, rv, W, d)
            P2, W2, L2 = fk(root2, rv2)
            c2 = cost(P2, rv2, W2)
            if c2 > c0:
                rejected += 1; lam = min(lam * 4.0, self.lam_max)
                if lam >= self.lam_max and rejected > 3: capped = False; break
                continue
            lam = max(lam / 3.0, self.lam_min); c0 = c2
            root, rv, P, W, L = root2, rv2, P2, W2, L2
            if np.abs(d).max() < self.tol and it > 1 and lam <= 10 * self.lam_min: capped = False; break
        out = pose.copy(); out.root = root; out.rv = rv
        out.P, out.W, out.L = P, W, L; out.iters = it
        out.info = {"capped": capped, "rejected": rejected, "reach": ratios, "pin_targets": [(j, p) for j, p in pins]}
        return out
