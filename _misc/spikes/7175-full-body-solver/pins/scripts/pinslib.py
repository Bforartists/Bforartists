"""Library for the pins-anywhere tests (runs inside Bforartists, headless). Uses the frozen kit v4.1 unchanged (imported from its folder).
Mine: the plain-biped map with joint limits, the PlainRig class (root bone written once; same idea as in the plain-chain test, rewritten here),
stiffness variants, a drag runner with measurements, undo check, exports for the pictures."""
import sys, os, json, math, time
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/pins/")
KIT = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1/code")
sys.path.insert(0, KIT)
import numpy as np
import bpy
from mathutils import Matrix, Vector
import puppet as pp
import rigtools as rt
from skel_gen import exp_b, log_b, rot_angle_deg

BLEND_A = (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/blends/A.blend")


def mx(s): return "mixamorig:" + s


# ------------------------------------------------------------------ map from bones (same rule as the plain-chain test) + limits
def auto_map(arm, mesh_names, subject):
    bones = [b for b in arm.data.bones if b.use_deform]
    names = [b.name for b in bones]; nset = set(names)
    def dpar(b):
        p = b.parent
        while p is not None and p.name not in nset: p = p.parent
        return p.name if p else None
    par = {b.name: dpar(b) for b in bones}
    kids = {n: [m for m in names if par[m] == n] for n in names}
    roots = [n for n in names if par[n] is None]
    leaves = [n for n in names if not kids[n]]
    J = {}
    for n in names: J[n] = dict(parent=par[n], bone=n, end="head", kind="ball")
    for n in leaves: J[n + ".tip"] = dict(parent=n, bone=n, end="tail", kind="tip")
    pts = np.array([np.array(arm.data.bones[n].head_local) for n in names] + [np.array(arm.data.bones[n].tail_local) for n in leaves])
    diag = float(np.linalg.norm(pts.max(0) - pts.min(0)))
    m = dict(format=2, engine="plain", subject=subject, note="generated from the bones only", armature=arm.name, meshes=list(mesh_names),
             joints=J, frame=dict(up=[0, 0, 1.0], forward=[0, -1.0, 0]),
             size=dict(root=roots[0], ground=[leaves[-1] + ".tip"], ratio=0.925, normalise=dict(height_m=1.75, accept=[0.0, 1e9])),
             mesh_follow={n: n for n in names}, fk={}, limbs={}, pins=dict(default=[], parts={}, orient=[]), solver={}, scenarios={}, roles={}, _scale=0.54 * diag)
    for n in names:
        if n == roots[0]: continue
        m["fk"][n] = dict(control=n, gain=1.0)
    m["plain_root"] = dict(control=roots[0], joint=roots[0])
    return m


class PlainRig(pp.Rig):
    """Rig whose plan writes the root bone's rotation and location through one 'ik_target' item (the kit's format has a translate control and an
    fk control for one joint, and the translate item overwrites the rotation of the same bone)."""
    def __init__(self, map_path, tmp_dir):
        super().__init__(map_path, tmp_dir)
        self.scale = float(self.map["_scale"])
    def plan(self, mode):
        items = super().plan(mode)
        pr = self.map.get("plain_root")
        if pr:
            items.append((pr["control"], "ik_target", pr["joint"], 1.0))
            items.sort(key=lambda it: self.depth[it[0]])
        return items


# joint limits (mine, in the joint's rest frame: y along the bone, x across; radians): box on the rotation vector. Hinges: bend 0..150 deg.
def _box(x, y, z): return [[-x, -y, -z], [x, y, z]]
LIMITS = {
    "Spine": _box(0.5, 0.35, 0.35), "Spine1": _box(0.5, 0.35, 0.35), "Spine2": _box(0.5, 0.35, 0.35),
    "Neck": _box(0.6, 0.8, 0.5), "Head": _box(0.5, 0.8, 0.4), "HeadTop_End": _box(0.01, 0.01, 0.01),
    "LeftShoulder": _box(0.4, 0.4, 0.4), "RightShoulder": _box(0.4, 0.4, 0.4),
    "LeftArm": _box(2.0, 2.0, 2.0), "RightArm": _box(2.0, 2.0, 2.0),
    "LeftHand": _box(0.9, 0.5, 0.9), "RightHand": _box(0.9, 0.5, 0.9),
    "LeftUpLeg": _box(1.4, 0.7, 0.8), "RightUpLeg": _box(1.4, 0.7, 0.8),
    "LeftFoot": _box(0.7, 0.4, 0.5), "RightFoot": _box(0.7, 0.4, 0.5),
    "LeftToeBase": _box(0.7, 0.1, 0.1), "RightToeBase": _box(0.7, 0.1, 0.1),
    "LeftToe_End": _box(0.01, 0.01, 0.01), "RightToe_End": _box(0.01, 0.01, 0.01),
}
HINGES = {"LeftForeArm": "LeftHand", "RightForeArm": "RightHand", "LeftLeg": "LeftFoot", "RightLeg": "RightFoot"}

# centre-out tiers for the stiffness tables
TIER = {}
for n in ("Hips", "Spine", "Spine1", "Spine2"): TIER[n] = 0
for n in ("Neck", "LeftShoulder", "RightShoulder", "LeftArm", "RightArm", "LeftUpLeg", "RightUpLeg"): TIER[n] = 1
for n in ("Head", "LeftForeArm", "RightForeArm", "LeftLeg", "RightLeg"): TIER[n] = 2
for n in ("LeftHand", "RightHand", "LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase", "HeadTop_End", "LeftToe_End", "RightToe_End"): TIER[n] = 3


def build_map(limits=True, tag=""):
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    m = auto_map(arm, meshes, "A")
    if limits:
        for n, b in LIMITS.items(): m["joints"][mx(n)]["box_rad"] = b
        for n, ch in HINGES.items():
            e = m["joints"][mx(n)]; e["kind"] = "hinge"; e["hinge"] = dict(axis="chain_normal", child=mx(ch), bend_deg=[0, 150])
    return m


def make_rig(limits=True, tag="", extra=None):
    m = build_map(limits)
    if extra: extra(m)
    os.makedirs(W + "results/maps", exist_ok=True)
    p = W + "results/maps/A_%s.json" % (("lim" if limits else "nolim") + tag)
    json.dump(m, open(p, "w"), indent=1)
    return PlainRig(p, W + "tmp"), m


def kvec(R, k0, factors=(1.0, 0.3, 0.1, 0.03)):
    """stiffness per puppet joint: k0 times the factor of the joint's tier (joints that are not in the tier table keep 1)"""
    S = R.S; k = np.ones(S.N)
    for n, t in TIER.items(): k[S.idx[mx(n)]] = max(1.0, k0 * factors[t])
    return k


def make_solver(R, orient=(), k=None, preset="press_e", **over):
    S = R.S
    kw = dict(orient_joints=[S.idx[j] for j in orient])
    if k is not None: kw["stiffness"] = k; kw["stiff"] = True
    kw.update(over)
    return R.make_solver(preset=preset, **kw)


# ------------------------------------------------------------------ helpers
def reset(R):
    for p in R.pb:
        p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.scale = (1, 1, 1)
    R.vl.update()


def path_to(p0, p1, steps=40):
    t = np.linspace(0, 1, steps); sm = t * t * (3 - 2 * t); return p0[None, :] + sm[:, None] * (p1 - p0)[None, :]


def mm(a): return float(a * 1e3)


def limit_report(R, rv):
    """rv: unclamped rotation vectors read from the rig. Returns max excess beyond the limits (deg), joints at >= 98 % of a limit, usage per joint"""
    S = R.S; cl = S.clamp(rv.copy())
    exc = np.degrees(np.abs(rv - cl).max(1)); exc[~S.dof_mask] = 0
    use = np.zeros(S.N)
    for j in S.dof_joints:
        if S.is_hinge[j]:
            a = float(rv[j] @ S.hinge_axis_loc[j]); use[j] = a / S.hhi[j] if a >= 0 else a / S.hlo[j]
        else:
            r = rv[j]; u = np.where(r >= 0, r / np.maximum(S.hi[j], 1e-9), r / np.minimum(S.lo[j], -1e-9)); use[j] = float(u.max())
    return exc, use


def joint_ang(Lb, La):
    return np.array([rot_angle_deg(Lb[i], La[i]) for i in range(len(Lb))])


NAMED = dict(head="mixamorig:HeadTop_End.tip", neck="mixamorig:Neck", chest="mixamorig:Spine2", hips="mixamorig:Hips",
             handL="mixamorig:LeftHand.tip", handR="mixamorig:RightHand.tip", footL="mixamorig:LeftFoot", footR="mixamorig:RightFoot",
             shoulderL="mixamorig:LeftArm", shoulderR="mixamorig:RightArm", elbowL="mixamorig:LeftForeArm", elbowR="mixamorig:RightForeArm",
             kneeL="mixamorig:LeftLeg", kneeR="mixamorig:RightLeg")


def run_drag(R, solver, pose, dj, target, pinned, steps=40, undo_check=True):
    """one drag from `pose` (the rig's current pose), release (write + fit). Measures on the rig. Returns (record, pose_after_read_from_rig, arrays)"""
    S = R.S
    allc = [b.name for b in R.bones]
    snap0 = R.snapshot(allc)
    P0, D0 = R.joint_world(); M0 = rt.mesh_points(R)
    sess = pp.DragSession(R, solver, "fk", pinned=pinned).press(pose, dj)
    pin_j = [j for j, _ in sess.pins]
    path = path_to(pose.P[dj], np.asarray(target, float), steps)
    pp_max = 0.0; ms = []
    p0pin = np.array([p for _, p in sess.pins]) if sess.pins else np.zeros((0, 3))
    for k in range(len(path)):
        t0 = time.perf_counter(); sess.move(path[k]); ms.append((time.perf_counter() - t0) * 1e3)
        if pin_j: pp_max = max(pp_max, float(np.linalg.norm(sess.pose.P[pin_j] - p0pin, axis=1).max()))
    pz = sess.pose
    fr = sess.release()
    P1, D1 = R.joint_world(); M1 = rt.mesh_points(R)
    rv_u = R.read_pose(clamp=False)[0].rv
    exc, use = limit_report(R, rv_u)
    d = np.linalg.norm(P1 - P0, axis=1) * 1e3
    ang = np.array([rot_angle_deg(D0[i], D1[i]) for i in range(S.N)])
    Lb = pose.L; La = pz.L
    jang = joint_ang(Lb, La)
    rec = dict(target_miss_mm=mm(np.linalg.norm(P1[dj] - target)), puppet_miss_mm=mm(np.linalg.norm(pz.P[dj] - target)),
               target_dist_mm=mm(np.linalg.norm(np.asarray(target) - P0[dj])), drag_joint=S.names[dj],
               pins=[dict(joint=S.names[j], move_mm=float(d[j]), turn_deg=float(ang[j])) for j in pin_j],
               pin_move_max_mm=float(max([d[j] for j in pin_j], default=0.0)), pin_puppet_move_max_mm=mm(pp_max),
               named_move_mm={k: float(d[S.idx[v]]) for k, v in NAMED.items()},
               n_joints_moved_over_5mm=int((d > 5).sum()), n_joints=int(S.N),
               mesh_move_max_mm=float(np.linalg.norm(M1 - M0, axis=1).max() * 1e3),
               joint_turn_deg={S.names[i]: float(jang[i]) for i in range(S.N) if jang[i] > 2.0 and not S.is_end[i]},
               joint_turn_max_deg=float(jang.max()),
               limit_excess_max_deg=float(exc.max()), limit_excess_joint=S.names[int(exc.argmax())],
               at_limit=[S.names[i] for i in S.dof_joints if use[i] >= 0.98], limit_use_max=float(use.max()),
               joint_turn_all_deg=[float(x) for x in jang], world_turn_all_deg=[float(x) for x in ang],
               fit_settled=bool(fr["settled"]), ms_per_move=float(np.mean(ms)), iters=float(np.mean(sess.iters)))
    if D0 is not None:
        pass
    pose_after = R.read_pose()[0]
    arrays = dict(P0=P0, P1=P1, M0=M0, M1=M1, target=np.asarray(target, float), start=P0[dj].copy(), pin_j=np.array(pin_j, int))
    # undo: restore the stored channel values, check the pose is back exactly
    if undo_check:
        snap1 = R.snapshot(allc)
        R.restore(snap0); R.vl.update()
        P2, _ = R.joint_world(); M2 = rt.mesh_points(R)
        # channel values vs stored values
        ch = 0.0
        for c in allc:
            p = R.pb[c]; v = snap0[c]
            for a, b in zip((tuple(p.location), tuple(p.rotation_quaternion), tuple(p.rotation_euler), tuple(p.scale)), (v[0], v[1], v[2], v[4])):
                ch = max(ch, float(np.abs(np.array(a) - np.array(b)).max()))
        rec["undo_joint_diff_mm"] = float(np.linalg.norm(P2 - P0, axis=1).max() * 1e3)
        rec["undo_mesh_diff_mm"] = float(np.linalg.norm(M2 - M0, axis=1).max() * 1e3)
        rec["undo_channel_diff"] = ch
        R.restore(snap1); R.vl.update()
    R.clear_base()
    return rec, pose_after, arrays


def mesh_faces():
    ob = [o for o in bpy.data.objects if o.type == 'MESH'][0]
    me = ob.data; me.calc_loop_triangles()
    return np.array([t.vertices[:] for t in me.loop_triangles], int)


def dump(path, obj):
    def conv(o):
        if isinstance(o, np.floating): return float(o)
        if isinstance(o, np.integer): return int(o)
        if isinstance(o, np.ndarray): return o.tolist()
        if isinstance(o, np.bool_): return bool(o)
        return str(o)
    json.dump(obj, open(path, "w"), indent=1, default=conv)


# ------------------------------------------------------------------ solver copy (lock, position springs): code/solve_gen_x.py, changes listed in PINS_REPORT.md
sys.path.insert(0, W + "code")
import solve_gen_x as sgx


def make_solver_x(R, orient=(), k=None, frozen=(), frozen_root=False, spring=None, hold=(), hold_w=300.0, hold_when_dragged=False, preset="press_e", **over):
    """same arguments as the kit's Rig.make_solver, built on the copy of the solver. frozen: joint names; hold: joint names (world orientation held)."""
    S = R.S; a = dict(w_pin=pp.DEFAULTS["w_pin"], w_drag=pp.DEFAULTS["w_drag"], orient_w=pp.DEFAULTS["orient_w"], mu=pp.DEFAULTS["mu"], max_iter=pp.DEFAULTS["max_iter"],
                      drag_clamp=0.10 * R.scale, orient_joints=[S.idx[j] for j in orient], stiffness=(np.ones(S.N) if k is None else k),
                      hold_joints=[S.idx[j] for j in hold], hold_w=hold_w, hold_when_dragged=hold_when_dragged, share_groups=[], share_w=300.0,
                      swivel_chains=[], swivel_w=100.0, frozen_joints=[S.idx[j] for j in frozen], frozen_root=frozen_root, pos_spring=spring)
    if k is not None: a["stiff"] = True
    a.update(over)
    return sgx.PuppetSolver(S, preset=preset, **a)
