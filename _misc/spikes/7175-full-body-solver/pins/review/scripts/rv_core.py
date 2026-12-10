"""Review core (no bpy): skeleton from the exported spec, three solver sources (the frozen kit, the tester's copy, my copy),
the approaches compared, scenarios, the drag runner and the measurements. Runs in plain Python and inside Bforartists.
Kit and tester files are imported read-only (no bytecode written)."""
import sys, os, json, math, time, importlib.util
sys.dont_write_bytecode = True
import numpy as np

RW = (__import__("os").environ.get("PUPPET_WORK", ".") + "/pins/review/")
KIT_SOLVER = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1/code/solver/")
TESTER_COPY = (__import__("os").environ.get("PUPPET_WORK", ".") + "/pins/code/solve_gen_x.py")
MY_COPY = RW + "code/solve_rv.py"
if KIT_SOLVER not in sys.path: sys.path.insert(0, KIT_SOLVER)
import skel_gen as sg
from skel_gen import SkelGen, Pose, rot_angle_deg


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


KIT = _load("kit_solve_gen", KIT_SOLVER + "solve_gen.py")
TST = _load("tester_solve_gen_x", TESTER_COPY)
MINE = _load("review_solve_rv", MY_COPY)
MX = "mixamorig:"
def mx(s): return MX + s

FWD = np.array([0, -1.0, 0]); UP = np.array([0, 0, 1.0]); RIGHT = np.array([-1.0, 0, 0]); LEFT = -RIGHT
def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)


# ------------------------------------------------------------------ skeleton, mesh, masses
class Body:
    def __init__(self, form="lim"):
        d = json.load(open(RW + "out/spec_%s.json" % form))
        spec = d["spec"]
        for k in ("P", "Q"): spec[k] = np.array(spec[k], float)
        spec["frame"] = {k: np.array(v, float) for k, v in spec["frame"].items()}
        for n, h in spec.get("hinge", {}).items(): h["axis_world"] = np.array(h["axis_world"], float)
        self.S = SkelGen(spec); self.form = form
        self.scale_kit = d["scale_kit"]; self.height = d["height"]
        S = self.S; self.ix = S.idx
        m = np.load(RW + "out/mesh_A.npz"); self.V0 = m["V"]; self.F = m["F"]; self.Wv = m["W"]
        # mass proxy: vertex area (a third of every adjacent triangle), assigned to joints by skin weight, then each segment's mass split
        # half to its own joint and half to its child joints (tips included) so masses sit at joint positions
        V, F = self.V0, self.F
        a = 0.5 * np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1)
        va = np.zeros(len(V)); np.add.at(va, F.ravel(), np.repeat(a / 3.0, 3))
        seg = self.Wv.T @ va                              # area per joint segment
        mj = np.zeros(S.N)
        kids = {i: [k for k in range(S.N) if S.parent[k] == i] for i in range(S.N)}
        for i in range(S.N):
            if seg[i] <= 0: continue
            if kids[i]:
                mj[i] += 0.5 * seg[i]
                for k in kids[i]: mj[k] += 0.5 * seg[i] / len(kids[i])
            else: mj[i] += seg[i]
        self.mass = mj / mj.sum()                         # fractions of the body
        # subtree inertia about each joint, in fractions of body mass times m^2
        P0 = S.P0; self.inertia = np.zeros(S.N)
        for j in range(S.N):
            sub = [k for k in range(S.N) if k == j or S.anc[k, j]]
            self.inertia[j] = float(np.sum(self.mass[sub] * np.sum((P0[sub] - P0[j]) ** 2, 1)))

    def P(self, n): return self.S.P0[self.ix[n]]
    def j(self, n): return self.ix[n]

    def skin(self, pose):
        """linear blend skinning of the rest mesh on the puppet joints (W = world rotation delta from rest)"""
        S = self.S
        Mx = np.einsum("vj,jab->vab", self.Wv, pose.W)
        Tj = pose.P - np.einsum("jab,jb->ja", pose.W, S.P0)
        return np.einsum("vab,vb->va", Mx, self.V0) + self.Wv @ Tj


TIER = {}
for n in ("Hips", "Spine", "Spine1", "Spine2"): TIER[n] = 0
for n in ("Neck", "LeftShoulder", "RightShoulder", "LeftArm", "RightArm", "LeftUpLeg", "RightUpLeg"): TIER[n] = 1
for n in ("Head", "LeftForeArm", "RightForeArm", "LeftLeg", "RightLeg"): TIER[n] = 2
for n in ("LeftHand", "RightHand", "LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase", "HeadTop_End", "LeftToe_End", "RightToe_End"): TIER[n] = 3

PARTS = {"hips": ["Hips"], "head": ["Head"], "chest": ["Spine2"], "neck": ["Neck"], "shR": ["RightArm"], "shL": ["LeftArm"], "elbR": ["RightForeArm"],
         "elbL": ["LeftForeArm"], "kneeR": ["RightLeg"], "kneeL": ["LeftLeg"], "wristR": ["RightHand"], "wristL": ["LeftHand"],
         "handL": ["LeftHand", "LeftHand.tip"], "handR": ["RightHand", "RightHand.tip"],
         "footL": ["LeftFoot", "LeftToeBase", "LeftToe_End", "LeftToe_End.tip"], "footR": ["RightFoot", "RightToeBase", "RightToe_End", "RightToe_End.tip"],
         "ankleL": ["LeftFoot"], "ankleR": ["RightFoot"]}
ORIENT_J = {"hips": "Hips", "head": "Head", "handL": "LeftHand", "handR": "RightHand", "footL": "LeftFoot", "footR": "RightFoot", "chest": "Spine2",
            "wristR": "RightHand", "wristL": "LeftHand", "ankleL": "LeftFoot", "ankleR": "RightFoot", "neck": "Neck"}
NAMED = dict(head="HeadTop_End.tip", chest="Spine2", hips="Hips", handL="LeftHand.tip", handR="RightHand.tip", footL="LeftFoot", footR="RightFoot",
             elbowR="RightForeArm", shoulderR="RightArm", kneeR="RightLeg", kneeL="LeftLeg")


# ------------------------------------------------------------------ approaches
KIT_ARGS = dict(w_pin=3000.0, w_drag=30.0, orient_w=3000.0, mu=0.003, max_iter=15)   # puppet.DEFAULTS


def _base(B, orient, **kw):
    S = B.S
    a = dict(KIT_ARGS, drag_clamp=0.10 * B.scale_kit, orient_joints=[S.idx[mx(j)] for j in orient], stiffness=np.ones(S.N),
             hold_joints=[], hold_w=300.0, hold_when_dragged=False, share_groups=[], share_w=300.0, swivel_chains=[], swivel_w=100.0)
    a.update(kw); return a


def tier_vec(B, factors, scale):
    w = np.zeros(B.S.N)
    for n, t in TIER.items(): w[B.ix[mx(n)]] = scale * factors[t]
    return w


class Staged:
    """hierarchy-ordered solve (mine): every mouse move is solved first with the trunk frozen (limbs and head only), then, only if the drag
    or a pin is still off by more than tol, with the clavicles and neck added, then the spine, then hips rotation and body position."""
    def __init__(self, B, mk, tol=0.002, pin_tol=0.001):
        S = B.S; ix = B.ix
        g2 = [ix[mx(n)] for n in ("Neck", "LeftShoulder", "RightShoulder")]
        g3 = [ix[mx(n)] for n in ("Spine", "Spine1", "Spine2")]
        g4 = [ix[mx("Hips")]]
        self.groups = [g2, g3, g4]; self.mk = mk; self.B = B; self.tol = tol; self.pin_tol = pin_tol; self.cache = {}
        self.start = "previous"; self.stage_used = []
    def _solver(self, stage, dj):
        key = (stage, dj)
        if key not in self.cache:
            frozen = [j for g in self.groups[stage - 1:] for j in g if j != dj]
            root = (stage <= 3) and dj != 0
            self.cache[key] = self.mk(frozen, root)
        return self.cache[key]
    def solve(self, pose, pins, drag, ref=None):
        dj, tgt = drag; cur = pose
        for stage in (1, 2, 3, 4):
            out = self._solver(stage, dj).solve(cur, pins, drag, ref=ref)
            miss = float(np.linalg.norm(out.P[dj] - tgt)); pe = max([float(np.linalg.norm(out.P[j] - p)) for j, p in pins], default=0.0)
            cur = out
            if miss < self.tol and pe < self.pin_tol: break
        self.stage_used.append(stage)
        return cur


TRUNK = ("Hips", "Spine", "Spine1", "Spine2", "Neck")


def limb_mask(B, drag):
    """1 everywhere except on the dragged limb: the dragged joint's subtree and its ancestors up to the trunk. A trunk joint dragged: only itself."""
    S = B.S; m = np.ones(S.N)
    if drag is None: return m
    dj = B.ix[mx(drag)]; trunk = set(B.ix[mx(n)] for n in TRUNK)
    if dj in trunk: m[dj] = 0; return m
    for k in range(S.N):
        if k == dj or S.anc[k, dj]: m[k] = 0
    p = S.parent[dj]
    while p >= 0 and p not in trunk: m[p] = 0; p = S.parent[p]
    return m


def free_limb_factor(B, f):
    """f on arm and leg joints (from the upper arm / thigh down), 1 on trunk, clavicles and head: limbs trail less"""
    S = B.S; out = np.full(S.N, f)
    for n in TRUNK + ("Head", "HeadTop_End", "HeadTop_End.tip", "LeftShoulder", "RightShoulder"): out[B.ix[mx(n)]] = 1.0
    return out


def make(B, name, orient=(), frozen=(), frozen_root=False, hold=(), hold_w=3000.0, drag=None):
    """approach name -> solver object with .solve(pose, pins, drag, ref) and .start. orient: joint names (short) whose orientation is pinned
    with the position (kit pins.orient). frozen: joint names (short) for a lock (my copy). hold: joint names held in world orientation (kit)."""
    S = B.S; ix = B.ix
    fz = [ix[mx(n)] for n in frozen]
    hj = [ix[mx(n)] for n in hold]
    def mine(**kw):
        a = _base(B, orient, frozen_joints=fz, frozen_root=frozen_root, hold_joints=hj, hold_w=hold_w, hold_when_dragged=True); a.update(kw)
        return MINE.PuppetSolver(S, preset="press_e", **a)
    def kit(**kw):
        if fz or frozen_root: return mine(**kw)          # a lock needs my copy; same code otherwise
        a = _base(B, orient, hold_joints=hj, hold_w=hold_w, hold_when_dragged=True); a.update(kw)
        return KIT.PuppetSolver(S, preset="press_e", **a)
    # ---- the kit
    if name == "D": return kit()
    if name.startswith("B"):        # tester's rotation tiers through the kit's own table
        k0 = {"Bs": 3000.0, "B": 10000.0, "Bh": 100000.0}[name]; f = (1.0, 0.01, 0.003, 0.001); k = np.ones(S.N)
        for n, t in TIER.items(): k[ix[mx(n)]] = max(1.0, k0 * f[t])
        return kit(stiffness=k, stiff=True)
    # ---- the tester's copy, variant X at 0.5x, 1x, 2x
    if name.startswith("X"):
        s = {"X": 3.0, "Xh": 1.5, "X2": 6.0}[name]
        a = _base(B, orient, frozen_joints=fz, frozen_root=frozen_root, pos_spring=tier_vec(B, (1.0, 0.1, 0.03, 0.01), s), hold_joints=hj, hold_w=hold_w, hold_when_dragged=True)
        return TST.PuppetSolver(S, preset="press_e", **a)
    # ---- inertia-scaled joint prior (mine, through the kit's own table): k_j = c * I_j / mu, root position weight c
    if name.startswith("IP"):
        c = float(name[2:] or 3)
        k = np.maximum(c * B.inertia / KIT_ARGS["mu"], 1e-6)
        return kit(stiffness=k, stiff=True, root_w=c)
    # ---- mass displacement springs (mine): c * m_j on every joint (masses as body fractions), no extra root weight
    if name.startswith("Fx"):     # same, but the dragged limb itself carries no spring (it is meant to move)
        c = float(name[2:] or 1)
        return mine(pos_spring=c * B.mass * limb_mask(B, drag), root_w=0.0)
    if name.startswith("F"):
        c = float(name[1:] or 3)
        return mine(pos_spring=c * B.mass, root_w=0.0)
    # ---- weighted damped least squares (mine): fixed damping lam0 * (I_j for rotations, 1 for body position), no pull to the press pose
    if name.startswith("WD"):
        lam0 = float(name[2:] or 30)
        S_ = S; dv = np.ones(3 + sum(1 if S_.is_hinge[j] else 3 for j in S_.dof_joints)); c = 3
        for j in S_.dof_joints:
            kk = 1 if S_.is_hinge[j] else 3; dv[c:c + kk] = max(B.inertia[j], 1e-5); c += kk
        dv[:3] = 1.0
        return mine(damp=lam0 * dv, lam_min=1.0, lam_max=1.0, mu=0.0, root_w=0.0)
    # ---- hierarchy-ordered solve with the kit's prior (H) or with the inertia prior (HI)
    if name in ("H", "HI") or name.startswith("HF"):
        def mk(fr, root):
            kw = {}
            if name == "HI": kw = dict(stiffness=np.maximum(3.0 * B.inertia / KIT_ARGS["mu"], 1e-6), stiff=True, root_w=3.0)
            if name.startswith("HFz"): kw = dict(pos_spring=float(name[3:] or 1) * B.mass * limb_mask(B, drag) * free_limb_factor(B, 0.0), root_w=0.0)
            elif name.startswith("HFy"): kw = dict(pos_spring=float(name[3:] or 1) * B.mass * limb_mask(B, drag) * free_limb_factor(B, 0.2), root_w=0.0)
            elif name.startswith("HFx"): kw = dict(pos_spring=float(name[3:] or 1) * B.mass * limb_mask(B, drag), root_w=0.0)
            elif name.startswith("HF"): kw = dict(pos_spring=float(name[2:] or 1) * B.mass, root_w=0.0)
            a = _base(B, orient, frozen_joints=sorted(set(fr) | set(fz)), frozen_root=root or frozen_root, hold_joints=hj, hold_w=hold_w, hold_when_dragged=True); a.update(kw)
            return MINE.PuppetSolver(S, preset="press_e", **a)
        return Staged(B, mk)
    raise KeyError(name)


# ------------------------------------------------------------------ drag runner and measurement
def path_to(p0, p1, steps=40):
    t = np.linspace(0, 1, steps); sm = t * t * (3 - 2 * t); return p0[None, :] + sm[:, None] * (p1 - p0)[None, :]


def pins_for(B, pose, parts, exclude=-1):
    out = []
    for pid in parts:
        for n in PARTS[pid]:
            j = B.ix[mx(n)]
            if j != exclude: out.append((j, pose.P[j].copy()))
    return out


def orient_for(parts, extra=()):
    o = [ORIENT_J[p] for p in parts if p in ORIENT_J and p not in ("shR", "shL")] + list(extra)
    return o


def drag(B, solver, pose, dname, target, parts, steps=40):
    """one drag (press at `pose`, `steps` mouse moves along a smooth path, release). Solver-level result."""
    S = B.S; dj = B.ix[mx(dname)]
    ref = KIT.Reference.from_pose(pose)
    pins = pins_for(B, pose, parts, exclude=dj)
    tgt = np.asarray(target, float); path = path_to(pose.P[dj], tgt, steps)
    cur = pose.copy(); pin_max = 0.0; ms = []
    for k in range(steps):
        st = pose if getattr(solver, "start", "previous") == "press" else cur        # as DragSession.move
        t0 = time.perf_counter(); cur = solver.solve(st, pins, (dj, path[k]), ref=ref); ms.append((time.perf_counter() - t0) * 1e3)
        if pins: pin_max = max(pin_max, max(float(np.linalg.norm(cur.P[j] - p)) for j, p in pins))
    return cur, dict(pins=pins, pin_max_mm=pin_max * 1e3, ms=float(np.mean(ms)), ms_max=float(np.max(ms)), dj=dj, target=tgt)


def measure(B, p0, p1, info):
    S = B.S; d = np.linalg.norm(p1.P - p0.P, axis=1) * 1e3
    dj = info["dj"]
    rec = dict(miss_mm=float(np.linalg.norm(p1.P[dj] - info["target"]) * 1e3), drag_travel_mm=float(d[dj]),
               pin_max_mm=info["pin_max_mm"], pin_end_mm=max([float(np.linalg.norm(p1.P[j] - p) * 1e3) for j, p in info["pins"]], default=0.0),
               move={k: float(d[B.ix[mx(v)]]) for k, v in NAMED.items()},
               head_turn_deg=float(rot_angle_deg(p0.W[B.ix[mx("Head")]], p1.W[B.ix[mx("Head")]])),
               ms=info["ms"], ms_max=info["ms_max"])
    # limits: joints at >= 98 % of a limit in the end pose
    rv = p1.rv; at = []
    for j in S.dof_joints:
        if S.is_hinge[j]:
            a = float(rv[j] @ S.hinge_axis_loc[j]); u = a / S.hhi[j] if a >= 0 else a / S.hlo[j]
        else:
            r = rv[j]; u = float(np.max(np.where(r >= 0, r / np.maximum(S.hi[j], 1e-9), r / np.minimum(S.lo[j], -1e-9))))
        if u >= 0.98 and (S.hi[j].max() < 3.0 or S.is_hinge[j] and S.hhi[j] < 3.0): at.append(S.names[j].replace(MX, ""))
    rec["at_limit"] = at
    # joint turn (local) per joint, deg
    rec["joint_turn"] = {S.names[i].replace(MX, ""): float(rot_angle_deg(p0.L[i], p1.L[i])) for i in S.dof_joints}
    return rec


def rest(B): return Pose(B.S)


def dump(path, obj):
    def conv(o):
        if isinstance(o, np.floating): return float(o)
        if isinstance(o, np.integer): return int(o)
        if isinstance(o, np.ndarray): return o.tolist()
        if isinstance(o, np.bool_): return bool(o)
        return str(o)
    with open(path, "w") as f: json.dump(obj, f, indent=1, default=conv)
