import json,re
R=json.load(open('code/maps/rigify__biped_light.json'))
vg=[l.split()[0] for l in open('mine/vg.txt') if l.strip()]
J={}
def ball(par,bone,box,end="head"): return {"parent":par,"bone":bone,"end":end,"kind":"ball","box_rad":box}
def box(x,y=None,z=None): return [[-x,-(y or x),-(z or x)],[x,(y or x),(z or x)]]
J["hips"]=ball(None,"root.x",box(3.0))
J["spine1"]=ball("hips","spine_01.x",box(0.45))
J["spine2"]=ball("spine1","spine_02.x",box(0.45))
J["neck"]=ball("spine2","neck.x",box(0.6,0.8,0.6))
J["head"]=ball("neck","head.x",box(0.6,0.8,0.6))
J["head_end"]={"parent":"head","bone":"head.x","end":"tail","kind":"tip"}
for s,sd in (("L","l"),("R","r")):
    J["clav_"+s]=ball("spine2","shoulder."+sd,box(0.4))
    J["uarm_"+s]=ball("clav_"+s,"c_arm_twist_offset."+sd,box(2.2))
    J["farm_"+s]={"parent":"uarm_"+s,"bone":"forearm_stretch."+sd,"end":"head","kind":"hinge","hinge":{"axis":"chain_normal","child":"hand_"+s,"bend_deg":[0,150]}}
    J["hand_"+s]=ball("farm_"+s,"hand."+sd,box(1.2))
    J["hand_end_"+s]={"parent":"hand_"+s,"bone":"hand."+sd,"end":"tail","kind":"tip"}
    J["thigh_"+s]=ball("hips","thigh_twist."+sd,R["joints"]["thigh_"+s]["box_rad"])
    J["shin_"+s]={"parent":"thigh_"+s,"bone":"leg_stretch."+sd,"end":"head","kind":"hinge","hinge":{"axis":"chain_normal","child":"foot_"+s,"bend_deg":[0,150]}}
    f=ball("shin_"+s,"foot."+sd,R["joints"]["foot_"+s]["box_rad"]); f["rule"]=R["joints"]["foot_"+s]["rule"]; J["foot_"+s]=f
    J["toe_"+s]={"parent":"foot_"+s,"bone":"toes_01."+sd,"end":"head","kind":"hinge","hinge":{"axis":"bone_x","range_rad":[-0.8,0.8]}}
    J["toe_end_"+s]={"parent":"toe_"+s,"bone":"toes_01."+sd,"end":"tail","kind":"tip"}
M=dict(R); M["engine"]="arp"; M["subject"]="biped_light"
M["note"]="Version 3 map of the Auto-Rig Pro light biped (first draft, before check). Reference bones are not mapped. Two spine bones only, so no spine3: the chest role is spine2."
M["armature"]="ARP RIG BIPED Light"; M["meshes"]=["ARP BIPED Light"]
M["joints"]=J
mf={"root.x":"hips","spine_01.x":"spine1","spine_02.x":"spine2","neck.x":"neck","head.x":"head"}
for n in vg:
    if n in mf: continue
    s=n[-1].upper() if n.endswith(('.l','.r')) else None
    if re.match(r'(shoulder)\.',n): mf[n]="clav_"+s
    elif n.startswith(('arm_stretch','c_arm_twist_offset')): mf[n]="uarm_"+s
    elif n.startswith(('forearm_stretch','forearm_twist')): mf[n]="farm_"+s
    elif n.startswith('hand.') or re.search(r'(index|middle|ring|pinky|thumb)',n): mf[n]="hand_"+s
    elif n.startswith(('thigh_twist','thigh_stretch')): mf[n]="thigh_"+s
    elif n.startswith(('leg_stretch','leg_twist')): mf[n]="shin_"+s
    elif n.startswith('foot.'): mf[n]="foot_"+s
    elif n.startswith('toes_01'): mf[n]="toe_"+s
    else: print("UNMAPPED",n)
M["mesh_follow"]=mf
fk={"hips":"c_root.x","spine1":"c_spine_01.x","spine2":"c_spine_02.x","neck":"c_neck.x","head":"c_head.x"}
for s,sd in (("L","l"),("R","r")):
    fk.update({"clav_"+s:"c_shoulder."+sd,"uarm_"+s:"c_arm_fk."+sd,"farm_"+s:"c_forearm_fk."+sd,"hand_"+s:"c_hand_fk."+sd,
      "thigh_"+s:"c_thigh_fk."+sd,"shin_"+s:"c_leg_fk."+sd,"foot_"+s:"c_foot_fk."+sd,"toe_"+s:"c_toes_fk."+sd})
M["fk"]={k:{"control":v,"gain":1.0} for k,v in fk.items()}
M["translate"]={"control":"c_root_master.x","anchor":"hips","note":"c_root_master.x moves the torso and leaves IK targets; c_traj and c_pos move everything and are not listed"}
L={}
for s,sd in (("L","l"),("R","r")):
    L["arm_"+s]={"joints":["uarm_"+s,"farm_"+s,"hand_"+s],"switch":{"bone":"c_hand_ik."+sd,"prop":"ik_fk_switch","fk":1.0,"ik":0.0},
      "ik":{"target":{"control":"c_hand_ik."+sd,"joint":"hand_"+s},"pole":{"control":"c_arms_pole."+sd},"extra":{}}}
    L["leg_"+s]={"joints":["thigh_"+s,"shin_"+s,"foot_"+s,"toe_"+s],"switch":{"bone":"c_foot_ik."+sd,"prop":"ik_fk_switch","fk":1.0,"ik":0.0},
      "ik":{"target":{"control":"c_foot_ik."+sd,"joint":"foot_"+s},"pole":{"control":"c_leg_pole."+sd},"extra":{"toe_"+s:{"control":"c_toes_ik."+sd,"gain":1.0}}}}
M["limbs"]=L
M["pins"]=R["pins"]
sv=dict(R["solver"]); sv["share_groups"]=[["spine1","spine2"]]
sv["stiffness"]={"hips":20.0,"spine1":8.0,"spine2":8.0,"neck":3.0,"head":3.0,"clav_L":3.0,"clav_R":3.0}
M["solver"]=sv
M["roles"]={"hips":"hips","chest":"spine2","hand":"hand_R","foot":"foot_L"}
M["scenarios"]=R["scenarios"]
M["ik_stretch"]={"how_off":"ARP: auto_stretch (0 as found) on c_hand_ik/c_foot_ik drives the 'autostretch' IK constraints (influence 0, use_stretch on); the working IK is on the *_nostr twin chain (use_stretch off). Off = auto_stretch 0 and use_stretch off, ik_stretch 0 on the chain bones.",
 "off":[{"type":"constraints_use_stretch","value":False},{"type":"ik_chain_bones_ik_stretch","value":0.0},{"type":"custom_prop","bones":["c_hand_ik.l","c_hand_ik.r","c_foot_ik.l","c_foot_ik.r"],"prop":"auto_stretch","value":0.0}],
 "report":[{"bone":b,"prop":p} for b in ("c_hand_ik.l","c_hand_ik.r","c_foot_ik.l","c_foot_ik.r") for p in ("auto_stretch","stretch_length")]}
json.dump(M,open('arp__biped_light.json','w'),indent=1)
