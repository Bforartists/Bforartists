"""v5.7 review (regression fork): plain Blender, no puppet code. Is an unkeyed pose edit on an ANIMATED channel kept when an undo step lands on it after the frame was changed? (explains the 'hand' landing mismatches of r_q6r.py)"""
import sys; sys.dont_write_bytecode = True  # v5.7 review: Blender ignores PYTHONDONTWRITEBYTECODE; no .pyc next to the code under review
import sys, os, json, bpy
from mathutils import Quaternion
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[2]
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; AN = arm.name; bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode='POSE')
pb = arm.pose.bones["mixamorig:LeftArm"]; pb.rotation_mode = 'QUATERNION'; sc = bpy.context.scene
res = {}
for variant in ("frame changed between", "same frame"):
    sc.frame_set(1); pb.rotation_quaternion = (1, 0, 0, 0); pb.keyframe_insert("rotation_quaternion", frame=1); pb.rotation_quaternion = Quaternion((0, 0, 1), 0.5); pb.keyframe_insert("rotation_quaternion", frame=20)
    sc.frame_set(1); bpy.ops.ed.undo_push(message="keyed")
    pb = arm.pose.bones["mixamorig:LeftArm"]; pb.rotation_quaternion = Quaternion((1, 0, 0), 0.4); bpy.context.view_layer.update(); q_h = list(pb.rotation_quaternion); bpy.ops.ed.undo_push(message="H: unkeyed edit")
    if variant == "frame changed between": bpy.context.scene.frame_set(5)
    arm = bpy.data.objects[AN]; arm["probe"] = 1.0; arm.update_tag(); bpy.ops.ed.undo_push(message="X")
    bpy.ops.ed.undo(); arm = bpy.data.objects[AN]; pb = arm.pose.bones["mixamorig:LeftArm"]
    res[variant] = dict(frame_after_undo=bpy.context.scene.frame_current, quat_H=[round(x, 5) for x in q_h], quat_after_undo=[round(x, 5) for x in pb.rotation_quaternion], kept=max(abs(a - b) for a, b in zip(q_h, pb.rotation_quaternion)) < 1e-5)
    arm.animation_data_clear(); sc = bpy.context.scene
print("RES", json.dumps(res)); json.dump(res, open(os.path.join(OUT, "r_undo_frame.json"), "w"), indent=1)
