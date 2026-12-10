"""Run on rigify__quad_dog.blend (copy). Dumps the DEFORM skeleton + rest mesh + weights (armature space) to out/src_dog.json.
The Rigify deform bones have no single deform root: every DEF bone hangs under an ORG bone (non deform). The plain skeleton needs ONE tree,
so the parent of every DEF root is set to the DEF twin of its ORG parent (done by hand rules below, each recorded in 'fixes').
The tail DEF chain is oriented tip -> body (DEF-spine at the tail tip, DEF-spine.003 at the body): it is flipped (head/tail swapped, parents
reversed) so that it grows out of the hips like a plain tail would. Rest mesh is unchanged (checked by build_dog.py).
usage: -- <out json> [flip_tail 0|1]"""
import bpy, sys, json, numpy as np
A = sys.argv[sys.argv.index("--") + 1:]
OUT = A[0]; FLIP = (A[1] if len(A) > 1 else "1") == "1"
arm = bpy.data.objects["RIG QUAD Dog"]; me = bpy.data.objects["RGF QUAD Dog"]
Minv = arm.matrix_world.inverted()
fixes = []
dnames = [b.name for b in arm.data.bones if b.use_deform]
def orig_par(n):
    p = arm.data.bones[n].parent
    while p is not None and not p.use_deform: p = p.parent
    return p.name if p else None
# parent of every deform bone whose own deform-ancestor does not exist: its ORG parent's DEF twin
PARENT = {}
for n in dnames:
    op = orig_par(n)
    if op is not None: PARENT[n] = op; continue
    pp = arm.data.bones[n].parent
    twin = None
    while pp is not None:
        t = pp.name.replace("ORG-", "DEF-", 1)
        if t in dnames and t != n: twin = t; break
        pp = pp.parent
    PARENT[n] = twin
    fixes.append("%s: no deform ancestor, parent set to %s (twin of its ORG parent %s)" % (n, twin, arm.data.bones[n].parent.name if arm.data.bones[n].parent else None))
tail = ["DEF-spine", "DEF-spine.001", "DEF-spine.002", "DEF-spine.003"]      # tip ... base in the file
ROOT = "DEF-spine.004"
bones = []
for n in dnames:
    b = arm.data.bones[n]; pb = arm.pose.bones[n]
    d = dict(name=n, parent=PARENT[n], matrix=[list(r) for r in b.matrix_local], head=list(b.head_local), tail=list(b.tail_local), rotation_mode=pb.rotation_mode, connect=bool(b.use_connect), flipped=False)
    if n == "DEF-spine.004": d["parent"] = None
    bones.append(d)
by = {d["name"]: d for d in bones}
if FLIP:
    # tail chain: base = DEF-spine.003 (head at 0.41, tail at the hips joint 0.32). Flip: head <-> tail, chain grows out of the hips
    for k, n in enumerate(tail):
        d = by[n]; d["head"], d["tail"] = d["tail"], d["head"]; d["flipped"] = True; d.pop("matrix")
        d["parent"] = ROOT if n == tail[-1] else tail[k + 1]; d["connect"] = False
    fixes.append("tail chain flipped (head<->tail, roll 0) and re-parented: %s grows out of %s" % (list(reversed(tail)), ROOT))
else:
    by[tail[-1]]["parent"] = ROOT   # unflipped: chain keeps its original (tip->body) parents; only the whole chain hangs under hips? (not used)
# order: parents first
order = []; seen = set()
def add(n):
    if n in seen: return
    p = by[n]["parent"]
    if p: add(p)
    seen.add(n); order.append(by[n])
for d in bones: add(d["name"])
Mm = Minv @ me.matrix_world
co = np.array([list(Mm @ v.co) for v in me.data.vertices])
faces = [list(p.vertices) for p in me.data.polygons]
gname = {g.index: g.name for g in me.vertex_groups}
weights = [[(gname[g.group], g.weight) for g in v.groups] for v in me.data.vertices]
for m in me.modifiers:
    if m.type != 'ARMATURE': m.show_viewport = False
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get(); ev = me.evaluated_get(dg)
orig = [list(Minv @ me.matrix_world @ v.co) for v in ev.data.vertices]
# is the source rig at rest?
pose_nonrest = max((max(abs(x) for x in pb.location) + abs(pb.rotation_quaternion[0] - 1) for pb in arm.pose.bones if pb.rotation_mode == 'QUATERNION'), default=0)
out = dict(tag="dog", bones=order, co=co.tolist(), faces=faces, weights=weights, orig_eval_rest=orig, world_offset=list(arm.matrix_world.translation), fixes=fixes,
           group_names=sorted(gname.values()), src_pose_nonrest=pose_nonrest, mesh_modifiers=[(m.type, m.show_viewport) for m in me.modifiers])
json.dump(out, open(OUT, "w"))
print("OK", len(order), "deform bones", len(co), "verts"); print("\n".join(fixes))
print("vgroups not deform:", [g for g in gname.values() if g not in dnames])
print("pose non-rest", pose_nonrest)
