"""Bone classes on the leg by three rules (names, custom shapes, collection visibility). -- <armature> <out>"""
import bpy, os, importlib.util
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("rv", os.path.join(here, "rv_common.py"))
rv = importlib.util.module_from_spec(spec); spec.loader.exec_module(rv)
A = rv.argv(); rig = bpy.data.objects[A[0]]
rows = []
for b in rig.data.bones:
    pb = rig.pose.bones[b.name]
    cols = [c.name for c in b.collections]
    vis = any(c.is_visible for c in b.collections) and not b.hide
    rows.append({"bone": b.name, "deform": b.use_deform, "shape": pb.custom_shape.name if pb.custom_shape else None,
                 "cols": cols, "visible_default": vis, "n_cns": len(pb.constraints)})
ref = [r for r in rows if "Reference" in r["cols"]]
rest = [r for r in rows if "Reference" not in r["cols"]]
def k(rule):
    out = {}
    for r in rest:
        c = rule(r)
        out.setdefault(c, []).append(r["bone"])
    return {c: (len(v), v) for c, v in out.items()}
res = {"n_ref": len(ref),
       "by_visible_collection": k(lambda r: ("control" if r["visible_default"] else "hidden") + ("+deform" if r["deform"] else "")),
       "by_c_prefix": k(lambda r: ("control" if r["bone"].startswith("c_") else "other") + ("+deform" if r["deform"] else "")),
       "by_shape": k(lambda r: ("shape" if r["shape"] else "noshape") + ("+deform" if r["deform"] else "")),
       "collections": {c.name: c.is_visible for c in rig.data.collections_all}, "rows": rows}
rv.dump(res, A[1])
for key in ("by_visible_collection", "by_c_prefix", "by_shape"):
    print(key, {c: v[0] for c, v in res[key].items()})
