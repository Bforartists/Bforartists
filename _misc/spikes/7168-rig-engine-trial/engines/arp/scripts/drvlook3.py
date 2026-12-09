import bpy
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
for val in (0.0,0.5,1.0):
    rig.pose.bones["c_foot_ik.l"]["ik_fk_switch"]=val
    rig.update_tag(); bpy.context.view_layer.update()
    e=rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    print("EV",val,[ (b,c,round(e.pose.bones[b].constraints[c].influence,3)) for b,c in (("thigh.l","rotIK"),("leg.l","locIK"),("foot.l","rotIK"),("foot.l","rotFK"),("thigh.l","rotFK"),("toes_01.l","ik_rot"))])
