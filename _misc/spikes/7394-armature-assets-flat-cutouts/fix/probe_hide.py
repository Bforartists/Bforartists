import bpy
arm=bpy.data.armatures.new("a"); ob=bpy.data.objects.new("a",arm); bpy.context.scene.collection.objects.link(ob)
bpy.context.view_layer.objects.active=ob; ob.select_set(True); bpy.ops.object.mode_set(mode='EDIT')
for n in ("fk","ik"):
    e=arm.edit_bones.new(n); e.head=(0,0,0); e.tail=(0,0,1)
bpy.ops.object.mode_set(mode='OBJECT')
ob.pose.bones["ik"]["ik"]=1.0
for n,ex in (("fk","v > 0.999"),):
    fc=ob.driver_add('pose.bones["%s"].hide'%n); d=fc.driver; d.type='SCRIPTED'; d.expression=ex
    v=d.variables.new(); v.name="v"; v.type='SINGLE_PROP'; v.targets[0].id=ob; v.targets[0].data_path='pose.bones["ik"]["ik"]'
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
def st(): 
    e=ob.evaluated_get(bpy.context.evaluated_depsgraph_get()); return (ob.pose.bones["fk"].hide, e.pose.bones["fk"].hide)
print("P ik=1",st(), fc.driver.is_simple_expression, fc.driver.is_valid)
ob.pose.bones["ik"]["ik"]=0.0; ob.update_tag(); bpy.context.view_layer.update(); print("P ik=0",st())
ob.pose.bones["ik"]["ik"]=1.0; ob.update_tag(); bpy.context.view_layer.update(); print("P ik=1",st())
