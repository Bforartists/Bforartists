"""Run on a source rig file. Dumps the deform skeleton (armature space) and a mesh (armature space) to blends/src_<tag>.json.
usage: -- <tag> <armature object> <mesh object> <weights 0|1>"""
import bpy, sys, json, numpy as np
A = sys.argv[sys.argv.index("--") + 1:]
tag, an, mn, w = A[0], A[1], A[2], int(A[3])
arm = bpy.data.objects[an]; me = bpy.data.objects[mn]
Minv = arm.matrix_world.inverted()
bones = []
for b in arm.data.bones:
    if not b.use_deform: continue
    par = b.parent
    while par is not None and not par.use_deform: par = par.parent
    bones.append(dict(name=b.name, parent=par.name if par else None, matrix=[list(r) for r in b.matrix_local], head=list(b.head_local), tail=list(b.tail_local),
                      rotation_mode=arm.pose.bones[b.name].rotation_mode, connect=bool(b.use_connect)))
Mm = Minv @ me.matrix_world
co = np.array([list(Mm @ v.co) for v in me.data.vertices])
faces = [list(p.vertices) for p in me.data.polygons]
out = dict(tag=tag, bones=bones, co=co.tolist(), faces=faces)
if w:
    gname = {g.index: g.name for g in me.vertex_groups}
    out["weights"] = [[(gname[g.group], g.weight) for g in v.groups] for v in me.data.vertices]
# the original rig's evaluated mesh at rest, armature modifier only (subsurf off), in armature space
for m in me.modifiers:
    if m.type != 'ARMATURE': m.show_viewport = False
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get(); ev = me.evaluated_get(dg)
out["orig_eval_rest"] = [list(Minv @ me.matrix_world @ v.co) for v in ev.data.vertices]
out["orig_world_offset"] = list(arm.matrix_world.translation)
json.dump(out, open((__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/blends/src_%s.json") % tag, "w"))
print("OK", tag, len(bones), "bones", len(co), "verts", "modifiers", [(m.type, m.show_viewport) for m in me.modifiers])
