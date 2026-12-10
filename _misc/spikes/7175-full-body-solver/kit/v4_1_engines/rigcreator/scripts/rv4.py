"""Helpers for the Rig Creator puppet v4.1 run. Own harness (not part of the kit). Loads the puppet code named in PUPPET_CODE (v3 or v4.1),
the map named in RC_MAP, writes to RC_W/results/RC_TAG. Based on the helpers of the version 3 review (same measuring rules), adapted: code folder and map by environment,
no add-on code or add-on property is used (the add-on is never loaded), step timing added."""
import sys, os, json, math, time
CODE = os.environ["PUPPET_CODE"].replace("\\", "/")
for p in (CODE + "/solver", CODE):
    if p not in sys.path: sys.path.insert(0, p)
import bpy
import numpy as np
from mathutils import Matrix, Euler, Quaternion, Vector
import puppet as pp
import rigtools as rt

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
W = os.environ["RC_W"]; TAG = os.environ["RC_TAG"]; MAP = os.environ["RC_MAP"]
OUT = W + "/results/" + TAG
R = pp.Rig(MAP, W + "/tmp")
S = R.S; ob = R.ob; sc = bpy.context.scene; H = R.height; SLV = R.make_solver(); PB = ob.pose.bones
GRABS = [j for j in range(S.N) if not S.is_end[j]]
FWD, UP, LAT = R.fwd, R.up, R.lat
TR = R.map["translate"]["control"]
ROTMODE0 = {p.name: p.rotation_mode for p in PB}
LIVE = os.environ.get("PUPPET_LIVE_LENGTHS", "")


def log(*a): print(*a, flush=True)


def dump(name, d):
    d = dict(d); d["info"] = dict(code=CODE, map=os.path.basename(MAP), live_lengths_env=LIVE, height_puppet_m=H, puppet_py_sha256=__import__("hashlib").sha256(open(pp.__file__, "rb").read()).hexdigest())
    pp.dumpj(OUT + "/" + name, d)


def restore_modes():
    for p in PB:
        if p.rotation_mode != ROTMODE0[p.name]: p.rotation_mode = ROTMODE0[p.name]


def zero():
    R.clear_animation(); restore_modes(); R.reset_pose(None); sc.frame_set(1); R.vl.update()


def rot(c, axis, deg):
    rt.set_rot(R, c, "XYZ".index(axis) if isinstance(axis, str) else axis, deg); R.vl.update()


def mov(c, v):
    ok = rt.move_world(R, c, np.array(v, float)); R.vl.update(); return ok


def basis_all(): return {p.name: Matrix(p.matrix_basis) for p in PB}


def basis_diff(B0, tol=0.01):
    out = []
    for n, b in B0.items():
        m1 = Matrix(PB[n].matrix_basis); l_, r_ = rt.basis_change(b, m1)
        s_ = float((Vector(m1.to_scale()) - Vector(b.to_scale())).length)
        if l_ > tol or r_ > tol or s_ > 1e-4: out.append((n, round(l_, 3), round(r_, 3), round(s_, 5)))
    return sorted(out, key=lambda x: -(x[1] + x[2]))


def clamp_loss():
    u = R.read_pose(clamp=False)[0]; c = R.read_pose(clamp=True)[0]
    d = np.degrees(np.linalg.norm(u.rv - c.rv, axis=1)); k = int(d.argmax()); return float(d[k]), S.names[k]


def touch(grabs=None, mode="keep"):
    """zero-length drag on each grab from the current state; worst mesh, rig and every pose channel that changed (location mm, rotation deg, scale)"""
    fr = sc.frame_current; snap = rt.snap_all(R)
    D0 = rt.def_points(R); M0 = rt.mesh_points(R); B0 = basis_all()
    w = dict(mesh=0.0, rig=0.0, ctl_loc=0.0, ctl_rot=0.0, ctl_scale=0.0); who = {}; changed = {}
    for g in (grabs if grabs is not None else GRABS):
        rt.restore_all(R, snap); sc.frame_set(fr); R.vl.update()
        pose = R.read_pose()[0]
        sess = pp.DragSession(R, SLV, mode).press(pose.copy(), g)
        sess.move(sess.pose0.P[g].copy()); sess.write_step(); sess.release()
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


DISP = dict(hand=FWD * 0.06 * H, hips=-UP * 0.05 * H, chest=(FWD * 0.05 - UP * 0.02) * H, foot=(FWD * 0.06 + UP * 0.02) * H)


def drag(role, disp=None, n=20, mode="keep", pinned=None, keep_state=False):
    """a real drag of a role's joint by disp (n moves, each followed by the write step). Pinned parts on the rig (position mm and orientation deg), miss of the dragged joint (mm),
    time per step (solve = move, write = write_step incl. the depsgraph update) in ms. Restores the state after unless keep_state."""
    if disp is None: disp = DISP[role]
    fr = sc.frame_current; snap = rt.snap_all(R)
    pose = R.read_pose()[0]; P0, D0 = R.joint_world(); j = R.role(role) if isinstance(role, str) else role
    sess = pp.DragSession(R, SLV, mode, pinned=pinned).press(pose.copy(), j)
    t0 = pose.P[j].copy(); ts = []; tw = []
    for k in np.linspace(0, 1, n + 1)[1:]:
        a = time.perf_counter(); sess.move(t0 + disp * k); b = time.perf_counter(); sess.write_step(); c = time.perf_counter()
        ts.append((b - a) * 1e3); tw.append((c - b) * 1e3)
    sess.release()
    P1, D1 = R.joint_world()
    firsts = [S.idx[R.map["pins"]["parts"][pid][0]] for pid in (pinned or R.map["pins"]["default"]) if pid != sess.released]
    pins = {S.names[pj]: float(np.linalg.norm(P1[pj] - P0[pj]) * 1e3) for pj in firsts}
    orient = {S.names[pj]: float(pp.rot_angle_deg(D1[pj], D0[pj])) for pj in firsts}
    out = dict(role=role, joint=S.names[j], pins_mm=pins, pin_max_mm=max(pins.values()) if pins else 0.0, orient_deg=orient, orient_max_deg=max(orient.values()) if orient else 0.0,
               miss_mm=float(np.linalg.norm(P1[j] - (P0[j] + disp)) * 1e3), skel_miss_mm=float(np.linalg.norm(sess.pose.P[j] - (pose.P[j] + disp)) * 1e3),
               solve_ms_median=float(np.median(ts)), write_ms_median=float(np.median(tw)), step_ms_median=float(np.median(np.array(ts) + np.array(tw))), step_ms_p90=float(np.percentile(np.array(ts) + np.array(tw), 90)))
    if keep_state: out["_sess"] = sess
    else: rt.restore_all(R, snap); sc.frame_set(fr); R.vl.update()
    return out


def strip(d): return {k: v for k, v in d.items() if not k.startswith("_")}
