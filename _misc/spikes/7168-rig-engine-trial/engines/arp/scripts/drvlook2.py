import bpy
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
bpy.context.view_layer.update()
e=rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
for b,c in (("thigh.l","rotIK"),("leg.l","locIK"),("toes_01.l","ik_rot"),("thigh.l","locIK")):
    try: print("EV",b,c,"orig",rig.pose.bones[b].constraints[c].influence,"eval",e.pose.bones[b].constraints[c].influence)
    except Exception as ex: print("EV",b,c,ex)
print("EV ikfk", rig.pose.bones["c_foot_ik.l"]["ik_fk_switch"])
for b in ("thigh.l","leg.l","foot.l","toes_01.l"):
    print("EV cons",b,[(c.name,c.type,round(e.pose.bones[b].constraints[c.name].influence,2)) for c in rig.pose.bones[b].constraints])
