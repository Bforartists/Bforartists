import bpy, math
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
pb = rig.pose.bones
ik = pb["ik_hand.L"]
def d(): 
    bpy.context.view_layer.update(); return [round(x,4) for x in pb["DEF-hand.L"].head]
pb["spine_3"].rotation_euler=(math.radians(25),0,0)
print("A", d())
ik["parent"]=1; print("B no tag", d())
rig.update_tag(); print("C tag object", d())
ik["parent"]=2; rig.update_tag(refresh={'OBJECT'}); print("D tag OBJECT", d())
ik["parent"]=0; rig.update_tag(refresh={'DATA'}); print("E tag DATA", d())
ik["parent"]=1; rig.update_tag(refresh={'OBJECT','DATA','TIME'}); print("F tag all", d())
ik["parent"]=0; print("G nothing", d())
ik["parent"]=1; bpy.context.view_layer.depsgraph.update(); print("H depsgraph.update", d())
ik["parent"]=0; rig.pose.bones["root"].location=rig.pose.bones["root"].location; print("I touch", d())
