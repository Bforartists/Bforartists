"""DSP- display bones: rest offset vs the copied deform bone's rest; who uses them."""
import bpy, sys, os
sys.path.insert(0, os.path.dirname(__file__))
import rv_common as C
out = C.args()[0]
R = C.find_rig(); P = R.pose.bones
for pb in P:
    pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
bpy.context.view_layer.update()
res = []
for pb in P:
    if not pb.name.startswith("DSP-"):
        continue
    ct = [c for c in pb.constraints if c.type == 'COPY_TRANSFORMS']
    tgt = ct[0].subtarget if ct else None
    r = {"bone": pb.name, "target": tgt, "users_as_shape_transform": [p.name for p in P if p.custom_shape_transform == pb]}
    if tgt:
        tb = R.data.bones[tgt]
        r["rest_head_dsp_vs_target_mm"] = round((pb.bone.head_local - tb.head_local).length * 1000, 4)
        r["rest_tail_dsp_vs_target_mm"] = round((pb.bone.tail_local - tb.tail_local).length * 1000, 4)
        r["pose_head_vs_target_pose_head_mm"] = round((pb.head - P[tgt].head).length * 1000, 4)
        r["target_bbone_segments"] = tb.bbone_segments
        r["copy_transforms_follow_bbone"] = getattr(ct[0], "use_bbone_shape", None)
        r["target_pose_vs_rest_head_mm"] = round((P[tgt].head - tb.head_local).length * 1000, 4)
        r["target_pose_vs_rest_tail_mm"] = round((P[tgt].tail - tb.tail_local).length * 1000, 4)
    r["pose_vs_rest_head_mm"] = round((pb.head - pb.bone.head_local).length * 1000, 4)
    r["pose_vs_rest_tail_mm"] = round((pb.tail - pb.bone.tail_local).length * 1000, 4)
    res.append(r)
    print(r)
C.dump(res, out)
