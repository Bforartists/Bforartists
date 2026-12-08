import bpy, sys, json, re, os
out = sys.argv[sys.argv.index("--")+1]
rig = [o for o in bpy.data.objects if o.type=="ARMATURE" and o.name.startswith("MX RIG")][0]
pb = rig.pose.bones
coll = {}
for c in rig.data.collections_all:
    for b in c.bones: coll[b.name] = c.name
R = {"file_kb": round(os.path.getsize(bpy.data.filepath)/1024, 1)}
R["bones_by_collection"] = {c.name: len(c.bones) for c in rig.data.collections_all}
R["collection_visible"] = {c.name: c.is_visible for c in rig.data.collections_all}
cc = {}
for b in pb:
    for c in b.constraints:
        k = coll.get(b.name, "none"); cc.setdefault(k, {}); cc[k][c.type] = cc[k].get(c.type, 0) + 1
R["constraints_by_collection_and_type"] = cc
R["constraints_by_collection"] = {k: sum(v.values()) for k, v in cc.items()}
dp = {"influence": 0, "custom_shape_scale": 0, "other": 0}
for fc in rig.animation_data.drivers:
    if fc.data_path.endswith(".influence"): dp["influence"] += 1
    elif "custom_shape_scale" in fc.data_path: dp["custom_shape_scale"] += 1
    else: dp["other"] += 1
R["drivers_by_purpose"] = dp
names = [b.name for b in rig.data.bones]
R["finger_deform_bones"] = len([b for b in rig.data.bones if b.use_deform and any(f in b.name for f in ("Thumb", "Index", "Middle", "Ring", "Pinky"))])
R["finger_controls"] = len([n for n in names if n.startswith("Ctrl_") and any(f in n for f in ("Thumb", "Index", "Middle", "Ring", "Pinky"))])
R["toe_bones"] = [n for n in names if "Toe" in n]
R["twist_like_bones"] = [n for n in names if "twist" in n.lower() or "roll" in n.lower()]
R["bendy_bones"] = len([b for b in rig.data.bones if b.bbone_segments > 1])
R["ik_constraints"] = [(b.name, c.subtarget, c.pole_subtarget, c.chain_count, c.use_stretch) for b in pb for c in b.constraints if c.type == "IK"]
R["custom_props_pose"] = {b.name: [k for k in b.keys()] for b in pb if len(b.keys())}
R["bone_props"] = len([1 for b in rig.data.bones if len(b.keys())])
R["widget_objects"] = sorted({b.custom_shape.name for b in pb if b.custom_shape})
R["bound_meshes"] = [(o.name, [(m.type, m.show_viewport) for m in o.modifiers], len(o.data.vertices), len(o.vertex_groups), o.data.shape_keys is not None) for o in bpy.data.objects if o.type == "MESH" and o.find_armature() == rig]
R["armature_modifier_preserve_volume"] = [m.use_deform_preserve_volume for o in bpy.data.objects if o.type == "MESH" for m in o.modifiers if m.type == "ARMATURE"]
R["rotation_modes"] = {}
for b in pb: R["rotation_modes"][b.rotation_mode] = R["rotation_modes"].get(b.rotation_mode, 0) + 1
R["actions"] = [a.name for a in bpy.data.actions]; R["texts"] = [t.name for t in bpy.data.texts]; R["nla"] = len(rig.animation_data.nla_tracks) if rig.animation_data else 0
R["transform_locks_on_controls"] = sum(1 for b in pb if coll.get(b.name) == "CTRL" and (any(b.lock_location) or any(b.lock_rotation) or any(b.lock_scale)))
R["hidden_collections_with_controls"] = [c.name for c in rig.data.collections_all if not c.is_visible]
json.dump(R, open(out, "w"), indent=1, default=str); print("DONE")
