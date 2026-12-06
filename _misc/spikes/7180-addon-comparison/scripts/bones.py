import bpy,sys
p=sys.argv[sys.argv.index('--')+1]
if p.endswith('.blend'): bpy.ops.wm.open_mainfile(filepath=p,load_ui=False)
elif p.endswith('.glb'): bpy.ops.import_scene.gltf(filepath=p)
else: bpy.ops.import_scene.fbx(filepath=p)
for o in bpy.data.objects:
    if o.type=='ARMATURE':
        print("ARM",o.name,[b.name for b in o.data.bones if b.use_deform][:80])
