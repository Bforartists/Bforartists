import bpy, sys
out = sys.argv[sys.argv.index("--")+1]
rig = [o for o in bpy.data.objects if o.type=="ARMATURE" and o.name.startswith("MX RIG")][0]
n = 0
for fc in list(rig.animation_data.drivers):
    if "custom_shape_scale" in fc.data_path:
        rig.animation_data.drivers.remove(fc); n += 1
print("REMOVED", n, "left", len(rig.animation_data.drivers))
bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
