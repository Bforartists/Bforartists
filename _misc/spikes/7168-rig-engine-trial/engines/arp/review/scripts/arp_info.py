"""Add-on registered: read rig-level settings and the limb settings stored on reference bones. -- <armature> <out>"""
import bpy, os, importlib.util
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("rv", os.path.join(here, "rv_common.py"))
rv = importlib.util.module_from_spec(spec); spec.loader.exec_module(rv)
A = rv.argv(); rig = bpy.data.objects[A[0]]
ok, ms = rv.enable_arp()
res = {"enabled": ok, "enable_ms": ms}
for p in ("arp_secondary_type", "arp_rig_type", "arp_init_scale", "arp_master_fly", "rig_fingers_rot", "arp_fingers_shape_style"):
    res[p] = str(getattr(rig, p, None))
res["scale"] = tuple(rig.scale); res["parent"] = rig.parent.name if rig.parent else None
res["ref_props"] = {}
for b in rig.data.bones:
    if any(c.name == "Reference" for c in b.collections) and len(b.keys()):
        res["ref_props"][b.name] = {k: (b[k] if isinstance(b[k], (int, float, str)) else str(b[k])) for k in b.keys()}
res["rotation_modes"] = {}
for pb in rig.pose.bones:
    if pb.name.startswith("c_"):
        res["rotation_modes"].setdefault(pb.rotation_mode, []).append(pb.name)
res["rotation_modes"] = {k: (len(v), v[:12]) for k, v in res["rotation_modes"].items()}
res["bone_names"] = [b.name for b in rig.data.bones]
res["collections"] = {c.name: (len(c.bones), c.is_visible) for c in rig.data.collections_all}
res["handlers"] = {k: [h.__name__ for h in getattr(bpy.app.handlers, k)] for k in ("frame_change_pre", "frame_change_post", "load_post", "depsgraph_update_post", "depsgraph_update_pre")}
res["screen_has_v3d"] = True
try:
    rv.v3d()
except Exception as e:
    res["screen_has_v3d"] = str(e)
rv.dump(res, A[1])
print("DONE")
