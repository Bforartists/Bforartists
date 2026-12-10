"""Review harness (independent of the kit's own tests). Imports the kit under test from PUPPET_CODE.
Variants (PUPPET_VER): v3, v4, v4L (live lengths on), v4z (v4 with the anchor offset forced to zero, a diagnosis switch made here, not in the kit).
Starts are built here by hand with the rig's own controls. Bone names are Rigify's (this review is about the Rigify light biped only)."""
import sys, os, json, math, time, hashlib
CODE = os.environ["PUPPET_CODE"]; VER = os.environ.get("PUPPET_VER", "v4")
for p in (CODE + "/solver", CODE):
    if p not in sys.path: sys.path.insert(0, p)
import bpy
import numpy as np
from mathutils import Matrix, Vector, Quaternion, Euler
import puppet as pp

RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4/review")
OUT = RV + "/out"; TMP = RV + "/tmp"
MAP = os.environ.get("PUPPET_MAP") or (CODE + "/maps/rigify__biped_light.json")
R = pp.Rig(MAP, TMP); S = R.S; ob = R.ob; sc = bpy.context.scene; PB = ob.pose.bones
SLV = R.make_solver()
H = R.height
MESH = [bpy.data.objects[n] for n in R.map["meshes"]]

if VER == "v4z":
    _cb = pp.Rig.capture_base
    def _cb0(self, pose, items, mode):
        _cb(self, pose, items, mode); self.base["anchor_off"] = np.zeros(3)
    pp.Rig.capture_base = _cb0

DIAG = os.environ.get("PUPPET_DIAG", "")
if "nolimits" in DIAG:       # diagnosis only: every joint limit of the puppet opened (box, hinge range, anatomical rules)
    S.lo[:] = -3.14; S.hi[:] = 3.14; S.hlo[:] = -3.14; S.hhi[:] = 3.14
    for j in list(S.rules): A_, lo_, hi_, act_, inf_ = S.rules[j]; S.rules[j] = (A_, lo_ * 0 - 1e9, hi_ * 0 + 1e9, act_, inf_)
if VER == "v4z": pass
VERD = VER + (("+" + DIAG) if DIAG else "") + (("+" + os.path.basename(os.environ["PUPPET_MAP"]).replace("rigify__biped_light__", "").replace(".json", "")) if os.environ.get("PUPPET_MAP") else "")

INFO = dict(diag=DIAG,ver=VER, code=CODE, puppet_sha256=hashlib.sha256(open(pp.__file__, "rb").read()).hexdigest(), blender=bpy.app.version_string,
            map_sha256=hashlib.sha256(open(MAP, "rb").read()).hexdigest(), height_m=H, K=R.K)

J = {n: i for i, n in enumerate(S.names)}
GRABS = [j for j in range(S.N) if not S.is_end[j]]
WRITTEN = sorted(set(it[0] for it in R.plan("fk") + R.plan("ik")))


def dump(name, obj):
    obj = dict(obj); obj["info"] = INFO; pp.dumpj(os.path.join(OUT, name), obj)


def log(*a): print(*a, flush=True)


# ---------------- measurement ----------------
def mesh():
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for o in MESH:
        ev = o.evaluated_get(dg); n = len(ev.data.vertices); a = np.empty(n * 3, np.float32); ev.data.vertices.foreach_get("co", a)
        Mo = np.array(o.matrix_world); out.append(a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3])
    return np.concatenate(out)


def mm(a, b): return float(np.linalg.norm(a - b, axis=1).max() * 1e3)


def joints(): return R.joint_world()


def channels():
    d = {}
    for p in PB:
        d[p.name] = np.concatenate([np.array(p.location), np.array(p.rotation_quaternion), np.array(p.rotation_euler), np.array(p.rotation_axis_angle), np.array(p.scale)])
    return d


def props():
    d = {}
    for p in PB:
        for k in p.keys():
            v = p[k]
            if isinstance(v, (int, float)) and not isinstance(v, bool): d[(p.name, k)] = float(v)
    return d


def snap():
    s = {}
    for p in PB:
        s[p.name] = (p.rotation_mode, tuple(p.location), tuple(p.rotation_quaternion), tuple(p.rotation_euler), tuple(p.rotation_axis_angle), tuple(p.scale),
                     {k: p[k] for k in p.keys() if isinstance(p[k], (int, float, bool))})
    return s


def restore(s):
    for n, v in s.items():
        p = PB[n]; p.rotation_mode = v[0]
        p.location, p.rotation_quaternion, p.rotation_euler, p.rotation_axis_angle, p.scale = v[1:6]
        for k, x in v[6].items(): p[k] = x
    R.vl.update()


def clamp_deg():
    u = R.read_pose(clamp=False)[0]; c = R.read_pose(clamp=True)[0]
    d = np.degrees(np.linalg.norm(u.rv - c.rv, axis=1)); k = int(d.argmax()); return float(d[k]), S.names[k]


def basis_rot_change_deg(a, b):
    """rotation between two 4x4 basis matrices (deg), and location change (mm)"""
    Ra = a[:3, :3] / np.linalg.norm(a[:3, :3], axis=0); Rb = b[:3, :3] / np.linalg.norm(b[:3, :3], axis=0)
    c = (np.trace(Ra.T @ Rb) - 1) / 2; return math.degrees(math.acos(max(-1, min(1, c)))), float(np.linalg.norm(a[:3, 3] - b[:3, 3]) * 1e3)


def basis_all(): return {p.name: np.array(p.matrix_basis) for p in PB}


# ---------------- user edits (an animator's hand) ----------------
def rot(c, axis, deg):
    """turn control c by deg about its own local axis (vector or 'X'/'Y'/'Z'), composed after what it has. Euler: for a single named axis the
    channel itself is incremented (so values past 180 and 360 are kept as an animator types them)."""
    p = PB[c]
    if isinstance(axis, str):
        i = "XYZ".index(axis); v = [0.0, 0.0, 0.0]; v[i] = 1.0
    else: i = None; v = list(axis)
    v = Vector(v).normalized()
    if p.rotation_mode == 'QUATERNION':
        p.rotation_quaternion = p.rotation_quaternion @ Quaternion(v, math.radians(deg))
    elif p.rotation_mode == 'AXIS_ANGLE':
        ang, *ax = p.rotation_axis_angle
        if abs(ang) < 1e-12 and i is not None:
            p.rotation_axis_angle = (math.radians(deg), *v)
        elif abs(ang) > 1e-12 and Vector(ax).normalized().cross(v).length < 1e-9:
            s = 1.0 if Vector(ax).dot(v) > 0 else -1.0; p.rotation_axis_angle = (ang + s * math.radians(deg), *ax)
        else:
            q = Quaternion(Vector(ax), ang) @ Quaternion(v, math.radians(deg)); a, an = q.to_axis_angle(); p.rotation_axis_angle = (an, *a)
    else:
        if i is not None:      # an animator types the channel value
            e = list(p.rotation_euler); e[i] += math.radians(deg); p.rotation_euler = e
        else:
            m = p.rotation_euler.to_matrix() @ Quaternion(v, math.radians(deg)).to_matrix(); p.rotation_euler = m.to_euler(p.rotation_mode, p.rotation_euler)


def loc(c, vec): p = PB[c]; p.location = tuple(np.array(p.location) + np.array(vec, float))
def scl(c, vec): p = PB[c]; p.scale = tuple(np.array(p.scale) * np.array(vec, float))
def prop(b, k, v): PB[b][k] = v


def mode_all(m):
    """'fk' or 'ik' on all four limbs through the rig's switches (the user's own slider)"""
    for ln, lm in R.limbs.items():
        sw = lm["switch"]; PB[sw["bone"]][sw["prop"]] = sw["fk"] if m == "fk" else sw["ik"]


_MODES0 = {p.name: p.rotation_mode for p in PB}
_PROPS0 = {p.name: {k: p[k] for k in p.keys() if isinstance(p[k], (int, float, bool))} for p in PB}


def zero():
    """the file's own state: channels at rest, rotation modes and custom properties as stored"""
    for p in PB:
        p.rotation_mode = _MODES0[p.name]
        for k, v in _PROPS0[p.name].items(): p[k] = v
    for p in PB:
        p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_axis_angle = (0, 0, 1, 0); p.scale = (1, 1, 1)


# ---------------- tool actions (as the operator does them) ----------------
def touch(g, key=False, pose=None):
    pose = R.read_pose()[0] if pose is None else pose
    sess = pp.DragSession(R, SLV, "keep").press(pose.copy(), g)
    sess.move(sess.pose0.P[g].copy()); sess.write_step(); sess.release()
    if key: R.key_controls(sess.controls, sc.frame_current, switch_props=False)
    return sess


def drag(g, disp, n=20, pinned=None, key=False, pose=None, trace=None):
    """a real drag of joint g by disp (puppet units = m here), n moves, write every move (variant a), release (fit), optional key"""
    pose = R.read_pose()[0] if pose is None else pose
    sess = pp.DragSession(R, SLV, "keep", pinned=pinned).press(pose.copy(), g); t0 = sess.pose0.P[g].copy()
    for k in np.linspace(0, 1, n + 1)[1:]:
        sess.move(t0 + disp * k); sess.write_step()
        if trace is not None: trace(sess, t0 + disp * k)
    sess.release()
    if key: R.key_controls(sess.controls, sc.frame_current, switch_props=False)
    return sess


def pins_for(role_joint):
    pins = list(R.map["pins"]["default"]); part = R.part_of(S.names[role_joint])
    return [p for p in pins if p != part]


def drag_measure(g, disp, **kw):
    """drag and measure on the rig: dragged joint miss (rig, against rig joint at press + disp), puppet miss, pinned joints moved (position, orientation)"""
    P0, D0 = joints(); M0 = mesh()
    pinned = kw.pop("pinned", None)
    sess = drag(g, disp, pinned=pinned, **kw)
    P1, D1 = joints()
    pj = [j for j, _ in sess.pins]
    pin_pos = max([float(np.linalg.norm(P1[j] - P0[j]) * 1e3) for j in pj] or [0.0])
    pin_rot = max([pp.rot_angle_deg(D1[j], D0[j]) for j in pj if not S.is_end[j]] or [0.0])
    miss = float(np.linalg.norm(P1[g] - (P0[g] + disp)) * 1e3)
    skel = float(np.linalg.norm(sess.pose.P[g] - (sess.pose0.P[g] + disp)) * 1e3)
    # puppet-rig consistency: the rig's change of every joint against the puppet's change (relative write promise)
    dP_rig = P1 - P0; dP_pup = sess.pose.P - sess.pose0.P
    rel_gap = float(np.linalg.norm(dP_rig - dP_pup, axis=1).max() * 1e3)
    rel_gap_j = S.names[int(np.linalg.norm(dP_rig - dP_pup, axis=1).argmax())]
    return dict(miss_mm=miss, puppet_miss_mm=skel, pinned_moved_mm=pin_pos, pinned_turn_deg=pin_rot, rig_vs_puppet_change_mm=rel_gap, rig_vs_puppet_joint=rel_gap_j,
                anchor_off_mm=None, mesh_moved_mm=mm(M0, mesh()))
