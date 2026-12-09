import bpy
rig = bpy.data.objects["RC RIG BIPED Light"]
g = rig.RGC_Armature_GrupsProps[0]
def inf(): return [round(c.influence,3) for c in rig.pose.bones["rot_leg_L.001"].constraints] + [round(c.influence,3) for c in rig.pose.bones["ik_leg_L.002"].constraints]
def ev_inf():
    ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get()); return [round(c.influence,3) for c in ev.pose.bones["rot_leg_L.001"].constraints]
bpy.context.view_layer.update(); print("load", inf(), ev_inf(), g.leg_ik_fk_L)
g.leg_ik_fk_L = 0.0; bpy.context.view_layer.update(); print("attr set", g.leg_ik_fk_L, inf(), ev_inf())
rig.update_tag(); bpy.context.view_layer.update(); print("after tag", inf(), ev_inf())
bpy.context.scene.frame_set(2); print("frame_set", inf(), ev_inf())
for d in rig.animation_data.drivers:
    if 'rot_leg_L.001"].constraints["Copy Transforms.001"].influence' in d.data_path:
        print(d.data_path, d.driver.type, d.driver.expression, [(v.name, v.targets[0].data_path) for v in d.driver.variables], [(m.type) for m in d.modifiers], len(d.keyframe_points), d.evaluate(1))
