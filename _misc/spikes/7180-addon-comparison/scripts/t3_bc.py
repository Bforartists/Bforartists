import bpy,sys,os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rt_common import *
sys.path.insert(0, r"D:\bfa_spikes_work\7180-addon-comparison\addons\pr7088_boneforge_parent")
from boneforge.autorig import rig_build
arm=bpy.data.armatures.new("BCrig"); ob=bpy.data.objects.new("BCrig",arm); bpy.context.collection.objects.link(ob)
bpy.context.view_layer.objects.active=ob; ob.select_set(True)
try:
    plan=rig_build.build_control_rig(ob)
except Exception as e:
    import traceback; traceback.print_exc()
print("BONES",len(ob.data.bones))
print([ (b.name,b.use_deform, b.parent.name if b.parent else None) for b in ob.data.bones][:200])
print("cons",sum(len(pb.constraints) for pb in ob.pose.bones),"dims",ob.dimensions)
