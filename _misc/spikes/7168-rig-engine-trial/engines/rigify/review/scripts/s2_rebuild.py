"""Rebuild: the user's press (reproduction) and the wrapper (bfa_rebuild.generate) around the same press.
bforartists -b -t 1 --factory-startup <file> --python s2_rebuild.py -- <tester config.json> <out.json> [scenarios]"""
import bpy, sys, os, json, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv_common as C
import bfa_rebuild as W

argv = sys.argv[sys.argv.index("--") + 1:]
cfg = json.load(open(argv[0]))
OUT = argv[1]
ALL = ["user_keyed", "user_unkeyed", "user_nla", "wrap_same", "wrap_length", "wrap_rename", "wrap_add",
       "wrap_threeway", "wrap_twoway_param_change"]
SCEN = argv[2].split(",") if len(argv) > 2 else ALL
SRC = bpy.data.filepath
WORK = os.path.join(C.REVIEW, "work")
META = cfg["rebuild"]["metarig"]
RIGN = cfg["armature"]
VAR = cfg["variants"][0]
reb = cfg["rebuild"]
res = {"id": cfg["id"], "variant": VAR["name"], "blender": bpy.app.version_string}


def meta():
    return bpy.data.objects[META]


def rig():
    return bpy.data.objects[RIGN]


def reload():
    bpy.ops.wm.open_mainfile(filepath=SRC)
    C.enable_rigify()


def act_state(R):
    ad = R.animation_data
    return {"action_assigned": bool(ad and ad.action), "nla_tracks": len(ad.nla_tracks) if ad else 0,
            "actions": {a.name: [a.users, a.use_fake_user] for a in bpy.data.actions},
            "switch_values": {s["path"]: _try(R, s["path"]) for s in VAR.get("set", [])}}


def _try(R, p):
    try:
        return R.path_resolve(p)
    except Exception:
        return "unresolved"


def save_reload_check(tag, before=None, name_map=None):
    fp = os.path.join(WORK, "s2_%s_%s.blend" % (cfg["id"], tag))
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True, compress=True)
    bpy.ops.wm.open_mainfile(filepath=fp)
    R = rig()
    d = {"actions_in_reloaded_file": len(bpy.data.actions), **act_state(R)}
    if R.animation_data and R.animation_data.action:
        d["curves"] = C.resolve_stats(R, R.animation_data.action)
    if before is not None:
        d["pose_vs_before_press"] = C.cmp_snap(before, C.snapshot(R), name_map)
    d["user_driver_present"] = bool(R.animation_data and any("FK_limb_follow" in fc.data_path and fc.driver.expression == "var*0.5"
                                                             for fc in R.animation_data.drivers))
    d["user_constraint_present"] = any(c.name == "BFA floor" for pb in R.pose.bones for c in pb.constraints)
    os.remove(fp)
    return d


def prop_bone():
    p = VAR["set"][0]["path"] if VAR.get("set") else None
    return p.split('"')[1] if p else None


def add_user_edits(R):
    """a driver and a constraint the animator added on the generated rig"""
    pbn = prop_bone()
    out = {}
    if pbn and "FK_limb_follow" in R.pose.bones[pbn].keys():
        fc = R.driver_add('pose.bones["%s"]["FK_limb_follow"]' % pbn)
        fc.driver.type = 'SCRIPTED'
        v = fc.driver.variables.new()
        v.type = 'TRANSFORMS'
        v.targets[0].id = R
        v.targets[0].bone_target = VAR["controls"][0]["bone"]
        v.targets[0].transform_type = 'LOC_Z'
        v.targets[0].transform_space = 'LOCAL_SPACE'
        v.name = "var"
        fc.driver.expression = "var*0.5"
        out["driver_on"] = pbn
    cb = VAR["controls"][0]["bone"]
    c = R.pose.bones[cb].constraints.new('LIMIT_LOCATION')
    c.name = "BFA floor"
    c.use_min_z = True
    c.min_z = -10.0
    c.owner_space = 'WORLD'
    out["constraint_on"] = cb
    return out


def key(R, switches):
    act = C.key_motion(R, VAR, key_switches=switches)
    return act


def edit_meta(fn):
    m = meta()
    bpy.context.view_layer.objects.active = m
    m.hide_set(False); m.hide_viewport = False
    bpy.ops.object.mode_set(mode="EDIT")
    r = fn(m)
    bpy.ops.object.mode_set(mode="OBJECT")
    return r


def wrap(tag, rec):
    log = {}
    W.generate(meta(), log)
    rec[tag] = log
    return rig()


def orphan_groups(R):
    out = {}
    for o in C.bound_meshes(R):
        orph = [g.name for g in o.vertex_groups if g.name.startswith("DEF-") and g.name not in R.data.bones]
        out[o.name] = orph
    return out


def weights_cmp(a, b, gmap=None):
    diff = 0
    for k, wa in a.items():
        wb = b.get(k, {})
        for (vi, gn), w in wa.items():
            if wb.get((vi, (gmap or {}).get(gn, gn))) != w:
                diff += 1
    return diff


def run(sc):
    rec = {}
    R = rig()
    if sc.startswith("user_"):
        act = key(R, switches=(sc != "user_unkeyed"))
        an = act.name
        if sc == "user_nla":
            tr = R.animation_data.nla_tracks.new()
            tr.strips.new(an, 1, act)
            R.animation_data.action = None
        before = C.snapshot(R)
        r, ms = C.press(meta())
        R = rig()
        rec["press"] = [r, ms]
        rec["right_after"] = act_state(R)
        # re-assign by hand (what the user can do while the action is still in memory)
        a = bpy.data.actions.get(an)
        if a:
            R.animation_data_create()
            R.animation_data.action = a
            rec["reassigned_vs_before"] = C.cmp_snap(before, C.snapshot(R))
            R.animation_data.action = None
        rec["saved_file"] = save_reload_check(sc)
        return rec
    if sc == "wrap_same":
        act = key(R, switches=False)            # switches only set: the hard case
        tr = R.animation_data.nla_tracks.new()   # plus an NLA track holding a copy of the action
        tr.name = "layer"
        cp = act.copy(); cp.name = "user_layer"
        st = tr.strips.new("user_layer", 30, cp)
        st.influence = 0.5
        rec["user_edits"] = add_user_edits(R)
        bpy.context.view_layer.update()
        before = C.snapshot(R)
        t = time.perf_counter(); R = wrap("wrapper", rec); rec["wrapper_ms_outer"] = round((time.perf_counter() - t) * 1000, 1)
        rec["right_after"] = act_state(R)
        rec["vs_before_press"] = C.cmp_snap(before, C.snapshot(R))
        rec["nla_strip_after"] = [(s.name, s.action.name if s.action else None, s.frame_start, s.influence)
                                  for t in R.animation_data.nla_tracks for s in t.strips]
        rec["baseline_json_kb"] = round(len(R[W.BASE_KEY]) / 1024, 1)
        rec["saved_file"] = save_reload_check("wrap_same", before)
        # second wrapped press on the reloaded file: baseline present now, nothing changed
        R = rig()
        b2 = C.snapshot(R)
        R = wrap("wrapper_second_press", rec)
        rec["second_press_vs_before"] = C.cmp_snap(b2, C.snapshot(R))
        ts = []
        for i in range(3):
            l = {}; W.generate(meta(), l); ts.append([l["press_ms"], l["wrapper_total_ms"]])
        rec["press_and_wrapper_ms_x3"] = ts
        return rec
    # the edit cases start after one wrapped press (uids + baseline in place), keys made on that rig
    wrap("wrapper_first", rec)
    R = rig()
    act = key(R, switches=sc.endswith("_keyed"))
    bpy.context.view_layer.update()
    before = C.snapshot(R)
    w0 = C.weights(R)
    if sc == "wrap_rename_spine":
        # a numbered chain bone: Rigify writes the number after its own suffix (spine_fk.002)
        for bn in ("spine_fk.002", "tweak_spine.002"):
            if bn in R.pose.bones:
                pb = R.pose.bones[bn]
                for fr, a in ((1, 0.0), (21, 0.17)):
                    pb.rotation_mode = 'QUATERNION'
                    pb.rotation_quaternion = (1, 0, 0, 0) if a == 0 else __import__("mathutils").Quaternion((1, 0, 0), a)
                    pb.keyframe_insert("rotation_quaternion", frame=fr, group=bn)
        bpy.context.view_layer.update()
        before = C.snapshot(R)
        w0 = C.weights(R)
        reb.update({"lengthen_bone": "spine.002", "rename_to": "spine_mid"})  # run this scenario alone
        rec["note"] = "renamed spine.002 -> spine_mid; extra keys on spine_fk.002 and tweak_spine.002"
    if sc == "wrap_length":
        def f(m):
            eb = m.data.edit_bones[reb["lengthen_bone"]]
            L0 = eb.length
            eb.tail = eb.head + (eb.tail - eb.head) * reb["factor"]
            return [round(L0, 4), round(eb.length, 4)]
        rec["length_m"] = edit_meta(f)
        R = wrap("wrapper", rec)
        rec["right_after"] = act_state(R)
        rec["curves"] = C.resolve_stats(R, R.animation_data.action) if R.animation_data and R.animation_data.action else None
        rec["vs_before_press"] = C.cmp_snap(before, C.snapshot(R))
        rec["weights_changed"] = weights_cmp(w0, C.weights(R))
        rec["saved_file"] = save_reload_check(sc)
    elif sc in ("wrap_rename", "wrap_rename_keyed", "wrap_rename_spine"):
        old, new = reb["lengthen_bone"], reb["rename_to"]
        meta().data.bones[old].name = new
        R = wrap("wrapper", rec)
        dmap = rec["wrapper"].get("derived_map", {})
        rec["right_after"] = act_state(R)
        rec["curves"] = C.resolve_stats(R, R.animation_data.action) if R.animation_data and R.animation_data.action else None
        rec["vs_before_press"] = C.cmp_snap(before, C.snapshot(R), dmap)
        rec["orphan_vertex_groups"] = orphan_groups(R)
        rec["weights_changed"] = weights_cmp(w0, C.weights(R), dmap)
        rec["saved_file"] = save_reload_check(sc, before, dmap)
    elif sc == "wrap_add":
        def f(m):
            pe = m.data.edit_bones[reb["add_parent"]]
            eb = m.data.edit_bones.new("extra_bone")
            eb.head = pe.tail
            eb.tail = pe.tail + (pe.tail - pe.head).normalized() * 0.05
            eb.parent = pe
            for c in pe.collections:
                c.assign(eb)
        edit_meta(f)
        meta().pose.bones["extra_bone"].rigify_type = "basic.super_copy"
        R = wrap("wrapper", rec)
        rec["right_after"] = act_state(R)
        rec["vs_before_press"] = C.cmp_snap(before, C.snapshot(R))
        rec["weights_changed"] = weights_cmp(w0, C.weights(R))
        rec["new_def_has_group"] = [("DEF-extra_bone" in o.vertex_groups) for o in C.bound_meshes(R)]
        rec["saved_file"] = save_reload_check(sc, before)
    elif sc in ("wrap_threeway", "wrap_twoway_param_change"):
        lb = reb["lengthen_bone"]
        R.data.bones["DEF-shin.L"].bbone_segments = 2      # hand edit by the user
        rec["before"] = {n: R.data.bones[n].bbone_segments for n in ("DEF-thigh.L", "DEF-shin.L")}
        meta().pose.bones[lb].rigify_parameters.bbones = 4  # metarig change: Rigify's own output changes
        if sc == "wrap_twoway_param_change":
            del R[W.BASE_KEY]                                # what a wrapper without a stored baseline sees
        R = wrap("wrapper", rec)
        rec["after"] = {n: R.data.bones[n].bbone_segments for n in ("DEF-thigh.L", "DEF-shin.L")}
        rec["expected"] = {"DEF-thigh.L": 4, "DEF-shin.L": 2}
    return rec


for sc in SCEN:
    reload()
    try:
        res[sc] = run(sc)
    except Exception as e:
        import traceback
        res[sc] = {"error": repr(e), "tb": traceback.format_exc()[-2000:]}
    C.dump(res, OUT)
print("S2 DONE")
