import bpy,sys
print("VER",bpy.app.version_string)
import addon_utils
print([m.__name__ for m in addon_utils.modules() if 'rigify' in m.__name__])
try:
    r=bpy.ops.preferences.addon_enable(module="rigify"); print("enable",r)
except Exception as e: print("ERR",e)
import rigify; print(rigify.__file__)
