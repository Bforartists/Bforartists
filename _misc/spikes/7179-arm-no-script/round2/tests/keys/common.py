# Shared helpers of the #7179 keyed-switch tests. Reads the built arm file, never saves over it.
# What is measured: world head, tail and rotation of every deform bone, and every F-curve's value at fixed sample frames.
import bpy, sys, os, json, math, importlib.util
from mathutils import Vector, Euler, Quaternion, Matrix

K = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLEND = os.path.join(K, "blend", "arm_noscript.blend")
LAST_FRAME = 45
L = "pose.bones[\"%s\"]"
FK = ["fk_upper_arm.L", "fk_forearm.L", "fk_hand.L"]
ops = None


def load_ops(name="bfa_rig_ops"):
    global ops
    spec = importlib.util.spec_from_file_location(name, os.path.join(K, "code", name + ".py"))
    ops = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ops)
    ops.register()
    return ops


def rig():
    return bpy.data.objects["Arm"]


def pb(n):
    return rig().pose.bones[n]


def fresh(autokey=True):
    """open the test file again, pose mode, hand control active"""
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    r = rig()
    bpy.context.view_layer.objects.active = r
    r.select_set(True)
    bpy.ops.object.mode_set(mode='POSE')
    r.data.bones.active = r.data.bones["ik_hand.L"]
    bpy.context.scene.tool_settings.use_keyframe_insert_auto = autokey
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, LAST_FRAME


def frame(x):
    bpy.context.scene.frame_set(int(math.floor(x)), subframe=x - math.floor(x))


def key(bone, attr, value, f, interp='BEZIER'):
    """a user's key: set the value and insert it"""
    r = rig()
    p = r.pose.bones[bone]
    if attr.startswith('["'):
        p[attr[2:-2]] = value
        p.keyframe_insert(attr, frame=f, group=bone)
    else:
        setattr(p, attr, value)
        p.keyframe_insert(attr, frame=f, group=bone)
    path = p.path_from_id() + ("" if attr.startswith('[') else ".") + attr
    for fc in curves():
        if fc.data_path == path:
            for k in fc.keyframe_points:
                if abs(k.co.x - f) < 1e-4:
                    k.interpolation = interp
            fc.update()


def curves(action=None):
    r = rig()
    ad = r.animation_data
    if not ad or not ad.action:
        return []
    out = []
    for layer in ad.action.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                if cb.slot_handle == ad.action_slot_handle:
                    out += list(cb.fcurves)
    return out


def dump_curves():
    """every key of every curve of every slot, exact"""
    out = {}
    for a in bpy.data.actions:
        for layer in a.layers:
            for strip in layer.strips:
                for cb in strip.channelbags:
                    for fc in cb.fcurves:
                        out["%s|%d|%s|%d" % (a.name, cb.slot_handle, fc.data_path, fc.array_index)] = [
                            [round(k.co.x, 5), round(k.co.y, 6), k.interpolation, k.type, k.handle_left_type, k.handle_right_type,
                             round(k.handle_left.x, 4), round(k.handle_left.y, 5), round(k.handle_right.x, 4), round(k.handle_right.y, 5)]
                            for k in fc.keyframe_points]
    return out


SAMPLES = [x / 4 for x in range(0, LAST_FRAME * 4 + 1)]


def sample_curves():
    return {(fc.data_path, fc.array_index): [fc.evaluate(x) for x in SAMPLES] for fc in curves()}


def measure(samples=SAMPLES):
    """world head, tail, rotation of the deform bones at every sample frame"""
    back = bpy.context.scene.frame_current
    out = {}
    for x in samples:
        frame(x)
        r = rig()
        d = {}
        for p in r.pose.bones:
            if p.bone.use_deform:
                M = r.matrix_world @ p.matrix
                d[p.name] = (r.matrix_world @ p.head, r.matrix_world @ p.tail, M.to_quaternion())
        out[x] = d
    frame(back)
    return out


def diff(a, b, pick):
    """largest change (mm, deg, frame) over the sample frames that `pick` accepts"""
    mm = deg = 0.0
    at = None
    n = 0
    for x in a:
        if not pick(x):
            continue
        n += 1
        for bone in a[x]:
            h, t, q = a[x][bone]
            h2, t2, q2 = b[x][bone]
            m = max((h - h2).length, (t - t2).length) * 1000
            ang = q.rotation_difference(q2).angle
            g = math.degrees(min(ang, 2 * math.pi - ang))
            if m > mm:
                mm, at = m, x
            deg = max(deg, g)
    return {"mm": round(mm, 4), "deg": round(deg, 4), "at": at, "frames_compared": n}


def report_frames(a, b, F, end=None):
    r = {"before_F-1": diff(a, b, lambda x: x < F - 1), "F-1": diff(a, b, lambda x: x == F - 1),
         "F": diff(a, b, lambda x: x == F), "after_F": diff(a, b, lambda x: x > F), "whole": diff(a, b, lambda x: True)}
    if end is not None:
        r["from_next_key"] = diff(a, b, lambda x: x >= end)
    return r


def curve_drift(a, b, F, end=None):
    """curve values that may not change: everything up to F-1 and from `end` on (curves that did not exist are skipped)"""
    worst = 0.0
    for k, va in a.items():
        vb = b[k]
        for x, p, q in zip(SAMPLES, va, vb):
            if x <= F - 1 or (end is not None and x >= end):
                worst = max(worst, abs(p - q))
    return worst


def call(name, F=None, **kw):
    """run an operator as a click would (one undo step); returns (result, LAST or error text)"""
    if F is not None:
        frame(F)
    ops.LAST.clear()
    try:
        res = getattr(bpy.ops.bfa_rig, name)('EXEC_DEFAULT', True, **kw)
    except RuntimeError as e:
        return "ERROR", str(e).strip()
    return list(res)[0], dict(ops.LAST)


def switched(name, F, end=None, **kw):
    """call + the before/after measurement of one operator run"""
    frame(F)
    a, ca = measure(), sample_curves()
    res, info = call(name, **kw)
    b, cb = measure(), sample_curves()
    out = {"result": res, "info": info}
    if not isinstance(info, str):
        end = info.get("end", end)
    out["frames"] = report_frames(a, b, F, end)
    # a curve that did not exist before is compared against the static value it replaced, through the bone measurement only
    out["curve_drift_protected"] = round(curve_drift(ca, {k: cb[k] for k in ca}, F, end), 7)
    return out, a, b


def fk_animation(extra_interp=('BEZIER', 'LINEAR', 'BEZIER', 'BEZIER')):
    """4 FK poses over 40 frames with different interpolation, torso moving, switch static at FK"""
    poses = {1: ((0.1, 0.0, 0.2), (0.3, 0, 0), (0.0, 0.0, 0.0)), 14: ((0.9, 0.2, -0.3), (1.1, 0, 0), (0.3, 0.2, 0.4)),
             28: ((-0.4, -0.1, 0.6), (0.6, 0, 0), (-0.5, 0.0, 0.1)), 40: ((0.3, 0.3, 0.0), (1.5, 0, 0), (0.2, -0.4, -0.3))}
    for (f, p), interp in zip(sorted(poses.items()), extra_interp):
        for bone, rot in zip(FK, p):
            key(bone, "rotation_euler", rot, f, interp)
    for f, a, b_ in ((1, 0.0, 0.0), (14, 0.3, 0.1), (28, -0.15, 0.35), (40, 0.2, -0.2)):
        key("spine_3", "rotation_euler", (a, 0.0, b_), f)
        key("spine_1", "rotation_euler", (0.0, b_, a / 2), f)
    pb("ik_hand.L")["ik"] = 0.0
    rig().update_tag()
    frame(1)


def ik_key(f, loc, rot, interp='BEZIER'):
    """the animator poses the IK hand on a later frame and keys it (relative to the pose it has on that frame)"""
    frame(f)
    p = pb("ik_hand.L")
    l = [a + b_ for a, b_ in zip(p.location, loc)]
    e = [a + b_ for a, b_ in zip(p.rotation_euler, rot)]
    key("ik_hand.L", "location", l, f, interp)
    key("ik_hand.L", "rotation_euler", e, f, interp)


def save_json(name, data):
    with open(os.path.join(K, "results", name + ".json"), "w") as f:
        json.dump(data, f, indent=1, default=str)
    print("SAVED", name)
