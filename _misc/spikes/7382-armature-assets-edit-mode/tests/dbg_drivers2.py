import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
bpy.context.view_layer.objects.active=None
src=[o for o in bpy.data.objects if o.type=='ARMATURE' and o.name.startswith("RIG")][0]
fc=[f for f in src.animation_data.drivers if f.data_path.startswith('pose.bones["MCH-thigh_parent.L"]')][0]
print(fc.data_path, fc.array_index)
rig=bpy.data.objects.new("T", bpy.data.armatures.new("T"))
try:
    r=rig.driver_add(fc.data_path, fc.array_index); print("with index ok", r)
except Exception as e: print("with index FAIL", e)
rig.animation_data_clear()
try:
    r=rig.driver_add(fc.data_path); print("no index ok", r)
except Exception as e: print("no index FAIL", e)
