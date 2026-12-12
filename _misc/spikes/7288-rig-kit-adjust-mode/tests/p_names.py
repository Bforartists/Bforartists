import bpy
for o in bpy.data.objects:
    if o.type == 'MESH':
        print("N", o.name, len(o.data.vertices), tuple(round(x, 3) for x in o.scale))
