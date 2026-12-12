import bpy
m=[o for o in bpy.data.objects if o.type=='MESH' and o.name.startswith('RGF')][0]
print("MESH",m.name,len(m.data.vertices))
print("GROUPS",[g.name for g in m.vertex_groups])
print("OBJS",[(o.name,o.type) for o in bpy.data.objects])
