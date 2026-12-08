import bpy, addon_utils, sys
print("REPOS",[ (r.module,r.directory) for r in bpy.context.preferences.extensions.repos])
for m in ("bl_ext.user_default.cloudrig","cloudrig"):
    try:
        addon_utils.enable(m, default_set=True, persistent=False); print("ENABLED",m, m in bpy.context.preferences.addons); break
    except Exception as e: print("ERR",m,e)
print([o for o in dir(bpy.ops.object) if 'cloud' in o][:10], [o for o in dir(bpy.ops.pose) if 'cloud' in o][:10])
print([o for o in dir(bpy.ops.armature) if 'cloud' in o][:10])
