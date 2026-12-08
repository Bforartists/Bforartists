import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mxlib import *
out = sys.argv[sys.argv.index("--")+1]
CFG = json.load(open("<work>/engines/mixamo/configs/mixamo__biped_light.json"))
enable_addon(); rig = get_rig(); activate(rig); DEF = deform_names(rig)
def snap(tag):
    zero_pose(rig)
    for n in SWITCH_BONES: rig.pose.bones[n]["ik_fk_switch"] = 1.0
    for s in CFG["variants"][1]["controls"]: apply_control(rig, s, 1.0)
    rig.update_tag(); bpy.context.view_layer.update(); bpy.context.scene.frame_set(1); bpy.context.view_layer.update()
    ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    infl = {}
    for pb in ev.pose.bones:
        for c in pb.constraints:
            if c.name.startswith("FK"): infl[pb.name + ":" + c.name] = round(c.influence, 3)
    drv = {}
    for fc in rig.animation_data.drivers:
        if fc.data_path.endswith(".influence"):
            drv[fc.data_path] = (fc.is_valid, fc.driver.is_valid, [t.data_path for v in fc.driver.variables for t in v.targets])
    return {n: [list(r) for r in (rig.matrix_world @ rig.pose.bones[n].matrix)] for n in DEF}, infl, drv
b, i0, d0 = snap("before")
bpy.ops.mr.reconnect_rig('EXEC_DEFAULT')
a, i1, d1 = snap("after")
R = {"influences_before": i0, "influences_after": i1, "drivers_before_sample": dict(list(d0.items())[:6]), "drivers_after_sample": dict(list(d1.items())[:6]),
     "invalid_driver_paths_after": [k for k, v in d1.items() if not v[0]], "n_infl_drivers": len(d1),
     "driver_paths_that_no_longer_resolve": [k for k in d1 if not _ok(k)] if False else None}
bad = []
for k in d1:
    try: rig.path_resolve(k)
    except Exception: bad.append(k)
R["influence_driver_paths_not_resolving_after_reconnect"] = bad
R["fk_pose_diff"] = diff({1: b}, {1: a})
json.dump(R, open(out, "w"), indent=1, default=str)
print("DONE")
