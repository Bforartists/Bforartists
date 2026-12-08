import bpy, addon_utils, sys
print("REPOS", [(r.name, r.use_remote_url, r.directory) for r in bpy.context.preferences.extensions.repos])
for modname in ("bl_ext.user_default.mixamo_rig",):
    try:
        m = addon_utils.enable(modname, default_set=True, persistent=False)
        print("ENABLED", modname, m)
    except Exception as e:
        print("FAIL", e)
print("OPS", [o for o in dir(bpy.ops.mr)], [o for o in dir(bpy.ops.pose) if "mr_" in o])
print("PROPS", hasattr(bpy.types.Scene, "mix_source_armature"))
