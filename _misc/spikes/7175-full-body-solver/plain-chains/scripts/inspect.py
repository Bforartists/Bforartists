import bpy, sys
for ob in bpy.data.objects:
    print("OB", ob.name, ob.type, ob.parent.name if ob.parent else None, ob.hide_viewport, tuple(round(x,3) for x in ob.matrix_world.translation), tuple(round(x,3) for x in ob.scale))
    if ob.type=='ARMATURE':
        bs=ob.data.bones
        nd=sum(b.use_deform for b in bs)
        print("  ARM bones",len(bs),"deform",nd, "cons", sum(len(p.constraints) for p in ob.pose.bones), "drivers", len(ob.animation_data.drivers) if ob.animation_data else 0)
    if ob.type=='MESH':
        print("  MESH verts",len(ob.data.vertices),"vgroups",len(ob.vertex_groups),"mods",[ (m.type,getattr(m,'object',None) and m.object.name) for m in ob.modifiers])
