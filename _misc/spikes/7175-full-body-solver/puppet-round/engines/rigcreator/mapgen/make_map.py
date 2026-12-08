# first draft of the map for the Rig Creator light biped (human template). Run with plain python.
import json, re, copy, sys
W = "<work>/engines/rigcreator"
rig = open(W + "/results/rig_inspect.txt").read().splitlines()
deform = [re.match(r"BONE (\S+) ", l).group(1) for l in rig if l.startswith("BONE ") and "def=True" in l]
ref = json.load(open(W + "/code/maps/rigify__biped_light.json"))
J = {}
def box(v): return [[-v]*3, [v]*3]
J["hips"] = dict(parent=None, bone="def_spine.001", end="head", kind="ball", box_rad=box(3.0))
for jid, b, par in (("spine1","def_spine.002","hips"),("spine2","def_spine.003","spine1"),("spine3","def_spine.004","spine2")):
    J[jid] = dict(parent=par, bone=b, end="head", kind="ball", box_rad=box(0.45))
nb = [[-0.6,-0.8,-0.6],[0.6,0.8,0.6]]
J["neck"] = dict(parent="spine3", bone="def_spine.005", end="head", kind="ball", box_rad=nb)
J["head"] = dict(parent="neck", bone="def_spine.006", end="head", kind="ball", box_rad=nb)
J["head_end"] = dict(parent="head", bone="def_spine.006", end="tail", kind="tip")
for s in "LR":
    J["clav_"+s] = dict(parent="spine3", bone="def_shoulder_%s.002"%s, end="head", kind="ball", box_rad=box(0.4))
    J["uarm_"+s] = dict(parent="clav_"+s, bone="def_arm_UP_%s.001"%s, end="head", kind="ball", box_rad=box(2.2))
    J["farm_"+s] = dict(parent="uarm_"+s, bone="def_arm_DOWN_%s.001"%s, end="head", kind="hinge",
                        hinge=dict(axis="chain_normal", child="hand_"+s, bend_deg=[0,150]))
    J["hand_"+s] = dict(parent="farm_"+s, bone="def_hand_"+s, end="head", kind="ball", box_rad=box(1.2))
    J["hand_end_"+s] = dict(parent="hand_"+s, bone="def_hand_"+s, end="tail", kind="tip")
    J["thigh_"+s] = dict(parent="hips", bone="def_leg_UP_%s.001"%s, end="head", kind="ball", box_rad=[[-2.0,-1.0,-1.4],[1.2,1.0,1.4]])
    J["shin_"+s] = dict(parent="thigh_"+s, bone="def_leg_DOWN_%s.001"%s, end="head", kind="hinge",
                        hinge=dict(axis="chain_normal", child="foot_"+s, bend_deg=[0,150]))
    J["foot_"+s] = dict(parent="shin_"+s, bone="def_feet_%s.001"%s, end="head", kind="ball", box_rad=[[-0.8,-0.5,-0.6],[0.8,0.5,0.6]],
                        rule=copy.deepcopy(ref["joints"]["foot_L"]["rule"]))
    J["toe_"+s] = dict(parent="foot_"+s, bone="def_feet_%s.002"%s, end="head", kind="hinge", hinge=dict(axis="bone_x", range_rad=[-0.8,0.8]))
    J["toe_end_"+s] = dict(parent="toe_"+s, bone="def_feet_%s.002"%s, end="tail", kind="tip")
mf = {}
face = ("eye","mouth","brow","cheek","jaw","tooth","tongue","lip","nose","ear","face","chin","subeye","head")
for d in deform:
    m = None
    mm = re.match(r"def_spine\.00(\d)$", d)
    if mm: m = ["hips","spine1","spine2","spine3","neck","head"][int(mm.group(1))-1]
    elif d.startswith("def_hip_"): m = "hips"
    elif re.match(r"def_shoulder_([LR])\.001$", d): m = "spine3"
    elif re.match(r"def_shoulder_([LR])\.002$", d): m = "clav_"+d[13]
    elif d.startswith("def_arm_UP_"): m = "uarm_"+d[11]
    elif d.startswith("def_arm_DOWN_"): m = "farm_"+d[13]
    elif d.startswith("def_leg_UP_"): m = "thigh_"+d[11]
    elif d.startswith("def_leg_DOWN_"): m = "shin_"+d[13]
    elif re.match(r"def_hand_[LR]$", d): m = "hand_"+d[-1]
    elif re.match(r"def_feet_([LR])\.002$", d): m = "toe_"+d[9]
    elif d.startswith("def_feet_"): m = "foot_"+d[9]
    elif re.match(r"def_(thumb|index_finger|middle_finger|ring_finger|pinky)_([LR])\.", d): m = "hand_"+re.match(r"def_\w+_([LR])\.", d).group(1)
    else: m = "head"
    mf[d] = m
fk = {"hips":"rot_spine_DOWN.002","spine2":"rot_spine_UP.001","spine3":"rot_spine_UP.002","neck":"neck","head":"head"}
for s in "LR":
    fk.update({"clav_"+s:"shoulder_"+s,"uarm_"+s:"fk_arm_%s.001"%s,"farm_"+s:"fk_arm_%s.002"%s,"hand_"+s:"fk_arm_%s.003"%s,
               "thigh_"+s:"fk_leg_%s.001"%s,"shin_"+s:"fk_leg_%s.002"%s,"foot_"+s:"fk_leg_%s.003"%s,"toe_"+s:"fk_leg_%s.004"%s})
M = dict(format=2, engine="rigcreator", subject="biped_light",
  note="Rig Creator 1.5.3 human template, light biped, FK only. The IK/FK switch of this rig is an add-on property group, not a bone property, so no switch and no IK is written. Controls are the FK primaries of the earlier measuring review.",
  armature="RC RIG BIPED Light", meshes=["RC BIPED Light"], joints=J,
  frame=ref["frame"], size=ref["size"], mesh_follow=mf,
  fk={k:dict(control=v, gain=1.0) for k,v in fk.items()},
  translate=dict(control="Root_hip", anchor="hips", note="centre of gravity control, moves every deform bone in FK"),
  limbs={}, pins=copy.deepcopy(ref["pins"]), solver=copy.deepcopy(ref["solver"]), roles=copy.deepcopy(ref["roles"]),
  scenarios=copy.deepcopy(ref["scenarios"]))
for s in "LR":
    M["limbs"]["arm_"+s] = dict(joints=["uarm_"+s,"farm_"+s,"hand_"+s])
    M["limbs"]["leg_"+s] = dict(joints=["thigh_"+s,"shin_"+s,"foot_"+s,"toe_"+s])
M["roles"]["chest"]="spine3"
json.dump(M, open(sys.argv[1], "w"), indent=1)
print(len(deform), "deform bones;", len(J), "joints;", len(fk), "fk controls;", sorted(set(mf.values())) == sorted(set(mf.values())))
