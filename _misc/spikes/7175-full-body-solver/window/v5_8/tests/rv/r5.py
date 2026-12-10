"""v5.5 review harness, shared part (reviewer's own; based on the v5.4 review's rv_common.py).
init(code_dir, kind, out_dir): builds the Core of the window edition in code_dir on the open blend, headless.
Rigify map: env MAPN = readorg | def (default readorg, what `-Rig rigify` launches in v5.5) or MAPFILE = full path.
Every drag is measured per mouse move (Drag.move once per move, the evaluated rig read after every move), then settle/polish to rest, then finish (release)."""
import sys, os, json, math, time
import numpy as np
import bpy
from mathutils import Matrix, Vector

G = {}
MAPS = dict(readorg="rigify__biped_light__readorg.json", **{"def": "rigify__biped_light.json"})


def init(code, kind, out, register=False):
    code = code.replace("\\", "/")
    if code not in sys.path: sys.path.insert(0, code)
    import puppet as pp
    import puppet_window as PW
    os.makedirs(out, exist_ok=True)
    tmp = os.environ.get("TEMP", out)
    if kind == "plain":
        import automap as plain5
        arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
        m = plain5.auto_map(arm, meshes); MAP = os.path.join(tmp, "plain_map_%d.json" % os.getpid()); json.dump(m, open(MAP, "w"), indent=1)
        p = "mixamorig:"
        J = dict(hips=p + "Hips", head=p + "Head", neck=p + "Neck", hand_R=p + "RightHand", hand_L=p + "LeftHand", foot_L=p + "LeftFoot", foot_R=p + "RightFoot", chest=p + "Spine2", spine1=p + "Spine1", spine=p + "Spine",
                 tip_R=p + "RightHand.tip", tip_L=p + "LeftHand.tip", elbow_R=p + "RightForeArm", elbow_L=p + "LeftForeArm", knee_L=p + "LeftLeg", knee_R=p + "RightLeg", uarm_R=p + "RightArm", uarm_L=p + "LeftArm",
                 thigh_L=p + "LeftUpLeg", thigh_R=p + "RightUpLeg", toe_L=p + "LeftToeBase", toe_R=p + "RightToeBase", headtop=p + "HeadTop_End", clav_R=p + "RightShoulder", clav_L=p + "LeftShoulder")
        CT = dict(body=p + "Hips", chest=p + "Spine2", spine1=p + "Spine1", spine=p + "Spine", neck=p + "Neck", head=p + "Head", uarm_R=p + "RightArm", uarm_L=p + "LeftArm", farm_R=p + "RightForeArm", farm_L=p + "LeftForeArm",
                  hand_L=p + "LeftHand", hand_R=p + "RightHand", thigh_L=p + "LeftUpLeg", thigh_R=p + "RightUpLeg", shin_L=p + "LeftLeg", shin_R=p + "RightLeg", foot_L=p + "LeftFoot", foot_R=p + "RightFoot")
    else:
        MAP = os.environ.get("MAPFILE") or os.path.join(code, "maps", MAPS[os.environ.get("MAPN", "readorg")])
        J = dict(hips="hips", head="head", neck="neck", hand_R="hand_R", hand_L="hand_L", foot_L="foot_L", foot_R="foot_R", chest="spine3", spine1="spine1", spine="spine2", tip_R="hand_end_R", tip_L="hand_end_L",
                 elbow_R="farm_R", elbow_L="farm_L", knee_L="shin_L", knee_R="shin_R", uarm_R="uarm_R", uarm_L="uarm_L", thigh_L="thigh_L", thigh_R="thigh_R", toe_L="toe_L", toe_R="toe_R", headtop="head_end", clav_R="clav_R", clav_L="clav_L")
        CT = dict(body="torso", chest="chest", chest_fk="spine_fk.003", spine_fk2="spine_fk.002", hipsctl="hips", neck="neck", head="head", uarm_R="upper_arm_fk.R", uarm_L="upper_arm_fk.L", farm_R="forearm_fk.R", farm_L="forearm_fk.L",
                  hand_L="hand_fk.L", hand_R="hand_fk.R", thigh_L="thigh_fk.L", thigh_R="thigh_fk.R", shin_L="shin_fk.L", shin_R="shin_fk.R", foot_L="foot_fk.L", foot_R="foot_fk.R", footik_L="foot_ik.L", footik_R="foot_ik.R",
                  handik_L="hand_ik.L", handik_R="hand_ik.R")
    C = PW.CORE
    info = None
    if register: info = PW.register(MAP, tmp, mode="keep", solver="PUPPET")
    else: C.setup(MAP, tmp, mode="keep", solver="PUPPET")
    R = C.R; S = R.S
    J = {k: v for k, v in J.items() if v in S.idx}
    CT = {k: v for k, v in CT.items() if v in R.pb}
    if kind == "rigify": R.reset_pose("fk"); R.vl.update()
    C.init_snap = C.snap_all()
    if hasattr(C, "save_pins"): C.save_pins()
    G.update(pp=pp, PW=PW, C=C, R=R, S=S, J=J, CT=CT, KIND=kind, OUT=out, MAP=MAP, CODE=code, reg_info=info, Mo=np.array(R.ob.matrix_world)[:3, :3])
    return G


def rebind():
    C = G["PW"].CORE; G["C"] = C; G["R"] = C.R; G["S"] = C.R.S


def vec(name, dist):
    R = G["R"]; return {"up": R.up, "down": -R.up, "fwd": R.fwd, "back": -R.fwd, "right": -R.lat, "left": R.lat}[name] * dist


def rigP():
    R = G["R"]; R.rebind(); return R.joint_world()[0].copy()


def rigPD():
    R = G["R"]; R.rebind(); P, D = R.joint_world(); return P.copy(), D.copy()


def rigP_world(): return G["R"].to_world(rigP())


_FACES = {}
def mesh_world():
    R = G["R"]; dg = bpy.context.evaluated_depsgraph_get(); out = []
    for n in R.map["meshes"]:
        ob = bpy.data.objects[n]; ev = ob.evaluated_get(dg); me = ev.data; k = len(me.vertices); a = np.empty(k * 3, np.float32); me.vertices.foreach_get("co", a)
        Mo = np.array(ob.matrix_world); out.append(a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3])
    return np.concatenate(out)


def rest(d):
    n = 0
    while d.pending and n < 400: d.settle(); n += 1
    m = 0
    while not d.is_tight and not d.pending and m < 300: d.polish(); m += 1


def viol_of(rv):
    S = G["S"]; cl = S.clamp(rv.copy()); return np.degrees(np.linalg.norm(rv - cl, axis=1))


def viol_now():
    """how far the rig (unclamped read) is outside the map's limits: worst joint (deg, name) and the per-joint array"""
    R = G["R"]; S = G["S"]; R.rebind(); p = R.read_pose(clamp=False)[0]; v = viol_of(np.asarray(p.rv, float)); return float(v.max()), S.names[int(v.argmax())], v


def drag(jn, total, n=12, finish=True, cancel=False, autokey=False, mid=None, mesh=False, rel_target=True):
    """drag joint jn by the world vector `total` in n smooth moves. The mouse target is the dragged joint's place at press (solver frame, as the window's invoke does) plus the mouse travel.
    Per move: rig joint positions (world) and optionally the mesh. Returns dict."""
    C = G["C"]; R = G["R"]; S = G["S"]; j = S.idx[jn]
    P_before = rigP_world(); X0 = mesh_world() if mesh else None
    d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j])
    fk_vs_rig = float(np.linalg.norm(R.to_world(d.pose0.P) - P_before, axis=1).max() * 1e3)
    frames = [P_before]; mj = []; ms = []; t_ = []
    for k in range(1, n + 1):
        t = k / n; t = t * t * (3 - 2 * t); t0 = time.perf_counter(); d.move(p0 + total * t); t_.append((time.perf_counter() - t0) * 1e3)
        if mid and mid[0] == k: mid[1](d)
        frames.append(rigP_world())
        if mesh: X = mesh_world(); mj.append(float(np.linalg.norm(X - X0, axis=1).max() * 1e3)); X0 = X
    if not cancel: rest(d); frames.append(rigP_world())
    res = None
    if cancel: d.cancel()
    elif finish: res = d.finish(autokey, bpy.context.scene.frame_current)
    C.end_drag()
    P_after = rigP_world(); frames.append(P_after)
    F = np.array(frames); steps = np.linalg.norm(np.diff(F, axis=0), axis=2) * 1e3
    return dict(d=d, P_before=P_before, P_after=P_after, fk_vs_rig_at_press_mm=fk_vs_rig, first_step_mm=steps[0], steps=steps, result=res, from_mem=d.from_mem, mesh_jump_mm=mj, step_ms=t_,
                target_rig_world=P_before[j] + total, unfollowed_moves=len(getattr(d.sess, "unfollowed", []) or []))


def channels():
    R = G["R"]; R.rebind(); out = []
    for p in R.pb:
        out += list(p.location) + list(p.rotation_quaternion) + list(p.rotation_euler) + list(p.rotation_axis_angle) + list(p.scale)
    for b, pr in R.switches: out.append(float(R.pb[b][pr]))
    return np.array(out, float)


def pins_snapshot():
    C = G["C"]
    return {jn: dict(loc=None if st["loc"] is None else np.array(st["loc"], float), rot=None if st["rot"] is None else np.array(st["rot"], float), stop=bool(st["stop"]), lrot=bool(st["lrot"])) for jn, st in C.pins.items()}


def pins_diff(a, b):
    R = G["R"]
    if set(a) != set(b): return dict(mm=None, differs=sorted(set(a) ^ set(b)))
    worst = 0.0
    for jn in a:
        x, y = a[jn], b[jn]
        if (x["loc"] is None) != (y["loc"] is None) or (x["rot"] is None) != (y["rot"] is None) or x["stop"] != y["stop"] or x["lrot"] != y["lrot"]: return dict(mm=None, differs=[jn + " flags"])
        if x["loc"] is not None: worst = max(worst, float(np.linalg.norm(R.to_world(x["loc"]) - R.to_world(y["loc"])) * 1e3))
        if x["rot"] is not None: worst = max(worst, float(np.abs(x["rot"] - y["rot"]).max()) * 1e3)
    return dict(mm=worst, differs=[])


# ---- hand edits with the rig's own controls (as the v5.4 review's rv_clamp.py) ----------------------------------------------------------------------
def rot(ctrl, world_axis, deg):
    R = G["R"]; Mo = G["Mo"]; pb = R.pb[ctrl]
    PM = np.array(pb.matrix)[:3, :3]; PM = PM / np.linalg.norm(PM, axis=0); B = np.array(pb.matrix_basis)[:3, :3]; B = B / np.linalg.norm(B, axis=0)
    base = PM @ np.linalg.inv(B)
    a = np.linalg.inv(base) @ np.linalg.inv(Mo) @ np.asarray(world_axis, float); a = a / np.linalg.norm(a)
    if pb.rotation_mode not in ('QUATERNION', 'AXIS_ANGLE'): pass
    pb.matrix_basis = pb.matrix_basis @ Matrix.Rotation(math.radians(deg), 4, Vector(a)); R.vl.update()


def move(ctrl, world_vec):
    R = G["R"]; Mo = G["Mo"]; pb = R.pb[ctrl]; PM = np.array(pb.matrix)[:3, :3]; B = np.array(pb.matrix_basis)[:3, :3]
    base = (PM / np.linalg.norm(PM, axis=0)) @ np.linalg.inv(B / np.linalg.norm(B, axis=0))
    loc_dir = np.linalg.inv(base) @ np.linalg.inv(Mo) @ np.asarray(world_vec, float)
    pb.location = tuple(np.array(pb.location) + loc_dir * (1.0 / np.cbrt(abs(np.linalg.det(Mo))))); R.vl.update()


def reset(mode="fk"):
    C = G["C"]; R = G["R"]
    C.msg = ""; C.restore_all(C.init_snap); C.mem = None; C.pins = {}; C.dirty = True; R.clear_animation(); R.rebind()
    if G["KIND"] == "rigify" and mode: R.reset_pose(mode); R.vl.update()
    for a in list(bpy.data.actions): bpy.data.actions.remove(a)
    bpy.context.scene.frame_set(1)
    if hasattr(C, "save_pins"): C.save_pins()


def dumpj(name, obj):
    def conv(o):
        if isinstance(o, np.ndarray): return o.tolist()
        if isinstance(o, (np.floating,)): return float(o)
        if isinstance(o, (np.integer,)): return int(o)
        if isinstance(o, (np.bool_,)): return bool(o)
        return str(o)
    json.dump(obj, open(os.path.join(G["OUT"], name), "w"), indent=1, default=conv)


def r2(x, n=1):
    if isinstance(x, dict): return {k: r2(v, n) for k, v in x.items()}
    if isinstance(x, (list, tuple)): return [r2(v, n) for v in x]
    if isinstance(x, (float, np.floating)): return round(float(x), n)
    return x
