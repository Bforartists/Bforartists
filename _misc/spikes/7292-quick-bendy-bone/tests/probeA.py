import bpy
for o in bpy.data.objects: print(o.type, o.name, o.parent.name if o.parent else None)
a=[o for o in bpy.data.objects if o.type=='ARMATURE'][0]
print(len(a.data.bones), [ (b.name, b.parent.name if b.parent else None, b.use_connect) for b in a.data.bones][:60])
