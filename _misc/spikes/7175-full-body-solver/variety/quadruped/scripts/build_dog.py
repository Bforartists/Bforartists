"""Builds the PLAIN quadruped (a): empty scene, plain armature (deform bones only, one tree), the dog mesh with its weights, armature modifier, no constraints, no drivers.
Same method as wp_f_plainchain/scripts/build_subjects.py subject A (copy hierarchy, rest matrices, rotation modes, weights), with the tree fixes of extract_dog.py.
usage: -- <src json> <out blend> <out info json>"""
import bpy, sys, json, math
import numpy as np
from mathutils import Vector, Matrix
A = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT, INFO = A
src = json.load(open(SRC))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
ad = bpy.data.armatures.new("PLAIN QUADRUPED"); ob = bpy.data.objects.new("PLAIN QUADRUPED", ad); scene.collection.objects.link(ob)
bpy.context.view_layer.objects.active = ob; ob.select_set(True)
bpy.ops.object.mode_set(mode='EDIT'); eb = ad.edit_bones
for s in src["bones"]:
    b = eb.new(s["name"]); b.head = s["head"]; b.tail = s["tail"]
    if "matrix" in s:
        M3 = Matrix(s["matrix"]).to_3x3()
        _, roll = bpy.types.Bone.AxisRollFromMatrix(M3, axis=(Vector(s["tail"]) - Vector(s["head"])).normalized()); b.roll = roll
    else: b.roll = 0.0
    b.use_deform = True
for s in src["bones"]:
    if s["parent"]:
        b = eb[s["name"]]; b.parent = eb[s["parent"]]; b.use_connect = bool(s["connect"]) and (Vector(s["head"]) - eb[s["parent"]].tail).length < 1e-6
bpy.ops.object.mode_set(mode='OBJECT')
for s in src["bones"]: ob.pose.bones[s["name"]].rotation_mode = s["rotation_mode"]
me = bpy.data.meshes.new("PLAIN MESH"); me.from_pydata([tuple(c) for c in src["co"]], [], [tuple(f) for f in src["faces"]]); me.update()
mesh = bpy.data.objects.new("PLAIN MESH", me); scene.collection.objects.link(mesh)
order = [b["name"] for b in src["bones"]]
for g in sorted(set(g for ws in src["weights"] for g, _ in ws), key=lambda x: order.index(x)): mesh.vertex_groups.new(name=g)
for vi, ws in enumerate(src["weights"]):
    for g, w in ws: mesh.vertex_groups[g].add([vi], w, 'REPLACE')
mesh.parent = ob; md = mesh.modifiers.new("Armature", 'ARMATURE'); md.object = ob
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get(); ev = mesh.evaluated_get(dg)
ev_co = np.array([list(v.co) for v in ev.data.vertices]); base = np.array([list(v.co) for v in mesh.data.vertices])
info = dict(bones=len(ad.bones), deform=sum(b.use_deform for b in ad.bones), constraints=sum(len(p.constraints) for p in ob.pose.bones),
            drivers=len(ob.animation_data.drivers) if ob.animation_data else 0, verts=len(base), vgroups=len(mesh.vertex_groups), fixes=src["fixes"],
            roots=[b.name for b in ad.bones if b.parent is None])
info["rest_eval_vs_base_mm"] = float(np.abs(ev_co - base).max() * 1e3)
info["rest_eval_vs_source_mesh_coords_mm"] = float(np.abs(ev_co - np.array(src["co"])).max() * 1e3)
info["rest_eval_vs_source_rig_evaluated_mm"] = float(np.abs(ev_co - np.array(src["orig_eval_rest"])).max() * 1e3)
info["unweighted_verts"] = sum(1 for v in mesh.data.vertices if sum(g.weight for g in v.groups) < 1e-6)
mx = 0.0; mxt = 0.0; nflip = 0
for b in src["bones"]:
    bb = ad.bones[b["name"]]
    mxt = max(mxt, float(np.linalg.norm(np.array(bb.tail_local) - np.array(b["tail"])) * 1e3), float(np.linalg.norm(np.array(bb.head_local) - np.array(b["head"])) * 1e3))
    if "matrix" in b: mx = max(mx, float(np.abs(np.array(bb.matrix_local) - np.array(b["matrix"])).max() * 1e3))
    else: nflip += 1
info["bone_matrix_vs_source_max_mm_unflipped"] = mx; info["bone_head_tail_vs_source_max_mm"] = mxt; info["flipped_bones"] = nflip
wd = 0.0
for vi, ws in enumerate(src["weights"]):
    mine = {mesh.vertex_groups[g.group].name: g.weight for g in mesh.data.vertices[vi].groups}
    for g, w in ws: wd = max(wd, abs(mine.get(g, 0.0) - w))
info["weight_diff_max"] = wd
# deformation sanity: a weight-bearing bone rotated moves its vertices (the plain rig deforms)
ob.pose.bones["DEF-front_thigh.L"].rotation_quaternion = (0.9239, 0.3827, 0, 0); bpy.context.view_layer.update()
ev2 = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()); c2 = np.array([list(v.co) for v in ev2.data.vertices])
info["moved_verts_when_front_thigh.L_rotated_45deg"] = int((np.linalg.norm(c2 - base, axis=1) > 1e-4).sum())
ob.pose.bones["DEF-front_thigh.L"].rotation_quaternion = (1, 0, 0, 0)
mesh["_note"] = "built by script from rigify__quad_dog.blend"
bpy.ops.wm.save_as_mainfile(filepath=OUT, check_existing=False)
json.dump(info, open(INFO, "w"), indent=1); print("BUILD", json.dumps(info))
