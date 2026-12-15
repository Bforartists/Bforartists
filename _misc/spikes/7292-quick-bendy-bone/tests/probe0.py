import bpy, sys
print("VER", bpy.app.version_string, bpy.app.build_branch)
a = bpy.data.armatures.new("a")
print([p for p in dir(a.edit_bones) if not p.startswith("_")])
ob = bpy.data.objects.new("o", a); bpy.context.collection.objects.link(ob)
bpy.context.view_layer.objects.active = ob
bpy.ops.object.mode_set(mode='EDIT')
eb = a.edit_bones.new("b")
print([p for p in dir(eb) if "bbone" in p])
print([p for p in dir(a.collections) if not p.startswith("_")])
print(bpy.app.build_platform, hasattr(bpy.types, "Armature"))
