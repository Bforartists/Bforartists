import bpy, sys
A=sys.argv[sys.argv.index("--")+1:]
ob=bpy.data.objects["CLOUD RIG BIPED Light"]; pr=ob.pose.bones["Properties"]
moved=[]
for p in ob.pose.bones:
    if any(abs(x)>1e-9 for x in p.location) or any(abs(a-b)>1e-9 for a,b in zip(p.rotation_quaternion,(1,0,0,0))) or any(abs(x)>1e-9 for x in p.rotation_euler) or any(abs(x-1)>1e-9 for x in p.scale): moved.append(p.name)
print("POSED CONTROLS IN STORED FILE", moved)
print("action", ob.animation_data.action.name if ob.animation_data and ob.animation_data.action else None)
for k in ("ik_left_arm","ik_right_arm","ik_left_leg","ik_right_leg","Spine_ik"): print("before",k,pr[k]); pr[k]=0.0
ob.update_tag(); bpy.context.view_layer.update()
for k in ("ik_left_arm","ik_right_arm","ik_left_leg","ik_right_leg","Spine_ik"): print("after",k,pr[k])
bpy.ops.wm.save_as_mainfile(filepath=A[0], check_existing=False)
