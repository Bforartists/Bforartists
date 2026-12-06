import bpy, sys
p = sys.argv[sys.argv.index("--") + 1]
with bpy.data.libraries.load(p, link=False) as (src, dst): dst.objects = list(src.objects)
rig = sorted([o for o in bpy.data.objects if o.type == 'ARMATURE'], key=lambda o: -len(o.data.bones))[0]
for b in rig.data.bones:
    if (not b.use_inherit_rotation) or b.inherit_scale != 'FULL' or not b.use_local_location:
        print("INH", b.name, "inherit_rot", b.use_inherit_rotation, "inherit_scale", b.inherit_scale, "local_loc", b.use_local_location, "deform", b.use_deform)
