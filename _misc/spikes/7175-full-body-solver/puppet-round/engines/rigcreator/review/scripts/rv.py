"""Review helpers (Rig Creator light biped). Loads the frozen kit (byte copy in review/frozen) as the thing under test and a map (default: byte copy
of the tester's map in review/rig). Bone names of this rig live here and in the review scripts on purpose: this is a review of one rig.
No add-on code is used or copied; with run_on.sh the add-on is only enabled and its property group read and set."""
import sys, os, json, math
RV = "<work>/engines/rigcreator/review"
CODE = RV + "/" + os.environ.get("RV_CODE", "frozen")
for p in (CODE + "/solver", CODE):
    if p not in sys.path: sys.path.insert(0, p)
import bpy
import numpy as np
from mathutils import Matrix, Euler, Quaternion, Vector
import puppet as pp
import rigtools as rt

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MAPS = {"tester": RV + "/rig/map_tester.json"}
MAP = os.environ.get("RV_MAP", "tester")
MAP = MAPS.get(MAP, MAP)
ob0 = bpy.data.objects["RC RIG BIPED Light"]
ADDON = hasattr(ob0, "RGC_Armature_GrupsProps") and hasattr(type(ob0), "RGC_Armature_GrupsProps")
GROUP_KEYS = ("arm_ik_fk_L", "arm_ik_fk_R", "leg_ik_fk_L", "leg_ik_fk_R")


def grp():
    return ob0.RGC_Armature_GrupsProps[0] if ADDON else None


def set_group(**kw):
    """set values of the add-on's object property group (only when the add-on is registered)"""
    g = grp()
    for k, v in kw.items(): setattr(g, k, type(getattr(g, k))(v))
    bpy.context.view_layer.update()


def group_vals(keys=GROUP_KEYS):
    g = grp(); return {k: float(getattr(g, k)) for k in keys} if g else None


R = pp.Rig(MAP, RV + "/tmp")
S = R.S; ob = R.ob; sc = bpy.context.scene
H = R.height
SLV = R.make_solver()
GRABS = [j for j in range(S.N) if not S.is_end[j]]
PB = ob.pose.bones


def log(*a): print(*a, flush=True)


def dump(name, d):
    pp.dumpj(RV + "/out/" + name, d)


def zero():
    R.clear_animation(); R.reset_pose(None); sc.frame_set(1); R.vl.update()


def rot(c, axis, deg):
    rt.set_rot(R, c, "XYZ".index(axis) if isinstance(axis, str) else axis, deg); R.vl.update()


def mov(c, v):
    """move a control's head by a world vector (m), through its own free location channels"""
    ok = rt.move_world(R, c, np.array(v, float)); R.vl.update(); return ok


FWD, UP, LAT = R.fwd, R.up, R.lat


def basis_all():
    return {p.name: Matrix(p.matrix_basis) for p in PB}


def basis_diff(B0, tol=0.01):
    out = []
    for n, b in B0.items():
        m1 = Matrix(PB[n].matrix_basis)
        l_, r_ = rt.basis_change(b, m1)
        s_ = float((Vector(m1.to_scale()) - Vector(b.to_scale())).length)
        if l_ > tol or r_ > tol or s_ > 1e-4: out.append((n, round(l_, 3), round(r_, 3), round(s_, 5)))
    return sorted(out, key=lambda x: -(x[1] + x[2]))


def clamp_loss():
    u = R.read_pose(clamp=False)[0]; c = R.read_pose(clamp=True)[0]
    d = np.degrees(np.linalg.norm(u.rv - c.rv, axis=1)); k = int(d.argmax()); return float(d[k]), S.names[k]


def touch(grabs=None, mode="keep"):
    """zero-length drag on each grab from the current state, as rig_tests.touch does it; worst mesh, rig, and every pose channel that changed"""
    fr = sc.frame_current; snap = rt.snap_all(R)
    D0 = rt.def_points(R); M0 = rt.mesh_points(R); B0 = basis_all()
    w = dict(mesh=0.0, rig=0.0, ctl_loc=0.0, ctl_rot=0.0, ctl_scale=0.0); who = {}; changed = {}
    for g in (grabs if grabs is not None else GRABS):
        rt.restore_all(R, snap); sc.frame_set(fr); R.vl.update()
        pose = R.read_pose()[0]
        sess = pp.DragSession(R, SLV, mode).press(pose.copy(), g)
        sess.move(pose.P[g].copy()); sess.write_step(); sess.release()
        dm = rt.maxd(M0, rt.mesh_points(R)); dd = rt.maxd(D0, rt.def_points(R))
        if dm > w["mesh"]: w["mesh"] = dm; who["mesh"] = S.names[g]
        if dd > w["rig"]: w["rig"] = dd
        for n, l_, r_, s_ in basis_diff(B0):
            a = changed.get(n, (0.0, 0.0, 0.0)); changed[n] = (max(a[0], l_), max(a[1], r_), max(a[2], s_))
            if l_ > w["ctl_loc"]: w["ctl_loc"] = l_; who["ctl_loc"] = n
            if r_ > w["ctl_rot"]: w["ctl_rot"] = r_; who["ctl_rot"] = n
            if s_ > w["ctl_scale"]: w["ctl_scale"] = s_; who["ctl_scale"] = n
    rt.restore_all(R, snap); sc.frame_set(fr); R.vl.update()
    big = sorted([(n, v[0], v[1], v[2]) for n, v in changed.items() if v[0] > 0.1 or v[1] > 0.1 or v[2] > 1e-4], key=lambda x: -(x[1] + x[2]))[:8]
    return dict(worst=w, who=who, controls_changed=big)


def drag(role, disp=None, n=20, mode="keep", pinned=None, hook=None, keep_state=False):
    """a real drag of a role's joint by disp (puppet units); pinned first joints and orientation on the rig, dragged joint miss. Restores the state after
    unless keep_state."""
    if disp is None: disp = dict(hand=FWD * 0.06 * H, hips=-UP * 0.05 * H)[role]
    fr = sc.frame_current; snap = rt.snap_all(R)
    pose = R.read_pose()[0]; P0, D0 = R.joint_world(); j = R.role(role) if isinstance(role, str) else role
    sess = pp.DragSession(R, SLV, mode, pinned=pinned).press(pose.copy(), j)
    if hook: hook(sess)
    t0 = pose.P[j].copy()
    for k in np.linspace(0, 1, n + 1)[1:]: sess.move(t0 + disp * k); sess.write_step()
    sess.release()
    P1, D1 = R.joint_world()
    firsts = [S.idx[R.map["pins"]["parts"][pid][0]] for pid in (pinned or R.map["pins"]["default"]) if pid != sess.released]
    pins = {S.names[pj]: float(np.linalg.norm(P1[pj] - P0[pj]) * 1e3) for pj in firsts}
    orient = {S.names[pj]: float(pp.rot_angle_deg(D1[pj], D0[pj])) for pj in firsts}
    jd = np.linalg.norm(P1 - sess.pose.P, axis=1) * 1e3
    out = dict(pins_mm=pins, pin_max_mm=max(pins.values()) if pins else 0.0, orient_deg=orient, miss_mm=float(np.linalg.norm(P1[j] - (P0[j] + disp)) * 1e3),
               skel_miss_mm=float(np.linalg.norm(sess.pose.P[j] - (pose.P[j] + disp)) * 1e3), skel_pin_mm=max([float(np.linalg.norm(sess.pose.P[pj] - p) * 1e3) for pj, p in sess.pins] or [0.0]),
               rig_vs_puppet_max_mm=float(jd.max()), rig_vs_puppet_worst=S.names[int(jd.argmax())], solved=sess.pose.copy())
    if not keep_state:
        rt.restore_all(R, snap); sc.frame_set(fr); R.vl.update()
    return out


def jw(name):
    return np.array(ob.matrix_world)[:3, :3] @ np.array(PB[name].head) + np.array(ob.matrix_world)[:3, 3]


def mat_w(name):
    return np.array(ob.matrix_world) @ np.array(PB[name].matrix)


def strip(d):
    return {k: v for k, v in d.items() if k != "solved"}
