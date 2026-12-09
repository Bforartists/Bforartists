import bpy, sys, math
a = sys.argv[sys.argv.index("--") + 1:]
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
bpy.ops.wm.fbx_import(filepath=a[0])
for o in bpy.data.objects:
    if o.type == 'ARMATURE':
        act = o.animation_data.action if o.animation_data else None
        w = sum(b.use_deform for b in o.data.bones)
        print("PROBE", a[0].split("/")[-1], o.name, len(o.data.bones), "deform", w, "scale", tuple(round(x, 4) for x in o.scale), "rot", tuple(round(math.degrees(x)) for x in o.rotation_euler), "action", act.name if act else None, list(act.frame_range) if act else None, "first bones", [b.name for b in o.data.bones][:2])
print("PROBE meshes", [(o.name, len(o.data.vertices)) for o in bpy.data.objects if o.type == 'MESH'])
