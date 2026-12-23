# #7179, joined code: the three decisions taken while joining the two rounds. (1) a snap pressed in its own mode does
# nothing, (2) the IK value has its own field and the old form is still read, (3) a guess leaves an animated rig and its
# keys as they were, with Auto Key on or off. It must never save. Usage: <rig .blend> -- <code dir> <out.json>
import bpy, sys, os, json, math
from mathutils import Matrix, Vector

code, out_path = sys.argv[sys.argv.index("--") + 1:][:2]
sys.path.insert(0, code)
import rig_guess, bfa_rig_ops as O

scene = bpy.context.scene
R = {"rig": os.path.basename(bpy.data.filepath)}


def upd(rig):
    rig.update_tag(); bpy.context.view_layer.update()


def raw(rig):
    out = {}
    for p in rig.pose.bones:
        for c in ("location", "scale", "rotation_quaternion", "rotation_euler", "rotation_axis_angle"):
            out[p.name, c] = tuple(round(v, 6) for v in getattr(p, c))
        for k in p.keys():
            if isinstance(p[k], (int, float, str)):
                out[p.name, "[%s]" % k] = p[k]
        for c in p.constraints:
            out[p.name, "mute " + c.name] = c.mute
    return out


def curves(rig):
    ad = rig.animation_data
    if not ad or not ad.action:
        return []
    return [f for l in ad.action.layers for s in l.strips for cb in s.channelbags for f in cb.fcurves]


def dump(rig):
    return {(f.data_path, f.array_index): [(k.co.x, k.co.y, k.interpolation) for k in f.keyframe_points] for f in curves(rig)}


def file_state(rig):
    """everything a guess could leave behind"""
    meta = lambda o: sorted((k, str(o[k])) for k in o.keys())
    return {"curves": dump(rig), "channels": raw(rig), "data_props": meta(rig.data), "object_props": meta(rig),
            "bone_props": [meta(b) for b in rig.data.bones], "collections": [(c.name, meta(c), c.is_visible) for c in rig.data.collections_all],
            "active_collection": rig.data.collections.active_index, "actions": len(bpy.data.actions), "objects": len(bpy.data.objects),
            "modifiers": [(o.name, m.name, m.show_viewport) for o in bpy.data.objects if o.type == 'MESH' for m in o.modifiers],
            "autokey": scene.tool_settings.use_keyframe_insert_auto, "pose_position": rig.data.pose_position, "frame": scene.frame_current}


def shown(rig):
    bpy.context.view_layer.update()
    return {p.name: (p.head.copy(), p.tail.copy()) for p in rig.pose.bones if p.bone.use_deform}


def moved(a, b):
    return round(max(max((a[n][0] - b[n][0]).length, (a[n][1] - b[n][1]).length) for n in a) * 1000, 4)


def differing(a, b):
    return [k for k in a if a[k] != b[k]]


rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE' and not o.name.startswith(("META", "CMETA"))]
rig = max(rigs, key=lambda o: len(o.data.bones))
kit = "bfa_rig_version" in rig.data
bpy.context.view_layer.objects.active = rig
rig.hide_set(False); rig.select_set(True)
bpy.ops.object.mode_set(mode='POSE')
pb = rig.pose.bones
O.register()

if not kit:
    # (3) a guess on an animated rig: every control of the first offered limb, its switch and two IK keys are keyed
    g = rig_guess.guess(rig)
    limbs = [l for l in g["limbs"] if l["status"] == "guessed"]
    limb = next(l for l in limbs if l["kind"] == "arm")
    for n in [c for c in limb["fk_controls"] if c] + [limb["ik_control"]]:
        p = pb[n]
        rot = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(p.rotation_mode, "rotation_euler")
        for f, v in ((1, 0.0), (30, 0.3)):
            if rot == "rotation_euler":
                p.rotation_euler = (v, 0, v / 2)
            elif rot == "rotation_quaternion":
                p.rotation_quaternion = (math.cos(v / 2), math.sin(v / 2), 0, 0)
            p.keyframe_insert(rot, frame=f)
            if n == limb["ik_control"]:
                p.location = (v / 5, 0, 0); p.keyframe_insert("location", frame=f)
    for f, v in ((1, limb["fk_value"]), (30, limb["ik_value"])):
        pb[limb["switch_bone"]][limb["switch_prop"]] = type(pb[limb["switch_bone"]][limb["switch_prop"]])(v)
        rig.keyframe_insert('pose.bones["%s"]["%s"]' % (limb["switch_bone"], limb["switch_prop"]), frame=f)
    summary = lambda gg: sorted((l["side"], l["kind"], l["status"], l.get("ik_control"), str(l.get("fk_controls")), l.get("pole_control")) for l in gg["limbs"])
    for auto in (True, False):
        for at in (1, 17, 30):
            scene.frame_set(at)
            scene.tool_settings.use_keyframe_insert_auto = auto
            before, seen = file_state(rig), shown(rig)
            g2 = rig_guess.guess(rig)
            after, seen2 = file_state(rig), shown(rig)
            R["guess_autokey_%s_frame_%d" % (auto, at)] = {
                "differs_in": differing(before, after), "shown_moved_mm": moved(seen, seen2), "offered": sum(l["status"] == "guessed" for l in g2["limbs"]),
                "same_as_unanimated_guess": summary(g) == summary(g2),
                "messages": [l["message"] for l in g2["limbs"] if l["status"] != "guessed" and not l["kind"].startswith("small")]}
    rig.animation_data.action = None
    for p in pb:
        p.matrix_basis = Matrix()
    upd(rig)
    rig_guess.write_description(rig, g)
    part = next(c for c in rig.data.collections_all if c.name.endswith(" %d" % g["limbs"].index(limb)))
    R["new_field"] = {"ik": part.get("bfa_rig_switch_ik"), "fk": part.get("bfa_rig_switch_fk"), "has_reset": "bfa_rig_switch_reset" in part}

d = O.Desc(rig)
part = next(c for c in d.part_by_id.values() if "bfa_rig_switch_bone" in c and (kit or c.name.startswith("Rig right arm")))
sw, path, fk_val, ik_val = O.switch_info(d, part)
ik = next(b.name for b in d.controls(part) if b.get("bfa_rig_mode") == "ik" and b.get("bfa_rig_role", "joint") == "joint")
fk = [b.name for b in d.controls(part) if b.get("bfa_rig_mode") == "fk"]
rig.data.bones.active = rig.data.bones[ik]

# (1) snaps in their own mode, in the other mode, and out of a half blend
for auto in (True, False):
    for value, label in ((fk_val, "FK"), (ik_val, "IK"), (0.5, "half")):
        for op in ("snap_ik_to_fk", "snap_fk_to_ik"):
            if rig.animation_data:
                rig.animation_data.action = None
            for p in pb:
                p.matrix_basis = Matrix()
            O.write_path(sw, path, type(O.read_path(sw, path))(value)); upd(rig)
            pb[ik].location.x += 0.08; pb[ik].location.z += 0.05
            p = pb[fk[1]]
            if p.rotation_mode == 'QUATERNION':
                p.rotation_quaternion = (math.cos(0.3), 0, 0, math.sin(0.3))
            else:
                p.rotation_euler.z += 0.6
            upd(rig)
            scene.tool_settings.use_keyframe_insert_auto = auto
            before, seen = raw(rig), shown(rig)
            O.LAST.clear()
            getattr(bpy.ops.bfa_rig, op)('EXEC_DEFAULT', True)
            after = shown(rig)
            row = {"op": O.LAST.get("op"), "shown_moved_mm": moved(seen, after), "channels_changed": len(differing(before, raw(rig))),
                   "curves": len(curves(rig))}
            target = fk_val if op == "snap_ik_to_fk" else ik_val
            O.write_path(sw, path, type(O.read_path(sw, path))(target)); upd(rig)
            row["target_mode_vs_shown_before_mm"] = moved(seen, shown(rig))
            R["%s with switch %s, autokey %s" % (op, label, auto)] = row

# (2) the kit arm: the old form, the new field, and a reset value that means FK
if kit:
    keep = {k: part[k] for k in ("bfa_rig_switch_reset",) if k in part}
    R["old_form"] = {"fields": {k: part[k] for k in ("bfa_rig_switch_fk", "bfa_rig_switch_reset") if k in part},
                     "read_as_fk_ik": O.switch_info(d, part)[2:]}
    part["bfa_rig_switch_ik"], part["bfa_rig_switch_reset"] = 1.0, 0.0
    R["new_field_with_reset_at_FK"] = {"read_as_fk_ik": O.switch_info(d, part)[2:]}
    del part["bfa_rig_switch_ik"]
    R["old_form_with_reset_at_FK"] = {"read_as_fk_ik": O.switch_info(d, part)[2:]}
    part["bfa_rig_switch_reset"] = keep["bfa_rig_switch_reset"]

json.dump(R, open(out_path, "w"), indent=1, default=str)
for k, v in R.items():
    print("DEC", k, v)
