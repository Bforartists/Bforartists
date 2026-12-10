"""Puppet solver v2: damped least squares (Levenberg-Marquardt) on joint rotations with an analytic Jacobian and a one-pass
active set for joint limits. Numerical core (the Jacobian, the rotation update, the damping rule, the active set) is the 7175
solver (solvers.M2DLS / solver2.M2DLS2 / solver_as.M2DLS2AS) written once and generalised. What is new:

  reference   : what "unchanged" means. A Reference holds the rotation vectors and world rotations of the pose at press (R1, R2) or of
                the rest pose (the v1 behaviour, kept selectable as prior="rest" / orient_ref="rest").
  orient pins : a pinned part listed in orient_joints is held at the reference orientation (press orientation by default).
  stiffness   : per joint weight of the posture prior relative to mu (heavier for pelvis and spine than for limbs).
  hold        : joints that keep the reference orientation as a soft task (the pelvis), with their own weight.
  share       : groups of joints (the spine) that share the change of bend evenly (each joint's change from the reference is pulled
                toward the mean change of the group).
  start       : "previous" (warm start from the previous move) or "press" (every move starts from the pose at press, so the result
                depends only on the cursor, not on the path).
No joint names live here. Everything comes from SkelGen and from the arguments.
"""
import math
import numpy as np
from skel_gen import exp_b, log_b, I3, skew_b, Pose


class Reference:
    """rv (N,3): rotation vectors of the reference pose, W (N,3,3): its world rotations, P (N,3): its joint positions"""
    def __init__(self, rv, W, P):
        self.rv = rv; self.W = W; self.P = P
    @staticmethod
    def from_pose(pose): return Reference(pose.rv.copy(), pose.W.copy(), pose.P.copy())
    @staticmethod
    def rest(S):
        P, W, L = S.fk_vec(S.P0[0], np.zeros((S.N, 3)))
        return Reference(np.zeros((S.N, 3)), W, P)


def _p(**kw):
    d = dict(prior="press", orient_ref="press", hinge_prior=True, rules=False, stiff=False, start="previous", dir_w=0.0, hold_dragged=False, share=True, swivel=False,
             root_w=0.0, ori_w=0.0, hpos_w=0.0, reach=0.0)
    d.update(kw); return d

# Presets. The letters follow the three ideas of the task: (a) every move starts from the pose at press, (b) explicit rules for redundant joints,
# (c) per joint stiffness. The others were found in the drift study: (d) bone direction prior, (e) rules extended (the dragged joint keeps its
# orientation, the pelvis keeps it also when dragged, the pelvis keeps its position unless dragged). press_e is the default.
PRESETS = {
    # v1 behaviour, for comparison: prior toward the rest pose, orientation pins at the rest orientation, no rules
    "legacy":    dict(prior="rest", orient_ref="rest", hinge_prior=False, rules=False, stiff=False, start="previous", cost_clamped=True, dir_w=0.0, hold_dragged=False, share=True, swivel=False,
                      root_w=0.0, ori_w=0.0, hpos_w=0.0, reach=0.0),
    # R1 + R2 only: prior and orientation pins toward the pose at press
    "press":     _p(),
    # (a) every move starts from the pose at press
    "press_a":   _p(start="press"),
    # (b) as asked: the pelvis keeps its press orientation unless it is the dragged part; the spine shares the change of bend evenly
    "press_b":   _p(rules=True),
    # (c) per joint stiffness (table in the map)
    "press_c":   _p(stiff=True),
    "press_bc":  _p(rules=True, stiff=True),
    "press_abc": _p(rules=True, stiff=True, start="press"),
    # (d) bone direction prior: every bone keeps its world direction (as at press) unless a task needs it to move; heavy joints are protected by the
    #     geometry (a pelvis tilt turns every bone above it), no table of weights
    "press_d":   _p(dir_w=0.1),
    # (e) rules extended: the dragged ball joint keeps its world orientation, the pelvis keeps its orientation also when dragged, the pelvis keeps its position unless dragged
    "press_e":   _p(rules=True, hold_dragged=True, hold_when_dragged=True, root_w=3.0),
    # (d) + (e)
    "press_de":  _p(rules=True, hold_dragged=True, hold_when_dragged=True, root_w=3.0, dir_w=0.1),
    # tried and dropped (kept selectable): limb swivel hold, world orientation prior, soft world pins on the joints the drag does not carry, reach limit
    "press_es":  _p(rules=True, hold_dragged=True, hold_when_dragged=True, root_w=3.0, swivel=True),
    "press_o":   _p(ori_w=0.02),
    "press_eh":  _p(rules=True, hold_dragged=True, hold_when_dragged=True, root_w=3.0, hpos_w=3.0),
    "press_er":  _p(rules=True, hold_dragged=True, hold_when_dragged=True, root_w=10.0, reach=0.01),
}


class PuppetSolver:
    name = "puppet_v2"

    def __init__(self, S, preset="press_abc", w_pin=3000.0, w_drag=30.0, orient_w=3000.0, mu=0.003, lam_min=1e-2, lam_max=10.0,
                 max_iter=15, tol=1e-4, drag_clamp=0.10, orient_joints=(), stiffness=None, hold_joints=(), hold_w=300.0,
                 hold_when_dragged=False, share_groups=(), share_w=300.0, swivel_chains=(), swivel_w=100.0, reach_chains=(),
                 frozen_joints=(), frozen_root=False, pos_spring=None, damp=None, **over):   # REVIEW-COPY: 4 new arguments
        self.S = S; self.preset = preset
        cfg = dict(cost_clamped=False); cfg.update(PRESETS[preset]); cfg.update(over)
        self.cfg = cfg
        self.prior = cfg["prior"]; self.orient_ref = cfg["orient_ref"]; self.hinge_prior = cfg["hinge_prior"]
        self.use_rules = cfg["rules"]; self.use_stiff = cfg["stiff"]; self.start = cfg["start"]; self.dir_w = cfg["dir_w"]; self.hold_dragged = cfg["hold_dragged"]; self.root_w = cfg.get("root_w", 0.0); self.ori_w = cfg.get("ori_w", 0.0); self.hpos_w = cfg.get("hpos_w", 0.0); self.reach_margin = cfg.get("reach", 0.0)
        self.hold_when_dragged = cfg.get("hold_when_dragged", hold_when_dragged)
        self.use_share = cfg["share"]; self.use_swivel = cfg["swivel"]
        self.swivel_chains = [tuple(int(j) for j in c) for c in swivel_chains]; self.swivel_w = swivel_w
        self.reach = {}          # end joint -> (root joint, max reach): a dragged limb end cannot pull the body (reach rule)
        for (r_, m_, e_) in self.swivel_chains: self.reach[e_] = (r_, S.rest_len[(int(S.parent[m_]), int(m_))] + S.rest_len[(int(S.parent[e_]), int(e_))])
        self.w_pin, self.w_drag, self.orient_w, self.mu = w_pin, w_drag, orient_w, mu
        self.lam_min, self.lam_max, self.max_iter, self.tol, self.drag_clamp = lam_min, lam_max, max_iter, tol, drag_clamp
        self.orient_joints = set(int(j) for j in orient_joints)
        self.hold_joints = [int(j) for j in hold_joints]; self.hold_w = hold_w
        self.share_groups = [[int(j) for j in g] for g in share_groups]; self.share_w = share_w
        k = np.ones(S.N)
        if stiffness is not None: k = 1.0 + (np.array(stiffness, float) - 1.0) * cfg.get("stiff_scale", 1.0)
        self.k_all = k
        # columns
        cols = [("root", 0, 3)]; c = 3
        for j in S.dof_joints:
            kk = 1 if S.is_hinge[j] else 3
            cols.append(("j", j, kk)); c += kk
        self.ndof = c
        self.jcol = {}; c = 3
        for _, j, kk in cols[1:]: self.jcol[j] = (c, kk); c += kk
        self.dj = np.array(S.dof_joints)
        sel = []
        for jj, j in enumerate(S.dof_joints):
            for a in range(1 if S.is_hinge[j] else 3): sel.append(jj * 3 + a)
        self.sel = np.array(sel)
        self.balls = np.array([j for j in S.dof_joints if not S.is_hinge[j]], int)
        self.hinges = np.array([j for j in S.dof_joints if S.is_hinge[j]], int)
        self.bcols = np.array([self.jcol[j][0] - 3 for j in self.balls], int)
        self.hcols = np.array([self.jcol[j][0] - 3 for j in self.hinges], int)
        self.bpar = S.parent[self.balls]
        self.kcol = np.ones(self.ndof - 3)         # stiffness per column (used when stiffness is on)
        for j in S.dof_joints:
            c0, kk = self.jcol[j]; self.kcol[c0 - 3:c0 - 3 + kk] = k[j]
        self.last_cost_terms = None
        # REVIEW-COPY: frozen joints (rotation columns not solved), frozen root translation, per joint world position springs to the press pose,
        # per column damping weights of the Levenberg-Marquardt step (default: identity, as the kit)
        self.frozen_joints = [int(j) for j in frozen_joints]; self.frozen_root = bool(frozen_root)
        self.pos_spring = None if pos_spring is None else np.asarray(pos_spring, float)
        self.damp = np.ones(self.ndof) if damp is None else np.asarray(damp, float)

    def settings(self):
        return dict(preset=self.preset, **self.cfg, w_pin=self.w_pin, w_drag=self.w_drag, orient_w=self.orient_w, mu=self.mu, max_iter=self.max_iter,
                    hold_w=self.hold_w, hold_when_dragged=self.hold_when_dragged, share_w=self.share_w,
                    hold_joints=[self.S.names[j] for j in self.hold_joints], share_groups=[[self.S.names[j] for j in g] for g in self.share_groups],
                    stiffness={self.S.names[j]: float(self.k_all[j]) for j in range(self.S.N) if self.k_all[j] != 1.0})

    # ---- numerical core (7175) ---------------------------------------------------------------
    def _axis_w(self, W, j):
        S = self.S; p = S.parent[j]
        Wp = W[p] if p >= 0 else I3
        return Wp @ S.Q[j] @ S.hinge_axis_loc[j]

    def _jac(self, P, W, Tj):
        S = self.S; T = len(Tj); J = np.zeros((3 * T, self.ndof))
        for t in range(T): J[3 * t:3 * t + 3, 0:3] = I3
        dj = self.dj
        D = P[Tj][:, None, :] - P[dj][None, :, :]
        Sk = -skew_b(D)
        mask = S.anc[Tj][:, dj]
        par = S.parent[dj]
        Wp = np.where((par >= 0)[:, None, None], W[np.maximum(par, 0)], I3)
        ax = (Wp @ (S.Q[dj] @ S.hinge_axis_loc[dj][..., None]))[..., 0]
        hv = S.is_hinge[dj]
        hcol = (Sk @ ax[None, :, :, None])[..., 0]
        hfull = np.stack([hcol, np.zeros_like(hcol), np.zeros_like(hcol)], -1)
        full = np.where(hv[None, :, None, None], hfull, Sk)
        full = full * mask[:, :, None, None]
        Jm = np.transpose(full, (0, 2, 1, 3)).reshape(T * 3, len(dj) * 3)
        J[:, 3:] = Jm[:, self.sel]
        return J

    def _apply(self, root, rv, W, d, clamp=True):
        S = self.S; root = root + d[:3]; rv = rv.copy()
        dj = self.dj; hv = S.is_hinge[dj]
        c0 = np.array([self.jcol[j][0] for j in S.dof_joints])
        w = np.stack([d[c0], d[np.minimum(c0 + 1, self.ndof - 1)], d[np.minimum(c0 + 2, self.ndof - 1)]], 1)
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
        return root, (S.clamp(rv) if clamp else rv)

    # ---- posture prior toward the reference (R2) ----------------------------------------------
    def _prior_vec(self, W, rv, ref):
        S = self.S; out = np.zeros(self.ndof - 3); b = self.balls
        if len(b):
            r = log_b(exp_b(ref.rv[b]) @ np.swapaxes(exp_b(rv[b]), 1, 2))
            Wp = np.where((self.bpar >= 0)[:, None, None], W[np.maximum(self.bpar, 0)], I3)
            v = (Wp @ (S.Q[b] @ r[..., None]))[..., 0]
            for k in range(3): out[self.bcols + k] = v[:, k]
        if self.hinge_prior and len(self.hinges):
            h = self.hinges; ax = S.hinge_axis_loc[h]
            out[self.hcols] = np.sum(ref.rv[h] * ax, -1) - np.sum(rv[h] * ax, -1)
        return out

    def _prior_cost(self, rv, ref):
        S = self.S; c = 0.0; kk = self.k_all if self.use_stiff else np.ones(S.N)
        b = self.balls
        if len(b):
            d = log_b(np.swapaxes(exp_b(ref.rv[b]), 1, 2) @ exp_b(rv[b]))
            c += float(np.sum(kk[b] * np.sum(d ** 2, -1)))
        if len(self.hinges):
            h = self.hinges; c += float(np.sum(kk[h] * np.sum((rv[h] - ref.rv[h]) ** 2, -1)))
        return self.mu * c

    # ---- share rule ---------------------------------------------------------------------------
    def _share_rows(self, W, rv, ref):
        """rows and residual of the share rule: the change from the reference (in rest aligned axes) of every joint of a group is
        pulled toward the group mean. returns (J (3k_total, ndof), e (3k_total)) or None"""
        S = self.S; Js = []; es = []
        for g in self.share_groups:
            k = len(g)
            s = np.stack([S.Q[j] @ (rv[j] - ref.rv[j]) for j in g])             # (k,3)
            mean = s.mean(0)
            B = np.zeros((3 * k, self.ndof))
            for a, j in enumerate(g):
                p = S.parent[j]; Wp = W[p] if p >= 0 else I3
                c0 = self.jcol[j][0]
                for bb in range(k):
                    coef = (1.0 if a == bb else 0.0) - 1.0 / k
                    jb = g[bb]; pb = S.parent[jb]; Wpb = W[pb] if pb >= 0 else I3; cb = self.jcol[jb][0]
                    B[3 * a:3 * a + 3, cb:cb + 3] += coef * Wpb.T
            Js.append(B); es.append((mean[None, :] - s).reshape(-1))
        if not Js: return None
        return np.vstack(Js), np.concatenate(es)

    def _share_cost(self, rv, ref):
        S = self.S; c = 0.0
        for g in self.share_groups:
            s = np.stack([S.Q[j] @ (rv[j] - ref.rv[j]) for j in g]); c += float(np.sum((s - s.mean(0)) ** 2))
        return self.share_w * c

    # ---- bone direction prior (d) ----------------------------------------------------------------
    def _dir_setup(self):
        S = self.S
        if getattr(self, "_dir_ok", False): return
        self._dir_j = np.arange(1, S.N); self._dir_p = S.parent[1:]
        self._dir_len = np.array([max(S.rest_len[(int(S.parent[j]), int(j))], 1e-6) for j in self._dir_j])
        self._dir_ok = True

    def _dir_rows(self, P, W, ref):
        """rows of the bone direction prior: for every bone (parent -> joint) the world vector change divided by the rest length"""
        self._dir_setup(); S = self.S; N = S.N
        Jall = self._jac(P, W, np.arange(N))
        j, p = self._dir_j, self._dir_p
        v = P[j] - P[p]; v0 = ref.P[j] - ref.P[p]
        e = ((v0 - v) / self._dir_len[:, None]).reshape(-1)
        rows = np.zeros((3 * len(j), self.ndof))
        for a in range(3):
            rows[a::3] = (Jall[3 * j + a] - Jall[3 * p + a]) / self._dir_len[:, None]
        rows[:, :3] = 0.0
        return rows, e

    def _dir_cost(self, P, ref):
        self._dir_setup(); j, p = self._dir_j, self._dir_p
        d = ((ref.P[j] - ref.P[p]) - (P[j] - P[p])) / self._dir_len[:, None]
        return self.dir_w * float(np.sum(d ** 2))

    # ---- world orientation prior (o) ---------------------------------------------------------------
    def _ori_setup(self):
        if getattr(self, "_ori_ok", False): return
        S = self.S
        self._ori_j = np.array([j for j in S.dof_joints], int)
        self._ori_mask = (S.anc | np.eye(S.N, dtype=bool))[self._ori_j][:, self.dj]        # (n, ndof_joints): joint dj[k] moves the orientation of ori_j[i]
        self._ori_ok = True

    def _ori_rows(self, W, ref):
        """rows of the world orientation prior: every dof joint keeps the world rotation it had in the reference. Turning a joint turns
        every joint below it, so heavy joints (pelvis, spine) are protected by the geometry alone."""
        self._ori_setup(); S = self.S; oj = self._ori_j; n = len(oj)
        rows = np.zeros((n, 3, self.ndof))
        par = S.parent[self.dj]; Wp = np.where((par >= 0)[:, None, None], W[np.maximum(par, 0)], I3)
        ax = (Wp @ (S.Q[self.dj] @ S.hinge_axis_loc[self.dj][..., None]))[..., 0]
        for kk, j in enumerate(self.dj):
            c0, k = self.jcol[j]; m = self._ori_mask[:, kk]
            if S.is_hinge[j]: rows[m, :, c0] = ax[kk]
            else:
                for a in range(3): rows[m, a, c0 + a] = 1.0
        e = log_b(ref.W[oj] @ np.swapaxes(W[oj], 1, 2)).reshape(-1)
        return rows.reshape(3 * n, self.ndof), e

    def _ori_cost(self, W, ref):
        self._ori_setup(); oj = self._ori_j
        return self.ori_w * float(np.sum(log_b(ref.W[oj] @ np.swapaxes(W[oj], 1, 2)) ** 2))

    # ---- the solve ----------------------------------------------------------------------------
    def solve(self, pose, pins, drag, ref=None):
        """pose: start pose. pins [(joint, xyz)]. drag (joint, xyz) or None. ref: Reference (the pose at press); None = taken from `pose`"""
        S = self.S
        if ref is None: ref = Reference.from_pose(pose)
        prior_ref = ref if self.prior == "press" else Reference.rest(S)
        or_ref = ref if self.orient_ref == "press" else Reference.rest(S)
        pins = [(j, np.asarray(p, float)) for j, p in pins]
        tasks = [(j, p, self.w_pin) for j, p in pins]
        if drag is not None: tasks.append((drag[0], np.asarray(drag[1], float), self.w_drag))
        has_drag = drag is not None; dj_drag = drag[0] if has_drag else -1
        root = pose.root.copy(); rv = pose.rv.copy(); fk = S.fk_vec
        Tj = np.array([t[0] for t in tasks], int); Tt = np.array([t[1] for t in tasks]); Tw = np.sqrt([t[2] for t in tasks])
        # orientation tasks: pinned parts that hold their orientation, plus the held joints (pelvis)
        otasks = []
        pinned_j = set(j for j, _ in pins)
        if self.orient_w is not None:
            for j in pinned_j:
                if j in self.orient_joints: otasks.append((j, or_ref.W[j], self.orient_w))
        if self.use_rules:
            for j in self.hold_joints:
                if j in pinned_j or any(o[0] == j for o in otasks): continue
                if j == dj_drag and not self.hold_when_dragged: continue
                otasks.append((j, ref.W[j], self.hold_w))
        if self.hold_dragged and has_drag:
            if S.kind_ball[dj_drag] and not any(o[0] == dj_drag for o in otasks):
                otasks.append((dj_drag, ref.W[dj_drag], self.hold_w))
        oj = [o[0] for o in otasks]; oW = [o[1] for o in otasks]; ow = np.sqrt([o[2] for o in otasks]) if otasks else np.zeros(0)
        use_share = self.use_rules and self.use_share and bool(self.share_groups); cfg_clamped = self.cfg["cost_clamped"]
        kvec = self.kcol if self.use_stiff else np.ones(self.ndof - 3)

        # limb swivel (s): press direction of the middle joint around the root-end axis, in the root's parent frame
        swc = []
        if self.use_swivel and self.swivel_chains:
            rest_ref = None
            for (r, m, e_) in self.swivel_chains:
                if m == dj_drag: continue
                par = S.parent[r]
                a0 = ref.P[e_] - ref.P[r]; v0 = ref.P[m] - ref.P[r]; a0 = a0 / max(np.linalg.norm(a0), 1e-9); pp_ = v0 - (v0 @ a0) * a0
                Wp0 = ref.W[par] if par >= 0 else I3; src = ref
                if np.linalg.norm(pp_) < 0.01 * max(np.linalg.norm(v0), 1e-9):       # straight at press: use the rest pose's direction
                    if rest_ref is None: rest_ref = Reference.rest(S)
                    src = rest_ref; a0 = src.P[e_] - src.P[r]; a0 = a0 / np.linalg.norm(a0); v0 = src.P[m] - src.P[r]; pp_ = v0 - (v0 @ a0) * a0
                    Wp0 = src.W[par] if par >= 0 else I3
                l1 = S.rest_len[(int(S.parent[m]), int(m))]; l2 = S.rest_len[(int(S.parent[e_]), int(e_))]
                swc.append((r, m, e_, Wp0.T @ (pp_ / np.linalg.norm(pp_)), l1, l2))
        swm = np.array([c[1] for c in swc], int)

        def sw_fn(Pr, Pe, Pm, Wp, ul, l1, l2):
            """residual (3,) of one chain: where the middle joint should be on its circle minus where it is, times sqrt(fade)"""
            ax = Pe - Pr; L_ = np.linalg.norm(ax)
            if L_ < 1e-6: return np.zeros(3)
            a = ax / L_; x = (L_ * L_ + l1 * l1 - l2 * l2) / (2 * L_); rho2 = l1 * l1 - x * x
            if rho2 <= 1e-10: return np.zeros(3)
            u = Wp @ ul; u = u - (u @ a) * a; nu = np.linalg.norm(u)
            if nu < 1e-4: return np.zeros(3)
            f = min(nu / 0.3, 1.0) ** 2
            return math.sqrt(f) * (Pr + x * a + math.sqrt(rho2) * u / nu - Pm)

        def sw_eval(P, W_):
            res = np.zeros((len(swc), 3))
            for k, (r, m, e_, ul, l1, l2) in enumerate(swc):
                par = S.parent[r]; Wp = W_[par] if par >= 0 else I3
                res[k] = sw_fn(P[r], P[e_], P[m], Wp, ul, l1, l2)
            return res, None

        def sw_rows(P, W_):
            """residual and its Jacobian (finite differences on the 12 inputs P_root, P_end, P_mid, parent rotation, chained with the analytic
            position and orientation Jacobians)"""
            K_ = len(swc); res = np.zeros((K_, 3)); Jout = np.zeros((3 * K_, nd))
            Jall = self._jac(P, W_, np.concatenate([[c[0], c[2], c[1]] for c in swc]).astype(int))
            eps = 1e-6
            for k, (r, m, e_, ul, l1, l2) in enumerate(swc):
                par = S.parent[r]; Wp = W_[par] if par >= 0 else I3
                base = sw_fn(P[r], P[e_], P[m], Wp, ul, l1, l2); res[k] = base
                if not base.any(): continue
                Jr_, Je_, Jm_ = Jall[9 * k:9 * k + 3], Jall[9 * k + 3:9 * k + 6], Jall[9 * k + 6:9 * k + 9]
                # orientation Jacobian of the parent frame (world increments)
                Jw_ = np.zeros((3, nd))
                if par >= 0:
                    for j_ in S.dof_joints:
                        if j_ == par or S.anc[par, j_]:
                            c0_, kk = self.jcol[j_]
                            if S.is_hinge[j_]: Jw_[:, c0_] = self._axis_w(W_, j_)
                            else: Jw_[:, c0_:c0_ + 3] = np.eye(3)
                for a_ in range(3):
                    d = np.zeros(3); d[a_] = eps
                    dr = (sw_fn(P[r] + d, P[e_], P[m], Wp, ul, l1, l2) - base) / eps
                    de = (sw_fn(P[r], P[e_] + d, P[m], Wp, ul, l1, l2) - base) / eps
                    dm = (sw_fn(P[r], P[e_], P[m] + d, Wp, ul, l1, l2) - base) / eps
                    dw = (sw_fn(P[r], P[e_], P[m], exp_b(d) @ Wp, ul, l1, l2) - base) / eps
                    Jout[3 * k:3 * k + 3] += np.outer(dr, Jr_[a_]) + np.outer(de, Je_[a_]) + np.outer(dm, Jm_[a_]) + np.outer(dw, Jw_[a_])
            # the residual is (target - mid): the step solves J d = res, with J the Jacobian of (mid - target)... sign: res decreases when J d = res
            return res, -Jout

        reach_on = self.reach_margin > 0 and has_drag and dj_drag in self.reach
        if reach_on: r_root, r_len = self.reach[dj_drag]; r_len = r_len * (1.0 - self.reach_margin)

        def tgt_now(P):
            """the task targets; the dragged limb end is pulled back onto the sphere of its full reach around the chain root (reach rule)"""
            if not reach_on: return Tt
            T2 = Tt.copy(); v = Tt[-1] - P[r_root]; n = np.linalg.norm(v)
            if n > r_len: T2[-1] = P[r_root] + v * (r_len / n)
            return T2

        def task_err(P):
            e = tgt_now(P) - P[Tj]
            if has_drag and self.drag_clamp:
                n_ = np.linalg.norm(e[-1])
                if n_ > self.drag_clamp: e[-1] *= self.drag_clamp / n_
            return e

        def rot_err(W_):
            return np.concatenate([log_b(oW[k] @ W_[j].T) * ow[k] for k, j in enumerate(oj)]) if oj else np.zeros(0)

        def cost(P, rv_, W_):
            e = task_err(P) if cfg_clamped else (tgt_now(P) - P[Tj])        # v1 compared the clamped drag error; v2 compares the true error (the clamp only limits the step)
            c = float(np.sum((e * Tw[:, None]) ** 2)) + self._prior_cost(rv_, prior_ref)
            if oj: c += float(np.sum(rot_err(W_) ** 2))
            if use_share: c += self._share_cost(rv_, ref)
            if use_dir: c += self._dir_cost(P, ref)
            if use_ori: c += self._ori_cost(W_, ref)
            if held.size: c += self.hpos_w * float(np.sum((P[held] - ref.P[held]) ** 2))
            if use_root: c += self.root_w * float(np.sum((P[0] - ref.P[0]) ** 2))
            if swc: c += self.swivel_w * float(np.sum(sw_eval(P, W_)[0] ** 2))
            if sidx.size: c += float(np.sum(swv * np.sum((P[sidx] - ref.P[sidx]) ** 2, 1)))     # REVIEW-COPY
            return c

        use_dir = self.dir_w > 0
        use_root = self.root_w > 0 and dj_drag != 0
        use_ori = self.ori_w > 0
        held = np.zeros(0, int)
        if self.hpos_w > 0 and has_drag:
            # (h) every joint that is not carried by the dragged joint (its subtree), is not its parent and has no task of its own stays where it was (soft world pin)
            sub = set([dj_drag]) | set(int(i) for i in range(S.N) if S.anc[i, dj_drag]); sub.add(int(S.parent[dj_drag])); sub |= pinned_j; sub.add(0)
            held = np.array([j for j in range(S.N) if j not in sub], int)
        # REVIEW-COPY: springs on every joint with weight > 0, except pinned joints and the dragged joint
        sidx = np.zeros(0, int); swv = np.zeros(0)
        if self.pos_spring is not None:
            sidx = np.array([j for j in range(S.N) if self.pos_spring[j] > 0 and j not in pinned_j and j != dj_drag], int); swv = self.pos_spring[sidx]
        lam = self.lam_min
        P, W, L = fk(root, rv); c0 = cost(P, rv, W)
        it = 0; capped = True; rejected = 0; nd = self.ndof; n_as = 0
        for it in range(1, self.max_iter + 1):
            e = task_err(P)
            J = self._jac(P, W, Tj)
            pr = self._prior_vec(W, rv, prior_ref)
            Jw = J * np.repeat(Tw, 3)[:, None]; ew = (e * Tw[:, None]).reshape(-1)
            if oj:
                Jr = np.zeros((3 * len(oj), nd))
                for k_, jt in enumerate(oj):
                    for j_ in S.dof_joints:
                        if j_ == jt or S.anc[jt, j_]:
                            c0_, kk = self.jcol[j_]
                            if S.is_hinge[j_]: Jr[3 * k_:3 * k_ + 3, c0_] = self._axis_w(W, j_)
                            else: Jr[3 * k_:3 * k_ + 3, c0_:c0_ + 3] = np.eye(3)
                    Jr[3 * k_:3 * k_ + 3] *= ow[k_]
                Jw = np.vstack([Jw, Jr]); ew = np.concatenate([ew, rot_err(W)])
            if use_share:
                sh = self._share_rows(W, rv, ref)
                if sh is not None:
                    sw = math.sqrt(self.share_w)
                    Jw = np.vstack([Jw, sh[0] * sw]); ew = np.concatenate([ew, sh[1] * sw])
            if held.size:
                Jh = self._jac(P, W, held); sh_ = math.sqrt(self.hpos_w)
                Jw = np.vstack([Jw, Jh * sh_]); ew = np.concatenate([ew, (ref.P[held] - P[held]).reshape(-1) * sh_])
            if use_ori:
                Jo, eo = self._ori_rows(W, ref); so = math.sqrt(self.ori_w)
                Jw = np.vstack([Jw, Jo * so]); ew = np.concatenate([ew, eo * so])
            if use_root:
                Jroot = np.zeros((3, nd)); Jroot[:, :3] = np.eye(3); sr = math.sqrt(self.root_w)
                Jw = np.vstack([Jw, Jroot * sr]); ew = np.concatenate([ew, (ref.P[0] - P[0]) * sr])
            if swc:
                res, Jsw = sw_rows(P, W)
                ssw = math.sqrt(self.swivel_w)
                Jw = np.vstack([Jw, Jsw * ssw]); ew = np.concatenate([ew, res.reshape(-1) * ssw])
            if use_dir:
                Jd, ed = self._dir_rows(P, W, ref)
                sd = math.sqrt(self.dir_w); Jw = np.vstack([Jw, Jd * sd]); ew = np.concatenate([ew, ed * sd])
            if sidx.size:   # REVIEW-COPY: spring rows
                sq = np.sqrt(swv)
                Jw = np.vstack([Jw, self._jac(P, W, sidx) * np.repeat(sq, 3)[:, None]]); ew = np.concatenate([ew, ((ref.P[sidx] - P[sidx]) * sq[:, None]).reshape(-1)])
            free = np.ones(nd, bool)
            if self.frozen_root: free[:3] = False            # REVIEW-COPY
            for jf in self.frozen_joints:                     # REVIEW-COPY
                c0f, kkf = self.jcol[jf]; free[c0f:c0f + kkf] = False
            for attempt in range(2):
                Jf = Jw * free[None, :]
                A = Jf.T @ Jf + lam * np.diag(self.damp); b = Jf.T @ ew        # REVIEW-COPY: per column damping (kit: identity)
                ar = np.arange(3, nd)
                A[ar, ar] += self.mu * kvec; b[3:] += self.mu * kvec * pr * free[3:]
                d = np.linalg.solve(A, b) * free
                if attempt == 1: break
                mm_ = np.abs(d[3:]).max(); dd_ = d * (0.35 / mm_ if mm_ > 0.35 else 1.0)
                _, raw = self._apply(root, rv, W, dd_, clamp=False); cl = S.clamp(raw.copy())
                hit = [j for j in S.dof_joints if np.abs(cl[j] - raw[j]).max() > 1e-9]
                if not hit: break
                for j in hit:
                    c0_, kk_ = self.jcol[j]; free[c0_:c0_ + kk_] = False
                n_as += 1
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
        out.info = {"capped": capped, "rejected": rejected, "active_set_passes": n_as, "cost": c0}
        return out
