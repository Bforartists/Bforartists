"""Review: does setting the Spine_ik property and a view layer update re-evaluate the switch drivers (headless, scripts off)?"""
import bpy, math
ob = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith("CLOUD RIG")); pb = ob.pose.bones; vl = bpy.context.view_layer; sc = bpy.context.scene
k = pb["FK-Spine"].constraints["Copy Transform (IK)"]
def st(tag): print("DRV %-40s Spine_ik %.2f influence %.3f  Chest z-axis %s" % (tag, pb["Properties"]["Spine_ik"], k.influence, tuple(round(v, 4) for v in pb["Chest"].matrix.col[2][:3])))
pb["FK-Spine"].rotation_euler = (math.radians(20), 0, 0); sc.frame_set(1); vl.update(); st("FK-Spine X 20, stored")
pb["Properties"]["Spine_ik"] = 0.0; vl.update(); st("prop 0 + vl.update")
ob.update_tag(); vl.update(); st("+ ob.update_tag + vl.update")
pb["Properties"]["Spine_ik"] = 1.0; vl.update(); st("prop 1 + vl.update")
pb["Properties"].location = pb["Properties"].location; vl.update(); st("+ channel touch + vl.update")
pb["Properties"]["Spine_ik"] = 0.0; sc.frame_set(1); st("prop 0 + frame_set")
