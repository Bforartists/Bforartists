import bpy, sys, json
out = sys.argv[sys.argv.index("--") + 1]
res = {"objects": []}
for o in bpy.data.objects:
    d = {"name": o.name, "type": o.type, "parent": o.parent.name if o.parent else None,
         "mw": [list(r) for r in o.matrix_world], "hide_vp": o.hide_viewport}
    if o.type == 'MESH':
        d["verts"] = len(o.data.vertices)
        d["mods"] = [(m.name, m.type, m.show_viewport, getattr(m, "use_deform_preserve_volume", None),
                      getattr(m, "object", None) and m.object.name) for m in o.modifiers]
        d["vgroups"] = len(o.vertex_groups)
        d["shape_keys"] = bool(o.data.shape_keys)
    if o.type == 'ARMATURE':
        d["bones"] = {b.name: {"head": list(b.head_local), "tail": list(b.tail_local), "deform": b.use_deform,
                               "parent": b.parent.name if b.parent else None} for b in o.data.bones
                      if b.use_deform or o.name.startswith("META")}
    res["objects"].append(d)
json.dump(res, open(out, "w"), indent=1)
