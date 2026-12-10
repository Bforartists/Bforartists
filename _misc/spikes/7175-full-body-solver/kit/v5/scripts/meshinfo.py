import bpy
for o in bpy.data.objects:
    if o.type == 'MESH': print("MESH", o.name, len(o.data.vertices), len(o.data.polygons), [m.type for m in o.modifiers], o.hide_viewport, o.hide_render)
    if o.type == 'ARMATURE': print("ARM", o.name, len(o.data.bones))
