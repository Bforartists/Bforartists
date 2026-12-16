"""R0: what is in each subject file (objects, matrices, vertex counts, modifiers). Read only, nothing saved."""
import bpy, sys, json, os
out = sys.argv[sys.argv.index("--") + 1]
dg = bpy.context.evaluated_depsgraph_get()
res = dict(file=os.path.basename(bpy.data.filepath), objects=[])
for o in bpy.data.objects:
    d = dict(name=o.name, type=o.type, in_scene=o.name in bpy.context.scene.objects,
             loc=[round(x, 5) for x in o.matrix_world.translation],
             rot_scale_identity=all(abs(o.matrix_world.to_3x3()[i][j] - (1.0 if i == j else 0.0)) < 1e-6 for i in range(3) for j in range(3)),
             modifiers=[m.type for m in o.modifiers], parent=o.parent.name if o.parent else None)
    if o.type == 'MESH':
        d["verts_base"] = len(o.data.vertices)
        if d["in_scene"]:
            ev = o.evaluated_get(dg)
            d["verts_eval"] = len(ev.data.vertices)
    if o.type == 'ARMATURE':
        d["bones"] = len(o.data.bones)
        d["data_props"] = list(o.data.keys())
    res["objects"].append(d)
json.dump(res, open(out, "w"), indent=1)
print("R0", res["file"], [(o["name"], o["type"], o.get("verts_eval")) for o in res["objects"]])
