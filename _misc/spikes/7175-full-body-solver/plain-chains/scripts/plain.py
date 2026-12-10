"""Library for the plain-chain tests. Runs inside Bforartists (bpy). Uses the frozen kit code (copy in ../code) unchanged.
Everything here is mine: map generation from bones alone, a Rig subclass that writes the root bone's rotation and location together,
user-style start poses, mesh and joint measurements, drag runners."""
import sys, os, json, math, time
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/")
sys.path.insert(0, W + "code")
import numpy as np
import bpy
from mathutils import Matrix, Vector, Quaternion, Euler
import puppet as pp
import rigtools as rt
from skel_gen import exp_b, log_b, rot_angle_deg

# ------------------------------------------------------------------ description from bones alone
def auto_map(arm, mesh_names, subject, merged_root=True):
    """Identity map: control = read bone = deform bone. No per-rig hand input. Returns (map dict, guesses list)."""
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
    guesses = []
    guesses.append(dict(item="root", what="the only deform bone without a deform parent: %s" % (roots,), certain=(len(roots) == 1),
                        note="the format allows exactly one root; %d found" % len(roots)))
    J = {}
    for n in names: J[n] = dict(parent=par[n], bone=n, end="head", kind="ball")
    for n in leaves: J[n + ".tip"] = dict(parent=n, bone=n, end="tail", kind="tip")
    guesses.append(dict(item="joint kind", what="every bone head is a 3-axis ball joint (%d joints)" % len(names), certain=False,
                        note="a hinge (elbow, knee, lamp joint) cannot be told from a ball joint by looking at bones"))
    guesses.append(dict(item="joint limits", what="none (kit default +-3.14 rad box)", certain=False, note="limits are not stored in plain bones"))
    guesses.append(dict(item="end of chain", what="%d leaf bones get a tip at their tail: %s" % (len(leaves), leaves), certain=False,
                        note="a leaf may be a real end (hand, tail tip) or a marker bone (heel, breast, HeadTop_End)"))
    guesses.append(dict(item="limbs", what="none declared (limbs = {}): no IK chain, no pole, no switch", certain=False,
                        note="which bone chains are limbs is not in the bones; without limbs the swivel rule and reach rule are off"))
    guesses.append(dict(item="roll", what="joint frame from the bone's y axis and a lateral reference; bone roll ignored", certain=False,
                        note="only matters for box limits and hinge axes, which are not used"))
    guesses.append(dict(item="up / forward", what="up = +Z, forward = -Y (Blender front view)", certain=False,
                        note="not in the bones. Only used for the character frame (not needed by the solver)"))
    # pin parts: each leaf with its parent bone
    parts = {}
    for n in leaves:
        p = par[n]; parts["pin:" + n] = ([p] if p else []) + [n, n + ".tip"]
    guesses.append(dict(item="pins", what="one pinnable part per leaf bone (leaf, its parent bone, tip); default pins: none", certain=False,
                        note="where a pin makes sense (a foot, a base, a tail root) is a choice of the animator, not in the bones"))
    pts = np.array([np.array(arm.data.bones[n].head_local) for n in names] + [np.array(arm.data.bones[n].tail_local) for n in leaves])
    diag = float(np.linalg.norm(pts.max(0) - pts.min(0)))
    guesses.append(dict(item="size", what="character size = 0.54 x bounding-box diagonal of the joints (%.3f m) -> %.3f m" % (diag, 0.54 * diag), certain=False,
                        note="the kit takes size = root height above ground joints / 0.925. That is a height, so it cannot be used for a chain lying flat; scale is set from the bounding box instead"))
    m = dict(format=2, engine="plain", subject=subject, note="generated from the bones only", armature=arm.name, meshes=list(mesh_names),
             joints=J, frame=dict(up=[0, 0, 1.0], forward=[0, -1.0, 0]),
             size=dict(root=roots[0], ground=[leaves[-1] + ".tip"], ratio=0.925, normalise=dict(height_m=1.75, accept=[0.0, 1e9])),
             mesh_follow={n: n for n in names}, fk={}, limbs={}, pins=dict(default=[], parts=parts, orient=[]), solver={}, scenarios={}, roles={}, _scale=0.54 * diag)
    for n in names:
        if n == roots[0] and merged_root: continue
        m["fk"][n] = dict(control=n, gain=1.0)
    if merged_root: m["plain_root"] = dict(control=roots[0], joint=roots[0])
    else: m["translate"] = dict(control=roots[0], anchor=roots[0])
    return m, guesses


class PlainRig(pp.Rig):
    """Rig with a plan that writes the root bone's rotation and location through one 'ik_target' item (the format has a translate control
    and an fk control for one joint, and the translate item overwrites the rotation of the same bone)."""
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

def make_rig(subject, merged_root=True, tag=""):
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
    meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    m, g = auto_map(arm, meshes, subject, merged_root)
    os.makedirs(W + "results/maps", exist_ok=True)
    p = W + "results/maps/%s%s_%s.json" % (subject, tag, "merged" if merged_root else "strict")
    json.dump(m, open(p, "w"), indent=1)
    R = PlainRig(p, W + "tmp")
    return R, m, g, p

def make_solver(R, **kw):
    return R.make_solver(**kw)

# ------------------------------------------------------------------ measuring
def mesh_pts(R): return rt.mesh_points(R)
def joints(R): return R.joint_world()[0]
def maxmm(a, b): return float(np.linalg.norm(a - b, axis=-1).max() * 1e3)

def reset(R):
    for p in R.pb:
        p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.scale = (1, 1, 1)
    R.vl.update()

def set_rot(pb, axis, deg):
    """rotate a pose bone by deg about its local axis (0,1,2), as a user pressing R X/Y/Z: replaces the channel value"""
    ax = [Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))][axis]
    if pb.rotation_mode == 'QUATERNION': pb.rotation_quaternion = Quaternion(ax, math.radians(deg))
    elif pb.rotation_mode == 'AXIS_ANGLE': pb.rotation_axis_angle = (math.radians(deg), *ax)
    else:
        e = Euler(pb.rotation_euler, pb.rotation_mode); e[axis] = math.radians(deg); pb.rotation_euler = e

def add_rot(pb, axis, deg):
    """compose an extra rotation about a local axis on top of the current channel value"""
    ax = [Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))][axis]
    q = pb.rotation_quaternion.copy() if pb.rotation_mode == 'QUATERNION' else Euler(pb.rotation_euler, pb.rotation_mode).to_quaternion()
    q = q @ Quaternion(ax, math.radians(deg))
    if pb.rotation_mode == 'QUATERNION': pb.rotation_quaternion = q
    else: pb.rotation_euler = q.to_euler(pb.rotation_mode)

def user_starts(R, rng, n_rot=6, n_multi=3, n_loc=3, n_over=4):
    """list of (label, setter) starts a user could make by hand: single bone rotations, several bones, moved location (unconnected bones),
    rotation past 180 degrees"""
    names = [b.name for b in R.bones]
    unconn = [b.name for b in R.bones if b.parent is not None and not b.use_connect]
    starts = [("rest", lambda: None)]
    for k in range(n_rot):
        b = names[int(rng.integers(len(names)))]; ax = int(rng.integers(3)); d = float(rng.choice([-1, 1]) * rng.uniform(15, 70))
        starts.append(("rot %s axis%d %+.0f" % (b, ax, d), (lambda b=b, ax=ax, d=d: set_rot(R.pb[b], ax, d))))
    for k in range(n_multi):
        sel = [names[int(i)] for i in rng.choice(len(names), min(4, len(names)), replace=False)]; ops = [(b, int(rng.integers(3)), float(rng.choice([-1, 1]) * rng.uniform(10, 50))) for b in sel]
        starts.append(("multi " + ",".join("%s/%d/%+.0f" % o for o in ops), (lambda ops=ops: [set_rot(R.pb[b], ax, d) for b, ax, d in ops])))
    root = [b.name for b in R.bones if b.parent is None][0]
    pool = unconn if unconn else [root]
    for k in range(n_loc):
        b = pool[int(rng.integers(len(pool)))]; v = Vector(rng.normal(size=3)).normalized() * float(rng.uniform(0.02, 0.05))
        starts.append(("loc %s %.0fmm" % (b, v.length * 1e3), (lambda b=b, v=v: setattr(R.pb[b], "location", v))))
    for k in range(n_over):
        b = names[int(rng.integers(len(names)))]; ax = int(rng.integers(3)); d = float(rng.choice([-1, 1]) * rng.choice([180, 190, 200, 270, 350]))
        starts.append(("over180 %s axis%d %+.0f" % (b, ax, d), (lambda b=b, ax=ax, d=d: set_rot(R.pb[b], ax, d))))
    starts.append(("root rot axis2 +30", lambda: set_rot(R.pb[root], 2, 30)))
    starts.append(("root rot axis0 -35", lambda: set_rot(R.pb[root], 0, -35)))
    starts.append(("root loc 40mm", lambda: setattr(R.pb[root], "location", Vector((0.02, -0.03, 0.02)))))
    return starts

def pose_from_rig(R): return R.read_pose()[0]

def reach_targets(P_mount, L, n, rng, lo=0.25, hi=0.95):
    out = []
    for i in range(n):
        d = rng.normal(size=3); d /= np.linalg.norm(d); out.append(P_mount + d * L * float(rng.uniform(lo, hi)))
    return out

def path_to(p0, p1, steps=30):
    t = np.linspace(0, 1, steps); sm = t * t * (3 - 2 * t); return p0[None, :] + sm[:, None] * (p1 - p0)[None, :]

def drag(R, solver, pose, dj, target, pinned, steps=30, mode="fk", write_every=False, fit=True):
    """one drag: press at pose, move along a smooth path to target, release (fit). Returns dict with puppet and rig numbers (mm)."""
    S = R.S
    P_rig_press = joints(R)
    sess = pp.DragSession(R, solver, mode, pinned=pinned).press(pose, dj)
    pin_j = [j for j, _ in sess.pins]; pin_p0 = np.array([p for _, p in sess.pins]) if sess.pins else np.zeros((0, 3))
    path = path_to(pose.P[dj], np.asarray(target, float), steps); pin_max = 0.0; ms = []
    for k in range(len(path)):
        t0 = time.perf_counter(); sess.move(path[k]); ms.append((time.perf_counter() - t0) * 1e3)
        if pin_j: pin_max = max(pin_max, float(np.linalg.norm(sess.pose.P[pin_j] - pin_p0, axis=1).max()))
    res = dict(puppet_miss_mm=float(np.linalg.norm(sess.pose.P[dj] - target) * 1e3), puppet_pin_max_mm=pin_max * 1e3, ms_per_move=float(np.mean(ms)), iters=float(np.mean(sess.iters)))
    pz = sess.pose
    if fit:
        fr = sess.release(); P_rig = joints(R)
        d, a = R.shift(pz)
        res.update(rig_miss_mm=float(np.linalg.norm(P_rig[dj] - target) * 1e3), fit_joint_mm=float(d.max() * 1e3), fit_angle_deg=float(a.max()),
                   fit_updates=fr["updates"], fit_settled=bool(fr["settled"]))
        if pin_j: res["rig_pin_move_mm"] = float(np.linalg.norm(P_rig[pin_j] - P_rig_press[pin_j], axis=1).max() * 1e3)
        res["puppet_pose"] = pz
        res["rig_P"] = P_rig
    else:
        R.clear_base()
        res["puppet_pose"] = pz
    res["pins"] = pin_j
    return res

def stats(a):
    a = np.asarray(a, float)
    if a.size == 0: return {}
    return dict(max=float(a.max()), median=float(np.median(a)), mean=float(a.mean()), n=int(a.size))

def dump(path, obj):
    def conv(o):
        if isinstance(o, np.floating): return float(o)
        if isinstance(o, np.integer): return int(o)
        if isinstance(o, np.ndarray): return o.tolist()
        if isinstance(o, np.bool_): return bool(o)
        return str(o)
    json.dump(obj, open(path, "w"), indent=1, default=conv)

def define_part(R, pid, joint_names):
    R.map["pins"]["parts"][pid] = list(joint_names)
