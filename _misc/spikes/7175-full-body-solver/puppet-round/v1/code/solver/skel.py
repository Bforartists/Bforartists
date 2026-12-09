"""Reduced skeleton, rotation helpers and forward kinematics (numpy). Not run directly.
Conventions: lengths in metres, rest frame = armature space of the rig.
A pose is (root position, per-joint local rotation vector r_i in the joint's rest frame Q_i).
  L_i = Q_i exp(r_i) Q_i^T   (rotation of joint i relative to its parent, in rest-aligned world axes)
  W_i = W_parent L_i         (world rotation delta from rest)
  P_i = P_parent + W_parent off_i      (off_i = rest offset to the parent joint)
"""
import json, os, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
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

def frame(a, b):
    """Orthonormal frame (columns) from direction a and a second vector b."""
    x = unit(a)
    y = b - (b @ x) * x
    y = unit(y)
    return np.stack([x, y, np.cross(x, y)], 1)

def swing(d_from, d_to):
    """Shortest rotation taking unit d_from to unit d_to."""
    a, b = unit(d_from), unit(d_to)
    c = float(a @ b)
    if c < -0.999999:
        ax = unit(np.cross(a, [1, 0, 0]) if abs(a[0]) < .9 else np.cross(a, [0, 1, 0]))
        return exp_b(ax * math.pi)
    v = np.cross(a, b)
    K = skew_b(v)
    return I3 + K + K @ K / (1 + c)

# joint limits in the joint's rest frame, on the rotation vector (rad). guesses, not anatomy.
LIMITS = {  # name prefix: (lo xyz, hi xyz)
    "hips": ([-3.0] * 3, [3.0] * 3),
    "spine1": ([-.45] * 3, [.45] * 3), "spine2": ([-.45] * 3, [.45] * 3), "spine3": ([-.45] * 3, [.45] * 3),
    "neck": ([-.6, -.8, -.6], [.6, .8, .6]), "head": ([-.6, -.8, -.6], [.6, .8, .6]),
    "clav": ([-.4] * 3, [.4] * 3), "uarm": ([-2.2] * 3, [2.2] * 3), "thigh": ([-2.0, -1.0, -1.4], [1.2, 1.0, 1.4]),
    "foot": ([-.8, -.5, -.6], [.8, .5, .6]),
}
HINGES = ("farm", "shin", "toe")
MAX_FLEX = math.radians(150)

class Skel:
    def __init__(self, path=os.path.join(HERE, "skeleton.json")):
        d = json.load(open(path))
        self.names = d["names"]; self.N = len(self.names)
        self.idx = {n: i for i, n in enumerate(self.names)}
        self.parent = np.array(d["parent"])
        self.P0 = np.array(d["P"]); self.Q = np.array(d["Q"])
        u, _, vt = np.linalg.svd(self.Q); self.Q = u @ vt      # rest frames came from float32: make them exactly orthonormal
        self.ctrlQ = d["ctrlQ"]; self.ctrl = d["ctrl"]; self.org = d["org"]
        self.off = self.P0 - self.P0[np.maximum(self.parent, 0)]; self.off[0] = 0
        self.is_end = np.array(["_end" in n for n in self.names])
        depth = np.zeros(self.N, int)
        for i in range(1, self.N): depth[i] = depth[self.parent[i]] + 1
        self.depth = depth
        self.levels = [np.where(depth == k)[0] for k in range(depth.max() + 1)]
        self.edges = [(int(self.parent[i]), i) for i in range(1, self.N)]
        self.rest_len = {e: float(np.linalg.norm(self.P0[e[1]] - self.P0[e[0]])) for e in self.edges}
        # degrees of freedom: all non-end joints except the hands (locked to the forearm)
        self.dof_joints = [i for i, n in enumerate(self.names) if not self.is_end[i] and not n.startswith("hand_")]
        self.hinge = {}; self.hinge_axis_loc = np.zeros((self.N, 3)); self.is_hinge = np.zeros(self.N, bool)
        self.lo = np.full((self.N, 3), -3.14); self.hi = np.full((self.N, 3), 3.14)
        self.hlo = np.full(self.N, -3.14); self.hhi = np.full(self.N, 3.14)
        for i, n in enumerate(self.names):
            base = n.split("_")[0]
            if base in LIMITS:
                self.lo[i], self.hi[i] = LIMITS[base]
        hax = d["hinge"]
        for i, n in enumerate(self.names):
            if n.split("_")[0] in HINGES and not self.is_end[i]:
                self.is_hinge[i] = True
                self.hinge_axis_loc[i] = self.Q[i].T @ np.array(hax[n])
        # flex sign + limits for hinges from rest geometry
        self.flex_sign = np.ones(self.N); self.bend0 = np.zeros(self.N)
        for s in ("L", "R"):
            for j, (a, c) in (("farm_", ("uarm_", "hand_")), ("shin_", ("thigh_", "foot_"))):
                ji, ai, ci = self.idx[j + s], self.idx[a + s], self.idx[c + s]
                self.bend0[ji] = self._bend(self.P0, ai, ji, ci)
                best = []
                for sg in (+1, -1):
                    rv = np.zeros((self.N, 3)); rv[ji] = self.hinge_axis_loc[ji] * 0.1 * sg
                    Pf = self.fk(np.zeros(3) + self.P0[0], rv)[0]
                    best.append(self._bend(Pf, ai, ji, ci))
                self.flex_sign[ji] = 1.0 if best[0] > best[1] else -1.0
                f_lo, f_hi = -self.bend0[ji], MAX_FLEX - self.bend0[ji]
                if self.flex_sign[ji] > 0: self.hlo[ji] = f_lo; self.hhi[ji] = f_hi
                else: self.hlo[ji] = -f_hi; self.hhi[ji] = -f_lo
            ti = self.idx["toe_" + s]
            self.hlo[ti] = -0.8; self.hhi[ti] = 0.8
        # ancestors: anc[t, j] true if joint j is a strict ancestor of node t
        self.anc = np.zeros((self.N, self.N), bool)
        for t in range(self.N):
            p = self.parent[t]
            while p >= 0:
                self.anc[t, p] = True; p = self.parent[p]
        self.total_dof = 3 + sum(1 if self.is_hinge[j] else 3 for j in self.dof_joints)

    @staticmethod
    def _bend(P, a, b, c):
        d1, d2 = P[b] - P[a], P[c] - P[b]
        return math.acos(np.clip(d1 @ d2 / (np.linalg.norm(d1) * np.linalg.norm(d2)), -1, 1))

    # ---- forward kinematics ------------------------------------------------
    def fk(self, root, rv):
        """Loop version. Returns P (N,3), W (N,3,3), L (N,3,3)."""
        N = self.N; P = np.zeros((N, 3)); W = np.zeros((N, 3, 3)); L = np.zeros((N, 3, 3))
        for i in range(N):
            Li = self.Q[i] @ exp_b(rv[i]) @ self.Q[i].T
            L[i] = Li
            p = self.parent[i]
            if p < 0:
                W[i] = Li; P[i] = root
            else:
                W[i] = W[p] @ Li; P[i] = P[p] + W[p] @ self.off[i]
        return P, W, L

    def fk_vec(self, root, rv):
        """Level-vectorised version (9 numpy steps instead of 27 python steps)."""
        N = self.N
        L = self.Q @ exp_b(rv) @ np.swapaxes(self.Q, 1, 2)
        P = np.zeros((N, 3)); W = np.zeros((N, 3, 3))
        W[0] = L[0]; P[0] = root
        for lv in self.levels[1:]:
            pa = self.parent[lv]
            Wp = W[pa]
            W[lv] = Wp @ L[lv]
            P[lv] = P[pa] + (Wp @ self.off[lv][..., None])[..., 0]
        return P, W, L

    def local_from_world(self, W):
        """Local rotation vectors in the joint rest frames from world rotation deltas."""
        par = np.maximum(self.parent, 0)
        Wp = W[par].copy(); Wp[0] = I3
        L = np.swapaxes(Wp, 1, 2) @ W
        return log_b(np.swapaxes(self.Q, 1, 2) @ L @ self.Q)

    def clamp(self, rv):
        """Joint limits. Hinges are projected on their axis first."""
        rv = rv.copy()
        h = self.is_hinge
        if h.any():
            ax = self.hinge_axis_loc[h]
            ang = np.clip(np.sum(rv[h] * ax, -1), self.hlo[h], self.hhi[h])
            hv = ang[:, None] * ax
        rv = np.clip(rv, self.lo, self.hi)
        if h.any(): rv[h] = hv
        # joints that are not DOF stay at zero
        mask = np.zeros(self.N, bool); mask[self.dof_joints] = True
        rv[~mask] = 0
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
