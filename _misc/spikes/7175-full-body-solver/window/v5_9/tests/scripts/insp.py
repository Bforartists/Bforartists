"""review v5.7: inventory of the meshes of a rig file (modifiers, vertex counts, parenting, hidden, vertex groups vs armature bones). bforartists -b <copy> --python insp.py -- <code> <kind> <out> <tag>"""
import sys, os, json, bpy
A = sys.argv[sys.argv.index("--") + 1:]; OUT, TAG = A[2], A[3]
res = dict(tag=TAG, objects=[])
dg = bpy.context.evaluated_depsgraph_get()
for o in bpy.data.objects:
    d = dict(name=o.name, type=o.type, parent=o.parent.name if o.parent else None, parent_type=o.parent_type, parent_bone=o.parent_bone, hide_viewport=o.hide_viewport, hide_get=o.hide_get() if o.name in bpy.context.view_layer.objects else "not in view layer", hide_render=o.hide_render, library=bool(o.library), override=bool(o.override_library))
    if o.type == 'MESH':
        ev = o.evaluated_get(dg); d.update(verts=len(o.data.vertices), polys=len(o.data.polygons), eval_verts=len(ev.data.vertices), vgroups=len(o.vertex_groups), modifiers=[(m.type, m.name, getattr(m, 'levels', None), m.show_viewport) for m in o.modifiers])
    if o.type == 'ARMATURE':
        d.update(bones=len(o.data.bones), deform=len([b for b in o.data.bones if b.use_deform]), rig_id="rig_id" in o.data, constraints_ik=sum(1 for pb in o.pose.bones for c in pb.constraints if c.type == 'IK'))
    res["objects"].append(d)
json.dump(res, open(os.path.join(OUT, "insp_%s.json" % TAG), "w"), indent=1)
for d in res["objects"]:
    if d["type"] in ("MESH", "ARMATURE"): print(TAG, json.dumps(d))
