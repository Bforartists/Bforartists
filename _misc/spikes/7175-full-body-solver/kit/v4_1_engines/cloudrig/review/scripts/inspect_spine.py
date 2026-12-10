"""Review script. Prints parents, constraints and drivers of the spine and shoulder/neck controls of the CloudRig light biped (read only)."""
import bpy, json, sys
ob = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith("CLOUD RIG"))
pb = ob.pose.bones
names = ["TORSO-Spine", "HIP-Spine", "HipsLower-Spine", "FK-Hips", "FK-Spine", "FK-Chest", "CHST-Spine", "IK-Spine", "IK-Chest", "IK-Chest1",
         "FK-Shoulder.L", "FK-Shoulder.R", "FK-Neck", "FK-Head", "FK-UpperArm.L", "IK-Hand.L", "POLE-Arm.L", "DEF-Spine", "DEF-Chest", "DEF-Hips",
         "ORG-Spine", "ORG-Chest", "Spine", "Chest", "UpperArm.L", "Shoulder.L", "Neck", "Properties"]
out = {}
for n in names:
    if n not in pb: out[n] = "MISSING"; continue
    p = pb[n]; b = ob.data.bones[n]
    cons = []
    for c in p.constraints:
        cons.append(dict(name=c.name, type=c.type, sub=getattr(c, "subtarget", None), infl=round(c.influence, 4), mute=c.mute,
                         targets=[t.subtarget for t in c.targets] if c.type == 'ARMATURE' else None))
    out[n] = dict(parent=b.parent.name if b.parent else None, mode=p.rotation_mode, cons=cons, children=[c.name for c in b.children][:12], use_deform=b.use_deform)
drv = []
ad = ob.animation_data
if ad:
    for d in ad.drivers:
        if "Spine" in d.data_path or "Chest" in d.data_path or "spine" in d.data_path.lower():
            drv.append(dict(path=d.data_path, expr=d.driver.expression, vars=[(v.name, [(t.id.name if t.id else None, t.data_path, t.bone_target) for t in v.targets]) for v in d.driver.variables]))
out["_drivers"] = drv
out["_props"] = {k: (pb["Properties"][k] if isinstance(pb["Properties"][k], (int, float)) else str(pb["Properties"][k])) for k in pb["Properties"].keys()} if "Properties" in pb else None
# which pose bones have a constraint targeting FK-Spine / FK-Chest / CHST-Spine
dep = {}
for p in pb:
    for c in p.constraints:
        subs = [t.subtarget for t in c.targets] if c.type == 'ARMATURE' else [getattr(c, "subtarget", "")]
        for s in subs:
            if s in ("FK-Spine", "FK-Chest", "CHST-Spine", "IK-Chest", "ORG-Chest", "Chest"): dep.setdefault(s, []).append((p.name, c.type, c.name))
out["_constraint_users"] = dep
print("INSPECT " + json.dumps(out, indent=1))
json.dump(out, open(sys.argv[sys.argv.index("--") + 1], "w"), indent=1)
