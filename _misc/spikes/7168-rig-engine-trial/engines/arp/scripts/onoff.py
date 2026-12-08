"""Add-on on/off: same file, same pose, evaluated deform bones + mesh with the add-on registered (arg 'on') or not ('off').
args: config.json out.json on|off"""
import bpy, sys, json, importlib.util, os, addon_utils
a = sys.argv[sys.argv.index("--") + 1:]
cfg = json.load(open(a[0])); OUT = a[1]; mode = a[2]
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("hm", os.path.join(here, "harness_v2.py")); H = importlib.util.module_from_spec(spec); spec.loader.exec_module(H)
res = {"mode": mode}
h0 = {k: len(getattr(bpy.app.handlers, k)) for k in dir(bpy.app.handlers) if not k.startswith("_") and isinstance(getattr(bpy.app.handlers, k), list)}
props0 = set(bpy.types.Scene.bl_rna.properties.keys()) | set("O:" + k for k in bpy.types.Object.bl_rna.properties.keys()) | set("P:" + k for k in bpy.types.PoseBone.bl_rna.properties.keys()) | set("A:" + k for k in bpy.types.Armature.bl_rna.properties.keys())
if mode == "on":
    addon_utils.enable("auto_rig_pro", default_set=True, persistent=False)
h1 = {k: len(getattr(bpy.app.handlers, k)) for k in dir(bpy.app.handlers) if not k.startswith("_") and isinstance(getattr(bpy.app.handlers, k), list)}
props1 = set(bpy.types.Scene.bl_rna.properties.keys()) | set("O:" + k for k in bpy.types.Object.bl_rna.properties.keys()) | set("P:" + k for k in bpy.types.PoseBone.bl_rna.properties.keys()) | set("A:" + k for k in bpy.types.Armature.bl_rna.properties.keys())
res["handlers_added"] = {k: h1[k] - h0[k] for k in h1 if h1[k] != h0[k]}
res["rna_props_added"] = sorted(props1 - props0)[:80]
res["rna_props_added_count"] = len(props1 - props0)
res["driver_namespace_keys"] = sorted(bpy.app.driver_namespace.keys())[:30]
res["arp_ops"] = sorted(o for o in dir(bpy.ops.arp)) if hasattr(bpy.ops, "arp") else []
res["arp_ops_count"] = len(res["arp_ops"])
rig = bpy.data.objects[cfg["armature"]]
res["unresolved_driver_vars"] = 0
n = 0
for fc in rig.animation_data.drivers:
    for v in fc.driver.variables:
        for t in v.targets:
            n += 1
            try:
                if t.id is None: res["unresolved_driver_vars"] += 1
                else: t.id.path_resolve(t.data_path)
            except Exception: res["unresolved_driver_vars"] += 1
res["driver_variables_checked"] = n
res["drivers_invalid"] = sum(1 for fc in rig.animation_data.drivers if not fc.driver.is_valid)
dn = H.deform_names(rig)
res["poses"] = {}
mesh = [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object is rig for m in o.modifiers)]
for var in cfg["variants"]:
    H.reset_pose(rig)
    for s in var["set"]: H.set_by_path(rig, s["path"], s["value"])
    for sp in var["controls"]: H.apply_control(rig, sp, 1.0)
    bpy.context.view_layer.update()
    mats = H.deform_matrices(rig, dn)
    dg = bpy.context.evaluated_depsgraph_get()
    mv = {}
    for m in mesh:
        e = m.evaluated_get(dg); me = e.to_mesh(); mv[m.name] = [tuple(round(c, 6) for c in v.co) for v in me.vertices]; e.to_mesh_clear()
    res["poses"][var["name"]] = {"mats": mats, "mesh": mv}
json.dump(res, open(OUT, "w"))
