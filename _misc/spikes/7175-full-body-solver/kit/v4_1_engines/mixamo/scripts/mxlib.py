"""Probe helpers for the Mixamo control rig (version 4.1 engine run). Adapted from the earlier review helpers (same measuring, new paths).
The puppet code under test comes from the environment variable PUPPET_CODE (v3 or v4.1 folder), the map from MX_MAP, results go to MX_OUT.
Bone names of the Mixamo control rig live here and in the probe scripts on purpose: this is a test of one rig."""
import sys, os, json, math
CODE = os.environ["PUPPET_CODE"]
for p in (CODE + "/solver", CODE):
    if p not in sys.path: sys.path.insert(0, p)
import bpy
import numpy as np
from mathutils import Matrix, Euler, Quaternion, Vector
import puppet as pp
import rigtools as rt

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MAP = os.environ["MX_MAP"]
OUT = os.environ["MX_OUT"]
os.makedirs(OUT, exist_ok=True)
R = pp.Rig(MAP, os.environ.get("MX_TMP", OUT))
S = R.S; ob = R.ob; sc = bpy.context.scene
H = R.height
SLV = R.make_solver()
GRABS = [j for j in range(S.N) if not S.is_end[j]]
SW = {"arm_L": "Ctrl_Hand_IK_Left", "arm_R": "Ctrl_Hand_IK_Right", "leg_L": "Ctrl_Foot_IK_Left", "leg_R": "Ctrl_Foot_IK_Right"}
PB = ob.pose.bones


def log(*a): print(*a, flush=True)


def dump(name, d):
    import hashlib
    d = dict(d); d["_info"] = dict(code_dir=CODE, puppet_py_sha256=hashlib.sha256(open(pp.__file__, "rb").read()).hexdigest(), map=os.path.basename(MAP), map_sha256=hashlib.sha256(open(MAP, "rb").read()).hexdigest(), blender=bpy.app.version_string)
    pp.dumpj(OUT + "/" + name, d)


def set_sw(vals):
    """vals: dict limb -> switch value (1 = FK, 0 = IK) or a number for all"""
    if not isinstance(vals, dict): vals = {k: vals for k in SW}
    for ln, v in vals.items(): PB[SW[ln]]["ik_fk_switch"] = float(v)
    R.vl.update()


def zero(sw=1.0):
    R.clear_animation(); R.reset_pose(None); set_sw(sw); sc.frame_set(1); R.vl.update()


def rot(c, axis, deg):
    rt.set_rot(R, c, "XYZ".index(axis) if isinstance(axis, str) else axis, deg); R.vl.update()


def mov(c, v):
    """move a control's head by a world vector (m), through its own location channels"""
    rt.move_world(R, c, np.array(v, float)); R.vl.update()


FWD, UP, LAT = R.fwd, R.up, R.lat


def basis_all():
    return {p.name: Matrix(p.matrix_basis) for p in PB}


def basis_diff(B0):
    out = []
    for n, b in B0.items():
        l_, r_ = rt.basis_change(b, Matrix(PB[n].matrix_basis))
        if l_ > 0.01 or r_ > 0.01: out.append((n, round(l_, 3), round(r_, 3)))
    return sorted(out, key=lambda x: -(x[1] + x[2]))


def clamp_loss():
    u = R.read_pose(clamp=False)[0]; c = R.read_pose(clamp=True)[0]
    d = np.degrees(np.linalg.norm(u.rv - c.rv, axis=1)); k = int(d.argmax()); return float(d[k]), S.names[k]


def touch(grabs=None, mode="keep"):
    """zero-length drag on each grab from the current state, as rig_tests.touch does it; worst mesh, rig, and every pose channel that changed"""
    fr = sc.frame_current; snap = rt.snap_all(R)
    D0 = rt.def_points(R); M0 = rt.mesh_points(R); B0 = basis_all()
    w = dict(mesh=0.0, rig=0.0, ctl_loc=0.0, ctl_rot=0.0); who = {}; changed = {}
    for g in (grabs if grabs is not None else GRABS):
        rt.restore_all(R, snap); sc.frame_set(fr); R.vl.update()
        pose = R.read_pose()[0]
        sess = pp.DragSession(R, SLV, mode).press(pose.copy(), g)
        sess.move(sess.pose0.P[g].copy()); sess.write_step(); sess.release()
        dm = rt.maxd(M0, rt.mesh_points(R)); dd = rt.maxd(D0, rt.def_points(R))
        if dm > w["mesh"]: w["mesh"] = dm; who["mesh"] = S.names[g]
        if dd > w["rig"]: w["rig"] = dd
        for n, l_, r_ in basis_diff(B0):
            a = changed.get(n, (0.0, 0.0)); changed[n] = (max(a[0], l_), max(a[1], r_))
            if l_ > w["ctl_loc"]: w["ctl_loc"] = l_; who["ctl_loc"] = n
            if r_ > w["ctl_rot"]: w["ctl_rot"] = r_; who["ctl_rot"] = n
    rt.restore_all(R, snap); sc.frame_set(fr); R.vl.update()
    big = sorted([(n, v[0], v[1]) for n, v in changed.items() if v[0] > 0.1 or v[1] > 0.1], key=lambda x: -(x[1] + x[2]))[:8]
    return dict(worst=w, who=who, controls_changed_over_0p1=big)


def drag(role, disp=None, n=20, mode="keep", pinned=None, hook=None):
    """a real drag of a role's joint by disp (puppet units); pinned first joints and orientation on the rig, dragged joint miss. Restores the state after."""
    if disp is None: disp = dict(hand=FWD * 0.06 * H, hips=-UP * 0.05 * H)[role]
    fr = sc.frame_current; snap = rt.snap_all(R)
    pose = R.read_pose()[0]; P0, D0 = R.joint_world(); j = R.role(role); M0 = rt.mesh_points(R)
    sess = pp.DragSession(R, SLV, mode, pinned=pinned).press(pose.copy(), j)
    if hook: hook(sess)
    t0 = pose.P[j].copy()
    for k in np.linspace(0, 1, n + 1)[1:]: sess.move(t0 + disp * k); sess.write_step()
    sess.release()
    P1, D1 = R.joint_world()
    firsts = [S.idx[R.map["pins"]["parts"][pid][0]] for pid in (pinned or R.map["pins"]["default"]) if pid != sess.released]
    pins = {S.names[pj]: float(np.linalg.norm(P1[pj] - P0[pj]) * 1e3) for pj in firsts}
    orient = {S.names[pj]: float(pp.rot_angle_deg(D1[pj], D0[pj])) for pj in firsts}
    out = dict(pins_mm=pins, pin_max_mm=max(pins.values()) if pins else 0.0, orient_deg=orient, miss_mm=float(np.linalg.norm(P1[j] - (P0[j] + disp)) * 1e3),
               skel_miss_mm=float(np.linalg.norm(sess.pose.P[j] - (pose.P[j] + disp)) * 1e3), skel_pin_mm=max([float(np.linalg.norm(sess.pose.P[pj] - p) * 1e3) for pj, p in sess.pins] or [0.0]))
    rt.restore_all(R, snap); sc.frame_set(fr); R.vl.update()
    return out


def head_w(name):
    return np.array(ob.matrix_world) [:3, :3] @ np.array(PB[name].head) + np.array(ob.matrix_world)[:3, 3]


def tail_w(name):
    return np.array(ob.matrix_world) [:3, :3] @ np.array(PB[name].tail) + np.array(ob.matrix_world)[:3, 3]
