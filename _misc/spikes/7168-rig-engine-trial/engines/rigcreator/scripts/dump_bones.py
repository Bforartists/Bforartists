import bpy, sys, json
out = sys.argv[sys.argv.index("--")+1]
res = {}
for o in bpy.data.objects:
    if o.type != 'ARMATURE': continue
    d = {"name": o.name, "bones": []}
    for pb in o.pose.bones:
        b = pb.bone
        d["bones"].append({"n": b.name, "par": b.parent.name if b.parent else None, "def": b.use_deform,
            "shape": pb.custom_shape.name if pb.custom_shape else None,
            "cons": [(c.type, getattr(c,'subtarget',None), c.influence) for c in pb.constraints],
            "locks": [pb.lock_location[:], pb.lock_rotation[:]],
            "colls": [c.name for c in b.collections][:2], "seg": b.bbone_segments})
    d["props"] = {k: str(o[k])[:80] for k in o.keys()}
    d["anim"] = bool(o.animation_data and (o.animation_data.action or o.animation_data.drivers))
    d["ndrv"] = len(o.animation_data.drivers) if o.animation_data else 0
    res[o.name] = d
json.dump(res, open(out, "w"), indent=0)
print("armatures", list(res))
