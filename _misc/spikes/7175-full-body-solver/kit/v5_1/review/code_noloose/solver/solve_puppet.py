"""V5 copy of solve_gen.py (the v3 solver, which stays the default and stays byte for byte as it was). With no extra argument it gives the same numbers as solve_gen.
Added in V5 (every changed line marked V5): per solve call the four switches (pin_rot: world orientation held with or without a position pin; frozen / frozen_root: LOCK rotation and
LOCK stop), pins at a point along a bone, soft world position springs (pos_spring, by body mass), and PuppetStaged (preset "puppet": limbs first, trunk only for what the limb cannot reach). V5
Puppet solver v2: damped least squares (Levenberg-Marquardt) on joint rotations with an analytic Jacobian and a one-pass V5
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
import math, os  # V51
import numpy as np
from skel_gen import exp_b as _exp_b_slow, log_b, I3, skew_b, Pose  # V51


def _skew_fast(v):  # V51
    """V51: skew matrices without np.stack (the step time profile showed 87 000 stack calls per 40 moves). Same numbers as skel_gen.skew_b."""  # V51
    s = np.zeros(v.shape[:-1] + (3, 3)); x = v[..., 0]; y = v[..., 1]; z = v[..., 2]  # V51
    s[..., 0, 1] = -z; s[..., 0, 2] = y; s[..., 1, 0] = z; s[..., 1, 2] = -x; s[..., 2, 0] = -y; s[..., 2, 1] = x  # V51
    return s  # V51


def exp_b(v):  # V51
    """V51: Rodrigues in the closed form cos(t) I + a [v]x + b v v^T (a = sin t / t, b = (1 - cos t) / t^2, series below t = 1e-4). Same rotation as skel_gen.exp_b to 1e-16."""  # V51
    t2 = np.einsum('...i,...i->...', v, v); th = np.sqrt(t2); small = th < 1e-4; ths = np.where(small, 1.0, th)  # V51
    a = np.where(small, 1.0 - t2 / 6.0, np.sin(ths) / ths); b = np.where(small, 0.5 - t2 / 24.0, (1.0 - np.cos(ths)) / (ths * ths))  # V51
    R = b[..., None, None] * (v[..., :, None] * v[..., None, :]) + a[..., None, None] * _skew_fast(v)  # V51
    c = 1.0 - b * t2; R[..., 0, 0] += c; R[..., 1, 1] += c; R[..., 2, 2] += c  # V51
    return R  # V51


_TRACE = None  # debugging: set to a list to collect (iteration, cost before, cost after, lam, max step, gain ratio) of every step  # V51
WARM_STAGES = os.environ.get("PUPPET_WARM_STAGES", "1") != "0"  # V51
NPASS = int(os.environ.get("PUPPET_NPASS", "2"))  # V51
DCOST_TOL = float(os.environ.get("PUPPET_DCOST", "1e-7"))  # V51: a step that lowers the cost by less than this is worth under 0.06 mm at the drag weight (30 x error^2)


def fk_fast(S, root, rv):  # V51
    """V51: forward kinematics of skel_gen.SkelGen.fk_vec with the fast exp"""  # V51
    N = S.N; L = S.Q @ exp_b(rv) @ np.swapaxes(S.Q, 1, 2)  # V51
    P = np.zeros((N, 3)); W = np.zeros((N, 3, 3)); W[0] = L[0]; P[0] = root  # V51
    for lv in S.levels[1:]:  # V51
        pa = S.parent[lv]; Wp = W[pa]; W[lv] = Wp @ L[lv]; P[lv] = P[pa] + (Wp @ S.off[lv][..., None])[..., 0]  # V51
    return P, W, L  # V51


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
                 hold_when_dragged=False, share_groups=(), share_w=300.0, swivel_chains=(), swivel_w=100.0, reach_chains=(), pos_spring=None, **over):  # V5
        self.S = S; self.preset = preset
        self.pos_spring = None if pos_spring is None else np.asarray(pos_spring, float)       # V5: per joint weight of a soft world position spring to the press pose (0 = none)
        self.supports_locks = True                                                              # V5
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
        Sk = -_skew_fast(D)  # V51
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
    def solve(self, pose, pins, drag, ref=None, pin_rot=(), frozen=(), frozen_root=False, carry=False, tol=None, lam0=None, max_iter=None, prior_to=None, prior_w=None):  # V5, V51
        """V51 extra arguments: carry = the springs of the joints below the dragged joint hold their place relative to the dragged joint (they ride with it), tol = convergence tolerance of the step (given: Nielsen
        damping, stop on a step that buys nothing; not given: the v3 rules, so press_e+ keeps its numbers), lam0 = the damping to start from, max_iter = iteration cap of this call, prior_to / prior_w = a Reference the posture prior pulls toward instead of the press pose, with this weight instead of mu (stages 2 to 4 of the staged solver).
        pose: start pose. pins [(joint, xyz)] or [(joint, xyz, (child, t))] (V5: the pinned point is joint + t * (child - joint), a point along a bone). drag (joint, xyz) or None.
        ref: Reference (the pose at press); None = taken from `pose`. V5: pin_rot = joints whose world orientation is held (PIN rotation, no position pin needed); frozen = joints whose
        rotation is not solved (LOCK rotation, and the joints a LOCK stop cuts off); frozen_root = the body position is not solved (LOCK stop reaching the root)."""  # V5
        S = self.S
        if ref is None: ref = Reference.from_pose(pose)
        prior_ref = ref if self.prior == "press" else Reference.rest(S)
        pk = 1.0  # V51
        if prior_to is not None: prior_ref = prior_to; pk = float(prior_w) / self.mu  # V51: the polish after a blend: stay near the blend (prior weight prior_w), but hold the pins
        or_ref = ref if self.orient_ref == "press" else Reference.rest(S)
        pin_c = [(int(pn[2][0]), float(pn[2][1])) if len(pn) > 2 and pn[2] is not None else None for pn in pins]       # V5: along-bone pins
        pins = [(pn[0], np.asarray(pn[1], float)) for pn in pins]  # V5
        tasks = [(j, p, self.w_pin) for j, p in pins]
        if drag is not None: tasks.append((drag[0], np.asarray(drag[1], float), self.w_drag)); pin_c.append(None)  # V5
        has_drag = drag is not None; dj_drag = drag[0] if has_drag else -1
        root = pose.root.copy(); rv = pose.rv.copy(); fk = lambda r_, v_: fk_fast(S, r_, v_)  # V51
        Tj = np.array([t[0] for t in tasks], int); Tt = np.array([t[1] for t in tasks]); Tw = np.sqrt([t[2] for t in tasks])
        # V5: pin points along a bone: task point = P[j] + t (P[c] - P[j]); Jacobian rows (1 - t) J_j + t J_c. Tc / Tf are the child joint and the fraction (0 = the joint itself).
        Tc = np.array([c_[0] if c_ is not None else tasks[i][0] for i, c_ in enumerate(pin_c)], int); Tf = np.array([c_[1] if c_ is not None else 0.0 for c_ in pin_c])  # V5
        along = bool(np.any(Tf != 0.0))  # V5
        pt_now = (lambda P_: P_[Tj] + Tf[:, None] * (P_[Tc] - P_[Tj])) if along else (lambda P_: P_[Tj])  # V5
        # orientation tasks: pinned parts that hold their orientation, plus the held joints (pelvis)
        otasks = []
        pinned_j = set(j for j, _ in pins)
        if self.orient_w is not None:
            for j in pinned_j:
                if j in self.orient_joints: otasks.append((j, or_ref.W[j], self.orient_w))
        for j in pin_rot:                      # V5: PIN rotation: the joint keeps its press world orientation at the pin weight; no position pin needed
            if not any(o[0] == int(j) for o in otasks): otasks.append((int(j), ref.W[int(j)], self.orient_w))  # V5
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
            e = tgt_now(P) - pt_now(P)  # V5
            if has_drag and self.drag_clamp:
                n_ = np.linalg.norm(e[-1])
                if n_ > self.drag_clamp: e[-1] *= self.drag_clamp / n_
            return e

        def rot_err(W_):
            return np.concatenate([log_b(oW[k] @ W_[j].T) * ow[k] for k, j in enumerate(oj)]) if oj else np.zeros(0)

        def cost(P, rv_, W_):
            e = task_err(P) if cfg_clamped else (tgt_now(P) - pt_now(P))        # v1 compared the clamped drag error; v2 compares the true error (the clamp only limits the step)  # V5
            c = float(np.sum((e * Tw[:, None]) ** 2)) + pk * self._prior_cost(rv_, prior_ref)  # V5, V51 (pk)
            if oj: c += float(np.sum(rot_err(W_) ** 2))
            if use_share: c += self._share_cost(rv_, ref)
            if use_dir: c += self._dir_cost(P, ref)
            if use_ori: c += self._ori_cost(W_, ref)
            if held.size: c += self.hpos_w * float(np.sum((P[held] - ref.P[held]) ** 2))
            if use_root: c += self.root_w * float(np.sum((P[0] - ref.P[0]) ** 2))
            if sidx.size: c += float(np.sum(swv * np.sum((P[sidx] - ref.P[sidx] - car[:, None] * (P[dj_drag] - ref.P[dj_drag])) ** 2, 1)))        # V5: position springs; V51: carried joints move with the dragged joint
            if swc: c += self.swivel_w * float(np.sum(sw_eval(P, W_)[0] ** 2))
            return c

        sidx = np.zeros(0, int); swv = np.zeros(0)                                              # V5: springs on every joint with weight > 0 except pinned and the dragged joint
        if self.pos_spring is not None:  # V5
            sidx = np.array([j for j in range(S.N) if self.pos_spring[j] > 0 and j not in pinned_j and j != dj_drag], int); swv = self.pos_spring[sidx]  # V5
        car = np.zeros(sidx.size)  # V51: 1 for a spring joint below the dragged joint (it holds its place relative to the dragged joint instead of in the room)
        if carry and has_drag and sidx.size: car = np.array([1.0 if S.anc[j, dj_drag] else 0.0 for j in sidx])  # V51
        use_dir = self.dir_w > 0
        use_root = self.root_w > 0 and dj_drag != 0
        use_ori = self.ori_w > 0
        held = np.zeros(0, int)
        if self.hpos_w > 0 and has_drag:
            # (h) every joint that is not carried by the dragged joint (its subtree), is not its parent and has no task of its own stays where it was (soft world pin)
            sub = set([dj_drag]) | set(int(i) for i in range(S.N) if S.anc[i, dj_drag]); sub.add(int(S.parent[dj_drag])); sub |= pinned_j; sub.add(0)
            held = np.array([j for j in range(S.N) if j not in sub], int)
        tol_ = self.tol if tol is None else tol; nu_ = 2.0  # V51
        dj_arr = np.array([dj_drag], int) if has_drag else np.zeros(0, int)  # V51
        if oj:  # V51: the orientation rows of the pinned and held joints: the ball joint blocks do not change between iterations, only the hinge columns do (they follow the parent's frame)
            oj_arr = np.array(oj, int); Jr_c = np.zeros((len(oj), 3, self.ndof)); hing = []  # V51
            for j_ in S.dof_joints:  # V51
                msk = (oj_arr == j_) | S.anc[oj_arr, j_]  # V51
                if not msk.any(): continue  # V51
                c0_, kk_ = self.jcol[j_]  # V51
                if S.is_hinge[j_]: hing.append((j_, c0_, msk))  # V51
                else:  # V51
                    for a_ in range(3): Jr_c[msk, a_, c0_ + a_] = 1.0  # V51
        lam = self.lam_min if lam0 is None else min(max(float(lam0), self.lam_min), self.lam_max)  # V51: the damping the last solve of this stage ended with
        P, W, L = fk(root, rv); c0 = cost(P, rv, W)
        it = 0; capped = True; rejected = 0; nd = self.ndof; n_as = 0
        for it in range(1, (self.max_iter if max_iter is None else max_iter) + 1):  # V51 (max_iter)
            e = task_err(P)
            J = self._jac(P, W, Tj)
            if along: J = J + (self._jac(P, W, Tc) - J) * np.repeat(Tf, 3)[:, None]              # V5: (1 - t) J_j + t J_c
            pr = self._prior_vec(W, rv, prior_ref)
            Jw = J * np.repeat(Tw, 3)[:, None]; ew = (e * Tw[:, None]).reshape(-1)
            if oj:
                Jr3 = Jr_c.copy()  # V51 (same rows as the loop over oj x dof joints it replaces)
                for j_, c0_, msk in hing: Jr3[msk, :, c0_] = self._axis_w(W, j_)  # V51
                Jr = Jr3.reshape(3 * len(oj), nd) * np.repeat(ow, 3)[:, None]  # V51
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
            if sidx.size:     # V5: spring rows
                sq = np.sqrt(swv)  # V5
                Js = self._jac(P, W, sidx)  # V51: carried springs: the target of the joint is its press place plus the move of the dragged joint
                if car.any(): Js = Js - np.repeat(car, 3)[:, None] * np.tile(self._jac(P, W, dj_arr), (len(sidx), 1))  # V51
                Jw = np.vstack([Jw, Js * np.repeat(sq, 3)[:, None]]); ew = np.concatenate([ew, ((ref.P[sidx] - P[sidx] + car[:, None] * (P[dj_drag] - ref.P[dj_drag])) * sq[:, None]).reshape(-1)])  # V5, V51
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
            free = np.ones(nd, bool)
            if frozen_root: free[:3] = False                       # V5: LOCK stop reaching the body: the body position is not solved
            for jf in frozen:                                       # V5: LOCK rotation / LOCK stop: the rotation columns of these joints are not solved
                if int(jf) in self.jcol: c0f, kkf = self.jcol[int(jf)]; free[c0f:c0f + kkf] = False  # V5
            pre = None  # V51
            for attempt in range(NPASS if tol is not None else 2):  # V51 (NPASS: active set passes of the staged solver)
                Jf = Jw * free[None, :]
                A = Jf.T @ Jf + lam * np.eye(nd); b = Jf.T @ ew
                ar = np.arange(3, nd)
                A[ar, ar] += self.mu * pk * kvec; b[3:] += self.mu * pk * kvec * pr * free[3:]  # V51 (pk)
                d = np.linalg.solve(A, b) * free
                if attempt == (NPASS if tol is not None else 2) - 1: break  # V51
                mm_ = np.abs(d[3:]).max(); dd_ = d * (0.35 / mm_ if mm_ > 0.35 else 1.0)
                _, raw = self._apply(root, rv, W, dd_, clamp=False); cl = S.clamp(raw.copy())
                dfc = np.abs(cl - raw).max(1); hit = [int(j) for j in self.dj[dfc[self.dj] > 1e-9]]  # V51 (vectorised)
                if not hit:  # V51
                    if mm_ <= 0.35: pre = (root + d[:3], cl)  # V51: this is the step that is applied below; not computed twice
                    break  # V51
                for j in hit:
                    c0_, kk_ = self.jcol[j]; free[c0_:c0_ + kk_] = False
                n_as += 1
            m = np.abs(d[3:]).max()
            if m > 0.35: d *= 0.35 / m
            if pre is not None and m <= 0.35: root2, rv2 = pre  # V51
            else: root2, rv2 = self._apply(root, rv, W, d)  # V51
            P2, W2, L2 = fk(root2, rv2)
            c2 = cost(P2, rv2, W2)
            if tol is not None:  # V51: Nielsen's damping update from the gain ratio (actual / predicted reduction of the model the step solves). The fixed x4 / 1/3 rule above rejected every second step near a stretched limb.
                pred = 2.0 * float(d @ b) - float(d @ (A @ d)) + lam * float(d @ d)  # V51
                rho = (c0 - c2) / pred if pred > 1e-30 else (1.0 if c2 <= c0 else -1.0)  # V51
                if _TRACE is not None: _TRACE.append((it, float(c0), float(c2), float(lam), float(np.abs(d).max()), float(rho)))  # V51
                if not (c2 <= c0 and rho > 0):  # V51
                    rejected += 1; lam = min(lam * nu_, self.lam_max); nu_ *= 2.0  # V51
                    if lam >= self.lam_max and rejected > 3: capped = False; break  # V51
                    continue  # V51
                lam = max(lam * max(1.0 / 3.0, 1.0 - (2.0 * rho - 1.0) ** 3), self.lam_min); nu_ = 2.0; dc_ = c0 - c2; c0 = c2  # V51
                root, rv, P, W, L = root2, rv2, P2, W2, L2  # V51
                if (np.abs(d).max() < tol_ or dc_ < DCOST_TOL + 1e-5 * c0) and it > 1 and lam <= 1.0: capped = False; break  # V51: the step is small, or no longer buys anything (see DCOST_TOL)
                continue  # V51
            if c2 > c0:
                rejected += 1; lam = min(lam * 4.0, self.lam_max)
                if lam >= self.lam_max and rejected > 3: capped = False; break
                continue
            lam = max(lam / 3.0, self.lam_min); c0 = c2
            root, rv, P, W, L = root2, rv2, P2, W2, L2
            if np.abs(d).max() < tol_ and it > 1 and lam <= 10 * self.lam_min: capped = False; break  # V51 (tol_)
        out = pose.copy(); out.root = root; out.rv = rv
        out.P, out.W, out.L = P, W, L; out.iters = it
        out.info = {"capped": capped, "rejected": rejected, "active_set_passes": n_as, "cost": c0, "lam": lam}  # V51 (lam)
        return out


# ============================================================================================== V5
# V5: preset "puppet" = hierarchy order + mass springs (the pins review's recommendation, "HFx1")
# ============================================================================================== V5
def derive_stages(S, up=None, spec=None):  # V5
    """V5: the staged groups, from the skeleton alone (or from a map table `spec`: dict(trunk=[names], neck=[names], g2=[...], g3=[...], g4=[...])).
    trunk path = from the root along the child with the biggest subtree, until a joint (not the root) with two or more non-tip children (the chest). g4 = the root, g3 = the other V5
    trunk joints, g2 = the dof children of the chest (neck, clavicles). `trunk_set` (for the free limb) = trunk path plus the neck (the chest child whose subtree reaches highest)."""  # V5
    N = S.N; kids = {i: [k for k in range(N) if S.parent[k] == i] for i in range(N)}  # V5
    size = {i: 1 + sum(1 for k in range(N) if S.anc[k, i]) for i in range(N)}  # V5
    if spec:  # V5
        ix = S.idx  # V5
        g2 = [ix[n] for n in spec["g2"]]; g3 = [ix[n] for n in spec["g3"]]; g4 = [ix[n] for n in spec["g4"]]; trunk = set(ix[n] for n in spec["trunk"])  # V5
        return dict(g2=g2, g3=g3, g4=g4, trunk_set=trunk, top=g3[-1] if g3 else 0)  # V5
    path = [0]; cur = 0  # V5
    while True:  # V5
        nk = [k for k in kids[cur] if not S.is_end[k]]  # V5
        if not nk: break  # V5
        if cur != 0 and len(nk) >= 2: break  # V5
        cur = max(nk, key=lambda k: size[k]); path.append(cur)  # V5
    top = path[-1]  # V5
    g2 = [k for k in kids[top] if not S.is_end[k] and k in S.dof_joints]  # V5
    upv = np.array([0, 0, 1.0]) if up is None else np.asarray(up, float)  # V5
    def reach(k): return max(float(S.P0[m] @ upv) for m in [k] + [m for m in range(N) if S.anc[m, k]])  # V5
    neck = max(g2, key=reach) if g2 else None  # V5
    trunk = set(path) | ({neck} if neck is not None else set())  # V5
    return dict(g2=g2, g3=[j for j in path[1:] if j in S.dof_joints], g4=[0] if 0 in S.dof_joints else [], trunk_set=trunk, top=top)  # V5


class PuppetStaged:  # V5, V51
    """V5 preset "puppet". Every mouse move is solved in stages (the dragged limb and the head free, the trunk frozen); only if the drag or a pin is still missed, the
    clavicles and neck join, then the spine, then the hips rotation and the body position. Free body parts are held softly in place in the room (a world position spring on every joint
    by its share of the body mass, strength = `spring` times one thirtieth of the drag weight); the dragged limb carries no spring. Pins and locks work as in PuppetSolver (kwargs).

    V51 (the same pose for the same mouse position, no pops):
    * Reference. Everything that resists a move is measured from the reference pose (the pose at press, or at the last pin / lock change), never from the previous move: the trunk and
      the body position of stage 1 are set to their reference values, the springs, the posture prior and the orientation holds already pointed there. The previous move's results are only the
      starting points of the iterations (`warm`, one pose per stage), so the answer is a function of (reference, pins, target) and not of the path.
    * Continuous stages. X_k = the solution with the groups up to k free (the stages of V5). The pose that is returned is F_1 = X_1, F_k = (1 - c_k) F_(k-1) + c_k X_k (joint rotation vectors and
      the body position), c_k = ramp(shortfall of F_(k-1)), shortfall = max(drag miss / tol, pin miss / pin_tol), ramp = smoothstep from 0 at ramp[0] (1) to 1 at ramp[1] (4). A group joins gradually, in
      proportion to how far the stage before still misses, so nothing switches at a threshold. (A stiffer prior on the trunk was tried first: closing a gap along a stretched limb takes a rotation of
      about sqrt(gap), so the trunk does not move at all until the prior is nearly gone and then moves all at once.)
    * Springs below the dragged joint follow it (carry): the unpinned chains that hang below a dragged trunk joint (the free arms when the hips are dragged) keep their place relative to the
      dragged joint, not in the room. A limb drag does not carry anything (nothing hangs below the dragged limb end)."""  # V51
    name = "puppet_v51"; supports_locks = True; start = "previous"; uses_warm = True  # V5, V51

    def __init__(self, S, make_inner, mass, stages, spring=1.0, tol=0.0011, pin_tol=0.00054, height=1.0, ramp=tuple(float(x) for x in os.environ.get("PUPPET_RAMP", "1,4").split(",")), pin_ramp_hi=3.0, solve_tol=float(os.environ.get("PUPPET_SOLVE_TOL", "3e-4")), carry=True, max_iter=40, polish_w=float(os.environ.get("PUPPET_POLISH_W", "0.03")), polish_iter=6, **_ignored):  # V5, V51
        self.S = S; self.make_inner = make_inner; self.mass = np.asarray(mass, float); self.st = stages; self.spring = float(spring)  # V5
        self.tol = tol * height; self.pin_tol = pin_tol * height; self.cache = {}; self.stage_used = []; self.groups = [stages["g2"], stages["g3"], stages["g4"]]  # V5
        self.ramp = tuple(ramp); self.pin_ramp_hi = pin_ramp_hi; self.solve_tol = solve_tol; self.carry = bool(carry); self.last = {}; self.height = height; self.max_iter = max_iter; self.polish_w = polish_w; self.polish_iter = polish_iter  # V51

    def _mask(self, dj):  # V5
        S = self.S; m = np.ones(S.N); trunk = self.st["trunk_set"]  # V5
        if dj is None or dj < 0: return m  # V5
        if dj in trunk: m[dj] = 0; return m  # V5
        for k in range(S.N):  # V5
            if k == dj or S.anc[k, dj]: m[k] = 0  # V5
        p = int(S.parent[dj])  # V5
        while p >= 0 and p not in trunk: m[p] = 0; p = int(S.parent[p])  # V5
        return m  # V5

    def inner(self, dj):  # V5
        if dj not in self.cache: self.cache[dj] = self.make_inner(self.spring * self.mass * self._mask(dj))  # V5
        return self.cache[dj]  # V5

    @property  # V5
    def cfg(self): return self.inner(-1).cfg  # V5
    def settings(self): return dict(preset="puppet", spring=self.spring, tol=self.tol, pin_tol=self.pin_tol, ramp=self.ramp, carry=self.carry, inner=self.inner(-1).settings())  # V5, V51

    def _c(self, r):  # V51
        lo, hi = self.ramp; x = min(max((r - lo) / (hi - lo), 0.0), 1.0); return x * x * (3.0 - 2.0 * x)  # V51

    def _pose_at(self, like, root, rv):  # V51
        out = like.copy(); out.root = np.array(root, float); out.rv = np.array(rv, float); out.P, out.W, out.L = fk_fast(self.S, out.root, out.rv); return out  # V51

    def solve(self, pose, pins, drag, ref=None, pin_rot=(), frozen=(), frozen_root=False, warm=None):  # V5, V51
        S = self.S; dj, tgt = drag; tgt = np.asarray(tgt, float); inner = self.inner(dj)  # V5  # V51
        if ref is None: ref = Reference.from_pose(pose)  # V51
        if warm is None: warm = {}  # V51
        pin_pts = []  # V5
        for pn in pins:  # V5
            c_ = pn[2] if len(pn) > 2 and pn[2] is not None else None  # V5
            pin_pts.append((pn[0], np.asarray(pn[1], float), c_))  # V5
        locks = set(int(x) for x in frozen)  # V51
        n_mv = warm.get("n", 0); warm["n"] = n_mv + 1  # V51
        if "ref_pose" not in warm: warm["ref_pose"] = self._pose_at(pose, ref.P[0], ref.rv)  # V51: the reference pose with the root where the reference has it

        def shortfall(o):  # V51
            miss = float(np.linalg.norm(o.P[dj] - tgt))  # V5  # V51
            pe = max([float(np.linalg.norm(((o.P[j] + c_[1] * (o.P[c_[0]] - o.P[j])) if c_ is not None else o.P[j]) - p)) for j, p, c_ in pin_pts], default=0.0)  # V5  # V51
            rp = pe / self.pin_tol  # V51: a pin is hard: its miss counts on a narrower ramp (from ramp[0] to pin_ramp_hi pin tolerances) than the drag's
            if rp > self.ramp[0]: rp = self.ramp[0] + (rp - self.ramp[0]) * (self.ramp[1] - self.ramp[0]) / (self.pin_ramp_hi - self.ramp[0])  # V51
            return max(miss / self.tol, rp)  # V51

        r_old = warm.get("r", {})  # V51: shortfall each stage's input had in the previous move

        def run(stage, start, prev=None):  # V51: the solution with the groups up to `stage` free (the V5 stage), from `start`; prev = the pose of the stage before: the posture prior of a later stage pulls toward it (reg_w)
            fz = [j for g in self.groups[stage - 1:] for j in g if j != dj]  # V5
            root_fz = (stage <= 3) and dj != 0  # V5
            # a stage whose result will be taken whole (the stage before missed by more than 1.5 x the ramp) and is not the last one only has to say that it still misses: two iterations from its last result V51
            loose = False  # REVIEW PATCH (was: stage < 4 and r_old.get(stage, 0.0) > 1.5 * self.ramp[1]): every stage gets its full iteration budget
            o = inner.solve(start, pins, drag, ref=ref, pin_rot=pin_rot, frozen=sorted(set(fz) | locks), frozen_root=bool(root_fz or frozen_root), carry=self.carry, tol=self.solve_tol,  # V5, V51
                            lam0=warm.get(("lam", stage)), max_iter=(2 if loose else self.max_iter), prior_to=None, prior_w=None)  # V51
            warm[("lam", stage)] = min(o.info["lam"], 1.0); return o  # V51

        X = run(1, warm.get(1, warm["ref_pose"])); warm[1] = X  # V51: stage 1 starts from the previous stage 1 result (the trunk of every stage 1 result is the reference)
        F = X; r = shortfall(F); used = 1; rs = [r]; cs = []; its = [X.iters]; rej = [X.info["rejected"]]; rx = [r]  # V51
        for stage in (2, 3, 4):  # V51
            c = self._c(r)  # V51: how much of this stage's solution is taken, from how far the pose so far still misses
            if c <= 0.003: break  # V51
            w_ = warm.get(stage)  # V51
            w_ = warm.get(stage); start = (w_[1] if (w_ is not None and w_[0] == n_mv - 1 and WARM_STAGES) else X)  # V51: WARM_STAGES: the same stage of the previous move when it ran (faster), else the stage before (X: the stage before's own solution, so the two blended solutions are neighbours)
            Xs = run(stage, start); warm[stage] = (n_mv, Xs); X = Xs; rx.append(shortfall(Xs))  # V51
            F = self._pose_at(F, (1.0 - c) * F.root + c * Xs.root, (1.0 - c) * F.rv + c * Xs.rv); F.iters = Xs.iters  # V51
            r = shortfall(F); used = stage; rs.append(r); cs.append(c); its.append(Xs.iters); rej.append(Xs.info["rejected"])  # V51
        if self.polish_w > 0 and (pins or len(pin_rot)) and any(0.003 < c_ < 0.997 for c_ in cs):  # V51: a blend of two solutions is exact to first order only: where they differ much (a trunk that can take two quite different shapes) a pin can slip several mm
            pe = max([float(np.linalg.norm(((F.P[j] + c_[1] * (F.P[c_[0]] - F.P[j])) if c_ is not None else F.P[j]) - p)) for j, p, c_ in pin_pts], default=0.0) / self.pin_tol  # V51
            g = min(max((pe - 1.0) / (self.pin_ramp_hi - 1.0), 0.0), 1.0); g = g * g * (3.0 - 2.0 * g)  # V51: only when a pin is off by more than its tolerance, and in proportion
            if g > 0.003:  # V51: one short solve from the blend, with the posture prior pulling to the blend, puts the pins and the drag back; taken in proportion g
                fz = [j for g_ in self.groups[used - 1:] for j in g_ if j != dj]; root_fz = (used <= 3) and dj != 0  # V51
                Fp = inner.solve(F, pins, (dj, tgt), ref=ref, pin_rot=pin_rot, frozen=sorted(set(fz) | locks), frozen_root=bool(root_fz or frozen_root), carry=self.carry, tol=self.solve_tol, max_iter=self.polish_iter, prior_to=Reference.from_pose(F), prior_w=self.polish_w)  # V51
                F = self._pose_at(F, (1.0 - g) * F.root + g * Fp.root, (1.0 - g) * F.rv + g * Fp.rv); r = shortfall(F); rs.append(r); its.append(Fp.iters)  # V51
        warm["r"] = {k + 1: v for k, v in enumerate(rs)}  # V51: r[k] = the shortfall of the pose after stage k
        self.stage_used.append(used); self.last = dict(shortfall=rs, participation=cs, stage=used, iters=its, rejected=rej, shortfall_X=rx)  # V5, V51
        F.iters = sum(its); return F  # V51
