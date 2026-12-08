import bpy, sys, json
out = sys.argv[sys.argv.index("--") + 1]
r = {"objects": {}, "armatures": {}}
for o in bpy.data.objects:
    r["objects"].setdefault(o.type, []).append(o.name)
cs = [o.name for o in bpy.data.objects if o.name.startswith("cs_")]
r["cs_count"] = len(cs)
used = set()
for o in bpy.data.objects:
    if o.type == 'ARMATURE':
        for pb in o.pose.bones:
            if pb.custom_shape: used.add(pb.custom_shape.name)
        a = o.data
        r["armatures"][o.name] = {"bones": len(a.bones), "deform": sum(b.use_deform for b in a.bones),
            "constraints": sum(len(pb.constraints) for pb in o.pose.bones),
            "collections": [c.name for c in a.collections_all],
            "drivers_obj": len(o.animation_data.drivers) if o.animation_data else 0,
            "drivers_data": len(a.animation_data.drivers) if a.animation_data else 0,
            "parent": o.parent.name if o.parent else None, "scale": list(o.scale), "loc": list(o.location),
            "custom_props": list(o.keys())[:30]}
r["cs_used_by_rig"] = len(used)
r["cs_unused"] = len([n for n in cs if n not in used])
r["texts"] = [t.name for t in bpy.data.texts]
r["actions"] = [a.name for a in bpy.data.actions]
r["meshes"] = {o.name: {"verts": len(o.data.vertices), "mods": [(m.type, m.show_viewport) for m in o.modifiers], "parent": o.parent.name if o.parent else None, "groups": len(o.vertex_groups)} for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith("cs_")}
r["collections"] = [c.name for c in bpy.data.collections]
json.dump(r, open(out, "w"), indent=1)
