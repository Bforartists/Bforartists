import bpy, addon_utils, sys
mode = sys.argv[sys.argv.index("--")+1]
if mode == "late":
    addon_utils.enable("bl_ext.user_default.rig_creator", default_set=False, persistent=False)
print("group registered:", hasattr(bpy.types.Object, "RGC_Armature_GrupsProps"))
rig = bpy.data.objects["RC RIG BIPED Light"]
bpy.context.view_layer.update()
ds = rig.animation_data.drivers
print("drivers", len(ds), "invalid", sum(1 for f in ds if not f.is_valid))
try:
    print("ik_fk_L", rig.RGC_Armature_GrupsProps[0].arm_ik_fk_L, rig.RGC_Armature_GrupsProps[0].leg_ik_fk_L)
except Exception as e: print("ERR", e)
