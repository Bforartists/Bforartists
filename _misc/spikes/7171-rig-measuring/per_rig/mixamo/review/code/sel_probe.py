import bpy, sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import measure_frozen as M
a = sys.argv[sys.argv.index("--") + 1:]
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
bpy.ops.wm.fbx_import(filepath=a[0]); bpy.context.view_layer.update()
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
bpy.context.view_layer.objects.active = rig
sel = lambda: {o.name: o.select_get() for o in bpy.data.objects}
print("SEL before", sel(), "active", bpy.context.view_layer.objects.active.name)
meta, arr = M.collect(rig, log=lambda *x: None)
print("SEL after ", sel(), "active", bpy.context.view_layer.objects.active.name if bpy.context.view_layer.objects.active else None, "hash unchanged", meta["unchanged"])
# isolate: only the hide_viewport toggle, no measuring
m = [o for o in bpy.data.objects if o.type == 'MESH']
for o in m: o.select_set(True)
print("SEL reset ", sel())
for o in m: o.hide_viewport = True
bpy.context.view_layer.update()
for o in m: o.hide_viewport = False
bpy.context.view_layer.update()
print("SEL after hide_viewport on/off only", sel())
