"""Only B-Bone density 0 (deform names unchanged, weights still match): is the rig still at rest, does the mesh move at rest?"""
import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(__file__))
import rv_common as C
C.enable_addon()
meta = C.find_meta()
g = meta.cloudrig.generator; g.use_global_bbone_density = True; g.global_bbone_density = 0
C.press_generate(meta)
R = C.find_rig(); P = R.pose.bones
for pb in P:
    pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
R.update_tag(); bpy.context.view_layer.update()
rows = {}
for pb in P:
    if pb.bone.use_deform:
        q = pb.matrix.to_quaternion().rotation_difference(pb.bone.matrix_local.to_quaternion()).angle
        rows[pb.name] = [round((pb.matrix.translation - pb.bone.matrix_local.translation).length * 1000, 3), round(math.degrees(min(q, 2 * math.pi - q)), 3),
                         [(c.type, c.subtarget) for c in pb.constraints]]
mesh = {}
for o in bpy.data.objects:
    if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == R for m in o.modifiers):
        dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); me = e.to_mesh()
        mesh[o.name] = round(max((me.vertices[i].co - o.data.vertices[i].co).length for i in range(len(o.data.vertices))) * 1000, 3); e.to_mesh_clear()
out = {"deform_rest": {k: v for k, v in rows.items() if v[0] > 0.01 or v[1] > 0.01}, "mesh_rest_max_mm": mesh,
       "str_vs_def_roll": {}}
for n in rows:
    s = n.replace("DEF-", "STR-")
    if s in R.data.bones:
        a = R.data.bones[n].matrix_local.to_quaternion(); b = R.data.bones[s].matrix_local.to_quaternion()
        d = a.rotation_difference(b).angle
        out["str_vs_def_roll"][n] = round(math.degrees(min(d, 2 * math.pi - d)), 3)
print(out)
C.dump(out, C.args()[0])
