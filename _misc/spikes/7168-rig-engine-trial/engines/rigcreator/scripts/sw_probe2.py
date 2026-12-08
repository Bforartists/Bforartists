import bpy
rig = bpy.data.objects["RC RIG BIPED Light"]
g = rig.RGC_Armature_GrupsProps[0]
def ev_inf():
    ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get()); return [round(c.influence,3) for c in ev.pose.bones["rot_leg_L.001"].constraints]
bpy.context.view_layer.update(); print("load", ev_inf())
p = rig.path_resolve('["RGC_Armature_GrupsProps"][0]'); print(type(p))
p["leg_ik_fk_L"] = 0.0; print("rna value", g.leg_ik_fk_L)
rig.update_tag(); bpy.context.view_layer.update(); print("raw set+tag", ev_inf())
g.leg_ik_fk_L = 1.0; rig.update_tag(); bpy.context.view_layer.update(); print("rna 1", ev_inf())
g["leg_ik_fk_L"] = 0.0; rig.update_tag(); bpy.context.view_layer.update(); print("rna item 0", ev_inf())
