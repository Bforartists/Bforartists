import json
def box(v): return [[-v]*3,[v]*3]
J={}; FK={}; MF={}
J["hips"]=dict(parent=None,bone="DEF-Hips",end="head",kind="ball",box_rad=box(3.0))
J["spine1"]=dict(parent="hips",bone="DEF-Spine",end="head",kind="ball",box_rad=box(0.45))
J["spine2"]=dict(parent="spine1",bone="DEF-Chest",end="head",kind="ball",box_rad=box(0.45))
NK=[[-0.6,-0.8,-0.6],[0.6,0.8,0.6]]
J["neck"]=dict(parent="spine2",bone="DEF-Neck",end="head",kind="ball",box_rad=NK)
J["head"]=dict(parent="neck",bone="DEF-Head",end="head",kind="ball",box_rad=NK)
J["head_end"]=dict(parent="head",bone="DEF-Head",end="tail",kind="tip")
for s in "LR":
    J["clav_"+s]=dict(parent="spine2",bone="DEF-Shoulder."+s,end="head",kind="ball",box_rad=box(0.4))
    J["uarm_"+s]=dict(parent="clav_"+s,bone="DEF-UpperArm_1."+s,end="head",kind="ball",box_rad=box(2.2))
    J["farm_"+s]=dict(parent="uarm_"+s,bone="DEF-Forearm_1."+s,end="head",kind="hinge",hinge=dict(axis="chain_normal",child="hand_"+s,bend_deg=[0,150]))
    J["hand_"+s]=dict(parent="farm_"+s,bone="DEF-Hand."+s,end="head",kind="ball",box_rad=box(1.2))
    J["hand_end_"+s]=dict(parent="hand_"+s,bone="DEF-Hand."+s,end="tail",kind="tip")
    J["thigh_"+s]=dict(parent="hips",bone="DEF-Thigh_1."+s,end="head",kind="ball",box_rad=[[-2.0,-1.0,-1.4],[1.2,1.0,1.4]])
    J["shin_"+s]=dict(parent="thigh_"+s,bone="DEF-Knee_1."+s,end="head",kind="hinge",hinge=dict(axis="chain_normal",child="foot_"+s,bend_deg=[0,150]))
    J["foot_"+s]=dict(parent="shin_"+s,bone="DEF-Foot."+s,end="head",kind="ball",box_rad=[[-0.8,-0.5,-0.6],[0.8,0.5,0.6]],
        rule={"axis":"lateral","neutral_dir":"forward","parent_neutral_dir":"down","positive_toward":"up","range_deg":[-50,50],"rest_deg":0.0})
    J["toe_"+s]=dict(parent="foot_"+s,bone="DEF-Toes."+s,end="head",kind="hinge",hinge=dict(axis="bone_x",range_rad=[-0.8,0.8]))
    J["toe_end_"+s]=dict(parent="toe_"+s,bone="DEF-Toes."+s,end="tail",kind="tip")
    FK.update({"clav_"+s:"FK-Shoulder."+s,"uarm_"+s:"FK-UpperArm."+s,"farm_"+s:"FK-Forearm."+s,"hand_"+s:"FK-Hand."+s,
               "thigh_"+s:"FK-Thigh."+s,"shin_"+s:"FK-Knee."+s,"foot_"+s:"FK-Foot."+s,"toe_"+s:"FK-Toes."+s})
    for a,j in (("UpperArm_2","uarm"),("Forearm_2","farm")): MF["DEF-%s.%s"%(a,s)]=j+"_"+s
    for a,j in (("Thigh_2","thigh"),("Knee_2","shin")): MF["DEF-%s.%s"%(a,s)]=j+"_"+s
    for a,j in (("Shoulder","clav"),("UpperArm_1","uarm"),("Forearm_1","farm"),("Hand","hand"),("Thigh_1","thigh"),("Knee_1","shin"),("Foot","foot"),("Toes","toe")):
        MF["DEF-%s.%s"%(a,s)]=j+"_"+s
MF.update({"DEF-Hips":"hips","DEF-Spine":"spine1","DEF-Chest":"spine2","DEF-Neck":"neck","DEF-Head":"head"})
fk={k:dict(control=v,gain=1.0) for k,v in FK.items()}
fk.update(hips=dict(control="HipsLower-Spine",gain=1.0),
          spine1=dict(control="FK-Spine",gain=2.0),spine2=dict(control="FK-Chest",gain=2.0),
          neck=dict(control="FK-Neck",gain=1.0),head=dict(control="FK-Head",gain=1.0))
limbs={}
for s,sd in (("L","left"),("R","right")):
    limbs["arm_"+s]=dict(joints=["uarm_"+s,"farm_"+s,"hand_"+s],switch=dict(bone="Properties",prop="ik_%s_arm"%sd,fk=0.0,ik=1.0),
        ik=dict(target=dict(control="IK-Hand."+s,joint="hand_"+s),pole=dict(control="POLE-Arm."+s),extra={}))
    limbs["leg_"+s]=dict(joints=["thigh_"+s,"shin_"+s,"foot_"+s,"toe_"+s],switch=dict(bone="Properties",prop="ik_%s_leg"%sd,fk=0.0,ik=1.0),
        ik=dict(target=dict(control="IK-Foot."+s,joint="foot_"+s),pole=dict(control="POLE-Leg."+s),extra={"toe_"+s:dict(control="FK-Toes."+s,gain=1.0)}))
limbs["spine"]=dict(joints=["spine1","spine2","neck"],switch=dict(bone="Properties",prop="Spine_ik",fk=0.0,ik=1.0))
m=dict(format=2,engine="cloudrig",subject="biped_light",
 note="CloudRig 2.2.34 light biped. Deform bones are the first segment bones (DEF-UpperArm_1, DEF-Forearm_1, DEF-Thigh_1, DEF-Knee_1). Spine written in FK: the limb entry 'spine' only carries the Spine_ik switch (FK value 0). FK-Spine and FK-Chest each turn DEF-Spine by 0.5 and the chain above by 1.0, so gain 2.0 is used.",
 armature="CLOUD RIG BIPED Light",meshes=["CLD BIPED Light"],joints=J,
 frame={"up":[0,0,1],"forward":{"from_pairs":[["foot_L","toe_end_L"],["foot_R","toe_end_R"]]}},
 size={"root":"hips","ground":["foot_L","foot_R"],"ratio":0.925,"normalise":{"height_m":1.75,"accept":[1.0,2.6]}},
 mesh_follow=MF,fk=fk,translate=dict(control="TORSO-Spine",anchor="hips"),limbs=limbs,
 pins={"default":["foot_L","foot_R"],"parts":{"foot_L":["foot_L","toe_L"],"foot_R":["foot_R","toe_R"],"hand_L":["hand_L"],"hand_R":["hand_R"]},"orient":["foot_L","foot_R"]},
 solver={"hold_orientation":["hips"],"hold_w":300.0,"hold_when_dragged":False,"share_groups":[["spine1","spine2"]],"share_w":300.0,
         "stiffness":{"hips":20.0,"spine1":8.0,"spine2":8.0,"neck":3.0,"head":3.0,"clav_L":3.0,"clav_R":3.0}},
 roles={"hips":"hips","chest":"spine2","hand":"hand_R","foot":"foot_L"},
 scenarios={"reach":{"joint":"hand_R","pins":"default","fwd":0.25,"inward":0.15},"crouch":{"joint":"hips","pins":"default","up":-0.22,"fwd":-0.08},
  "step":{"joint":"foot_L","pins":["foot_R"],"fwd":0.25,"up":0.03},"twist":{"joint":"uarm_L","pins":"default","fwd":-0.14,"inward":0.03},
  "knee":{"joint":"shin_L","pins":["foot_R"],"up":0.18,"fwd":0.12}},
 ik_stretch={"how_off":"CloudRig: the IK constraints have use_stretch on, the chain bones ik_stretch 0, and the stretch is a Limit Distance on IK-M-Hand / IK-M-Foot driven by the Properties bone props ik_stretch_<limb> (0 = no stretch, as stored). Off = use_stretch false and the four props at 0.",
  "off":[{"type":"constraints_use_stretch","value":False},{"type":"ik_chain_bones_ik_stretch","value":0.0}]+[{"type":"custom_prop","bones":["Properties"],"prop":"ik_stretch_%s_%s"%(sd,l),"value":0.0} for sd in("left","right") for l in("arm","leg")],
  "report":[{"bone":"Properties","prop":"ik_stretch_%s_%s"%(sd,l)} for sd in("left","right") for l in("arm","leg")]})
json.dump(m,open("cloudrig__biped_light.json","w"),indent=1)
