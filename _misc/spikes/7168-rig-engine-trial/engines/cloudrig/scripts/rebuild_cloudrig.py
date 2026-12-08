"""Rebuild protocol for CloudRig: press the add-on's own Generate operator (pose.cloudrig_generate).

  bforartists -b -t 1 --factory-startup <cloudrig file> --python rebuild_cloudrig.py -- <config.json> <out.json> <work dir>

Steps follow REVIEW.md section 4 item 7.  Add-on is enabled from the private user resources only.
"""
import bpy, sys, os, json, time, statistics, importlib.util, addon_utils, math
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
cfg = json.load(open(argv[0])); OUT = argv[1]; WORK = argv[2]
spec = importlib.util.spec_from_file_location("hm", "<work>/method/harness_v2.py")
H = importlib.util.module_from_spec(spec); spec.loader.exec_module(H)
addon_utils.enable("bl_ext.user_default.cloudrig", default_set=True, persistent=False)

meta = bpy.data.objects[cfg["rebuild"]["metarig"]]
RIGNAME = cfg["armature"]
var = cfg["variants"][0]
res = {"id": cfg["id"], "log": []}
# non-default switch values (the file defaults are IK on, pole follow 0, stretch 0, hinge 0, parents 0), so a reset to defaults is visible
_pbp = meta.cloudrig.generator.target_rig.pose.bones["Properties"]
EXTRA = []
for _k in sorted(_pbp.keys()):
    if _k.startswith("ik_pole_follow_") or _k.startswith("fk_hinge_"):
        EXTRA.append({"path": 'pose.bones["Properties"]["%s"]' % _k, "value": 1.0})
    elif _k.startswith("ik_stretch_"):
        EXTRA.append({"path": 'pose.bones["Properties"]["%s"]' % _k, "value": 0.5})
    elif _k.startswith("ik_parents_"):
        EXTRA.append({"path": 'pose.bones["Properties"]["%s"]' % _k, "value": 1})
var = dict(var)
var["set"] = list(var.get("set", [])) + EXTRA
res["switch_properties_set_non_default"] = [(e["path"], e["value"]) for e in EXTRA]
FR = (1, 11, 21)
sc = bpy.context.scene


def rig():
    return bpy.data.objects[RIGNAME]


def log(*a):
    res["log"].append(" ".join(str(x) for x in a))


def press():
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    meta.hide_viewport = False
    meta.hide_set(False)
    vl.objects.active = meta
    meta.select_set(True)
    t = time.perf_counter()
    r = bpy.ops.pose.cloudrig_generate()
    return r, (time.perf_counter() - t) * 1000.0


def bound_meshes(R):
    out = []
    for o in bpy.data.objects:
        if o.type == 'MESH':
            for m in o.modifiers:
                if m.type == 'ARMATURE' and m.object is not None and m.object.name == R.name:
                    out.append(o)
    return out


def snapshot(R):
    dn = H.deform_names(R)
    out = {}
    for f in FR:
        sc.frame_set(f)
        out[f] = H.deform_matrices(R, dn)
    return out


def cmp(a, b):
    w = [0.0, 0.0]
    for f in FR:
        c = H.compare_matrices(a[f], b[f])
        w[0] = max(w[0], c["max_translation_mm"]); w[1] = max(w[1], c["max_rotation_deg"])
    return [round(w[0], 4), round(w[1], 4)]


def mesh_eval(R, frame):
    sc.frame_set(frame)
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for o in bound_meshes(R):
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        out[o.name] = [tuple(v.co) for v in me.vertices]
        ev.to_mesh_clear()
    return out


def mesh_cmp(a, b):
    m = 0.0
    for k in a:
        if k not in b or len(a[k]) != len(b[k]):
            return None
        for p, q in zip(a[k], b[k]):
            m = max(m, (Vector(p) - Vector(q)).length)
    return round(m * 1000.0, 4)


def weights(R):
    out = {}
    for o in bound_meshes(R):
        names = {g.index: g.name for g in o.vertex_groups}
        out[o.name] = [sorted((names[g.group], round(g.weight, 5)) for g in v.groups) for v in o.data.vertices]
    return out


def counts(R):
    d = 0
    if R.animation_data:
        d += len(R.animation_data.drivers)
    if R.data.animation_data:
        d += len(R.data.animation_data.drivers)
    return {"bones": len(R.data.bones), "deform": sum(b.use_deform for b in R.data.bones),
            "constraints": sum(len(pb.constraints) for pb in R.pose.bones), "drivers": d,
            "bone_names": sorted(b.name for b in R.data.bones)}


def action_state(R):
    ad = R.animation_data
    a = ad.action if ad else None
    return {"animation_data": bool(ad), "action_assigned": bool(a), "action": a.name if a else None,
            "action_users": a.users if a else None, "fake_user": a.use_fake_user if a else None}


def prop_values(R):
    out = {}
    for s in var.get("set", []):
        try:
            out[s["path"]] = R.path_resolve(s["path"])
        except Exception as e:
            out[s["path"]] = "ERR " + str(e)[:60]
    return out


SAVED = {}


def saved_copy_actions(tag):
    fp = os.path.join(WORK, "rebuild_cr_%s_%s.blend" % (cfg["id"], tag))
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True, compress=True)
    with bpy.data.libraries.load(fp) as (df, dt):
        SAVED[tag] = list(df.actions)
    return fp


res["target_rig_property"] = meta.cloudrig.generator.target_rig.name if meta.cloudrig.generator.target_rig else None
R0 = rig()
c0 = counts(R0)
base_rest = None
sc.frame_set(1)
base_rest = H.deform_matrices(R0, H.deform_names(R0))
res["file_counts"] = {k: v for k, v in c0.items() if k != "bone_names"}
res["old_object_pointer"] = R0.as_pointer()

# (g) time 3 presses on the unchanged metarig
ts = []
for i in range(3):
    r, ms = press()
    ts.append(round(ms, 1))
res["operator_ms"] = ts
res["operator_result"] = str(r)
R1 = rig()
c1 = counts(R1)
res["after_first_press"] = {"same_object_pointer_as_file": R1.as_pointer() == res["old_object_pointer"],
                            "counts_equal_file": {k: c1[k] == c0[k] for k in c0},
                            "counts": {k: v for k, v in c1.items() if k != "bone_names"},
                            "rest_vs_file_mm_deg": [round(x, 4) for x in (lambda c: (c["max_translation_mm"], c["max_rotation_deg"]))(
                                H.compare_matrices(base_rest, H.deform_matrices(R1, H.deform_names(R1))))]}
sc.frame_set(1)
w_ref = weights(R1)
for m in bound_meshes(R1):
    res.setdefault("bound_meshes_after_press", []).append(m.name)
res["mesh_parent_after_press"] = {m.name: (m.parent.name if m.parent else None) for m in bound_meshes(R1)}

for mode in ("keyed_props", "static_props"):
    R = rig()
    H.reset_pose(R)
    if R.animation_data and R.animation_data.action:
        R.animation_data.action = None
    for s in var.get("set", []):
        H.set_by_path(R, s["path"], s["value"])
    for fr, fac in ((1, 0.0), (21, 1.0)):
        for sp in var["controls"]:
            H.apply_control(R, sp, fac)
            H.key_control(R, sp, fr)
        if mode == "keyed_props":
            for s in var.get("set", []):
                R.keyframe_insert(data_path=s["path"], frame=fr)
    act = R.animation_data.action
    out = {"action": act.name, "fake_user_before": act.use_fake_user, "users_before": act.users,
           "fcurves_before": len(act.layers[0].strips[0].channelbags[0].fcurves)}
    res[mode] = out
    before = snapshot(R)
    mesh_before = mesh_eval(R, 21)
    props_before = prop_values(R)
    ptr = R.as_pointer()
    rr, ms = press()
    R2 = rig()
    out.update({"operator_ms": round(ms, 1), "same_object_pointer": R2.as_pointer() == ptr, "operator_result": str(rr)})
    out["state_right_after"] = action_state(R2)
    out["props_before"] = props_before
    out["props_after"] = prop_values(R2)
    fp = saved_copy_actions(mode)
    out["saved_copy_kb"] = round(os.path.getsize(fp) / 1024, 1)
    out["actions_in_saved_copy"] = SAVED[mode]
    # does the animation survive in the file?
    out["action_users_after_press"] = act.users if act.name in bpy.data.actions else "gone"
    # measure the state right after the press WITHOUT touching anything (action assigned by the add-on?)
    after_direct = snapshot(R2)
    out["after_press_as_is_vs_before_mm_deg"] = cmp(before, after_direct)
    out["mesh_after_press_as_is_vs_before_mm_frame21"] = mesh_cmp(mesh_before, mesh_eval(R2, 21))
    # fcurves resolve?
    if R2.animation_data and R2.animation_data.action:
        a2 = R2.animation_data.action
        bad = 0; tot = 0
        for fc in a2.layers[0].strips[0].channelbags[0].fcurves:
            tot += 1
            try:
                R2.path_resolve(fc.data_path)
            except Exception:
                bad += 1
        out["fcurves_total_unresolved"] = [tot, bad]
    # re-assign (if not assigned) and compare
    if not (R2.animation_data and R2.animation_data.action):
        if R2.animation_data is None:
            R2.animation_data_create()
        R2.animation_data.action = act
        out["reassigned_by_test"] = True
    else:
        out["reassigned_by_test"] = False
    out["after_reassign_mm_deg"] = cmp(before, snapshot(R2))
    out["mesh_after_reassign_vs_before_mm_frame21"] = mesh_cmp(mesh_before, mesh_eval(R2, 21))
    out["weights_unchanged"] = weights(R2) == w_ref
    out["bone_names_unchanged"] = counts(R2)["bone_names"] == c0["bone_names"]
    # restore
    R2.animation_data.action = None
    act.use_fake_user = False
    H.reset_pose(R2)

# (h) lengthen one metarig bone by 10 percent, repeat
R = rig()
for s in var.get("set", []):
    H.set_by_path(R, s["path"], s["value"])
H.reset_pose(R)
if R.animation_data and R.animation_data.action:
    R.animation_data.action = None
for fr, fac in ((1, 0.0), (21, 1.0)):
    for sp in var["controls"]:
        H.apply_control(R, sp, fac)
        H.key_control(R, sp, fr)
    for s in var.get("set", []):
        R.keyframe_insert(data_path=s["path"], frame=fr)
act = R.animation_data.action
before = snapshot(R)
mesh_before = mesh_eval(R, 21)
joints_before = {b.name: Vector(b.head_local) for b in R.data.bones if b.use_deform}
for o in bpy.context.view_layer.objects:
    o.select_set(False)
bpy.context.view_layer.objects.active = meta
meta.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
eb = meta.data.edit_bones
bn = cfg["rebuild"]["lengthen_bone"]
b = eb[bn]
old_len = b.length
delta = (b.tail - b.head) * (cfg["rebuild"]["factor"] - 1.0)
subtree = []


def collect(x):
    for c in x.children:
        subtree.append(c.name)
        collect(c)


# move the whole sub-tree below the bone by the tail shift (the limb gets longer, the rest follows)
collect(b)
orig = {n: (eb[n].head.copy(), eb[n].tail.copy()) for n in subtree}
b.tail = b.tail + delta
for n in subtree:
    e = eb[n]
    e.head = orig[n][0] + delta
    e.tail = orig[n][1] + delta
bpy.ops.object.mode_set(mode='OBJECT')
res["lengthen"] = {"bone": bn, "length_before_m": round(old_len, 4), "length_after_m": round(meta.data.bones[bn].length, 4),
                   "bones_moved_with_it": len(subtree)}
ptr = R.as_pointer()
rr, ms = press()
R2 = rig()
h = {"operator_ms": round(ms, 1), "operator_result": str(rr), "same_object_pointer": R2.as_pointer() == ptr}
h["state_right_after"] = action_state(R2)
h["props_after"] = prop_values(R2)
cc = counts(R2)
h["bone_names_unchanged"] = cc["bone_names"] == c0["bone_names"]
h["counts"] = {k: v for k, v in cc.items() if k != "bone_names"}
fp = saved_copy_actions("lengthen")
if not (R2.animation_data and R2.animation_data.action):
    if R2.animation_data is None:
        R2.animation_data_create()
    R2.animation_data.action = act
h["actions_in_saved_copy"] = SAVED["lengthen"]
h["after_reassign_vs_before_edit_mm_deg"] = cmp(before, snapshot(R2))
h["mesh_posed_vs_before_edit_mm_frame21"] = mesh_cmp(mesh_before, mesh_eval(R2, 21))
j = {}
for n, p in joints_before.items():
    if n in R2.data.bones:
        j[n] = (Vector(R2.data.bones[n].head_local) - p).length * 1000.0
h["deform_joint_moved_mm_max"] = round(max(j.values()), 2) if j else None
h["deform_joints_over_1mm"] = sum(1 for v in j.values() if v > 1.0)
h["weights_unchanged"] = weights(R2) == w_ref
h["controls_values_at_21_vs_keyed"] = "see after_reassign"
res["lengthen_result"] = h
json.dump(res, open(OUT, "w"), indent=1, default=str)
print("REBUILD CLOUDRIG DONE")
