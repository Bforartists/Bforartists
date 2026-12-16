import bpy, json, sys
out = sys.argv[sys.argv.index("--")+1]
res = {}
for o in bpy.data.objects:
    if o.type == 'ARMATURE' and o.name.startswith("RIG "):
        arm = o
        res["armature"] = o.name
        res["matrix_world"] = [list(r) for r in o.matrix_world]
        for side in "LR":
            d = {}
            for k, bn in (("shoulder","DEF-upper_arm."+side),("elbow","DEF-forearm."+side),("wrist","DEF-hand."+side)):
                b = o.data.bones.get(bn)
                d[k] = list(b.head_local) if b else None
                if k == "wrist" and b: d["hand_tip"] = list(b.tail_local)
            res[side] = d
        # legs for drop-on-leg test
        for side in "LR":
            for k, bn in (("hip","DEF-thigh."+side),("knee","DEF-shin."+side)):
                b = o.data.bones.get(bn); res[side][k] = list(b.head_local) if b else None
    if o.type == 'MESH' and o.name.startswith("RGF "):
        res["mesh_matrix"] = [list(r) for r in o.matrix_world]
        res["mesh_verts"] = [list(v.co) for v in o.data.vertices]
json.dump(res, open(out,"w"))
print("REF", res.get("armature"), res.get("L"), len(res.get("mesh_verts",[])))
