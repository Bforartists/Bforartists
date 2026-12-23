# #7179, joined code: the keyed keep-pose switch on a GUESSED description of a rig made elsewhere. Builds a short
# animation in memory, switches to IK between keys, keys the IK control, switches back to FK, and measures every deform
# bone per phase; saves a copy for the plain-program comparison, then undoes. It must never save over the rig file.
# Usage: <rig .blend> ... -- <code dir> <out.json> <scratch dir>
import bpy, sys, os, json, math
from mathutils import Matrix, Vector, Quaternion

code, out_path, scratch = sys.argv[sys.argv.index("--") + 1:][:3]
sys.path.insert(0, code)
import rig_guess, bfa_rig_ops as O

engine, subject = os.path.basename(bpy.data.filepath)[:-6].split("__")
BODY = {"rigify": "torso", "arp": "c_root_master.x", "cloudrig": "TORSO-Spine", "mixamo": "Ctrl_Hips"}
LAST_FRAME = 45
SAMPLES = [x / 4 for x in range(4, LAST_FRAME * 4 + 1)]


def armature():
    rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE' and not o.name.startswith(("META", "CMETA"))]
    return max(rigs, key=lambda o: len(o.data.bones))


def upd(rig):
    rig.update_tag(); bpy.context.view_layer.update()


def quiet():
    for o in bpy.data.objects:
        if o.type == 'MESH':
            for m in o.modifiers:
                m.show_viewport = False


def frame(x):
    bpy.context.scene.frame_set(int(math.floor(x)), subframe=x - math.floor(x))


def curves(rig):
    ad = rig.animation_data
    if not ad or not ad.action:
        return []
    return [f for l in ad.action.layers for s in l.strips for cb in s.channelbags
            if cb.slot_handle == ad.action_slot_handle for f in cb.fcurves]


def dump_curves(rig):
    return {(f.data_path, f.array_index): [(round(k.co.x, 4), round(k.co.y, 5), k.interpolation,
            round(k.handle_left.y, 4), round(k.handle_right.y, 4)) for k in f.keyframe_points] for f in curves(rig)}


def measure(rig):
    back = bpy.context.scene.frame_current
    out = {}
    for x in SAMPLES:
        frame(x)
        out[x] = {p.name: (p.head.copy(), p.tail.copy(), p.matrix.to_quaternion()) for p in rig.pose.bones if p.bone.use_deform}
    frame(back)
    return out


def diff(a, b, pick):
    mm = deg = 0.0
    at = worst = None
    n = 0
    for x in a:
        if not pick(x):
            continue
        n += 1
        for bone, (h, t, q) in a[x].items():
            h2, t2, q2 = b[x][bone]
            m = max((h - h2).length, (t - t2).length) * 1000
            ang = q.rotation_difference(q2).angle
            if m > mm:
                mm, at, worst = m, x, bone
            deg = max(deg, math.degrees(min(ang, 2 * math.pi - ang)))
    return {"mm": round(mm, 4), "deg": round(deg, 3), "at": at, "bone": worst, "frames": n}


def phases(a, b, F, end=None):
    r = {"before_F-1": diff(a, b, lambda x: x < F - 1), "F-1": diff(a, b, lambda x: x == F - 1),
         "F": diff(a, b, lambda x: x == F), "after_F": diff(a, b, lambda x: x > F)}
    if end is not None:
        r["from_next_key"] = diff(a, b, lambda x: x >= end)
    return r


def turn(rig, name, axis, deg):
    upd(rig)
    p = rig.pose.bones[name]
    M = p.matrix.copy()
    h = M.translation.copy()
    O.set_matrix(rig, p, Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-h) @ M)


def rot_path(p):
    return {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(p.rotation_mode, "rotation_euler")


def set_interp(rig, path, f, interp):
    for fc in curves(rig):
        if fc.data_path == path:
            for k in fc.keyframe_points:
                if abs(k.co.x - f) < 1e-4:
                    k.interpolation = interp
            fc.update()


# FK key poses: frame, (world axis, deg) of the upper bone, hinge deg of the middle one, end deg, interpolation
FK_KEYS = ((1, (0, 10), 30, 0, 'BEZIER'), (14, (1, 40), 70, 25, 'LINEAR'), (28, (2, -35), 30, -30, 'SINE'),
           (40, (0, 25), 45, 0, 'BEZIER'))
AX = (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)))


def animate(rig, limb, rest_pose):
    """four FK poses with different interpolation while the torso moves; the switch stays static at FK"""
    key = (limb["switch_bone"], limb["switch_prop"])
    pb = rig.pose.bones
    fk = [n for n in limb["fk_controls"] if n]
    j = [rig.data.bones[n].head_local for n in limb["solver_chain"]] + [rig.data.bones[limb["solver_chain"][-1]].tail_local]
    hinge_rest = (j[1] - j[0]).cross(j[2] - j[1]).normalized()
    mirror = -1 if limb["side"] == "right" else 1
    pb[key[0]][key[1]] = type(pb[key[0]][key[1]])(limb["fk_value"]); upd(rig)
    for f, (a, deg), hinge, end, interp in FK_KEYS:
        for n in fk:
            pb[n].matrix_basis = Matrix()
        turn(rig, fk[0], AX[a], deg * (mirror if a else 1))
        h = (pb[fk[0]].matrix.to_3x3() @ (rig.data.bones[fk[0]].matrix_local.to_3x3().inverted() @ hinge_rest)).normalized()
        turn(rig, fk[1], h, hinge)
        if end and len(fk) > 2:
            turn(rig, fk[2], hinge_rest, end)
        for n in fk:
            p = pb[n]
            p.location, p.scale = (0, 0, 0), (1, 1, 1)
            p.keyframe_insert(rot_path(p), frame=f, group=n)
            set_interp(rig, p.path_from_id() + "." + rot_path(p), f, interp)
    body = pb.get(BODY[engine])
    if body:
        for f, ax, ay in ((1, 0.0, 0.0), (14, 0.25, 0.1), (28, -0.15, 0.3), (40, 0.15, -0.2)):
            q = Quaternion((1, 0, 0), ax) @ Quaternion((0, 0, 1), ay)
            if body.rotation_mode == 'QUATERNION':
                body.rotation_quaternion = q
            elif body.rotation_mode == 'AXIS_ANGLE':
                axis, ang = q.to_axis_angle(); body.rotation_axis_angle = (ang, *axis)
            else:
                body.rotation_euler = q.to_euler(body.rotation_mode)
            body.keyframe_insert(rot_path(body), frame=f, group=body.name)
    frame(1)


def ik_key(rig, name, f, loc, ang):
    """the animator goes on in IK: moves and turns the IK control on a later frame and keys it"""
    frame(f)
    p = rig.pose.bones[name]
    p.location = [a + b for a, b in zip(p.location, loc)]
    q = Quaternion(Vector((1, 1, 0)).normalized(), ang)
    if p.rotation_mode == 'QUATERNION':
        p.rotation_quaternion = p.rotation_quaternion @ q
    elif p.rotation_mode == 'XYZ' or p.rotation_mode != 'AXIS_ANGLE':
        e = p.rotation_euler.copy(); e.rotate(q.to_euler()); p.rotation_euler = e
    p.keyframe_insert("location", frame=f, group=name)
    p.keyframe_insert(rot_path(p), frame=f, group=name)


def switched(rig, F, end, mode):
    frame(F)
    a = measure(rig)
    O.LAST.clear()
    try:
        res = bpy.ops.bfa_rig.switch_ikfk('EXEC_DEFAULT', True, mode=mode)
    except RuntimeError as e:
        return {"result": "ERROR", "message": str(e).strip()}, a, a
    b = measure(rig)
    info = dict(O.LAST)
    return {"result": list(res)[0], "info": info, "phases": phases(a, b, F, info.get("end", end))}, a, b


def prepare(limb_name, save_guess=None):
    """open the file fresh, guess, confirm every offered limb, animate the chosen one"""
    bpy.ops.wm.open_mainfile(filepath=FILE, use_scripts=False)
    rig = armature()
    bpy.context.view_layer.objects.active = rig
    rig.hide_set(False); rig.select_set(True)
    quiet()
    bpy.ops.object.mode_set(mode='POSE')
    g = rig_guess.guess(rig)
    limb = next((l for l in g["limbs"] if l["status"] == "guessed" and (l["side"], l["kind"]) == limb_name), None)
    if limb is None:
        return rig, g, None
    rig_guess.write_description(rig, g)
    animate(rig, limb, None)
    rig.data.bones.active = rig.data.bones[limb["ik_control"]]
    bpy.context.scene.tool_settings.use_keyframe_insert_auto = True
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, LAST_FRAME
    return rig, g, limb


FILE = bpy.data.filepath
O.register()
R = {"rig": os.path.basename(FILE), "version": bpy.app.version_string, "limbs": {}}
for limb_name in (("right", "arm"), ("left", "leg"), ("right", "leg")):
    label = " ".join(limb_name)
    rig, g, limb = prepare(limb_name)
    if limb is None:
        R["limbs"][label] = {"skipped": [l["message"] for l in g["limbs"] if (l["side"], l["kind"]) == limb_name]}
        continue
    part = next(c for c in rig.data.collections_all if c.get("bfa_rig_switch_bone") is not None and c.name.endswith(" %d" % g["limbs"].index(limb)))
    rec = {"message": limb["message"], "self_check_pct": limb.get("self_check_pct"), "ik_value": limb["ik_value"],
           "has_new_ik_field": "bfa_rig_switch_ik" in part, "has_reset": "bfa_rig_switch_reset" in part}
    frame(1)
    original, start_curves = measure(rig), dump_curves(rig)
    values = lambda: (dump_curves(rig), float(rig.pose.bones[limb["switch_bone"]][limb["switch_prop"]]))
    bpy.ops.ed.undo_push(message="before")
    s0 = values()
    rec["1_to_IK_at_20"], _, after = switched(rig, 20, None, 'IK')
    if rec["1_to_IK_at_20"]["result"] == "FINISHED":
        for f, loc, ang in ((26, (0.03, -0.04, 0.05), 0.25), (32, (-0.02, 0.02, 0.03), -0.2)):
            ik_key(rig, limb["ik_control"], f, loc, ang)
        with_ik = measure(rig)
        rec["2_IK_keys_vs_original_upto_F-1"] = diff(original, with_ik, lambda x: x <= 19)
        rec["3_to_FK_at_32"], _, end = switched(rig, 32, None, 'FK')
        rec["4_end_vs_original_upto_F-1"] = diff(original, end, lambda x: x <= 19)
        rec["4_end_vs_original_from_40"] = diff(original, end, lambda x: x >= 40)
        rec["keys"] = sum(len(f.keyframe_points) for f in curves(rig))
        # save a copy and remember what this session shows, for the plain program
        blend = os.path.join(scratch, "%s_%s.blend" % (engine, label.replace(" ", "_")))
        bpy.ops.wm.save_as_mainfile(filepath=blend, copy=True, compress=True)
        json.dump({"rig": rig.name, "frames": {str(x): {n: [list(v[0]), list(v[1]), list(v[2])] for n, v in d.items()} for x, d in end.items()}},
                  open(blend + ".session.json", "w"))
    # undo: one switch on a fresh animation, one step back
    rig, g, limb = prepare(limb_name)
    frame(20)
    m0 = measure(rig)
    bpy.ops.ed.undo_push(message="before")
    s0 = values()
    res = bpy.ops.bfa_rig.switch_ikfk('EXEC_DEFAULT', True, mode='IK')
    s1 = values()
    bpy.ops.ed.undo()
    rig = armature()
    s2 = values()
    rec["undo"] = {"changed": s0 != s1, "curves_and_switch_back": s0 == s2, "deform": diff(m0, measure(rig), lambda x: True)}
    # half blend: must refuse and change nothing, or keep the pose
    rig, g, limb = prepare(limb_name)
    rig.pose.bones[limb["switch_bone"]][limb["switch_prop"]] = 0.5
    upd(rig); frame(20)
    s0 = values()
    res = bpy.ops.bfa_rig.switch_ikfk('EXEC_DEFAULT', True, mode='IK')
    rec["half_blend_to_IK"] = {"result": list(res)[0], "op": O.LAST.get("op"), "mm": O.LAST.get("residual_mm"), "nothing_changed": values() == s0,
                               "switch_type": type(rig.pose.bones[limb["switch_bone"]][limb["switch_prop"]]).__name__}
    R["limbs"][label] = rec
    p = rec["1_to_IK_at_20"]
    print("COMBO", engine, label, p["result"], {k: v["mm"] for k, v in p.get("phases", {}).items()},
          "| back", {k: v["mm"] for k, v in rec.get("3_to_FK_at_32", {}).get("phases", {}).items()},
          "| end<F", rec.get("4_end_vs_original_upto_F-1", {}).get("mm"), "from40", rec.get("4_end_vs_original_from_40", {}).get("mm"),
          "| undo", rec["undo"]["curves_and_switch_back"], rec["undo"]["deform"]["mm"], "| half", rec["half_blend_to_IK"]["op"], rec["half_blend_to_IK"]["nothing_changed"])
json.dump(R, open(out_path, "w"), indent=1, default=str)
