import bpy, sys, json
out = sys.argv[sys.argv.index("--")+1]
r = {}
r["objects"] = [(o.name, o.type, o.parent.name if o.parent else None, o.hide_viewport) for o in bpy.data.objects if o.type in ("ARMATURE","MESH") ]
rig = [o for o in bpy.data.objects if o.type=="ARMATURE" and o.name.startswith("MX RIG")][0]
r["rig"] = rig.name
r["rig_keys"] = list(rig.data.keys())
r["rig_obj_keys"] = list(rig.keys())
pb = rig.pose.bones
r["bones"] = [(b.name, b.parent.name if b.parent else None, b.use_deform, [c.bl_idname if hasattr(c,'bl_idname') else c.type for c in pb[b.name].constraints]) for b in rig.data.bones]
r["collections"] = {c.name:(c.is_visible,[b.name for b in c.bones]) for c in rig.data.collections_all}
r["props"] = {b.name: {k: b[k] for k in b.keys() if isinstance(b[k], (int,float))} for b in pb if len(b.keys())}
r["anim"] = [rig.animation_data.action.name if rig.animation_data and rig.animation_data.action else None]
r["actions"]=[a.name for a in bpy.data.actions]
r["texts"]=[t.name for t in bpy.data.texts]
r["meshes"]=[(o.name,[m.type for m in o.modifiers],len(o.data.vertices),len(o.vertex_groups)) for o in bpy.data.objects if o.type=="MESH" and o.find_armature()==rig]
json.dump(r, open(out,"w"), indent=1, default=str)
print("INSPECT DONE")
