"""Own depth + size probe, add-on not registered.  -- <armature> <out.json>"""
import bpy, sys, os, importlib.util, json
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("rv", os.path.join(here, "rv_common.py"))
rv = importlib.util.module_from_spec(spec); spec.loader.exec_module(rv)
A = rv.argv(); ARM, OUT = A[0], A[1]
rig = bpy.data.objects[ARM]
res = {"file": bpy.data.filepath, "armature": ARM, "counts": rv.rig_counts(rig)}
res["object_props"] = {k: (rig[k] if isinstance(rig[k], (int, float, str)) else str(rig[k])) for k in rig.keys()}
res["data_props"] = {k: (rig.data[k] if isinstance(rig.data[k], (int, float, str)) else str(rig.data[k])) for k in rig.data.keys()}
for label, ws, ik in (("B_parents_free", False, True), ("B_plus_custom_space", True, True), ("B0_no_ik_chain", False, False)):
    h = rv.hops(rig, with_space=ws, ik_chain=ik)
    h.pop("per_bone") if label != "B_parents_free" else None
    res[label] = h
# reference bones: any constraints/drivers on them? anything depends on them?
refs = {b.name for b in rig.data.bones if "_ref" in b.name}
E = rv.dep_edges(rig, True)
res["ref_bones"] = {"n": len(refs), "with_constraints": sum(1 for n in refs if len(rig.pose.bones[n].constraints)),
                    "depended_on_by_non_ref": sorted({y for x, y, k, w in E if y in refs and x not in refs})[:20],
                    "deform": sum(1 for n in refs if rig.data.bones[n].use_deform),
                    "collections": sorted({c.name for n in refs for c in rig.data.bones[n].collections}),
                    "in_Reference_collection": sum(1 for b in rig.data.bones if any(c.name == "Reference" for c in b.collections)),
                    "named_ref_not_in_Reference": sorted(n for n in refs if not any(c.name == "Reference" for c in rig.data.bones[n].collections))}
# bone classes by collection membership and flags
def cls(b):
    pb = rig.pose.bones[b.name]
    if any(c.name == "Reference" for c in b.collections): return "reference"
    ctrl = b.name.startswith("c_") or pb.custom_shape is not None
    if ctrl and b.use_deform: return "control+deform"
    if ctrl: return "control"
    if b.use_deform: return "deform"
    return "mechanism"
k = {}
for b in rig.data.bones:
    c = cls(b); k[c] = k.get(c, 0) + 1
res["classes"] = k
res["drv_bone_edges"] = [(x, y, w) for x, y, kk, w in E if kk == "drv_bone"][:20]
# drivers: expressions, constant ones, fcurve shape
ad = rig.animation_data
dr = []
for fc in (ad.drivers if ad else []):
    d = fc.driver
    dr.append({"path": fc.data_path, "idx": fc.array_index, "type": d.type, "expr": d.expression,
               "vars": [(v.name, v.type, [(t.id.name if t.id else None, t.data_path) for t in v.targets]) for v in d.variables],
               "valid": d.is_valid, "mute": fc.mute, "kp": len(fc.keyframe_points),
               "kp_vals": [tuple(round(x, 4) for x in k.co) for k in fc.keyframe_points][:4],
               "mods": [m.type for m in fc.modifiers],
               "mod_detail": [(m.type, getattr(m, "mode", None), list(getattr(m, "coefficients", []))[:3], m.mute) for m in fc.modifiers]})
res["drivers"] = dr
cons = {}
for e in dr:
    cons.setdefault(e["expr"], 0); cons[e["expr"]] += 1
res["driver_expressions"] = cons
rv.dump(res, OUT)
print("DONE", res["counts"], res["B_parents_free"]["max"], res["B_parents_free"]["median"])
