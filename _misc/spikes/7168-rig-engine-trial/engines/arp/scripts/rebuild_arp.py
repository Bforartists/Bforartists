"""Rebuild protocol on the Auto-Rig Pro rig, using the engine's own operator (arp.match_to_rig, "Match to Rig").

  bforartists -b --factory-startup <arp file> --python rebuild_arp.py -- <config.json> <out.json> <work dir> [--edit]

The add-on is enabled from BLENDER_USER_RESOURCES (private copy). Workarounds taken from the test file's setup notes
(Bone.select stand-in while the operators run, operators inside the 3D viewport context of the loaded screen, global undo
switched back on). Per variant (ik, fk) and per mode (keyed_props, static_props):
  key the controls with keyframe_insert (and the switch property keyed or only set), snapshot deform matrices,
  press the operator, record object / action / users / switch values, save a copy and look for the action in it,
  re-assign the action and compare the deform matrices at frames 1, 11, 21.
Then 3 timed presses on the unchanged rig, and (--edit) one reference bone lengthened by 10 %% and pressed again.
"""
import bpy, sys, os, json, time, math, importlib.util, addon_utils, re
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
cfg = json.load(open(argv[0])); OUT = argv[1]; WORK = argv[2]
DO_EDIT = "--edit" in argv
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("hm", os.path.join(here, "harness_v2.py"))
H = importlib.util.module_from_spec(spec); spec.loader.exec_module(H)
res = {"id": cfg["id"], "steps": []}


def log(*a):
    print("RB", *a, flush=True)


def v3d():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                return dict(window=w, area=a, region=next(r for r in a.regions if r.type == 'WINDOW'), space_data=a.spaces.active)
    raise RuntimeError("no 3D viewport in the loaded screen")


class bone_select_shim:
    def __enter__(self):
        self.had = hasattr(bpy.types.Bone, "select")
        if not self.had:
            def owner(b): return next((o for o in bpy.data.objects if o.data is b.id_data), None)
            def get(b):
                o = owner(b); return bool(o and b.name in o.pose.bones and o.pose.bones[b.name].select)
            def put(b, v):
                o = owner(b)
                if o and b.name in o.pose.bones: o.pose.bones[b.name].select = bool(v)
            bpy.types.Bone.select = property(get, put)
        return self
    def __exit__(self, *a):
        if not self.had and hasattr(bpy.types.Bone, "select"): del bpy.types.Bone.select


class undo_guard:
    def __enter__(self): return self
    def __exit__(self, *a): bpy.context.preferences.edit.use_global_undo = True


def op(fn, **kw):
    ctx = v3d()
    with undo_guard(), bone_select_shim(), bpy.context.temp_override(**ctx):
        return fn(**kw)


addon_utils.enable("auto_rig_pro", default_set=True, persistent=False)
rig = bpy.data.objects[cfg["armature"]]
vl = bpy.context.view_layer
FR = (1, 11, 21)


def go_object():
    if bpy.context.mode != 'OBJECT':
        op(bpy.ops.object.mode_set, mode='OBJECT')


def select_rig():
    go_object()
    for o in vl.objects: o.select_set(False)
    rig.hide_viewport = False
    rig.select_set(True); vl.objects.active = rig


def press():
    select_rig()
    t = time.perf_counter()
    try:
        r = op(bpy.ops.arp.match_to_rig)
        err = None
    except Exception as e:
        r, err = None, repr(e)[:300]
    ms = (time.perf_counter() - t) * 1000.0
    go_object()
    vl.update()
    return str(r), err, ms


def snapshot(names=None):
    dn = names or H.deform_names(rig)
    out = {}
    for f in FR:
        bpy.context.scene.frame_set(f)
        out[f] = H.deform_matrices(rig, dn)
    return out


def cmp(a, b):
    w = [0.0, 0.0]; miss = 0; worst = {}
    for f in FR:
        common = set(a[f]) & set(b[f]); miss = max(miss, len(set(a[f]) ^ set(b[f])))
        c = H.compare_matrices({k: a[f][k] for k in common}, {k: b[f][k] for k in common})
        w[0] = max(w[0], c["max_translation_mm"]); w[1] = max(w[1], c["max_rotation_deg"])
        for k in common:
            ma, mb = H.mat_from_list(a[f][k]), H.mat_from_list(b[f][k])
            dt = (ma.translation - mb.translation).length * 1000.0
            dr = H.quat_angle_deg(ma.to_3x3().normalized().to_quaternion(), mb.to_3x3().normalized().to_quaternion())
            o = worst.get(k, [0.0, 0.0]); worst[k] = [max(o[0], dt), max(o[1], dr)]
    top = sorted(worst.items(), key=lambda kv: -max(kv[1][0] / 10.0, kv[1][1]))[:6]
    cmp.top = [(k, round(v[0], 1), round(v[1], 1)) for k, v in top]
    return [round(w[0], 4), round(w[1], 4)], miss


def meshes():
    return [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object is rig for m in o.modifiers)]


def mesh_state():
    out = {}
    for m in meshes():
        names = {g.index: g.name for g in m.vertex_groups}
        tot = {}
        for v in m.data.vertices:
            for g in v.groups:
                tot[names[g.group]] = tot.get(names[g.group], 0.0) + g.weight
        out[m.name] = {"groups": len(m.vertex_groups), "weights": {k: round(w, 5) for k, w in tot.items()},
                       "mods": [(x.type, getattr(x, "object", None) and x.object.name) for x in m.modifiers],
                       "parent": m.parent.name if m.parent else None}
    return out


def mesh_eval_positions():
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for m in meshes():
        e = m.evaluated_get(dg); me = e.to_mesh()
        out[m.name] = [tuple(m.matrix_world @ v.co) for v in me.vertices][:]
        e.to_mesh_clear()
    return out


def mesh_diff(a, b):
    w = 0.0
    for k in a:
        if k in b and len(a[k]) == len(b[k]):
            for p, q in zip(a[k], b[k]):
                w = max(w, (Vector(p) - Vector(q)).length)
    return round(w * 1000, 3)


def action_names_in(fp):
    with bpy.data.libraries.load(fp) as (src, dst):
        return list(src.actions)


def setup_anim(var, keyed):
    H.reset_pose(rig)
    if rig.animation_data and rig.animation_data.action:
        rig.animation_data.action = None
    for s in var.get("set", []):
        H.set_by_path(rig, s["path"], s["value"])
    for fr, fac in ((1, 0.0), (21, 1.0)):
        for sp in var["controls"]:
            H.apply_control(rig, sp, fac)
            H.key_control(rig, sp, fr)
        if keyed:
            for s in var.get("set", []):
                rig.keyframe_insert(data_path=s["path"], frame=fr)
    return rig.animation_data.action


# ---- the unchanged-rig presses, with timing
select_rig()
res["before"] = {"bones": len(rig.data.bones), "deform": sum(b.use_deform for b in rig.data.bones),
                 "constraints": sum(len(p.constraints) for p in rig.pose.bones),
                 "drivers": len(rig.animation_data.drivers) if rig.animation_data else 0,
                 "ref_bones": [b.name for b in rig.data.bones if "_ref" in b.name][:80]}
ms_list = []
for i in range(3):
    r, err, ms = press()
    ms_list.append(round(ms, 1))
    log("press", i, r, err, round(ms, 1))
    if err:
        res["first_press_error"] = err
        break
res["operator_ms_unchanged_rig"] = ms_list
res["after_press"] = {"bones": len(rig.data.bones), "deform": sum(b.use_deform for b in rig.data.bones),
                      "constraints": sum(len(p.constraints) for p in rig.pose.bones),
                      "drivers": len(rig.animation_data.drivers) if rig.animation_data else 0}
json.dump(res, open(OUT, "w"), indent=1, default=str)
if res.get("first_press_error"):
    print("REBUILD STOPPED: operator failed"); sys.exit(0)

for var in cfg["variants"]:
    for mode in ("keyed_props", "static_props"):
        key = var["name"] + "__" + mode
        act = setup_anim(var, mode == "keyed_props")
        names = H.deform_names(rig)
        before = snapshot(names)
        ms0 = mesh_eval_positions(); w0 = mesh_state()
        bpy.context.scene.frame_set(1)
        sw_before = {s["path"]: rig.path_resolve(s["path"]) for s in var.get("set", [])}
        r = {"action": act.name, "users_before": act.users, "fake_user_before": act.use_fake_user,
             "fcurves_before": len(act.layers[0].strips[0].channelbags[0].fcurves) if hasattr(act, "layers") and act.layers else len(act.fcurves)}
        obj_id = rig.as_pointer()
        rr, err, ms = press()
        rig2 = bpy.data.objects.get(cfg["armature"])
        ad = rig2.animation_data
        r.update({"result": rr, "error": err, "operator_ms": round(ms, 1), "same_object": rig2.as_pointer() == obj_id,
                  "action_assigned_after": bool(ad and ad.action), "action_users_after": act.users,
                  "switch_before": sw_before,
                  "switch_after": {}})
        for s in var.get("set", []):
            try:
                r["switch_after"][s["path"]] = rig2.path_resolve(s["path"])
            except Exception as e:
                r["switch_after"][s["path"]] = "ERR " + str(e)[:60]
        fp = os.path.join(WORK, "rebuild_%s.blend" % key)
        bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True, compress=True)
        r["actions_in_saved_copy"] = action_names_in(fp)
        try: os.remove(fp)
        except Exception: pass
        if ad is None:
            rig2.animation_data_create()
        rig2.animation_data.action = act
        after_state = snapshot(names)
        r["after_reassign_mm_deg"], r["deform_names_missing_or_new"] = cmp(before, after_state)
        r["mesh_max_move_mm_after_reassign"] = mesh_diff(ms0, mesh_eval_positions())
        r["weights_same"] = mesh_state() == w0
        # fcurves resolve?
        bad = 0; n = 0
        for fc in (act.layers[0].strips[0].channelbags[0].fcurves if act.layers else act.fcurves):
            n += 1
            try: rig2.path_resolve(fc.data_path)
            except Exception: bad += 1
        r["fcurves_total_unresolved"] = [n, bad]
        rig2.animation_data.action = None
        act.use_fake_user = False
        res["steps"].append({key: r})
        log(key, r)
        json.dump(res, open(OUT, "w"), indent=1, default=str)

# ---- edit one reference bone by 10 %
if DO_EDIT:
    e = cfg["rebuild"]
    var = cfg["variants"][0]
    act = setup_anim(var, True)
    names = H.deform_names(rig)
    before = snapshot(names)
    # joints of deform bones (rest heads, world) before
    def heads():
        return {b.name: tuple((rig.matrix_world @ b.head_local)) for b in rig.data.bones if b.use_deform}
    h0 = heads(); w0 = mesh_state(); ms0 = mesh_eval_positions()
    go_object(); select_rig()
    op(bpy.ops.object.mode_set, mode='EDIT')
    eb = rig.data.edit_bones
    b = eb[e["ref_bone"]]
    d = (b.tail - b.head) * (e["factor"] - 1.0)
    L0 = b.length
    kids = b.children_recursive
    old_pos = {k.name: (k.head.copy(), k.tail.copy()) for k in kids}
    b.tail = b.tail + d
    for k in kids:
        k.head = old_pos[k.name][0] + d; k.tail = old_pos[k.name][1] + d
    res["edit"] = {"bone": e["ref_bone"], "length_before_m": round(L0, 4), "length_after_m": round(b.length, 4), "moved_children": len(kids)}
    op(bpy.ops.object.mode_set, mode='OBJECT')
    rr, err, ms = press()
    rig2 = bpy.data.objects.get(cfg["armature"])
    ad = rig2.animation_data
    r = {"result": rr, "error": err, "operator_ms": round(ms, 1), "same_object": rig2 is rig,
         "action_assigned_after": bool(ad and ad.action), "action_users_after": act.users}
    names2 = H.deform_names(rig2)
    r["deform_names_same"] = sorted(names) == sorted(names2)
    h1 = heads()
    mv = {k: round((Vector(h1[k]) - Vector(h0[k])).length * 1000, 2) for k in h0 if k in h1}
    r["rest_joint_move_mm_max"] = max(mv.values()) if mv else None
    r["rest_joints_moved_over_1mm"] = sum(1 for v in mv.values() if v > 1)
    fp = os.path.join(WORK, "rebuild_edit.blend")
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True, compress=True)
    r["actions_in_saved_copy"] = action_names_in(fp)
    try: os.remove(fp)
    except Exception: pass
    if ad is None:
        rig2.animation_data_create()
    rig2.animation_data.action = act
    after = snapshot(names2)
    r["posed_deform_diff_mm_deg_vs_before_edit"], r["deform_names_missing_or_new"] = cmp(before, after)
    r["worst_bones_mm_deg"] = cmp.top
    w1 = mesh_state()
    r["weights_same_by_group_name"] = (w1 == w0)
    r["vertex_groups"] = {m: v["groups"] for m, v in w1.items()}
    r["mesh_still_bound"] = [(m, v["mods"], v["parent"]) for m, v in w1.items()]
    r["posed_mesh_max_move_mm_vs_before_edit"] = mesh_diff(ms0, mesh_eval_positions())
    res["edit_result"] = r
    log("edit", r)
json.dump(res, open(OUT, "w"), indent=1, default=str)
print("REBUILD DONE")
