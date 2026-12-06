import bpy,sys,json,os
p=sys.argv[sys.argv.index('--')+1]
out={}
try:
    if p.lower().endswith('.blend'): bpy.ops.wm.open_mainfile(filepath=p,load_ui=False)
    elif p.lower().endswith('.fbx'): bpy.ops.import_scene.fbx(filepath=p)
    elif p.lower().endswith('.glb'): bpy.ops.import_scene.gltf(filepath=p)
except Exception as e:
    print("OPENFAIL",p,str(e)[:200]); sys.exit()
for o in bpy.data.objects:
    if o.type=='ARMATURE':
        ad=o.animation_data
        print("ARM",o.name,len(o.data.bones),"deform",sum(b.use_deform for b in o.data.bones),"cons",sum(len(pb.constraints) for pb in o.pose.bones),"action",ad.action.name if ad and ad.action else None, "scale",tuple(round(x,3) for x in o.scale),"ch",[c.name for c in o.children if c.type=='MESH'][:4])
print("ACTIONS",[(a.name,tuple(a.frame_range)) for a in bpy.data.actions][:8])
