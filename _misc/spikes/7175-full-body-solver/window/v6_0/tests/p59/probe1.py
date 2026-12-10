import bpy, sys, json
print("VERSION", bpy.app.version_string)
ob=[o for o in bpy.data.objects if o.type=='ARMATURE'][0]
print(ob.name, [ (b.name, b.rotation_mode) for b in ob.pose.bones][:14], ob.animation_data)
print("loc", ob.location, ob.scale, [o.name for o in bpy.data.objects])
w=bpy.context.window_manager.windows
print("windows", len(w), hasattr(bpy.types.Window,'modal_operators'))
act=bpy.data.actions.new("t"); print([a for a in dir(act) if not a.startswith('_')])
ob.animation_data_create(); ob.animation_data.action=act
pb=ob.pose.bones['t02']
pb.rotation_mode='QUATERNION'
pb.keyframe_insert('rotation_quaternion', frame=1); pb.rotation_quaternion=(0.9,0.1,0,0); pb.keyframe_insert('rotation_quaternion', frame=10, options={'INSERTKEY_NEEDED'} if False else set())
pb["contact"]=0.0
pb.keyframe_insert('["contact"]', frame=5)
for fc in act.layers[0].strips[0].channelbags[0].fcurves:
    print(fc.data_path, fc.array_index, len(fc.keyframe_points))
fc=act.layers[0].strips[0].channelbags[0].fcurves[0]
import numpy as np
n=len(fc.keyframe_points)
a=np.zeros(n,dtype=np.int32)
try:
    fc.keyframe_points.foreach_get('type',a); print("type foreach ok",a)
except Exception as e: print("type foreach fail",e)
co=np.zeros(n*2); fc.keyframe_points.foreach_get('co',co); print(co)
for nm in ('handle_left','handle_right'):
    h=np.zeros(n*2); fc.keyframe_points.foreach_get(nm,h); print(nm,h)
ht=np.zeros(n,dtype=np.int32)
try: fc.keyframe_points.foreach_get('handle_left_type',ht); print('hlt ok',ht)
except Exception as e: print("hlt fail",e)
# standalone action
t=bpy.data.actions.new("tmp")
sl=t.slots.new(id_type='OBJECT', name='x'); ly=t.layers.new('L'); st=ly.strips.new(type='KEYFRAME'); cb=st.channelbag(sl, ensure=True)
f2=cb.fcurves.new('foo',index=0); f2.keyframe_points.add(2); f2.keyframe_points.foreach_set('co',[1,0,10,5]); f2.update(); print("tmp eval", f2.evaluate(5))
print("key type enum", [k.type for k in fc.keyframe_points])
