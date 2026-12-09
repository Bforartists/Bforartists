import bpy, sys, time
p = sys.argv[sys.argv.index("--")+1]
t=time.time()
try:
    if p.lower().endswith(".fbx"):
        for o in list(bpy.data.objects): bpy.data.objects.remove(o)
        getattr(bpy.ops.wm,"fbx_import")(filepath=p) if hasattr(bpy.ops.wm,"fbx_import") else bpy.ops.import_scene.fbx(filepath=p)
    else:
        bpy.ops.wm.open_mainfile(filepath=p, load_ui=False, use_scripts=False)
    print("OPEN OK", p, time.time()-t)
except Exception as e:
    print("OPEN FAIL", p, str(e)[:200])
for o in bpy.data.objects:
    if o.type=='ARMATURE':
        print("ARM", o.name, len(o.data.bones), sum(b.use_deform for b in o.data.bones), tuple(o.scale), o.hide_viewport, o.hide_get() if bpy.context.view_layer.objects.get(o.name) else 'notinvl')
print("MESH", [(o.name, len(o.data.vertices)) for o in bpy.data.objects if o.type=='MESH'][:12])
