"""Review library (own code). Imports the frozen puppet kit named by RV_CODE as the thing under test; every measurement here is written for this review.
Runs inside Bforartists. Environment: RV_CODE, RV_MAP, RV_W, RV_TAG, RV_VER."""
import sys, os, json, math, time, hashlib
CODE = os.environ["RV_CODE"].replace("\\", "/")
for _p in (CODE + "/solver", CODE):
    if _p not in sys.path: sys.path.insert(0, _p)
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector, Euler
import puppet as pp

W = os.environ["RV_W"]; TAG = os.environ["RV_TAG"]; VER = os.environ.get("RV_VER", "?"); MAP = os.environ["RV_MAP"]
OUT = os.path.join(W, "out", TAG); os.makedirs(OUT, exist_ok=True)
TMPD = os.path.join(W, "tmp", "rig_" + TAG)
R = pp.Rig(MAP, TMPD); S = R.S; ob = R.ob; PB = ob.pose.bones; sc = bpy.context.scene
HR = R.height / R.K                      # character height, m
UP, FWD, LAT = R.up, R.fwd, R.lat
SLV = R.make_solver()
TR = R.map["translate"]["control"]
WRITTEN = []
for _m in ("fk",):
    for _it in R.plan(_m):
        if _it[0] not in WRITTEN: WRITTEN.append(_it[0])
FKW = [c for c in WRITTEN if c != TR]
ROTMODE0 = {p.name: p.rotation_mode for p in PB}
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
INFO = dict(ver=VER, code=CODE, puppet_sha=sha(pp.__file__)[:16], map=os.path.basename(MAP), map_sha=sha(MAP)[:16], blender=bpy.app.version_string, height_m=HR)


def log(*a): print(*a, flush=True)


def dump(name, obj):
    o = dict(obj) if isinstance(obj, dict) else dict(data=obj); o["info"] = INFO; pp.dumpj(os.path.join(OUT, name), o)


def upd(): R.vl.update()


# ---------------------------------------------------------------- state and measures
def zero():
    """no animation, every channel at rest, rotation modes as stored"""
    R.clear_animation()
    for p in PB:
        if p.rotation_mode != ROTMODE0[p.name]: p.rotation_mode = ROTMODE0[p.name]
        p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_axis_angle = (0, 0, 1, 0); p.scale = (1, 1, 1)
    R.pending_key_filter = None
    sc.frame_set(1); upd()


MESHES = [bpy.data.objects[n] for n in R.map["meshes"]]
DEFB = [p.name for p in PB if ob.data.bones[p.name].use_deform]


def mesh():
    dg = bpy.context.evaluated_depsgraph_get(); out = []
    for o in MESHES:
        ev = o.evaluated_get(dg); n = len(ev.data.vertices); a = np.empty(n * 3, np.float64); ev.data.vertices.foreach_get("co", a)
        Mo = np.array(o.matrix_world); out.append(a.reshape(-1, 3) @ Mo[:3, :3].T + Mo[:3, 3])
    return np.concatenate(out)


def defpts():
    Mw = np.array(ob.matrix_world); out = []
    for n in DEFB:
        p = PB[n]; out.append(Mw[:3, :3] @ np.array(p.head) + Mw[:3, 3]); out.append(Mw[:3, :3] @ np.array(p.tail) + Mw[:3, 3])
    return np.array(out)


def joints(): return R.joint_world()[0].copy()


def chans():
    """raw channels of every pose bone: location, quaternion, euler, axis-angle, scale (the stored numbers, not the rotation they mean)"""
    return {p.name: np.array(tuple(p.location) + tuple(p.rotation_quaternion) + tuple(p.rotation_euler) + tuple(p.rotation_axis_angle) + tuple(p.scale)) for p in PB}


def wmat(c): return np.array(ob.matrix_world) @ np.array(PB[c].matrix)


def rot_of(c):
    """the rotation the control's channel means (Quaternion, normalised), whatever its mode"""
    p = PB[c]
    if p.rotation_mode == "QUATERNION": return p.rotation_quaternion.normalized()
    if p.rotation_mode == "AXIS_ANGLE": a = p.rotation_axis_angle; return Quaternion(Vector(a[1:]).normalized(), a[0])
    return p.rotation_euler.to_quaternion()


def qang(q0, q1):
    a = q0.rotation_difference(q1).angle; return math.degrees(min(a, 2 * math.pi - a))


def md(a, b): return float(np.linalg.norm(a - b, axis=1).max() * 1e3)


def snap():
    s = {}
    for p in PB: s[p.name] = (p.rotation_mode, tuple(p.location), tuple(p.rotation_quaternion), tuple(p.rotation_euler), tuple(p.rotation_axis_angle), tuple(p.scale))
    return s


def restore(s):
    for n, v in s.items():
        p = PB[n]
        if p.rotation_mode != v[0]: p.rotation_mode = v[0]
        p.location, p.rotation_quaternion, p.rotation_euler, p.rotation_axis_angle, p.scale = v[1:]
    upd()


# ---------------------------------------------------------------- user edits (the way an animator poses)
def turn(c, axis, deg):
    """turn control c by deg about its own local axis 'X'/'Y'/'Z' (or a 3-vector), composed with what it has (as the viewport R X does in local)"""
    p = PB[c]; ax = Vector({"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}[axis] if isinstance(axis, str) else axis).normalized()
    dq = Quaternion(ax, math.radians(deg))
    if p.rotation_mode == "QUATERNION":
        q = p.rotation_quaternion.copy(); p.rotation_quaternion = q @ dq           # length and sign of the stored value kept (as Blender's rotate tool does)
    elif p.rotation_mode == "AXIS_ANGLE":
        q = rot_of(c) @ dq; a, ang = q.to_axis_angle(); p.rotation_axis_angle = (ang, *a)
    else:
        p.rotation_euler = (rot_of(c) @ dq).to_euler(p.rotation_mode, p.rotation_euler)
    upd()


def move(c, dw):
    """move control c so that its head moves by the world vector dw (m): location channels solved through the bone's own frame"""
    upd(); p = PB[c]; Mw = np.array(ob.matrix_world)
    h0 = Mw[:3, :3] @ np.array(p.head); J = np.zeros((3, 3)); l0 = np.array(p.location)
    for i in range(3):
        v = l0.copy(); v[i] += 0.01; p.location = v; upd(); J[:, i] = (Mw[:3, :3] @ np.array(p.head) - h0) / 0.01
    free = [i for i in range(3) if not p.lock_location[i]]
    d = np.zeros(3)
    if free: d[free] = np.linalg.lstsq(J[:, free], np.array(dw, float), rcond=None)[0]
    p.location = l0 + d; upd(); return free


def scale(c, f):
    PB[c].scale = (f, f, f) if np.isscalar(f) else tuple(f); upd()


# ---------------------------------------------------------------- drags (as the operator does them)
ROLE_DISP = dict(hand=FWD * 0.06, hips=-UP * 0.05, chest=FWD * 0.05 - UP * 0.02, foot=FWD * 0.06 + UP * 0.02)   # times height (the kit's drag sizes)


def role_joint(role):
    j = R.role(role); pins = list(R.map["pins"]["default"])
    if role == "foot": pins = [p for p in pins if p != R.part_of(S.names[j])]
    return j, pins


def drag(role, size="full", n=None, key=False, mode="keep", timing=False):
    """press (pose read from the rig), n moves with a write each, release (fit), the key step when key=True (auto key: the session's controls at this frame).
    size: 'full' (kit size), or a length in mm along the role's direction."""
    j, pins = role_joint(role); d = ROLE_DISP[role]
    disp = d * R.height if size == "full" else d / np.linalg.norm(d) * (float(size) * 1e-3 * R.K)
    n = n or (20 if size == "full" else 1)
    pose = R.read_pose()[0]
    J0 = joints(); pin_j = [S.idx[jn] for pid in pins for jn in R.map["pins"]["parts"][pid]]
    t_press = time.perf_counter(); sess = pp.DragSession(R, SLV, mode, pinned=pins).press(pose.copy(), j); t_press = time.perf_counter() - t_press
    t0 = sess.pose0.P[j].copy(); ts = []
    for k in np.linspace(0, 1, n + 1)[1:]:
        a = time.perf_counter(); sess.move(t0 + disp * k); b = time.perf_counter(); w, u = sess.write_step(); c = time.perf_counter()
        ts.append((b - a, w, u, c - a))
    a = time.perf_counter(); sess.release(); t_rel = time.perf_counter() - a
    nk = 0
    if key: nk = R.key_controls(sess.controls, sc.frame_current, switch_props=False)
    J1 = joints()
    tgt = t0 + disp
    r = dict(role=role, size=size, moves=n, miss_mm=float(np.linalg.norm(J1[j] - (J0[j] + disp)) / R.K * 1e3), miss_kit_mm=float(np.linalg.norm(J1[j] - tgt) / R.K * 1e3),
             read_off_mm=float(np.linalg.norm(J0[j] - t0) / R.K * 1e3), pins_mm=float(np.linalg.norm(J1[pin_j] - J0[pin_j], axis=1).max() / R.K * 1e3) if pin_j else 0.0,
             puppet_miss_mm=float(np.linalg.norm(sess.pose.P[j] - tgt) / R.K * 1e3), keyed_channels=nk,
             fit_err_mm=float(np.linalg.norm(J1 - sess.pose.P, axis=1).max() / R.K * 1e3),
             written=sorted(getattr(R, "changed", set())) if hasattr(R, "changed") else None)
    if timing:
        a_ = np.array(ts) * 1e3; r["ms"] = dict(solve=float(np.median(a_[:, 0])), write=float(np.median(a_[:, 1])), update=float(np.median(a_[:, 2])), step=float(np.median(a_[:, 3])), press=t_press * 1e3, release=t_rel * 1e3)
    r["_sess"] = sess
    return r


# ---------------------------------------------------------------- keys
def fcurves(): return R._fcurves()


def keyvals():
    out = {}
    for fc in fcurves():
        out[(fc.data_path, fc.array_index)] = [(round(k.co.x, 3), k.co.y, tuple(k.handle_left), tuple(k.handle_right), k.interpolation) for k in fc.keyframe_points]
    return out


def keydiff(a, b):
    """curves created, keys added, largest change of an existing key value (channel units)"""
    nc = len(set(b) - set(a)); na = 0; ch = 0.0
    for k in b:
        if k not in a: na += len(b[k]); continue
        fa = {x[0]: x[1] for x in a[k]}; fb = {x[0]: x[1] for x in b[k]}
        na += len(set(fb) - set(fa))
        for f in set(fa) & set(fb): ch = max(ch, abs(fa[f] - fb[f]))
    return dict(curves_new=nc, keys_added=na, key_value_change=ch)


def curve_value(c, f):
    """the stored rotation channel of c as its curves give it at frame f (None if no curves)"""
    p = PB[c]; dp = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(p.rotation_mode, "rotation_euler")
    n = 3 if dp == "rotation_euler" else 4
    v = {}
    for fc in fcurves():
        if fc.data_path == 'pose.bones["%s"].%s' % (c, dp): v[fc.array_index] = fc.evaluate(f)
    if len(v) < n: return None
    return [v[i] for i in range(n)]


def key_channels(c, f, dps=("location", "rot", "scale")):
    p = PB[c]; rp = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(p.rotation_mode, "rotation_euler")
    for dp in dps: p.keyframe_insert(data_path=rp if dp == "rot" else dp, frame=f, group=c)


def set_interp(kind):
    for fc in fcurves():
        for kp in fc.keyframe_points: kp.interpolation = kind
        fc.update()


def careful_value(c, tool_vals, pre):
    """the rotation channel an animator would key for the same rotation: the tool's rotation, written continuous with the value the channel had at this
    frame before the drag (pre): quaternion with the sign and the length of pre, Euler nearest to pre, axis-angle angle nearest to pre"""
    p = PB[c]; m = p.rotation_mode
    if m == "QUATERNION":
        q = Quaternion(tool_vals).normalized(); qp = Quaternion(pre)
        if q.dot(qp) < 0: q.negate()
        L = qp.magnitude
        return tuple(q * L) if L > 1e-9 else tuple(q)
    if m == "AXIS_ANGLE":
        ang, ax = tool_vals[0], Vector(tool_vals[1:]).normalized(); q = Quaternion(ax, ang)
        a2, ang2 = q.to_axis_angle()
        if a2.dot(Vector(pre[1:])) < 0: a2 = -a2; ang2 = -ang2
        ang2 += 2 * math.pi * round((pre[0] - ang2) / (2 * math.pi))
        return (ang2, *a2)
    e = Euler(tool_vals, m).to_quaternion().to_euler(m, Euler(pre, m)); return tuple(e)


def sweep(frames, watch=()):
    """per frame: mesh, deform points, puppet joints, raw channels of the watched controls, world matrix of the body control"""
    out = {}
    for f in frames:
        sc.frame_set(f)
        out[f] = dict(mesh=mesh(), defp=defpts(), J=joints(), body=wmat(TR), ch={c: chans_of(c) for c in watch}, rot={c: rot_of(c) for c in watch})
    return out


def chans_of(c):
    p = PB[c]; return np.array(tuple(p.location) + tuple(p.rotation_quaternion) + tuple(p.rotation_euler) + tuple(p.rotation_axis_angle) + tuple(p.scale))


def frames_cmp(A, B, frames, skip=()):
    """largest change over the frames (except skip): mesh, deform points, legs, body control move/turn"""
    legs = [S.idx[j] for ln in R.limbs if ln.startswith("leg") for j in R.limbs[ln]["joints"]]
    r = dict(mesh=0.0, defp=0.0, legs=0.0, body_mm=0.0, body_deg=0.0, frame=None)
    for f in frames:
        if f in skip: continue
        m = md(A[f]["mesh"], B[f]["mesh"])
        if m > r["mesh"]: r["mesh"] = m; r["frame"] = f
        r["defp"] = max(r["defp"], md(A[f]["defp"], B[f]["defp"]))
        r["legs"] = max(r["legs"], md(A[f]["J"][legs], B[f]["J"][legs]) / R.K)
        r["body_mm"] = max(r["body_mm"], float(np.linalg.norm(A[f]["body"][:3, 3] - B[f]["body"][:3, 3]) * 1e3))
        Ra = A[f]["body"][:3, :3]; Rb = B[f]["body"][:3, :3]
        Ra = Ra / np.linalg.norm(Ra, axis=0); Rb = Rb / np.linalg.norm(Rb, axis=0)
        r["body_deg"] = max(r["body_deg"], math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(Ra.T @ Rb) - 1) / 2)))))
    return r


def spin_steps(A, frames, c):
    """largest turn of control c between neighbouring frames (deg)"""
    w = 0.0
    for f0, f1 in zip(frames[:-1], frames[1:]): w = max(w, qang(A[f0]["rot"][c], A[f1]["rot"][c]))
    return w


# ---------------------------------------------------------------- one drag measured against what it must not change
def static_measure(before_ch, after_ch, before_body, after_body):
    """channels the tool must not change: location of every written FK control, rotation of the body control, every channel of every control not written"""
    loc = 0.0; locc = None
    for c in FKW:
        v = float(np.linalg.norm(after_ch[c][:3] - before_ch[c][:3]) * 1e3)
        if v > loc: loc, locc = v, c
    un = 0.0; unc = None
    wset = set(WRITTEN)
    for n in after_ch:
        if n in wset: continue
        v = float(np.abs(after_ch[n] - before_ch[n]).max())
        if v > un: un, unc = v, n
    qb = Quaternion(before_ch[TR][3:7]); qa = Quaternion(after_ch[TR][3:7])
    body_turn = qang(qb.normalized(), qa.normalized()) if PB[TR].rotation_mode == "QUATERNION" else None
    scl = max(float(np.abs(after_ch[c][14:17] - before_ch[c][14:17]).max()) for c in WRITTEN)
    return dict(fk_loc_change_mm=loc, fk_loc_control=locc, unwritten_change=un, unwritten_control=unc, body_turn_deg=body_turn, body_qlen_change=abs(qa.magnitude - qb.magnitude), written_scale_change=scl)
