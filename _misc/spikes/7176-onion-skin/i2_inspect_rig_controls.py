import bpy
rig=bpy.data.objects['rig']
ad=rig.animation_data
print("action",ad.action, len(ad.drivers))
print([b.name for b in rig.data.bones if 'ik' in b.name and not b.name.startswith(('MCH','ORG','DEF'))])
print(sum(b.name.startswith('DEF') for b in rig.data.bones))
for pb in rig.pose.bones:
    if pb.name in('foot_ik.L','torso','hips','upper_arm_ik.L','hand_ik.L','thigh_parent.L','chest'):
        print(pb.name, dict((k,pb[k]) for k in pb.keys() if not k.startswith('_')), pb.rotation_mode)
print(rig.pose_library if hasattr(rig,'pose_library') else '', [ (d.data_path, d.driver.type, d.driver.expression[:40]) for d in list(ad.drivers)[:5]])
print(any(d.driver.type=='SCRIPTED' and not d.driver.is_simple_expression for d in ad.drivers))
print(bpy.data.actions[:], bpy.context.scene.frame_current)
