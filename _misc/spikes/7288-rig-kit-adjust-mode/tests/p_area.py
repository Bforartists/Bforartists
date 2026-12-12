import bpy
print("AREA", [k for k in bpy.types.Area.bl_rna.properties.keys() if "menu" in k or "show" in k])
