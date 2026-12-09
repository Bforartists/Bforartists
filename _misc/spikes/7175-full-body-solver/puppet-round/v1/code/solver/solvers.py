"""Two solvers with the same interface: solve(pose, pins, drag) -> pose.  Not run directly.
  pins = [(joint_index, target_xyz), ...]   hard targets
  drag = (joint_index, target_xyz) or None  soft target (what the mouse pulls)
M1PBD : position based, Gauss-Seidel distance constraints (loop) or Jacobi (vec), pole half-space for knees/elbows.
M2DLS : damped least squares on joint rotations (analytic Jacobian), limits by clamping.
Each has vec=False (per-joint python loops) and vec=True (numpy batches) variants.
"""
import math
import numpy as np
from skel import *

def _cluster_frame(S, a, b):
    pass

class M1PBD:
    name = "M1_PBD"
    def __init__(self, S, vec=False, max_iter=30, tol=1e-4, spine_deg=40.0, posture_k=0.0):
        self.S, self.vec, self.max_iter, self.tol = S, vec, max_iter, tol
        self.posture_k = posture_k
        ix = S.idx; P0 = S.P0
        def dist(a, b): return float(np.linalg.norm(P0[ix[a]] - P0[ix[b]]))
        def chord(a, b, deg): return math.sqrt(a*a + b*b + 2*a*b*math.cos(math.radians(deg)))
        cons = []   # (i, j, lo, hi)
        for (i, j), L in S.rest_len.items(): cons.append((i, j, L, L))
        def rigid(a, b): cons.append((ix[a], ix[b], dist(a, b), dist(a, b)))
        rigid("thigh_L", "thigh_R"); rigid("spine1", "thigh_L"); rigid("spine1", "thigh_R")
        rigid("clav_L", "clav_R"); rigid("neck", "clav_L"); rigid("neck", "clav_R")
        rigid("neck", "head_end"); rigid("farm_L", "hand_end_L"); rigid("farm_R", "hand_end_R")
        for tri in (("hips", "spine1", "spine2"), ("spine1", "spine2", "spine3"), ("spine2", "spine3", "neck")):
            a, b = dist(tri[0], tri[1]), dist(tri[1], tri[2])
            cons.append((ix[tri[0]], ix[tri[2]], chord(a, b, spine_deg), a + b))
        for s in ("L", "R"):
            cons.append((ix["uarm_" + s], ix["spine3"], 0.8 * dist("uarm_" + s, "spine3"), 1.2 * dist("uarm_" + s, "spine3")))
            cons.append((ix["uarm_" + s], ix["neck"], 0.85 * dist("uarm_" + s, "neck"), 1.15 * dist("uarm_" + s, "neck")))
            for up, mid, end in (("uarm_", "farm_", "hand_"), ("thigh_", "shin_", "foot_")):
                a, b = dist(up + s, mid + s), dist(mid + s, end + s)
                cons.append((ix[up + s], ix[end + s], chord(a, b, 150.0), a + b))
        cons.append((ix["uarm_L"], ix["uarm_R"], 0.85 * dist("uarm_L", "uarm_R"), 1.15 * dist("uarm_L", "uarm_R")))
        self.cons = cons
        self.CI = np.array([c[0] for c in cons]); self.CJ = np.array([c[1] for c in cons])
        self.CLO = np.array([c[2] for c in cons]); self.CHI = np.array([c[3] for c in cons])
        w = np.ones(S.N)
        for n, v in (("hips", .5), ("thigh_L", .6), ("thigh_R", .6), ("spine1", .6), ("spine2", .8), ("spine3", .6)): w[ix[n]] = v
        self.w = w
        C = len(cons); cnt = np.zeros(S.N)
        Mi = np.zeros((S.N, C)); Mj = np.zeros((S.N, C))
        for c, (i, j, _, _) in enumerate(cons):
            Mi[i, c] = 1; Mj[j, c] = 1; cnt[i] += 1; cnt[j] += 1
        self.Mi, self.Mj, self.cnt = Mi, Mj, np.maximum(cnt, 1)
        # limbs: (upper, mid, end, side, frame cluster)
        self.limbs = []
        for s in ("L", "R"):
            for up, mid, end, cl in (("uarm_", "farm_", "hand_", "chest"), ("thigh_", "shin_", "foot_", "pelvis")):
                self.limbs.append((ix[up + s], ix[mid + s], ix[end + s], cl, up + s))
        self.B0 = {"pelvis": frame(P0[ix["spine1"]] - P0[ix["hips"]], P0[ix["thigh_R"]] - P0[ix["thigh_L"]]),
                   "chest": frame(P0[ix["neck"]] - P0[ix["spine3"]], P0[ix["clav_R"]] - P0[ix["clav_L"]])}
        self.pole0 = []; self.sgn0 = []; self.a0w = []
        hax = {n: np.array(v) for n, v in __import__("json").load(open(os.path.join(HERE, "skeleton.json")))["hinge"].items()}
        for (u, m, e, cl, nm) in self.limbs:
            v = P0[m] - (P0[u] + P0[e]) / 2; ln = unit(P0[e] - P0[u])
            pv = v - (v @ ln) * ln
            self.pole0.append(unit(pv))
            a0 = hax[nm]; self.a0w.append(a0)
            self.sgn0.append(np.sign(np.cross(P0[m] - P0[u], P0[e] - P0[m]) @ a0))
        self.reset()

    def reset(self):
        self.side = [p.copy() for p in self.pole0]
        self.nprev = [a.copy() for a in self.a0w]

    def _frames(self, X):
        S = self.S; ix = S.idx
        Wp = frame(X[ix["spine1"]] - X[ix["hips"]], X[ix["thigh_R"]] - X[ix["thigh_L"]]) @ self.B0["pelvis"].T
        Wc = frame(X[ix["neck"]] - X[ix["spine3"]], X[ix["clav_R"]] - X[ix["clav_L"]]) @ self.B0["chest"].T
        return {"pelvis": Wp, "chest": Wc}

    # ---- the solver core (positions only) -----------------------------------
    def core(self, X, pinned, drag):
        S = self.S; w = self.w.copy(); w[pinned] = 0.0
        di, dt = (drag if drag is not None else (-1, None))
        head = S.idx["head"]; neck = S.idx["neck"]; s3 = S.idx["spine3"]
        off_head = S.P0[head] - S.P0[neck]
        it = 0
        if not self.vec:
            Xl = [list(r) for r in X]; cons = [(int(a), int(b), float(c), float(d)) for a, b, c, d in self.cons]
            wl = [float(v) for v in w]
            sq = math.sqrt
            for it in range(1, self.max_iter + 1):
                if dt is not None: Xl[di] = [float(dt[0]), float(dt[1]), float(dt[2])]
                mv = 0.0
                for (i, j, lo, hi) in cons:
                    xi, xj = Xl[i], Xl[j]
                    dx = xj[0] - xi[0]; dy = xj[1] - xi[1]; dz = xj[2] - xi[2]
                    d = sq(dx*dx + dy*dy + dz*dz)
                    t = lo if d < lo else (hi if d > hi else d)
                    if t == d or d < 1e-9: continue
                    ws = wl[i] + wl[j]
                    if ws == 0.0: continue
                    k = (d - t) / (d * ws)
                    a = wl[i] * k; b = wl[j] * k
                    xi[0] += a*dx; xi[1] += a*dy; xi[2] += a*dz
                    xj[0] -= b*dx; xj[1] -= b*dy; xj[2] -= b*dz
                    m = abs(d - t)
                    if m > mv: mv = m
                Xn = np.array(Xl)
                mv = max(mv, self._poles(Xn, w))
                Xl = [list(r) for r in Xn]
                if mv < self.tol and (dt is None or it > 1): break
            Xn = np.array(Xl)
        else:
            Xn = X.copy(); wv = w
            CI, CJ, LO, HI, Mi, Mj, cnt = self.CI, self.CJ, self.CLO, self.CHI, self.Mi, self.Mj, self.cnt
            wI, wJ = wv[CI], wv[CJ]; ws = wI + wJ; okc = ws > 0
            inv = np.where(okc, 1.0 / np.where(okc, ws, 1.0), 0.0)
            omega = 1.6
            for it in range(1, self.max_iter * 3 + 1):
                if dt is not None: Xn[di] = dt
                D = Xn[CJ] - Xn[CI]; d = np.linalg.norm(D, axis=1)
                t = np.clip(d, LO, HI); err = d - t
                k = err / np.maximum(d, 1e-9) * inv
                Cv = D * k[:, None]
                dX = (Mi @ (Cv * wI[:, None]) - Mj @ (Cv * wJ[:, None])) / cnt[:, None]
                Xn = Xn + omega * dX
                mv = float(np.abs(err).max())
                mv = max(mv, self._poles(Xn, w))
                if mv < self.tol and (dt is None or it > 1): break
        # polish: a few constraint-only passes (drag released) so bone lengths are right
        for _ in range(8):
            Xn = self._pass(Xn, w)
        return Xn, it

    def _pass(self, X, w):
        if not self.vec:
            Xl = [list(r) for r in X]; sq = math.sqrt
            for (i, j, lo, hi) in self.cons:
                xi, xj = Xl[i], Xl[j]
                dx = xj[0] - xi[0]; dy = xj[1] - xi[1]; dz = xj[2] - xi[2]
                d = sq(dx*dx + dy*dy + dz*dz)
                t = lo if d < lo else (hi if d > hi else d)
                if t == d or d < 1e-9: continue
                ws = w[i] + w[j]
                if ws == 0.0: continue
                k = (d - t) / (d * ws); a = w[i] * k; b = w[j] * k
                xi[0] += a*dx; xi[1] += a*dy; xi[2] += a*dz; xj[0] -= b*dx; xj[1] -= b*dy; xj[2] -= b*dz
            return np.array(Xl)
        CI, CJ = self.CI, self.CJ
        wI, wJ = w[CI], w[CJ]; ws = wI + wJ
        inv = np.where(ws > 0, 1.0 / np.where(ws > 0, ws, 1.0), 0.0)
        D = X[CJ] - X[CI]; d = np.linalg.norm(D, axis=1)
        err = d - np.clip(d, self.CLO, self.CHI)
        Cv = D * (err / np.maximum(d, 1e-9) * inv)[:, None]
        return X + 1.6 * (self.Mi @ (Cv * wI[:, None]) - self.Mj @ (Cv * wJ[:, None])) / self.cnt[:, None]

    def _poles(self, X, w):
        """Knee/elbow must stay on the preferred side of the line root-end (no backwards bend). In place. Returns movement."""
        fr = self._frames(X); mv = 0.0
        for n, (u, m, e, cl, nm) in enumerate(self.limbs):
            if w[m] == 0: continue
            mid = (X[u] + X[e]) / 2; v = X[m] - mid; ln = unit(X[e] - X[u])
            pf = fr[cl] @ self.pole0[n]; pp = pf - (pf @ ln) * ln
            sref = pp / np.linalg.norm(pp) if np.linalg.norm(pp) > 0.35 else self.side[n]
            c = v @ sref
            if c < 0.002:
                X[m] += (0.002 - c) * sref; mv = max(mv, 0.002 - c)
        # light pull of the head back to its place on the neck (no head limit in the rig description)
        ix = self.S.idx; he = ix["head"]
        tgt = X[ix["neck"]] + fr["chest"] @ (self.S.P0[he] - self.S.P0[ix["neck"]])
        X[he] += 0.15 * (tgt - X[he])
        # weak posture prior on the upper spine (relative to the pelvis frame): gives the pose a way back (less hysteresis)
        for nm in ("spine2", "spine3"):
            j = ix[nm]; tj = X[ix["hips"]] + fr["pelvis"] @ (self.S.P0[j] - self.S.P0[ix["hips"]])
            X[j] += self.posture_k * (tj - X[j])
        return mv

    # ---- rotation extraction -------------------------------------------------
    def extract(self, X, pose):
        S = self.S; ix = S.idx; P0 = S.P0; N = S.N
        W = np.tile(I3, (N, 1, 1))
        W[ix["hips"]] = frame(X[ix["spine1"]] - X[ix["hips"]], X[ix["thigh_R"]] - X[ix["thigh_L"]]) @ self.B0["pelvis"].T
        def sw(j, k):
            p = S.parent[j]; Wp = W[p]
            W[j] = swing(Wp @ (P0[k] - P0[j]), X[k] - X[j]) @ Wp
        sw(ix["spine1"], ix["spine2"]); sw(ix["spine2"], ix["spine3"])
        W[ix["spine3"]] = frame(X[ix["neck"]] - X[ix["spine3"]], X[ix["clav_R"]] - X[ix["clav_L"]]) @ self.B0["chest"].T
        sw(ix["neck"], ix["head"]); sw(ix["head"], ix["head_end"])
        for n, (u, m, e, cl, nm) in enumerate(self.limbs):
            s = nm[-1]
            d1, d2 = X[m] - X[u], X[e] - X[m]
            cr = np.cross(d1, d2) * self.sgn0[n]
            nprev = self.nprev[n]
            if np.linalg.norm(cr) < 1e-6 * np.linalg.norm(d1) * np.linalg.norm(d2):
                nn = nprev
            elif cr @ nprev < 0:
                nn = nprev      # bend went backwards: keep the plane (reports as negative flex)
            else:
                nn = cr; self.nprev[n] = unit(cr)
            a0 = self.a0w[n]
            d10 = P0[m] - P0[u]; d20 = P0[e] - P0[m]
            if nm.startswith("uarm"):
                cl_j = ix["clav_" + s]; sw(cl_j, u)
            W[u] = frame(d1, nn) @ frame(d10, a0).T
            W[m] = frame(d2, nn) @ frame(d20, a0).T
            hand = ix["hand_" + s] if nm.startswith("uarm") else ix["foot_" + s]
            W[hand] = W[m] if nm.startswith("uarm") else W[m]
            if nm.startswith("thigh"):
                W[hand] = W[m]; sw(hand, ix["toe_" + s]); sw(ix["toe_" + s], ix["toe_end_" + s])
            # remember the side of the mid joint for the pole fallback
            v = X[m] - (X[u] + X[e]) / 2; ln = unit(d1 + d2); vp = v - (v @ ln) * ln
            if np.linalg.norm(vp) > 1e-4: self.side[n] = unit(vp)
        for i in range(N):
            if S.is_end[i] or S.names[i].startswith("hand_"): W[i] = W[S.parent[i]]
        rv = S.local_from_world(W)
        mask = np.zeros(N, bool); mask[S.dof_joints] = True; rv[~mask] = 0
        return W, rv

    def solve(self, pose, pins, drag):
        X = pose.info.get("particles", pose.P).copy(); pinned = []
        for j, p in pins: X[j] = p; pinned.append(j)
        Xn, it = self.core(X, pinned, drag)
        W, rv = self.extract(Xn, pose)
        out = pose.copy(); out.rv = rv; out.root = Xn[0].copy(); out.iters = it
        # the pose that would be written to a rig is the forward kinematics of the extracted rotations, not the particles
        out.P, out.W, out.L = self.S.fk(out.root, rv)
        out.info = {"particles": Xn, "capped": it >= self.max_iter}
        return out

class M2DLS:
    name = "M2_DLS"
    def __init__(self, S, vec=False, max_iter=15, w_pin=300.0, w_drag=3.0, lam=1e-3, mu=0.003, tol=1e-4, drag_clamp=0.10, lm=True, lam_min=1e-2, lam_max=10.0):
        self.lm, self.lam_min, self.lam_max = lm, lam_min, lam_max
        self.drag_clamp = drag_clamp   # max length of the drag error vector per iteration (m); None = off
        self.S, self.vec, self.max_iter = S, vec, max_iter
        self.w_pin, self.w_drag, self.lam, self.mu, self.tol = w_pin, w_drag, lam, mu, tol
        cols = [("root", 0, 3)]; c = 3
        for j in S.dof_joints:
            k = 1 if S.is_hinge[j] else 3
            cols.append(("j", j, k)); c += k
        self.cols = cols; self.ndof = c
        self.jcol = {}; c = 3
        for _, j, k in cols[1:]: self.jcol[j] = (c, k); c += k
        self.dj = np.array(S.dof_joints)
        # selection of the used columns in the (3 axes x joints) layout for the vec version
        sel = []
        for jj, j in enumerate(S.dof_joints):
            for a in range(1 if S.is_hinge[j] else 3): sel.append(jj * 3 + a)
        self.sel = np.array(sel)

    def solve(self, pose, pins, drag):
        S = self.S; tasks = [(j, np.asarray(p, float), self.w_pin) for j, p in pins]
        if drag is not None: tasks.append((drag[0], np.asarray(drag[1], float), self.w_drag))
        root = pose.root.copy(); rv = pose.rv.copy()
        fk = S.fk_vec if self.vec else S.fk
        Tj = np.array([t[0] for t in tasks]); Tt = np.array([t[1] for t in tasks]); Tw = np.sqrt([t[2] for t in tasks])
        has_drag = drag is not None
        def task_err(P):
            e = Tt - P[Tj]
            if has_drag and self.drag_clamp:
                n_ = np.linalg.norm(e[-1])
                if n_ > self.drag_clamp: e[-1] *= self.drag_clamp / n_
            return e
        def cost(P, rv_):
            e = task_err(P)
            return float(np.sum((e * Tw[:, None]) ** 2) + self.mu * np.sum(rv_[self.dj] ** 2))
        lam = self.lam_min if self.lm else self.lam
        P, W, L = fk(root, rv); c0 = cost(P, rv) if self.lm else 0.0
        it = 0; capped = True; rejected = 0
        for it in range(1, self.max_iter + 1):
            e = task_err(P)
            J = self._jac(P, W, Tj)                      # (3T, ndof)
            Jw = J * np.repeat(Tw, 3)[:, None]; ew = (e * Tw[:, None]).reshape(-1)
            A = Jw.T @ Jw + lam * np.eye(self.ndof)
            b = Jw.T @ ew
            pr = self._prior(W, rv)
            A[np.arange(3, self.ndof), np.arange(3, self.ndof)] += self.mu
            b[3:] += self.mu * pr
            d = np.linalg.solve(A, b)
            m = np.abs(d[3:]).max()
            if m > 0.35: d *= 0.35 / m
            root2, rv2 = self._apply(root, rv, W, d)
            P2, W2, L2 = fk(root2, rv2)
            if self.lm:
                c2 = cost(P2, rv2)
                if c2 > c0:                              # cost went up: reject the step, damp harder, try again
                    rejected += 1; lam = min(lam * 4.0, self.lam_max)
                    if lam >= self.lam_max and rejected > 3: capped = False; break
                    continue
                lam = max(lam / 3.0, self.lam_min); c0 = c2
            root, rv, P, W, L = root2, rv2, P2, W2, L2
            if np.abs(d).max() < self.tol and it > 1 and lam <= 10 * (self.lam_min if self.lm else self.lam): capped = False; break
        out = pose.copy(); out.root = root; out.rv = rv
        out.P, out.W, out.L = P, W, L; out.iters = it; out.info = {"capped": capped, "rejected": rejected}
        return out

    def _axis_w(self, W, j):
        S = self.S; p = S.parent[j]
        Wp = W[p] if p >= 0 else I3
        return Wp @ S.Q[j] @ S.hinge_axis_loc[j]

    def _jac(self, P, W, Tj):
        S = self.S; T = len(Tj); J = np.zeros((3 * T, self.ndof))
        for t in range(T): J[3*t:3*t+3, 0:3] = I3
        if not self.vec:
            for t in range(T):
                p = P[Tj[t]]
                for jj, j in enumerate(S.dof_joints):
                    if not S.anc[Tj[t], j]: continue
                    c0, k = self.jcol[j]
                    d = p - P[j]
                    Sk = -np.array([[0, -d[2], d[1]], [d[2], 0, -d[0]], [-d[1], d[0], 0]])
                    if S.is_hinge[j]: J[3*t:3*t+3, c0] = Sk @ self._axis_w(W, j)
                    else: J[3*t:3*t+3, c0:c0+3] = Sk
            return J
        dj = self.dj
        D = P[Tj][:, None, :] - P[dj][None, :, :]            # (T,nj,3)
        Sk = -skew_b(D)                                       # (T,nj,3,3)
        mask = S.anc[Tj][:, dj]                               # (T,nj)
        par = S.parent[dj]
        Wp = np.where((par >= 0)[:, None, None], W[np.maximum(par, 0)], I3)
        ax = (Wp @ (S.Q[dj] @ S.hinge_axis_loc[dj][..., None]))[..., 0]   # (nj,3)
        hv = S.is_hinge[dj]
        hcol = (Sk @ ax[None, :, :, None])[..., 0]            # (T,nj,3)
        hfull = np.stack([hcol, np.zeros_like(hcol), np.zeros_like(hcol)], -1)
        full = np.where(hv[None, :, None, None], hfull, Sk)   # (T,nj,3,3) columns = axes
        full = full * mask[:, :, None, None]
        # layout (T,3rows, nj*3 cols)
        Jm = np.transpose(full, (0, 2, 1, 3)).reshape(T * 3, len(dj) * 3)
        J[:, 3:] = Jm[:, self.sel]
        return J

    def _prior(self, W, rv):
        """Pull toward the neutral pose, expressed as a world rotation increment per dof."""
        S = self.S; out = np.zeros(self.ndof - 3)
        for j in S.dof_joints:
            c0, k = self.jcol[j]
            if S.is_hinge[j]:
                phi = rv[j] @ S.hinge_axis_loc[j]; out[c0-3] = -phi * 0.0 - 0.0  # hinges are left free in the prior (limits keep them sane)
            else:
                p = S.parent[j]; Wp = W[p] if p >= 0 else I3
                out[c0-3:c0] = Wp @ S.Q[j] @ (-rv[j])
        return out

    def _apply(self, root, rv, W, d):
        S = self.S; root = root + d[:3]; rv = rv.copy()
        if not self.vec:
            for j in S.dof_joints:
                c0, k = self.jcol[j]; p = S.parent[j]; Wp = W[p] if p >= 0 else I3
                if S.is_hinge[j]:
                    rv[j] = rv[j] + d[c0] * S.hinge_axis_loc[j]
                else:
                    w = d[c0:c0+3]
                    Lj = S.Q[j] @ exp_b(rv[j]) @ S.Q[j].T
                    Ln = exp_b(Wp.T @ w) @ Lj
                    rv[j] = log_b(S.Q[j].T @ Ln @ S.Q[j])
                lo, hi = S.lo[j], S.hi[j]
                if S.is_hinge[j]:
                    a = np.clip(rv[j] @ S.hinge_axis_loc[j], S.hlo[j], S.hhi[j]); rv[j] = a * S.hinge_axis_loc[j]
                else: rv[j] = np.clip(rv[j], lo, hi)
            return root, rv
        dj = self.dj; hv = S.is_hinge[dj]
        w = np.zeros((len(dj), 3)); phi = np.zeros(len(dj))
        for jj, j in enumerate(S.dof_joints):    # gather (small index copy only)
            pass
        c0 = np.array([self.jcol[j][0] for j in S.dof_joints])
        w = np.stack([d[c0], d[c0 + 1 if False else np.minimum(c0 + 1, self.ndof - 1)], d[np.minimum(c0 + 2, self.ndof - 1)]], 1)
        par = S.parent[dj]
        Wp = np.where((par >= 0)[:, None, None], W[np.maximum(par, 0)], I3)
        Q = S.Q[dj]
        Lj = Q @ exp_b(rv[dj]) @ np.swapaxes(Q, 1, 2)
        wl = (np.swapaxes(Wp, 1, 2) @ w[..., None])[..., 0]
        Ln = exp_b(wl) @ Lj
        new = log_b(np.swapaxes(Q, 1, 2) @ Ln @ Q)
        ax = S.hinge_axis_loc[dj]
        new[hv] = rv[dj][hv] + d[c0][hv][:, None] * ax[hv]
        rv[dj] = new
        return root, S.clamp(rv)
