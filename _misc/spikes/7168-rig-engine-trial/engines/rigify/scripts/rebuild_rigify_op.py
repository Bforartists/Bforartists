"""Rigify rebuild protocol, operator based (press Generate = bpy.ops.pose.rigify_generate), with user workarounds.

  bforartists -b -t 1 --factory-startup <rigify file> --python rebuild_rigify_op.py -- <config.json> <out.json> <work dir> [scenario,scenario,...]

Scenarios (each starts from the file as saved, reloaded):
  base_keyed        controls keyed + mode properties keyed, press, check, save, re-assign by hand
  base_static       controls keyed, mode properties only set (not keyed)
  fake_user         base_keyed + fake user on the action before the press
  nla_strip         base_keyed + action pushed down into an NLA strip before the press
  nla_fake          nla_strip + fake user
  weights_painted   hand-painted weights on the mesh (30 verts of one deform group), press, compare weights
  length_edit       metarig bone lengthened 10 %, press (animation re-assigned by hand), weights, posed mesh
  rename_bone       one metarig bone renamed, press
  add_bone          one extra metarig bone (basic.super_copy) added, press
"""
import bpy, sys, os, json, time, importlib.util, addon_utils, random

argv = sys.argv[sys.argv.index("--") + 1:]
cfg = json.load(open(argv[0])); OUT = argv[1]; WORK = argv[2]
SCEN = argv[3].split(",") if len(argv) > 3 else ["base_keyed", "base_static", "fake_user", "nla_strip", "nla_fake",
                                                   "weights_painted", "length_edit", "rename_bone", "add_bone"]
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("hm", os.path.join(here, "..", "harness_v2.py"))
H = importlib.util.module_from_spec(spec); spec.loader.exec_module(H)
SRC = bpy.data.filepath
addon_utils.enable("rigify", default_set=True, persistent=False)
FR = (1, 11, 21)
reb = cfg["rebuild"]
var = cfg["variants"][0]
META = reb["metarig"]
res = {"id": cfg["id"], "variant_used": var["name"], "blender": bpy.app.version_string}


def meta():
    return bpy.data.objects[META]


def rig():
    return meta().data.rigify_target_rig


def press():
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    m = meta()
    m.hide_viewport = False
    m.hide_set(False)
    vl.objects.active = m
    m.select_set(True)
    t = time.perf_counter()
    r = bpy.ops.pose.rigify_generate()
    return str(r), (time.perf_counter() - t) * 1000.0


def mesh_objs(R):
    return H.bound_meshes(R, cfg)


def eval_mesh(R):
    out = {}
    dg = bpy.context.evaluated_depsgraph_get()
    for o in mesh_objs(R):
        eo = o.evaluated_get(dg)
        me = eo.to_mesh()
        out[o.name] = [tuple(v.co) for v in me.vertices]
        eo.to_mesh_clear()
    return out


def snapshot(R):
    dn = H.deform_names(R)
    s = {}
    for f in FR:
        bpy.context.scene.frame_set(f)
        s[f] = {"m": H.deform_matrices(R, dn), "mesh": eval_mesh(R)}
    return s


def cmp(a, b):
    w = [0.0, 0.0, 0.0]
    for f in FR:
        c = H.compare_matrices(a[f]["m"], b[f]["m"])
        w[0] = max(w[0], c["max_translation_mm"]); w[1] = max(w[1], c["max_rotation_deg"])
        for k, va in a[f]["mesh"].items():
            vb = b[f]["mesh"].get(k)
            if vb is None or len(vb) != len(va):
                w[2] = 9e9; continue
            for p, q in zip(va, vb):
                d = ((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2) ** 0.5 * 1000.0
                if d > w[2]:
                    w[2] = d
    return {"deform_mm": round(w[0], 3), "deform_deg": round(w[1], 3), "mesh_mm": round(w[2], 3)}


def key_pose(R, keyprops):
    H.reset_pose(R)
    if R.animation_data and R.animation_data.action:
        R.animation_data.action = None
    for s in var.get("set", []):
        H.set_by_path(R, s["path"], s["value"])
    for fr, fac in ((1, 0.0), (21, 1.0)):
        for sp in var["controls"]:
            H.apply_control(R, sp, fac)
            H.key_control(R, sp, fr)
        if keyprops:
            for s in var.get("set", []):
                R.keyframe_insert(data_path=s["path"], frame=fr)
    return R.animation_data.action


def fcurve_stats(R, act):
    if act is None:
        return None
    n = ok = 0
    for fc in H_fcurves(act):
        n += 1
        try:
            R.path_resolve(fc.data_path)
            ok += 1
        except Exception:
            pass
    return {"fcurves": n, "resolve": ok}


def H_fcurves(act):
    out = []
    for l in act.layers:
        for s in l.strips:
            for cb in s.channelbags:
                out.extend(cb.fcurves)
    return out


def state_after(R, act_name, tag):
    ad = R.animation_data
    d = {"same_object": None, "action_assigned": bool(ad and ad.action),
         "animation_data_exists": ad is not None,
         "nla_tracks": len(ad.nla_tracks) if ad else 0,
         "actions_in_file": sorted(a.name for a in bpy.data.actions),
         "action_users": bpy.data.actions[act_name].users if act_name in bpy.data.actions else None,
         "action_fake_user": bpy.data.actions[act_name].use_fake_user if act_name in bpy.data.actions else None}
    d["props_now"] = {}
    for s in var.get("set", [])[:4]:
        try:
            d["props_now"][s["path"]] = R.path_resolve(s["path"])
        except Exception as e:
            d["props_now"][s["path"]] = "ERR"
    return d


def saved_check(fp):
    """open the saved copy, report actions and whether the rig has animation (state of the file a user would get)"""
    bpy.ops.wm.open_mainfile(filepath=fp)
    return {"actions_in_saved_file": sorted(a.name for a in bpy.data.actions)}


PREPRESS = os.environ.get("REB_PREPRESS") == "1"
res["pre_pressed_once_before_keying"] = PREPRESS


def reload_src():
    bpy.ops.wm.open_mainfile(filepath=SRC)
    addon_utils.enable("rigify", default_set=True, persistent=False)
    if PREPRESS:
        press()


def weights_of(R):
    out = {}
    for o in mesh_objs(R):
        names = {g.index: g.name for g in o.vertex_groups}
        w = {}
        for v in o.data.vertices:
            for g in v.groups:
                w[(v.index, names[g.group])] = round(g.weight, 6)
        out[o.name] = {"w": w, "groups": [g.name for g in o.vertex_groups]}
    return out


def cmp_weights(a, b):
    r = {}
    for k, va in a.items():
        vb = b.get(k)
        if vb is None:
            r[k] = "mesh missing"; continue
        wa, wb = va["w"], vb["w"]
        diff = sum(1 for key in wa if wa[key] != wb.get(key)) + sum(1 for key in wb if key not in wa)
        r[k] = {"entries_before": len(wa), "entries_after": len(wb), "entries_different": diff,
                "groups_same_list": va["groups"] == vb["groups"]}
    return r


def pre_press_common(keyprops, fake=False, nla=False):
    R = rig()
    act = key_pose(R, keyprops)
    name = act.name
    if fake:
        act.use_fake_user = True
    if nla:
        tr = R.animation_data.nla_tracks.new()
        st = tr.strips.new(name, 1, act)
        R.animation_data.action = None
    before = snapshot(R)
    return R, act, name, before


def press_and_report(R, act, name, before, tag, reassign_mode="action"):
    ts = []
    r, ms = press()
    R2 = rig()
    rec = state_after(R2, name, tag)
    rec["same_object"] = R2 is R
    rec["operator_ms_first_press_after_edit"] = round(ms, 1)
    rec["operator_result"] = r
    fp = os.path.join(WORK, "rb_%s_%s.blend" % (cfg["id"], tag))
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True, compress=True)
    rec["_saved"] = fp
    # without any action: pose error
    if R2.animation_data is None:
        R2.animation_data_create()
    # reassign by hand
    actobj = bpy.data.actions.get(name)
    if actobj is None:
        rec["reassign"] = "action object no longer in session"
    else:
        R2.animation_data.action = actobj
        rec["fcurves_resolve"] = fcurve_stats(R2, actobj)
        try:
            rec["after_reassign_props_not_restored"] = cmp(before, snapshot(R2))
        except Exception as e:
            rec["after_reassign_props_not_restored"] = "cannot compare: " + repr(e)[:120]
        unres = 0
        for s in var.get("set", []):
            try:
                H.set_by_path(R2, s["path"], s["value"])
            except Exception:
                unres += 1
        rec["mode_property_paths_unresolved"] = unres
        try:
            rec["after_reassign_props_restored_by_hand"] = cmp(before, snapshot(R2))
        except Exception as e:
            rec["after_reassign_props_restored_by_hand"] = "cannot compare: " + repr(e)[:120]
        R2.animation_data.action = None
    return rec


def run(name):
    rec = {}
    if name in ("base_keyed", "base_static", "fake_user", "nla_strip", "nla_fake"):
        keyprops = name != "base_static"
        R, act, an, before = pre_press_common(keyprops, fake=name in ("fake_user", "nla_fake"),
                                              nla=name in ("nla_strip", "nla_fake"))
        rec["action_before"] = {"name": an, "users": act.users, "fake_user": act.use_fake_user,
                                "nla_tracks": len(R.animation_data.nla_tracks)}
        rec.update(press_and_report(R, act, an, before, name))
        if name == "base_keyed":
            ts = []
            for i in range(3):
                ts.append(round(press()[1], 1))
            rec["operator_ms_3_presses_unchanged_metarig"] = ts
    elif name == "weights_painted":
        R = rig()
        W0 = None
        o = mesh_objs(R)[0]
        gname = "DEF-" + reb["lengthen_bone"]
        if gname not in o.vertex_groups:
            gname = o.vertex_groups[0].name
        vg = o.vertex_groups[gname]
        random.seed(5)
        idx = [v.index for v in o.data.vertices if any(g.group == vg.index for g in v.groups)][:30]
        for i in idx:
            vg.add([i], round(random.uniform(0.05, 0.95), 3), "REPLACE")
        res_w0 = weights_of(R)
        rec["painted_group"] = gname; rec["painted_verts"] = len(idx)
        act = key_pose(R, True); an = act.name
        before = snapshot(R)
        p = press_and_report(R, act, an, before, name)
        rec.update(p)
        rec["weights_before_vs_after"] = cmp_weights(res_w0, weights_of(rig()))
    elif name == "length_edit":
        R = rig()
        act = key_pose(R, True); an = act.name
        wb = weights_of(R)
        before = snapshot(R)
        bn_before = sorted(b.name for b in R.data.bones)
        m = meta()
        bpy.context.view_layer.objects.active = m
        bpy.ops.object.mode_set(mode="EDIT")
        eb = m.data.edit_bones[reb["lengthen_bone"]]
        L0 = eb.length
        eb.tail = eb.head + (eb.tail - eb.head) * reb["factor"]
        rec["metarig_bone_length_m"] = [round(L0, 4), round(eb.length, 4)]
        bpy.ops.object.mode_set(mode="OBJECT")
        rec.update(press_and_report(R, act, an, before, name))
        R2 = rig()
        rec["bone_names_identical"] = bn_before == sorted(b.name for b in R2.data.bones)
        rec["weights_before_vs_after"] = cmp_weights(wb, weights_of(R2))
    elif name == "rename_bone":
        R = rig()
        act = key_pose(R, True); an = act.name
        wb = weights_of(R)
        before = snapshot(R)
        bn_before = set(b.name for b in R.data.bones)
        old = reb["lengthen_bone"]; new = reb.get("rename_to", "renamed_" + old)
        meta().data.bones[old].name = new
        rec["renamed"] = [old, new]
        rec.update(press_and_report(R, act, an, before, name))
        R2 = rig()
        bn_after = set(b.name for b in R2.data.bones)
        rec["bones_removed"] = sorted(bn_before - bn_after)[:40]
        rec["bones_added"] = sorted(bn_after - bn_before)[:40]
        rec["n_removed"] = len(bn_before - bn_after); rec["n_added"] = len(bn_after - bn_before)
        wa = weights_of(R2)
        orphan = {}
        for o in mesh_objs(R2):
            orph = [g.name for g in o.vertex_groups if g.name not in R2.data.bones]
            tot = sum(w for (vi, gn), w in wa[o.name]["w"].items() if gn in orph)
            orphan[o.name] = {"groups_without_bone": orph, "weight_entries_lost": sum(1 for (vi, gn) in wa[o.name]["w"] if gn in orph)}
        rec["orphan_vertex_groups"] = orphan
        rec["weights_before_vs_after"] = cmp_weights(wb, wa)
    elif name == "add_bone":
        R = rig()
        act = key_pose(R, True); an = act.name
        wb = weights_of(R)
        before = snapshot(R)
        bn_before = set(b.name for b in R.data.bones)
        m = meta()
        bpy.context.view_layer.objects.active = m
        parent = reb.get("add_parent", reb["lengthen_bone"])
        bpy.ops.object.mode_set(mode="EDIT")
        pe = m.data.edit_bones[parent]
        eb = m.data.edit_bones.new("extra_bone")
        eb.head = pe.tail
        eb.tail = pe.tail + (pe.tail - pe.head).normalized() * 0.05 if (pe.tail - pe.head).length > 0 else pe.tail
        eb.parent = pe
        eb.use_connect = False
        eb.roll = 0
        for c in pe.collections:
            c.assign(eb)
        bpy.ops.object.mode_set(mode="OBJECT")
        m.pose.bones["extra_bone"].rigify_type = "basic.super_copy"
        rec.update(press_and_report(R, act, an, before, name))
        R2 = rig()
        bn_after = set(b.name for b in R2.data.bones)
        rec["bones_added"] = sorted(bn_after - bn_before); rec["bones_removed"] = sorted(bn_before - bn_after)
        rec["weights_before_vs_after"] = cmp_weights(wb, weights_of(R2))
        rec["new_bone_has_vertex_group"] = [("DEF-extra_bone" in o.vertex_groups) for o in mesh_objs(R2)]
        rec["new_bone_deform"] = {n: R2.data.bones[n].use_deform for n in rec["bones_added"] if "extra" in n}
    return rec


for sc in SCEN:
    reload_src()
    try:
        r = run(sc)
        fp = r.pop("_saved", None)
        if fp:
            reload_src_state = saved_check(fp)
            r.update(reload_src_state)
        res[sc] = r
    except Exception as e:
        import traceback
        res[sc] = {"error": repr(e), "tb": traceback.format_exc()[-1500:]}
    json.dump(res, open(OUT, "w"), indent=1, default=str)
print("REBUILD OP DONE")
