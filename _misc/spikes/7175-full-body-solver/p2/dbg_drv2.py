import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rigio import open_rig, find_armature, args
open_rig(args()[0]); rig = find_armature(); vl = bpy.context.view_layer
pb = rig.pose.bones
def infl():
    dg = bpy.context.evaluated_depsgraph_get(); r = rig.evaluated_get(dg)
    return r.pose.bones["DEF_thigh.L"].constraints["Copy Transforms.001"].influence, pb["DEF_thigh.L"].constraints["Copy Transforms.001"].influence, tuple(round(x, 3) for x in r.pose.bones["DEF_shin.L"].head)
print("A start", infl())
pb["IK_foot.L"]["IK"] = 0.0; vl.update(); print("B set0+update", infl())
pb["IK_foot.L"]["IK"] = 0.0; rig.update_tag(); vl.update(); print("C update_tag", infl())
pb["IK_foot.L"]["IK"] = 0.5; rig.update_tag(); vl.update(); print("D 0.5", infl())
pb["IK_foot.L"]["IK"] = 1.0; rig.update_tag(); vl.update(); print("E 1.0", infl())
for fc in rig.animation_data.drivers:
    if 'DEF_thigh.L' in fc.data_path and 'Copy Transforms.001' in fc.data_path:
        print("FC mods", [m.type for m in fc.modifiers], "keyframes", len(fc.keyframe_points))
