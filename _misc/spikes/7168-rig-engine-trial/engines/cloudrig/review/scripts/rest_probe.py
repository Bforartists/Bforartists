"""Which bones sit off their rest matrix with an empty pose, and why. Also mesh rest drift."""
import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(__file__))
import rv_common as C
out = C.args()[0]
R = C.find_rig(); P = R.pose.bones
for pb in P:
    pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
bpy.context.view_layer.update()
rows = []
for pb in P:
    A = pb.matrix; B = pb.bone.matrix_local
    t = (A.translation - B.translation).length * 1000
    tail = ((A @ __import__('mathutils').Vector((0, pb.bone.length, 0))) - pb.bone.tail_local).length * 1000 if False else None
    d = A.to_quaternion().rotation_difference(B.to_quaternion()).angle
    sc = max(abs(a - b) for a, b in zip(A.to_scale(), B.to_scale()))
    if t > 0.01 or math.degrees(d) > 0.01 or sc > 1e-4:
        rows.append({"bone": pb.name, "deform": pb.bone.use_deform, "mm": round(t, 4), "deg": round(math.degrees(d), 4), "scale_diff": round(sc, 5),
                     "length_m": round(pb.bone.length, 4), "parent": pb.parent.name if pb.parent else None,
                     "constraints": [(c.type, c.name, getattr(c, 'subtarget', ''), round(c.influence, 3)) for c in pb.constraints],
                     "collections": [c.name for c in pb.bone.collections], "custom_shape": pb.custom_shape.name if pb.custom_shape else None})
rows.sort(key=lambda r: -r["mm"])
# mesh drift (armature modifier only)
md = []
for o in bpy.data.objects:
    if o.type != 'MESH':
        continue
    arm = [m for m in o.modifiers if m.type == 'ARMATURE' and m.object == R]
    if not arm:
        continue
    keep = [(m, m.show_viewport) for m in o.modifiers if m.type != 'ARMATURE']
    for m, _ in keep:
        m.show_viewport = False
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); me = e.to_mesh()
    w = max((me.vertices[i].co - o.data.vertices[i].co).length for i in range(len(o.data.vertices))) * 1000
    e.to_mesh_clear()
    for m, v in keep:
        m.show_viewport = v
    md.append({"mesh": o.name, "max_mm": round(w, 4)})
res = {"off_rest": rows[:40], "n_off_rest": len(rows), "deform_off_rest_max_mm": max([r["mm"] for r in rows if r["deform"]] or [0]), "mesh": md}
C.dump(res, out)
for r in rows[:12]:
    print(r)
print(md)
