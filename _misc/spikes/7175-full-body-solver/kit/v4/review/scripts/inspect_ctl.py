import bpy, json, sys
ob = bpy.data.objects["RIG BIPED Light"]
names = ["torso", "hips", "chest", "spine_fk", "spine_fk.001", "spine_fk.002", "spine_fk.003", "neck", "head", "tweak_spine", "tweak_spine.001",
         "shoulder.L", "upper_arm_fk.L", "forearm_fk.L", "hand_fk.L", "hand_ik.L", "upper_arm_ik_target.L", "upper_arm_parent.L",
         "thigh_fk.L", "shin_fk.L", "foot_fk.L", "toe_fk.L", "foot_ik.L", "toe_ik.L", "thigh_ik_target.L", "thigh_parent.L", "foot_heel_ik.L", "root"]
out = {}
for n in names:
    if n not in ob.pose.bones: out[n] = None; continue
    p = ob.pose.bones[n]; b = ob.data.bones[n]
    out[n] = dict(mode=p.rotation_mode, parent=b.parent.name if b.parent else None, lock_loc=list(p.lock_location), lock_rot=list(p.lock_rotation), lock_scale=list(p.lock_scale),
                  cons=[(c.type, c.name, getattr(c, "subtarget", "")) for c in p.constraints], local_loc=b.use_local_location, inherit_scale=b.inherit_scale,
                  props={k: (p[k] if isinstance(p[k], (int, float)) else str(type(p[k]))) for k in p.keys()})
out["meshes"] = [o.name for o in bpy.data.objects if o.type == 'MESH']
out["armatures"] = [o.name for o in bpy.data.objects if o.type == 'ARMATURE']
json.dump(out, open(sys.argv[sys.argv.index("--") + 1], "w"), indent=1)
