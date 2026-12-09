"""Same file, same keyed animation, evaluated by frame_set (so frame-change handlers run), add-on on or off.
  -- <config.json> <variant> <on|off> <out.json>"""
import bpy, os, importlib.util, json
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("rv", os.path.join(here, "rv_common.py"))
rv = importlib.util.module_from_spec(spec); spec.loader.exec_module(rv)
A = rv.argv(); cfg = json.load(open(A[0])); VAR = A[1]; MODE = A[2]; OUT = A[3]
res = {"mode": MODE}
if MODE == "on":
    res["enabled"] = rv.enable_arp()
res["arp_ops"] = len(dir(bpy.ops.arp)) if hasattr(bpy.ops, "arp") else 0
res["frame_handlers"] = [h.__name__ for h in bpy.app.handlers.frame_change_post] + [h.__name__ for h in bpy.app.handlers.frame_change_pre]
rig = bpy.data.objects[cfg["armature"]]
var = next(v for v in cfg["variants"] if v["name"] == VAR)
rv.key_variant(rig, var, keyed_switch=True)
out = {}
for f in (1, 6, 11, 16, 21, 11, 1):
    bpy.context.scene.frame_set(f)
    out.setdefault(str(f), {})
    out[str(f)]["deform"] = {k: [list(r) for r in v] for k, v in rv.deform_world(rig).items()}
    out[str(f)]["mesh"] = {k: [list(p) for p in v] for k, v in rv.mesh_eval(rig).items()}
res["frames"] = out
ad = rig.animation_data
res["invalid_drivers"] = sum(1 for d in ad.drivers if not d.driver.is_valid)
rv.dump(res, OUT)
print("DONE", MODE, res["arp_ops"], res["frame_handlers"])
