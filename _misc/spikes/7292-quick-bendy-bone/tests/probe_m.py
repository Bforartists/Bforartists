import bpy
for o in bpy.data.objects: print(o.type, o.name, len(o.data.vertices) if o.type=='MESH' else '', tuple(round(x,2) for x in o.dimensions), o.parent.name if o.parent else None)
