import bpy, sys, json
out = sys.argv[sys.argv.index("--")+1]
rig = [o for o in bpy.data.objects if o.type=="ARMATURE" and o.name.startswith("MX RIG")][0]
pb = rig.pose.bones
names = ["mixamorig:Hips","mixamorig:LeftUpLeg","mixamorig:LeftLeg","mixamorig:LeftFoot","mixamorig:LeftToeBase","mixamorig:LeftToe_End"]
poses = {
 "rest": {},
 "ik_up": {("Ctrl_Foot_IK_Left","location"):(0,0,0.15), ("Ctrl_LegPole_IK_Left","location"):(0.1,0,0)},
 "ik_pitch": {("Ctrl_Foot_IK_Left","rotation_euler"):(-0.4,0,0),("Ctrl_Toe_IK_Left","rotation_euler"):(0.5,0,0)},
 "fk": {("Ctrl_Foot_IK_Left","ik_fk_switch"):1.0, ("Ctrl_UpLeg_FK_Left","rotation_euler"):(-0.5,0,0), ("Ctrl_Leg_FK_Left","rotation_euler"):(-0.7,0,0), ("Ctrl_Foot_FK_Left","rotation_euler"):(-0.3,0,0)},
 "hips": {("Ctrl_Hips","location"):(0,0.05,0), ("Ctrl_Hips_Free","rotation_euler"):(0,-0.3,0)},
}
res = {}
for pn, p in poses.items():
    for b in pb:
        b.location=(0,0,0); b.rotation_euler=(0,0,0); b.rotation_quaternion=(1,0,0,0); b.scale=(1,1,1)
        if "ik_fk_switch" in b.keys(): b["ik_fk_switch"]=0.0
    for (bn, prop), v in p.items():
        if prop=="ik_fk_switch": pb[bn][prop]=v
        else:
            pb[bn].rotation_mode='XYZ'; setattr(pb[bn], prop, v)
    bpy.context.view_layer.update()
    res[pn] = {n: [list(r) for r in (rig.matrix_world @ pb[n].matrix)] for n in names}
json.dump(res, open(out,"w"))
print("DUMP DONE")
