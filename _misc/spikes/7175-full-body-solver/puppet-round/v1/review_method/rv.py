"""Review helpers. Imports the frozen test code from ./code_copy (byte-identical copy, sha256 checked) and adds:
  RefSolver : the same active-set solver, but its posture prior pulls toward a reference pose (the pose at press)
              instead of toward the rest pose. Everything else (weights, limits, damping, iterations) unchanged.
  lbs_mesh  : mesh skinned with the rig's own vertex weights, but driven by the puppet joints (what a tool could
              draw as a preview during a drag)
  ik_bones  : the bones of every unmuted IK constraint chain (found from the rig, no names)
"""
import os, sys, math, time, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.join(HERE, "code_copy")
for p in (CODE, os.path.join(CODE, "solver")):
    if p not in sys.path: sys.path.insert(0, p)
import bpy
import puppet as pp
from puppet import stat, rot_angle_deg
from skel import exp_b, log_b, I3, Pose
from solver_as import M2DLS2AS

MAP = os.path.join(CODE, "maps", "rigify__biped_light.json")


class RefSolver(M2DLS2AS):
    """posture prior toward self.ref (N,3 rotation vectors) instead of zero. ref=None -> zero (identical to the original)."""
    ref = None

    orient_ref = None      # optional dict joint -> world rotation the orientation pin holds (default: rest orientation, as tested)

    def _prep(self):
        S = self.S
        if getattr(self, "_balls", None) is None:
            self._balls = np.array([j for j in S.dof_joints if not S.is_hinge[j]])
            self._hinges = np.array([j for j in S.dof_joints if S.is_hinge[j]])
            self._bcols = np.array([self.jcol[j][0] - 3 for j in self._balls])
            self._bpar = S.parent[self._balls]

    def _prior(self, W, rv):
        """vectorised; ref None -> toward zero (identical to the original prior)"""
        S = self.S; self._prep(); out = np.zeros(self.ndof - 3)
        ref = self.ref if self.ref is not None else np.zeros_like(rv)
        b = self._balls
        r = log_b(exp_b(ref[b]) @ np.swapaxes(exp_b(rv[b]), 1, 2))
        Wp = np.where((self._bpar >= 0)[:, None, None], W[np.maximum(self._bpar, 0)], I3)
        v = (Wp @ (S.Q[b] @ r[..., None]))[..., 0]
        for k in range(3): out[self._bcols + k] = v[:, k]
        return out

    def solve(self, pose, pins, drag):
        # the prior term in the cost: replace rv by its difference from ref (log of relative rotation)
        if self.ref is None and self.orient_ref is None:
            return super().solve(pose, pins, drag)
        return _solve_ref(self, pose, pins, drag)


def _solve_ref(self, pose, pins, drag):
    """copy of solver_as.M2DLS2AS.solve (soft scheme) with the prior cost mu*|log(ref^T rv)|^2"""
    import math as _m
    S = self.S
    pins = [(j, np.asarray(p, float)) for j, p in pins]
    w_pins = [self.w_pin for _ in pins]
    tasks = [(j, p, w) for (j, p), w in zip(pins, w_pins)]
    if drag is not None: tasks.append((drag[0], np.asarray(drag[1], float), self.w_drag))
    root = pose.root.copy(); rv = pose.rv.copy(); fk = S.fk_vec
    Tj = np.array([t[0] for t in tasks]); Tt = np.array([t[1] for t in tasks]); Tw = np.sqrt([t[2] for t in tasks])
    has_drag = drag is not None
    ref = self.ref if self.ref is not None else np.zeros_like(pose.rv)
    self._prep()
    oref = self.orient_ref or {}
    def task_err(P):
        e = Tt - P[Tj]
        if has_drag and self.drag_clamp:
            n_ = np.linalg.norm(e[-1])
            if n_ > self.drag_clamp: e[-1] *= self.drag_clamp / n_
        return e
    wc = Tw.copy()
    oj = [j for j, _ in pins if S.names[j].startswith(("foot",))] if self.orient_w is not None else []
    use_or = bool(oj)
    def rot_err(W_): return np.concatenate([log_b((oref[j] if j in oref else I3) @ W_[j].T) for j in oj])
    balls = self._balls; hinges = self._hinges
    def prior_cost(rv_):
        d = log_b(np.swapaxes(exp_b(ref[balls]), 1, 2) @ exp_b(rv_[balls]))
        return float(np.sum(d ** 2) + np.sum((rv_[hinges] - ref[hinges]) ** 2))
    def cost(P, rv_, W_=None):
        e = task_err(P)
        c = float(np.sum((e * wc[:, None]) ** 2) + self.mu * prior_cost(rv_))
        if use_or and W_ is not None: c += self.orient_w * float(np.sum(rot_err(W_) ** 2))
        return c
    lam = self.lam_min
    P, W, L = fk(root, rv); c0 = cost(P, rv, W)
    it = 0; capped = True; rejected = 0; nd = self.ndof
    for it in range(1, self.max_iter + 1):
        e = task_err(P)
        J = self._jac(P, W, Tj)
        pr = self._prior(W, rv)
        Jw = J * np.repeat(Tw, 3)[:, None]; ew = (e * Tw[:, None]).reshape(-1)
        if use_or:
            Jr = np.zeros((3 * len(oj), nd))
            for k_, jt in enumerate(oj):
                for j_ in S.dof_joints:
                    if j_ == jt or S.anc[jt, j_]:
                        c0_, kk = self.jcol[j_]
                        if S.is_hinge[j_]: Jr[3*k_:3*k_+3, c0_] = self._axis_w(W, j_)
                        else: Jr[3*k_:3*k_+3, c0_:c0_+3] = np.eye(3)
            sw = _m.sqrt(self.orient_w)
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
    out.info = {"capped": capped, "rejected": rejected}
    return out


def make_ref_solver(R, **kw):
    a = dict(scheme="soft", w_pin=pp.DEFAULTS["w_pin"], w_drag=pp.DEFAULTS["w_drag"], orient_w=pp.DEFAULTS["orient_w"])
    a.update(kw)
    return RefSolver(R.S, vec=True, drag_clamp=0.10 * R.scale, **a)


def ik_chain_bones(R):
    """bones of every unmuted IK constraint chain (owner + chain_count-1 parents)"""
    out = []
    for p in R.ob.pose.bones:
        for c in p.constraints:
            if c.type == 'IK':
                b = p; n = c.chain_count or 1
                for _ in range(n):
                    if b is None: break
                    out.append(b.name); b = b.parent
    return sorted(set(out))


def lbs_setup(R, mesh_name=None):
    """per mesh: rest coords (armature space, m), weights matrix (V x bones used), bone -> puppet joint (from mesh_follow)"""
    items = []
    for mn in R.map["meshes"]:
        ob = bpy.data.objects[mn]
        gname = {g.index: g.name for g in ob.vertex_groups}
        bones = [b for b in R.map["mesh_follow"].keys()]
        bi = {b: i for i, b in enumerate(bones)}
        Wt = np.zeros((len(ob.data.vertices), len(bones)))
        for v in ob.data.vertices:
            for g in v.groups:
                nm = gname[g.group]
                if nm in bi: Wt[v.index, bi[nm]] += g.weight
        s = Wt.sum(1); ok = s > 1e-9; Wt[ok] /= s[ok, None]
        items.append(dict(ob=ob, bones=bones, W=Wt, ok=ok, jidx=np.array([R.S.idx[R.map["mesh_follow"][b]] for b in bones])))
    return items


def lbs_coords(R, items, x0s, pose):
    """linear blend skinning of the rest coords (world*K, as MeshProbe.coords) with the puppet joint transforms"""
    S = R.S; out = []
    for it, x0 in zip(items, x0s):
        J = it["jidx"]; Wj = pose.W[J]; Pj = pose.P[J]; P0 = S.P0[J]
        # T_b(x) = W_j (x - P0_j) + P_j
        X = np.einsum("bij,vj->vbi", Wj, x0) + (Pj - np.einsum("bij,bj->bi", Wj, P0))[None]
        y = np.einsum("vb,vbi->vi", it["W"], X)
        y[~it["ok"]] = x0[~it["ok"]]
        out.append((y, it["ok"]))
    return out


def twist_swing_deg(Rdiff, axis):
    """split a rotation into twist about axis and swing (degrees)"""
    q = log_b(Rdiff); ang = np.linalg.norm(q)
    if ang < 1e-12: return 0.0, 0.0
    # quaternion twist-swing
    from mathutils import Matrix, Vector
    Q = Matrix(Rdiff.tolist()).to_quaternion()
    a = Vector(axis).normalized()
    proj = a * Vector(Q[1:]).dot(a)
    import mathutils
    tw = mathutils.Quaternion((Q[0], proj.x, proj.y, proj.z));
    if tw.magnitude < 1e-12: return 0.0, math.degrees(Q.angle)
    tw.normalize(); sw = Q @ tw.inverted()
    t = math.degrees(tw.angle); t = min(t, 360 - t)
    s = math.degrees(sw.angle); s = min(s, 360 - s)
    return t, s


def dump(path, obj): pp.dumpj(path, obj)
