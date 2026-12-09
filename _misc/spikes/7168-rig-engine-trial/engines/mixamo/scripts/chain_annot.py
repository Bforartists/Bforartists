import bpy, sys, json, re
out = sys.argv[sys.argv.index("--")+1]
rig = [o for o in bpy.data.objects if o.type=="ARMATURE" and o.name.startswith("MX RIG")][0]
pb = rig.pose.bones
chain = ['mixamorig:LeftFoot','Foot_IK_Left','Leg_IK_Left','UpLeg_IK_Left','Foot_IK_target_Left','Ctrl_Foot_01_Left','ToeEnd_Left','FootHeelMid_Left','FootHeelIn_Left','FootHeelOut_Left','Ctrl_FootRoll_Cursor_Left','Ctrl_Foot_IK_Left']
drv = {}
for fc in rig.animation_data.drivers:
    drv.setdefault(fc.data_path, []).append((fc.driver.expression, [(v.name, [t.data_path for t in v.targets]) for v in fc.driver.variables]))
res = []
for a, b in zip(chain, chain[1:]):
    A = pb[a]; ents = []
    if A.parent and A.parent.name == b: ents.append("parent")
    for c in A.constraints:
        tg = [getattr(c,"subtarget",None), getattr(c,"pole_subtarget",None)]
        if b in tg:
            dp = 'pose.bones["%s"].constraints["%s"].influence' % (a, c.name)
            ents.append({"constraint": c.type, "name": c.name, "target": tg, "influence": c.influence, "driver_on_influence": drv.get(dp), "space": (getattr(c,"target_space",None), getattr(c,"owner_space",None)), "mute": c.mute,
                         "extra": {k: getattr(c, k) for k in ("use_x","use_y","use_z","map_from","map_to","from_min_x_rot","from_max_x_rot","use_tail","chain_count","use_rotation","use_stretch","iterations") if hasattr(c, k)}})
    if A.constraints and any(c.type=="IK" for c in A.constraints) and not ents: ents.append("ik_chain (parent chain of IK bone)")
    res.append({"from": a, "to": b, "link": ents})
json.dump(res, open(out, "w"), indent=1, default=str)
# also list drivers by purpose
purpose = {"influence": 0, "custom_shape_scale": 0, "other": []}
for fc in rig.animation_data.drivers:
    if fc.data_path.endswith(".influence"): purpose["influence"] += 1
    elif "custom_shape_scale" in fc.data_path: purpose["custom_shape_scale"] += 1
    else: purpose["other"].append(fc.data_path)
json.dump(purpose, open(out.replace(".json","_driverpurpose.json"), "w"), indent=1)
print("DONE")
