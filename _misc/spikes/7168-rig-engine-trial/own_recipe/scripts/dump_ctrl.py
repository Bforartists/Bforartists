import bpy, sys, json
out = sys.argv[sys.argv.index("--") + 1]
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith('RIG ')][0]
res = {}
for p in rig.pose.bones:
    if p.name.startswith(("DEF-", "ORG-", "MCH-")):
        continue
    if not p.name.endswith(".L") and ".L." not in p.name and "." in p.name and not p.name.startswith(("torso", "root")):
        pass
    props = {k: p[k] for k in p.keys() if k not in ("_RNA_UI", "rigify_parameters") and isinstance(p[k], (int, float, bool))}
    res[p.name] = {"mode": p.rotation_mode, "props": props, "parent": p.parent.name if p.parent else None,
                   "lock": [list(p.lock_location), list(p.lock_rotation), list(p.lock_scale)]}
json.dump(res, open(out, "w"), indent=1)
print(rig.name, len(res))
