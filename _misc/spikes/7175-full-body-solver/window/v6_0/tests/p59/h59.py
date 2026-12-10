"""v5.9 test harness: builds the window Core headless (as the window does: PW.register), helpers for poses, keys, per-frame measurements. Usage: import h59; G = h59.init(kind, out)"""
import sys, os, json, math, time
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0")
CODE = W + "/code"
for p in (CODE, W + "/tests/rv", W + "/tests/scripts", W + "/tests/p59"):
    if p not in sys.path: sys.path.insert(0, p)
import numpy as np, bpy
from mathutils import Matrix, Vector
G = {}
TUBE_MAP = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/maps/T12__tilt30.json")
RIGIFY_MAP = CODE + "/maps/rigify__biped_light__readorg.json"


def init(kind, out, register=True):
    import puppet as pp, puppet_window as PW, puppet_v57 as V57, puppet_v59 as V59
    os.makedirs(out, exist_ok=True); tmp = os.environ.get("TEMP", out)
    if kind == "tube": MAP = TUBE_MAP
    elif kind == "rigify": MAP = RIGIFY_MAP
    else:
        import automap
        arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
        m = automap.auto_map(arm, meshes); MAP = os.path.join(tmp, "plain_map_%d.json" % os.getpid()); json.dump(m, open(MAP, "w"), indent=1)
    PW.register(MAP, tmp, mode="keep", solver="PUPPET")
    C = PW.CORE; R = C.R; S = R.S
    if kind == "rigify": R.reset_pose("fk"); R.vl.update()
    C.init_snap = C.snap_all(); C.save_pins()
    PW.puppet_tool_now = lambda: True
    G.update(pp=pp, PW=PW, V57=V57, V59=V59, C=C, R=R, S=S, E=C.contacts, KIND=kind, OUT=out, MAP=MAP)
    return G


def sc(): return bpy.context.scene
def R(): return G["R"]
def at(f): sc().frame_set(f); G["R"].rebind(); G["R"].vl.update()
def autokey(on): sc().tool_settings.use_keyframe_insert_auto = bool(on)
def mm(a, b): return float(np.linalg.norm(np.asarray(a) - np.asarray(b)) * 1e3)


def Pw():
    r = G["R"]; r.rebind(); return r.to_world(r.joint_world()[0])


def Dw():
    r = G["R"]; r.rebind(); return r.joint_world()[1].copy()


def jidx(jn): return G["S"].idx[jn]


def rest(d):
    n = 0
    while d.pending and n < 400: d.settle(); n += 1
    m = 0
    while not d.is_tight and not d.pending and m < 300: d.polish(); m += 1


def drag(jn, delta, n=10, autokey_=True):
    """a joint drag as the window does it (begin_drag, move per mouse step, release with keys)"""
    C = G["C"]; Rg = G["R"]; j = jidx(jn); d = C.begin_drag(j); p0 = Rg.to_world(d.pose0.P[j]); delta = np.asarray(delta, float)
    for k in range(1, n + 1):
        t = k / n; t = t * t * (3 - 2 * t); d.move(p0 + delta * t)
    rest(d); res = d.finish(autokey_, sc().frame_current); C.end_drag(); return res


def drag_to(jn, target_world, n=10, autokey_=True):
    return drag(jn, np.asarray(target_world, float) - Pw()[jidx(jn)], n, autokey_)


def key_all(f, controls=None):
    """key every control of the plan on frame f (user keys), as Insert Keyframe does"""
    Rg = G["R"]; Rg.rebind(); controls = controls or [it[0] for it in Rg.plan(G["C"].mode)]
    Rg.pending_key_filter = None; Rg.key_controls(controls, f, switch_props=False)


def series(frames):
    out = {}
    for f in frames: at(f); out[f] = Pw()
    return out


def refresh(**kw):
    """what the timer does after an edit, run to the end"""
    return G["E"].refresh_now(**kw)


def counts():
    """(user keys, generated keys, contact keys) over the rig's action"""
    V57 = G["V57"]; u = g = c = 0
    for fc, _ in V57.all_fcurves(G["R"].ob):
        isc = '["contact' in fc.data_path
        for k in fc.keyframe_points:
            if isc: c += 1
            elif k.type == 'GENERATED': g += 1
            else: u += 1
    return dict(user=u, generated=g, contact=c)


def movement(P, frames=None):
    """per frame, per joint movement (mm) from the previous frame"""
    fs = sorted(P); out = {}
    for a, b in zip(fs[:-1], fs[1:]): out[b] = np.linalg.norm(P[b] - P[a], axis=1) * 1e3
    return out


def bone_angles(frames, bones=None):
    """per frame, per control: the angle (deg) of the local rotation relative to rest: for the smoothness"""
    Rg = G["R"]; out = {}
    for f in frames:
        at(f); d = {}
        for c in (bones or [it[0] for it in Rg.plan(G["C"].mode)]):
            p = Rg.pb[c]; q = p.rotation_quaternion if p.rotation_mode == 'QUATERNION' else p.rotation_euler.to_quaternion()
            d[c] = np.array([q.w, q.x, q.y, q.z]) if hasattr(q, "w") else np.array(q)
        out[f] = d
    return out


def dump(name, obj):
    def conv(o):
        if isinstance(o, np.ndarray): return o.tolist()
        if isinstance(o, (np.floating,)): return float(o)
        if isinstance(o, (np.integer,)): return int(o)
        if isinstance(o, (np.bool_,)): return bool(o)
        return str(o)
    json.dump(obj, open(os.path.join(G["OUT"], name), "w"), indent=1, default=conv)


def move_ctrl(ctrl, world_vec):
    """a hand edit with the rig's own control: move a bone by a world vector (as the Grab tool would)"""
    Rg = G["R"]; Mo = np.array(Rg.ob.matrix_world)[:3, :3]; pb = Rg.pb[ctrl]
    PM = np.array(pb.matrix)[:3, :3]; B = np.array(pb.matrix_basis)[:3, :3]
    base = (PM / np.linalg.norm(PM, axis=0)) @ np.linalg.inv(B / np.linalg.norm(B, axis=0))
    loc_dir = np.linalg.inv(base) @ np.linalg.inv(Mo) @ np.asarray(world_vec, float)
    pb.location = tuple(np.array(pb.location) + loc_dir * (1.0 / np.cbrt(abs(np.linalg.det(Mo))))); Rg.vl.update()


def rot_ctrl(ctrl, world_axis, deg):
    Rg = G["R"]; Mo = np.array(Rg.ob.matrix_world)[:3, :3]; pb = Rg.pb[ctrl]
    PM = np.array(pb.matrix)[:3, :3]; PM = PM / np.linalg.norm(PM, axis=0); B = np.array(pb.matrix_basis)[:3, :3]; B = B / np.linalg.norm(B, axis=0)
    base = PM @ np.linalg.inv(B); a = np.linalg.inv(base) @ np.linalg.inv(Mo) @ np.asarray(world_axis, float); a = a / np.linalg.norm(a)
    pb.matrix_basis = pb.matrix_basis @ Matrix.Rotation(math.radians(deg), 4, Vector(a)); Rg.vl.update()


def key_bone(ctrl, f):
    """Insert Keyframe on a pose bone: location / rotation / scale as Auto key would (plain keyframe_insert)"""
    pb = G["R"].pb[ctrl]
    for dp in ("location", {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(pb.rotation_mode, "rotation_euler"), "scale"):
        pb.keyframe_insert(data_path=dp, frame=f, group=ctrl)


def refresh30(): return G["E"].refresh_now(budget_ms=30.0)


def playback_check(frames):
    """the file played with every handler unregistered and the tool's ID properties removed against the same frames with the tool: max joint difference (mm)"""
    C = G["C"]; PW = G["PW"]; V59 = G["V59"]; ob = G["R"].ob
    A = series(frames)
    for f, lst in PW._HANDLERS:
        while f in lst: lst.remove(f)
    V59.unregister(); saved = {k: ob[k] for k in list(ob.keys()) if k.startswith("_puppet")}
    for k in saved: del ob[k]
    try: B = series(frames)
    finally:
        for k, v in saved.items(): ob[k] = v
        for f, lst in PW._HANDLERS:
            if f not in lst: lst.append(f)
        V59.register(C)
    return max(float(np.linalg.norm(A[f] - B[f], axis=1).max()) * 1e3 for f in frames)


def user_digest():
    """hash of every user key (non-generated) of every f-curve of the action, handles of auto keys excluded"""
    V59 = G["V59"]; E = G["E"]; st = E.load_stamp(); info, _ = E.read_all(st, convert=False); return E.hashes(info)


def cache_values():
    """{curve: {frame: value}} of the generated keys"""
    V57 = G["V57"]; out = {}
    for fc, _ in V57.all_fcurves(G["R"].ob):
        for k in fc.keyframe_points:
            if k.type == 'GENERATED': out.setdefault("%s|%d" % (fc.data_path, fc.array_index), {})[round(k.co.x, 3)] = float(k.co.y)
    return out


def cache_diff(a, b):
    """largest value difference between two cache dumps (inf when the key sets differ)"""
    if set(a) != set(b): return float("inf")
    m = 0.0
    for k in a:
        if set(a[k]) != set(b[k]): return float("inf")
        for f in a[k]: m = max(m, abs(a[k][f] - b[k][f]))
    return m


def lengths_dev(frames):
    """largest bone length change (mm) against rest over the frames (stretch)"""
    S = G["S"]; Rg = G["R"]; at(1); out = 0.0; par = [(j, S.parent[j]) for j in range(S.N) if S.parent[j] >= 0]
    P0 = Pw(); L0 = np.array([np.linalg.norm(P0[j] - P0[p]) for j, p in par])
    for f in frames:
        at(f); P = Pw(); L = np.array([np.linalg.norm(P[j] - P[p]) for j, p in par]); out = max(out, float(np.abs(L - L0).max()) * 1e3)
    return out
