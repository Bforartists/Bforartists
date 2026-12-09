import bpy, sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import measure_frozen as M
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
bpy.ops.wm.fbx_import(filepath="D:/LIBRARY/RIGS/Mixamo/xbot.fbx"); bpy.context.view_layer.update()
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; mesh = [o for o in bpy.data.objects if o.type == 'MESH'][0]
bpy.context.view_layer.objects.active = mesh
st = lambda: (bpy.context.view_layer.objects.active.name if bpy.context.view_layer.objects.active else None, {o.name: o.select_get() for o in bpy.data.objects})
print("ACT before", st())
meta, arr = M.collect(rig, log=lambda *x: None)
print("ACT after ", st(), "hash unchanged", meta["unchanged"])
