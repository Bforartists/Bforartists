import bpy, addon_utils, sys
r = addon_utils.enable("bl_ext.user_default.rig_creator", default_set=False, persistent=False)
print("ENABLED", r)
print([o for o in dir(bpy.ops.rgc) if not o.startswith("_")][:60])
print("has group", hasattr(bpy.types.Object, "RGC_Armature_GrupsProps"))
