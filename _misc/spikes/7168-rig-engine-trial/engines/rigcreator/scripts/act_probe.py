import bpy
rig = bpy.data.objects["RC RIG LEG Single"]
rig.pose.bones["FKtoe.L.001"].rotation_quaternion=(1,0,0,0)
rig.pose.bones["FKtoe.L.001"].keyframe_insert("rotation_quaternion", frame=1)
act = rig.animation_data.action
print(type(act), [a for a in dir(act) if not a.startswith("_")][:60])
for l in act.layers:
    for st in l.strips:
        print(type(st), [a for a in dir(st) if not a.startswith("_")])
