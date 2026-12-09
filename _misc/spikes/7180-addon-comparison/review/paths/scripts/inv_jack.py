import bpy
bpy.ops.wm.open_mainfile(filepath=r"D:\LIBRARY\RIGS\Body Mechanics Rigs CC0.blend", load_ui=False)
for o in bpy.data.objects:
    print("OBJ",o.name,o.type,o.parent.name if o.parent else None,[m.type for m in getattr(o,'modifiers',[])], len(o.data.vertices) if o.type=='MESH' else '', o.users_scene[0].name if o.users_scene else None, o.hide_viewport, o.hide_get() if o.users_scene else None)
r=bpy.data.objects['Jack Controls']
for pb in r.pose.bones:
    n=pb.name
    if any(s in n for s in ('hand','foot','forearm','upper_arm','shin','thigh','torso','hips','chest')) and n.endswith('.L') or n in('torso','hips','chest'):
        print("PB",n,pb.bone.use_connect,[ (c.type, getattr(c,'subtarget',''), round(c.influence,2)) for c in pb.constraints][:4], pb.rotation_mode, tuple(pb.lock_location), pb.custom_shape is not None, [k for k in pb.keys()][:6])
print("SCENES",[s.name for s in bpy.data.scenes], bpy.context.scene.frame_start, bpy.context.scene.frame_end, bpy.context.scene.render.fps)
