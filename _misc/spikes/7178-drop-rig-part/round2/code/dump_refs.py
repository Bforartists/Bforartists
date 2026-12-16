"""Reference joints (Rigify deform bones, object-local space of the rig) and the vertices of the main body mesh of a rig file.
   run: -- <out.json>"""
import bpy, json, sys
out = sys.argv[sys.argv.index("--") + 1]
res = {}
for o in bpy.data.objects:
    if o.type == 'ARMATURE' and o.name.startswith("RIG "):
        res["armature"] = o.name
        res["matrix_world"] = [list(r) for r in o.matrix_world]
        for side in "LR":
            d = {}
            for k, bn in (("shoulder", "DEF-upper_arm." + side), ("elbow", "DEF-forearm." + side), ("wrist", "DEF-hand." + side)):
                b = o.data.bones.get(bn)
                d[k] = list(b.head_local) if b else None
                if k == "wrist" and b:
                    d["hand_tip"] = list(b.tail_local)
            res[side] = d
meshes = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith("RGF ")]
main = max(meshes, key=lambda m: len(m.data.vertices))
res["mesh_name"] = main.name
res["mesh_matrix"] = [list(r) for r in main.matrix_world]
res["mesh_verts"] = [list(v.co) for v in main.data.vertices]
json.dump(res, open(out, "w"))
print("REF", res.get("armature"), res.get("L"), len(res["mesh_verts"]))
