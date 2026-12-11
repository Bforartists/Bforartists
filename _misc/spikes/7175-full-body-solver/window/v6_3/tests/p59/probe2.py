import bpy, numpy as np
a=bpy.data.actions.new("t"); o=bpy.data.objects[0]; o.animation_data_create(); o.animation_data.action=a
fc=a.fcurve_ensure_for_datablock(o,'pose.bones["t02"].rotation_quaternion',index=0)
print(fc, fc.group)
help(a.fcurve_ensure_for_datablock)
fc.keyframe_points.insert(1,0.5,options={'FAST'},keyframe_type='GENERATED'); print(fc.keyframe_points[0].type)
for n in ('FREE','ALIGNED','VECTOR','AUTO','AUTO_CLAMPED'):
    fc.keyframe_points[0].handle_left_type=n; x=np.zeros(1,dtype=np.int32); fc.keyframe_points.foreach_get('handle_left_type',x); print(n,x)
for n in ('CONSTANT','LINEAR','BEZIER'):
    fc.keyframe_points[0].interpolation=n; x=np.zeros(1,dtype=np.int32); fc.keyframe_points.foreach_get('interpolation',x); print(n,x)
x=np.zeros(1,dtype=np.int32); fc.keyframe_points.foreach_get('type',x); print('gen',x)
print(bpy.context.window_manager.windows[0].modal_operators if hasattr(bpy.context.window_manager.windows[0],'modal_operators') else 'no modal_operators')
