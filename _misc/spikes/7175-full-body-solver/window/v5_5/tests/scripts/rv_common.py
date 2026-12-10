"""review harness, shared part. Imported by the review tests: rv_common.init(code_dir, kind, out_dir).
Builds the Core of the window edition found in code_dir (v5_4_window\\code or v5_3_window\\code) on the open blend, headless."""
import sys, os, json, math, time
import numpy as np
import bpy

G = {}


def init(code, kind, out):
    sys.path.insert(0, code)
    import puppet as pp
    import puppet_window as PW
    os.makedirs(out, exist_ok=True)
    tmp = os.environ.get("TEMP", out)
    if kind == "plain":
        import plain5
        arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
        m = plain5.auto_map(arm, meshes); MAP = os.path.join(tmp, "plain_map.json"); json.dump(m, open(MAP, "w"), indent=1)
        J = dict(hips="mixamorig:Hips", head="mixamorig:Head", neck="mixamorig:Neck", hand_R="mixamorig:RightHand", hand_L="mixamorig:LeftHand", foot_L="mixamorig:LeftFoot", foot_R="mixamorig:RightFoot",
                 chest="mixamorig:Spine2", tip_R="mixamorig:RightHand.tip", elbow_R="mixamorig:RightForeArm", knee_L="mixamorig:LeftLeg", elbow_L="mixamorig:LeftForeArm")
    else:
        MAP = os.path.join(code, "maps", os.environ.get("PUPPET_RIG_MAP", "rigify__biped_light.json"))
        J = dict(hips="hips", head="head", neck="neck", hand_R="hand_R", hand_L="hand_L", foot_L="foot_L", foot_R="foot_R", chest="spine3", tip_R="hand_end_R", elbow_R="farm_R", knee_L="shin_L", elbow_L="farm_L")
    C = PW.CORE
    C.setup(MAP, tmp, mode="keep", solver="PUPPET"); R = C.R; S = R.S
    J = {k: v for k, v in J.items() if v in S.idx}
    if kind == "rigify": R.reset_pose("fk"); R.vl.update()
    C.init_snap = C.snap_all()
    G.update(pp=pp, PW=PW, C=C, R=R, S=S, J=J, KIND=kind, OUT=out, MAP=MAP, V54=hasattr(C, "save_pins"))
    return G


def vec(name, dist):
    R = G["R"]; return {"up": R.up, "down": -R.up, "fwd": R.fwd, "back": -R.fwd, "right": -R.lat, "left": R.lat}[name] * dist


def rigP():
    R = G["R"]; R.rebind(); return R.joint_world()[0].copy()      # puppet units


def rigP_world(): return G["R"].to_world(rigP())


def rest(d):
    n = 0
    while d.pending and n < 400: d.settle(); n += 1
    m = 0
    while not d.is_tight and not d.pending and m < 300: d.polish(); m += 1


def limit_violation_deg(pose):
    """how far the solver pose is outside the joint limits (deg, worst joint): |rv - clamp(rv)|"""
    S = G["S"]; rv = pose.rv; cl = S.clamp(rv.copy()); return float(np.degrees(np.linalg.norm(rv - cl, axis=1).max()))


def drag(jn, total, n=16, finish=True, cancel=False, autokey=False, trace=False, mid=None):
    """drag joint jn (map name) by the world vector `total` in n smooth moves; per move: the rig positions (world). Returns dict with the Drag and measurements.
    mid: (move index, callable(d)) a switch in the middle of the drag"""
    C = G["C"]; R = G["R"]; S = G["S"]; j = S.idx[jn]
    P_before = rigP_world()
    d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j])
    fk_vs_rig = float(np.linalg.norm(R.to_world(d.pose0.P) - P_before, axis=1).max() * 1e3)
    frames = [P_before]; viol = []
    for k in range(1, n + 1):
        t = k / n; t = t * t * (3 - 2 * t); d.move(p0 + total * t)
        if mid and mid[0] == k: mid[1](d)
        frames.append(rigP_world()); viol.append(limit_violation_deg(d.sess.pose))
    if not cancel: rest(d); frames.append(rigP_world()); viol.append(limit_violation_deg(d.sess.pose))
    res = None
    if cancel: d.cancel()
    elif finish: res = d.finish(autokey, bpy.context.scene.frame_current)
    C.end_drag()
    P_after = rigP_world(); frames.append(P_after)
    F = np.array(frames); steps = np.linalg.norm(np.diff(F, axis=0), axis=2) * 1e3   # (n_frames-1, N) mm per shown frame
    return dict(d=d, P_before=P_before, P_after=P_after, fk_vs_rig_at_press_mm=fk_vs_rig, first_step_mm=steps[0], steps=steps, viol_deg=viol, result=res, from_mem=d.from_mem)


def channels():
    """every pose channel of the armature + switch props (for exact undo comparison)"""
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


def dumpj(name, obj):
    def conv(o):
        if isinstance(o, np.ndarray): return o.tolist()
        if isinstance(o, (np.floating,)): return float(o)
        if isinstance(o, (np.integer,)): return int(o)
        if isinstance(o, (np.bool_,)): return bool(o)
        return str(o)
    json.dump(obj, open(os.path.join(G["OUT"], name), "w"), indent=1, default=conv)
