import bpy,sys,os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rt_common import *
import addon_utils
tgt,_=load_target('rigify'); src,_=load_source('mixamo_walk')
addon_utils.enable('bl_ext.user_default.retarget', default_set=True, persistent=False)
from bl_ext.user_default.retarget import operators as RO

RO.ConstrainToArmature.current_m='POSE'
for o in bpy.data.objects: o.select_set(False)
src.select_set(True); tgt.select_set(True); bpy.context.view_layer.objects.active=tgt
bpy.ops.object.mode_set(mode='POSE')
n0=sum(len(pb.constraints) for pb in tgt.pose.bones); b0=len(tgt.data.bones)
print("before",n0,b0)
print(bpy.ops.armature.retarget_constrain_to_armature(src_preset='Mixamo.py',trg_preset='Rigify_Controls.py'))
print("after",sum(len(pb.constraints) for pb in tgt.pose.bones),len(tgt.data.bones), [c.name for c in tgt.data.collections_all][-3:])
print([ (pb.name,[ (c.type,getattr(c,'subtarget',None)) for c in pb.constraints]) for pb in tgt.pose.bones if any(getattr(c,'target',None)==src for c in pb.constraints)][:5])
print([pb.name for pb in tgt.pose.bones if 'COPY' in ''.join(c.type for c in pb.constraints)][:5])
print([c.name for pb in tgt.pose.bones for c in pb.constraints if 'etarget' in c.name or 'KBS' in c.name][:5])

for o in bpy.data.objects: o.select_set(False)
tgt.select_set(True); bpy.context.view_layer.objects.active=tgt
bpy.context.scene.frame_start=1; bpy.context.scene.frame_end=42
print("bake",bpy.ops.armature.retarget_bake_constrained_actions())
print("act",tgt.animation_data and tgt.animation_data.action, [a.name for a in bpy.data.actions])
print("tgt mode",tgt.mode)
