"""Generic puppet skeleton (numpy only, no bpy). v2 of the 7175 reduced skeleton: nothing about a biped is written here.
Joints, parents, rotation kinds (ball / hinge / fixed / tip), limits, hinge axes and one anatomical axis rule come in as data
(from the rig map, through puppet.Rig). The numerical core (exp/log, fk_vec, local_from_world, clamp) is the same as skel.py of
the 7175 spike; only the construction is new.

Conventions (unchanged): lengths in metres, rest frame = armature space of the rig.
  L_i = Q_i exp(r_i) Q_i^T     rotation of joint i relative to its parent, in rest-aligned world axes
  W_i = W_parent L_i            world rotation delta from rest
  P_i = P_parent + W_parent off_i
"""
import math
import numpy as np

I3 = np.eye(3)


def skew_b(v):
    z = np.zeros(v.shape[:-1])
    return np.stack([np.stack([z, -v[..., 2], v[..., 1]], -1),
                     np.stack([v[..., 2], z, -v[..., 0]], -1),
                     np.stack([-v[..., 1], v[..., 0], z], -1)], -2)


def exp_b(v):
    th = np.linalg.norm(v, axis=-1)
    small = th < 1e-9
    k = v / np.where(small, 1.0, th)[..., None]
    K = skew_b(k)
    s = np.sin(th)[..., None, None]; c = np.cos(th)[..., None, None]
    R = I3 + s * K + (1 - c) * (K @ K)
    return np.where(small[..., None, None], I3 + skew_b(v), R)


def log_b(R):
    tr = R[..., 0, 0] + R[..., 1, 1] + R[..., 2, 2]
    th = np.arccos(np.clip((tr - 1) / 2, -1, 1))
    w = np.stack([R[..., 2, 1] - R[..., 1, 2], R[..., 0, 2] - R[..., 2, 0], R[..., 1, 0] - R[..., 0, 1]], -1) / 2
    s = np.sin(th)
    f = np.where(th < 1e-7, 1.0, th / np.where(s < 1e-9, 1.0, s))
    return w * f[..., None]


def unit(v):
    return v / max(np.linalg.norm(v), 1e-12)


def ang_about(axis, n, d):
    """signed angle of rotation about unit `axis` taking the projection of n to the projection of d"""
    n = n - (n @ axis) * axis; d = d - (d @ axis) * axis
    if np.linalg.norm(n) < 1e-9 or np.linalg.norm(d) < 1e-9: return 0.0
    return math.atan2(np.cross(n, d) @ axis, n @ d)


def rot_angle_deg(Ra, Rb):
    R = Ra.T @ Rb
    c = (np.trace(R) - 1.0) / 2.0
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


class SkelGen:
    """spec keys
      names, parent (-1 root), P (N,3), Q (N,3,3) rest frames, kind (list of 'ball'|'hinge'|'fixed'|'tip'),
      box_rad: {name: ([lo xyz],[hi xyz])}   box limit on the rotation vector in the joint's rest frame (ball joints)
      hinge: {name: dict(axis_world=(3,), child=name or None, bend_deg=(lo,hi) or None, range_rad=(lo,hi) or None)}
      rules: {name: dict(axis (3,) world unit, neutral_dir (3,), parent_neutral_dir (3,), positive_toward (3,), range_deg (lo,hi), rest_deg float)}
      frame: dict(fwd, lat, up)
    """
    def __init__(self, spec):
        self.names = list(spec["names"]); self.N = len(self.names)
        self.idx = {n: i for i, n in enumerate(self.names)}
        self.parent = np.array(spec["parent"], int)
        self.P0 = np.array(spec["P"], float)
        Q = np.array(spec["Q"], float); u, _, vt = np.linalg.svd(Q); self.Q = u @ vt
        self.kind = list(spec["kind"])
        self.frame = {k: np.array(v, float) for k, v in spec["frame"].items()}
        N = self.N
        self.off = self.P0 - self.P0[np.maximum(self.parent, 0)]; self.off[0] = 0
        self.is_end = np.array([k == "tip" for k in self.kind])
        depth = np.zeros(N, int)
        for i in range(1, N): depth[i] = depth[self.parent[i]] + 1
        self.depth = depth
        self.levels = [np.where(depth == k)[0] for k in range(depth.max() + 1)]
        self.rest_len = {(int(self.parent[i]), i): float(np.linalg.norm(self.P0[i] - self.P0[self.parent[i]])) for i in range(1, N)}
        self.dof_joints = [i for i, k in enumerate(self.kind) if k in ("ball", "hinge")]
        self.is_hinge = np.array([k == "hinge" for k in self.kind])
        self.kind_ball = np.array([k == "ball" for k in self.kind])
        self.hinge_axis_loc = np.zeros((N, 3))
        self.lo = np.full((N, 3), -3.14); self.hi = np.full((N, 3), 3.14)
        self.hlo = np.full(N, -3.14); self.hhi = np.full(N, 3.14)
        for n, (lo, hi) in spec.get("box_rad", {}).items():
            self.lo[self.idx[n]] = lo; self.hi[self.idx[n]] = hi
        self.flex_sign = np.ones(N); self.bend0 = np.zeros(N)
        for n, h in spec.get("hinge", {}).items():
            j = self.idx[n]
            self.hinge_axis_loc[j] = self.Q[j].T @ np.array(h["axis_world"], float)
        for n, h in spec.get("hinge", {}).items():
            j = self.idx[n]
            if h.get("range_rad") is not None:
                self.hlo[j], self.hhi[j] = h["range_rad"]
            elif h.get("bend_deg") is not None:
                a = int(self.parent[j]); c = self.idx[h["child"]]
                self.bend0[j] = self._bend(self.P0, a, j, c)
                best = []
                for sg in (+1, -1):
                    rv = np.zeros((N, 3)); rv[j] = self.hinge_axis_loc[j] * 0.1 * sg
                    Pf = self.fk(self.P0[0], rv)[0]
                    best.append(self._bend(Pf, a, j, c))
                self.flex_sign[j] = 1.0 if best[0] > best[1] else -1.0
                f_lo = math.radians(h["bend_deg"][0]) - self.bend0[j]; f_hi = math.radians(h["bend_deg"][1]) - self.bend0[j]
                if self.flex_sign[j] > 0: self.hlo[j] = f_lo; self.hhi[j] = f_hi
                else: self.hlo[j] = -f_hi; self.hhi[j] = -f_lo
        self.anc = np.zeros((N, N), bool)
        for t in range(N):
            p = self.parent[t]
            while p >= 0:
                self.anc[t, p] = True; p = self.parent[p]
        self.total_dof = 3 + sum(1 if self.is_hinge[j] else 3 for j in self.dof_joints)
        self.rules = {}
        for n, r in spec.get("rules", {}).items(): self._make_rule(self.idx[n], r)
        self.dof_mask = np.zeros(N, bool); self.dof_mask[self.dof_joints] = True

    @staticmethod
    def _bend(P, a, b, c):
        d1, d2 = P[b] - P[a], P[c] - P[b]
        return math.acos(np.clip(d1 @ d2 / (np.linalg.norm(d1) * np.linalg.norm(d2)), -1, 1))

    def _make_rule(self, j, r):
        """one anatomical axis rule: the component of the joint's rotation about `axis` is kept inside range_deg (degrees from the
        anatomical neutral). rest_deg is the joint's own anatomical angle in the rest pose; the parent's tilt is taken from the rest segment."""
        nd = unit(np.array(r["neutral_dir"], float)); pn = unit(np.array(r["parent_neutral_dir"], float))
        tip = unit(np.array(r["positive_toward"], float)); f = unit(np.array(r["axis"], float))
        if (np.cross(f, nd) @ tip) < 0: f = -f
        pd = unit(self.P0[j] - self.P0[self.parent[j]])
        rest_f = math.radians(r.get("rest_deg", 0.0)) - ang_about(f, pn, pd)
        a = unit(np.cross(f, tip)) if abs(f @ tip) < 0.99 else unit(np.cross(f, np.array([1.0, 0, 0])))
        t = np.cross(f, a)
        A = np.stack([f, a, t]); lo = np.full(3, -1e9); hi = np.full(3, 1e9); act = np.zeros(3, bool)
        lo[0] = math.radians(r["range_deg"][0]) - rest_f; hi[0] = math.radians(r["range_deg"][1]) - rest_f; act[0] = True
        self.rules[j] = (A, lo, hi, act, dict(rest_flex_deg=math.degrees(rest_f)))
        kq = int(np.argmax(np.abs(self.Q[j].T @ f))); self.lo[j, kq] = -3.14; self.hi[j, kq] = 3.14

    # ---- forward kinematics
    def fk(self, root, rv):
        N = self.N; P = np.zeros((N, 3)); W = np.zeros((N, 3, 3)); L = np.zeros((N, 3, 3))
        for i in range(N):
            Li = self.Q[i] @ exp_b(rv[i]) @ self.Q[i].T
            L[i] = Li; p = self.parent[i]
            if p < 0: W[i] = Li; P[i] = root
            else: W[i] = W[p] @ Li; P[i] = P[p] + W[p] @ self.off[i]
        return P, W, L

    def fk_vec(self, root, rv):
        N = self.N
        L = self.Q @ exp_b(rv) @ np.swapaxes(self.Q, 1, 2)
        P = np.zeros((N, 3)); W = np.zeros((N, 3, 3))
        W[0] = L[0]; P[0] = root
        for lv in self.levels[1:]:
            pa = self.parent[lv]; Wp = W[pa]
            W[lv] = Wp @ L[lv]
            P[lv] = P[pa] + (Wp @ self.off[lv][..., None])[..., 0]
        return P, W, L

    def local_from_world(self, W):
        par = np.maximum(self.parent, 0)
        Wp = W[par].copy(); Wp[0] = I3
        L = np.swapaxes(Wp, 1, 2) @ W
        return log_b(np.swapaxes(self.Q, 1, 2) @ L @ self.Q)

    def limit_excess(self, rv):  # V6 (item 1): how far (rad) every joint is outside its limits: max over its ball box components, hinge angle range and anatomical rule. 0 inside. Soft limits: the pose may be outside, this is for reports and tests
        rv = np.asarray(rv, float); out = np.zeros(self.N)
        for j in self.dof_joints:
            if self.is_hinge[j]:
                a = float(rv[j] @ self.hinge_axis_loc[j]); out[j] = max(0.0, a - self.hhi[j], self.hlo[j] - a)
            else:
                out[j] = float(np.max(np.maximum(rv[j] - self.hi[j], self.lo[j] - rv[j]).clip(0.0)))
            if j in self.rules and not self.is_hinge[j]:
                A, lo, hi, act, _ = self.rules[j]; c = float((A @ (self.Q[j] @ rv[j]))[0]); out[j] = max(out[j], c - hi[0], lo[0] - c, 0.0)
        return out

    def clamp(self, rv):
        rv = rv.copy(); h = self.is_hinge
        if h.any():
            ax = self.hinge_axis_loc[h]
            ang = np.clip(np.sum(rv[h] * ax, -1), self.hlo[h], self.hhi[h])
            hv = ang[:, None] * ax
        rv = np.clip(rv, self.lo, self.hi)
        if h.any(): rv[h] = hv
        rv[~self.dof_mask] = 0
        for j, (A, lo, hi, act, _) in self.rules.items():
            if j not in self.dof_joints: continue
            rw = self.Q[j] @ rv[j]; comp = A @ rw; c2 = np.clip(comp, lo, hi)
            rv[j] = self.Q[j].T @ (rw + A.T @ ((c2 - comp) * act))
        return rv


class Pose:
    __slots__ = ("root", "rv", "P", "W", "L", "iters", "info")
    def __init__(self, skel, root=None, rv=None):
        self.root = skel.P0[0].copy() if root is None else root
        self.rv = np.zeros((skel.N, 3)) if rv is None else rv
        self.P, self.W, self.L = skel.fk(self.root, self.rv)
        self.iters = 0; self.info = {}
    def copy(self):
        p = Pose.__new__(Pose)
        p.root = self.root.copy(); p.rv = self.rv.copy(); p.P = self.P.copy(); p.W = self.W.copy(); p.L = self.L.copy()
        p.iters = self.iters; p.info = dict(self.info)
        return p
