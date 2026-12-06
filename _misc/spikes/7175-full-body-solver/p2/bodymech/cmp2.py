import bpy
bpy.ops.wm.open_mainfile(filepath=r"C:\3D_Stuff\bfa_spikes\7175-full-body-solver\p2\work\bodymech.blend", load_ui=False, use_scripts=False)
print("CMP scenes", [(s.name, [vl.name for vl in s.view_layers]) for s in bpy.data.scenes], "active", bpy.context.scene.name)
def walk(lc, d=0):
    print("CMP", "  "*d, lc.name, "exclude", lc.exclude, "hide_viewport", lc.hide_viewport, "coll.hide_viewport", lc.collection.hide_viewport, "objs", len(lc.collection.objects), [o.name for o in lc.collection.objects if o.type!='MESH' or 'WGT' not in o.name][:8])
    for c in lc.children: walk(c, d+1)
walk(bpy.context.view_layer.layer_collection)
