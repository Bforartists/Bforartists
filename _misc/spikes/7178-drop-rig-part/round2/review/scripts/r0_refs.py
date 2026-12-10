"""Reference joints from a Rigify rig file, in the space of the main rig mesh (mesh-local), both arms; plus the mesh's vertices
(to check later that the unrigged mesh file holds the same vertices).  -- <out json>"""
import bpy, sys, json
from mathutils import Vector
out = sys.argv[sys.argv.index("--") + 1]
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith("RIG ")][0]
meshes = [o for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith("RGF ")]
main = max(meshes, key=lambda m: len(m.data.vertices))
R2M = main.matrix_world.inverted() @ rig.matrix_world
res = dict(rig=rig.name, mesh=main.name, mesh_parent=main.parent.name if main.parent else None,
           parent_inverse_identity=all(abs(main.matrix_parent_inverse[i][j] - (1.0 if i == j else 0.0)) < 1e-6 for i in range(4) for j in range(4)))
B = rig.data.bones
for s in "LR":
    d = {}
    for k, bn, end in (("shoulder", "DEF-upper_arm.", "head"), ("elbow", "DEF-forearm.", "head"), ("wrist", "DEF-hand.", "head"), ("hand_bone_tail", "DEF-hand.", "tail"),
                       ("clavicle", "DEF-shoulder.", "head"), ("hip", "DEF-thigh.", "head"), ("knee", "DEF-shin.", "head"), ("ankle", "DEF-foot.", "head")):
        b = B.get(bn + s)
        d[k] = list(R2M @ (b.head_local if end == "head" else b.tail_local)) if b else None
    tips = [b for b in B if b.use_deform and b.name.endswith("." + s) and b.name.startswith("DEF-f_") and len(b.children) == 0]
    if tips:
        d["finger_tip"] = list(R2M @ max(tips, key=lambda b: (R2M @ b.tail_local - Vector(d["wrist"])).length).tail_local)
    res[s] = d
res["verts"] = [list(v.co) for v in main.data.vertices]
json.dump(res, open(out, "w"))
print("REFS", rig.name, main.name, len(res["verts"]), res["L"]["shoulder"], res["L"].get("finger_tip"))
