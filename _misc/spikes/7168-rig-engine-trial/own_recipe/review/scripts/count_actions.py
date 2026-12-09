import bpy
print("ACTIONS", len(bpy.data.actions), [o.name for o in bpy.data.objects], [(o.name, bool(o.animation_data and o.animation_data.action)) for o in bpy.data.objects])
