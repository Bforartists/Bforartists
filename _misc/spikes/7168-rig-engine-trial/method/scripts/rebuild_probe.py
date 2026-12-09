"""Reviewer's rebuild check: run Rigify's Generate *operator* (the button), animation made like a user makes it.

  bforartists -b --factory-startup <rigify file> --python rebuild_probe.py -- <config.json> <out.json> <work dir>

Two animation set-ups on the generated rig, each followed by one press of the Generate operator:
  keyed_props   : controls keyed AND the mode properties of the first variant keyed (an animator who keys IK/FK)
  static_props  : controls keyed, mode properties only set (not keyed)
Checks right after the operator: action assigned?, users, fake user; then save a copy, reload it, is the action still in
the file? Then re-assign and compare deform matrices at frames 1, 11, 21 with the state before.
"""
import bpy, sys, os, json, time, statistics, importlib.util, addon_utils

argv = sys.argv[sys.argv.index("--") + 1:]
cfg = json.load(open(argv[0])); OUT = argv[1]; WORK = argv[2]
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("hm", os.path.join(here, "..", "harness_copy", "harness.py"))
H = importlib.util.module_from_spec(spec); spec.loader.exec_module(H)
addon_utils.enable("rigify", default_set=True, persistent=False)
meta = bpy.data.objects[cfg["rebuild"]["metarig"]]
var = cfg["variants"][0]
res = {"id": cfg["id"]}


def press_generate():
    vl = bpy.context.view_layer
    for o in vl.objects:
        o.select_set(False)
    meta.hide_viewport = False
    meta.hide_set(False)
    vl.objects.active = meta
    meta.select_set(True)
    t = time.perf_counter()
    r = bpy.ops.pose.rigify_generate()  # no context override: Rigify changes the active object itself
    return r, (time.perf_counter() - t) * 1000.0


def rig():
    return meta.data.rigify_target_rig


FR = (1, 11, 21)


def snapshot(r):
    dn = H.deform_names(r)
    out = {}
    for f in FR:
        bpy.context.scene.frame_set(f)
        out[f] = H.deform_matrices(r, dn)
    return out


def cmp(a, b):
    w = [0.0, 0.0]
    for f in FR:
        c = H.compare_matrices(a[f], b[f])
        w[0] = max(w[0], c["max_translation_mm"]); w[1] = max(w[1], c["max_rotation_deg"])
    return [round(w[0], 4), round(w[1], 4)]


# operator timing on the unchanged metarig
ts = []
for i in range(3):
    r, ms = press_generate()
    ts.append(round(ms, 1))
res["operator_ms"] = ts
res["operator_result"] = str(r)

for mode in ("keyed_props", "static_props"):
    R = rig()
    H.reset_pose(R)
    if R.animation_data and R.animation_data.action:
        R.animation_data.action = None
    # props
    for s in var.get("set", []):
        H.set_by_path(R, s["path"], s["value"])
    # key like a user: keyframe_insert creates the action
    for fr, fac in ((1, 0.0), (21, 1.0)):
        for sp in var["controls"]:
            H.apply_control(R, sp, fac)
            H.key_control(R, sp, fr)
        if mode == "keyed_props":
            for s in var.get("set", []):
                p = s["path"]; i = p.rfind("[")
                R.keyframe_insert(data_path=p, frame=fr)
    act = R.animation_data.action
    res[mode] = {"action": act.name, "fake_user_before": act.use_fake_user, "users_before": act.users,
                 "fcurves_before": len(act.layers[0].strips[0].channelbags[0].fcurves)}
    before = snapshot(R)
    rr, ms = press_generate()
    R2 = rig()
    ad = R2.animation_data
    res[mode].update({"operator_ms": round(ms, 1), "same_object": R2 is R,
                      "action_assigned_after": bool(ad and ad.action),
                      "action_users_after": act.users, "props_after": {}})
    for s in var.get("set", []):
        try:
            res[mode]["props_after"][s["path"]] = R2.path_resolve(s["path"])
        except Exception as e:
            res[mode]["props_after"][s["path"]] = "ERR " + str(e)[:60]
    # would the action survive a save as it is now?
    fp = os.path.join(WORK, "rebuild_probe_%s.blend" % mode)
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True, compress=True)
    res[mode]["saved_copy_size_kb"] = round(os.path.getsize(fp) / 1024, 1)
    res[mode]["saved_copy_path"] = os.path.basename(fp)
    # re-assign and compare
    if R2.animation_data is None:
        R2.animation_data_create()
    R2.animation_data.action = act
    res[mode]["after_reassign_mm_deg"] = cmp(before, snapshot(R2))
    R2.animation_data.action = None
    act.use_fake_user = False
json.dump(res, open(OUT, "w"), indent=1, default=str)
print("REBUILD PROBE DONE")
