import json
R = json.load(open('code/maps/rigify__biped_light.json'))
m = {"format": 2, "engine": "mixamo", "subject": "biped_light",
 "note": "First draft map of the Mixamo control rig light biped, written from rig_inspect.txt and the reviewed facts. Deform bones are the plain mixamorig chain.",
 "armature": "MX RIG BIPED Light", "meshes": ["MX BIPED Light"]}
mx = {"hips":"Hips","spine1":"Spine","spine2":"Spine1","spine3":"Spine2","neck":"Neck","head":"Head"}
J = {}
def box(k): return R['joints'][k].get('box_rad')
for k,b in mx.items():
    J[k] = {"parent": R['joints'][k]['parent'], "bone": "mixamorig:"+b, "end":"head", "kind":"ball", "box_rad": box(k)}
J['head_end'] = {"parent":"head","bone":"mixamorig:HeadTop_End","end":"tail","kind":"tip"}
for s,S,p in (("L","Left","L"),("R","Right","R")):
    P = lambda n: n+"_"+s
    for j,b in (("clav","Shoulder"),("uarm","Arm"),("hand","Hand"),("thigh","UpLeg"),("foot","Foot")):
        r = R['joints'][P(j)]
        J[P(j)] = {"parent": r['parent'], "bone": "mixamorig:"+S+b, "end":"head", "kind":"ball", "box_rad": r['box_rad']}
        if 'rule' in r: J[P(j)]['rule'] = r['rule']
    J[P('farm')] = {"parent":P('uarm'),"bone":"mixamorig:"+S+"ForeArm","end":"head","kind":"hinge","hinge":{"axis":"chain_normal","child":P('hand'),"bend_deg":[0,150]}}
    J[P('shin')] = {"parent":P('thigh'),"bone":"mixamorig:"+S+"Leg","end":"head","kind":"hinge","hinge":{"axis":"chain_normal","child":P('foot'),"bend_deg":[0,150]}}
    J[P('toe')] = {"parent":P('foot'),"bone":"mixamorig:"+S+"ToeBase","end":"head","kind":"hinge","hinge":{"axis":"bone_x","range_rad":[-0.8,0.8]}}
    J[P('hand_end')] = {"parent":P('hand'),"bone":"mixamorig:"+S+"Hand","end":"tail","kind":"tip"}
    J[P('toe_end')] = {"parent":P('toe'),"bone":"mixamorig:"+S+"Toe_End","end":"tail","kind":"tip"}
m['joints'] = J
m['frame'] = R['frame']; m['size'] = R['size']
mf = {"mixamorig:HeadTop_End":"head","mixamorig:LeftToe_End":"toe_L","mixamorig:RightToe_End":"toe_R"}
for k,v in mx.items(): mf["mixamorig:"+v]=k
for s,S in (("L","Left"),("R","Right")):
    for j,b in (("clav","Shoulder"),("uarm","Arm"),("farm","ForeArm"),("hand","Hand"),("thigh","UpLeg"),("shin","Leg"),("foot","Foot"),("toe","ToeBase")):
        mf["mixamorig:"+S+b] = j+"_"+s
m['mesh_follow']=mf
fk = {"hips":"Ctrl_Hips_Free","spine1":"Ctrl_Spine","spine2":"Ctrl_Spine1","spine3":"Ctrl_Spine2","neck":"Ctrl_Neck","head":"Ctrl_Head"}
F = {k:{"control":v,"gain":1.0} for k,v in fk.items()}
limbs = {}
for s,S in (("L","Left"),("R","Right")):
    for j,c in (("clav","Ctrl_Shoulder_"),("uarm","Ctrl_Arm_FK_"),("farm","Ctrl_ForeArm_FK_"),("hand","Ctrl_Hand_FK_"),("thigh","Ctrl_UpLeg_FK_"),("shin","Ctrl_Leg_FK_"),("foot","Ctrl_Foot_FK_"),("toe","Ctrl_Toe_FK_")):
        F[j+"_"+s] = {"control": c+S, "gain":1.0}
    limbs["arm_"+s] = {"joints":["uarm_"+s,"farm_"+s,"hand_"+s],
      "switch":{"bone":"Ctrl_Hand_IK_"+S,"prop":"ik_fk_switch","fk":1.0,"ik":0.0},
      "ik":{"target":{"control":"Ctrl_Hand_IK_"+S,"joint":"hand_"+s},"pole":{"control":"Ctrl_ArmPole_IK_"+S},"extra":{}}}
    limbs["leg_"+s] = {"joints":["thigh_"+s,"shin_"+s,"foot_"+s,"toe_"+s],
      "switch":{"bone":"Ctrl_Foot_IK_"+S,"prop":"ik_fk_switch","fk":1.0,"ik":0.0},
      "ik":{"target":{"control":"Ctrl_Foot_IK_"+S,"joint":"foot_"+s},"pole":{"control":"Ctrl_LegPole_IK_"+S},"extra":{"toe_"+s:{"control":"Ctrl_Toe_IK_"+S,"gain":1.0}}}}
m['fk']=F
m['translate']={"control":"Ctrl_Hips","anchor":"hips"}
m['limbs']=limbs
m['pins']=R['pins']; m['solver']=R['solver']; m['roles']=R['roles']; m['scenarios']=R['scenarios']
m['ik_stretch']={"how_off":"Mixamo control rig: no stretch. IK constraints have use_stretch off, chain 2, ik_stretch 0 on every bone; nothing to switch off.","off":[{"type":"constraints_use_stretch","value":False},{"type":"ik_chain_bones_ik_stretch","value":0.0}],"report":[]}
json.dump(m, open('mixamo__biped_light.json','w'), indent=1)
