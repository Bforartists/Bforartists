import bpy, addon_utils, sys
r = addon_utils.enable("bl_ext.user_default.rig_creator", default_set=False, persistent=False)
print("ENABLE", r, hasattr(bpy.types.Object, "RGC_Armature_GrupsProps"))
ob = bpy.data.objects["RC RIG BIPED Light"]
dr = ob.animation_data.drivers
bad = sum(1 for d in dr if not d.is_valid)
print("DRIVERS", len(dr), "invalid", bad)
g = ob.RGC_Armature_GrupsProps[0] if hasattr(ob, "RGC_Armature_GrupsProps") and len(ob.RGC_Armature_GrupsProps) else None
print("GROUP", g is not None, g.arm_ik_fk_L if g else None, g.leg_ik_fk_L if g else None)
