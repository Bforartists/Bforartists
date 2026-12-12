import bpy
for o in bpy.data.objects:
    print("OBJ", o.type, o.name, [m.type for m in o.modifiers], len(o.vertex_groups) if o.type=='MESH' else '', "parent", o.parent.name if o.parent else None, tuple(round(x,2) for x in o.matrix_world.translation), o.hide_viewport, o.hide_get() if o.name in bpy.context.view_layer.objects else 'notinvl')
