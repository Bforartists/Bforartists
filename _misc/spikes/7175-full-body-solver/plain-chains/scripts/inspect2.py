import bpy
for an in ["MX RIG BIPED Light","META BIPED Light"]:
    ob=bpy.data.objects.get(an)
    if not ob: continue
    print("ARM",an, "rotmode", set(p.rotation_mode for p in ob.pose.bones))
    for b in ob.data.bones:
        if b.use_deform:
            print("  ",b.name,"| parent:",b.parent.name if b.parent else None,"| connect",b.use_connect,"| head",tuple(round(x,3) for x in b.head_local),"tail",tuple(round(x,3) for x in b.tail_local), "roll-axis x", tuple(round(x,2) for x in b.matrix_local.col[0][:3]))
for m in bpy.data.objects:
    if m.type=='MESH' and m.name in ("MX BIPED Light","RGF BIPED Light"):
        print("MESH",m.name,[g.name for g in m.vertex_groups], m.matrix_world.translation)
