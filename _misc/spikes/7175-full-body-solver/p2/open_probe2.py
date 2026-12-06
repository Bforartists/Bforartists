import bpy, sys
p = sys.argv[sys.argv.index("--") + 1]
try:
    with bpy.data.libraries.load(p, link=False) as (src, dst):
        print("available objects", len(src.objects), "armatures", len(src.armatures), "meshes", len(src.meshes), "texts", len(src.texts), "actions", len(src.actions))
        dst.objects = list(src.objects)
    print("loaded objects", len(bpy.data.objects), [o.name for o in bpy.data.objects if o.type=='ARMATURE'][:5])
except Exception as e:
    print("LOAD FAIL", str(e)[:200])
