# SPDX-License-Identifier: GPL-2.0-or-later
"""Review headless H2: what a release builds (make_state + build_from_state, as the operator's confirm), measured by the review:
joints, the user's own vertex groups, weight extent against the "mesh bound (whole mesh)" wording, far vertices when posed, the IK
bend direction relative to the character (also with the character turned 180 degrees), clothes, description ids, #7179 operators,
save for the plain-Blender reopen. -- <case light|light_rot180|female|heavy|stand> [side L|R]"""
import sys as _s; _s.dont_write_bytecode = True  # Blender ignores PYTHONDONTWRITEBYTECODE: never write caches into the add-on folder
import bpy, sys, os, json, math, time
from mathutils import Vector, Matrix
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = os.path.dirname(R)
sys.path.insert(0, os.environ.get("REVIEW_ADDON_ROOT") or W)
import bfa_rigging
from bfa_rigging import drop, ops, shelf

A = sys.argv[sys.argv.index("--") + 1:]
CASE = A[0]
SIDE = A[1] if len(A) > 1 else "L"
OBJ = {"light": "BIPED Light", "light_rot180": "BIPED Light", "female": "GEO-body_female_stylized", "heavy": "BIPED Heavy", "stand": "BIPED Light"}[CASE]
REF = {"light": "ref_light.json", "light_rot180": "ref_light.json", "female": "ref_body_female_stylized.json", "heavy": "ref_heavy.json", "stand": "ref_light.json"}[CASE]
out = dict(case=CASE, side=SIDE)
ops.register()
body = bpy.data.objects[OBJ]
if CASE == "light_rot180":
    body.rotation_euler.z = math.pi           # the character now faces +Y (its back is -Y)
    bpy.context.view_layer.update()
Rj = json.load(open(os.path.join(W, "blend", REF)))
J = {s: {k: body.matrix_world @ Vector(v) for k, v in Rj[s].items() if v} for s in "LR"}
if CASE == "stand":
    side = "R"
else:
    side = SIDE
# the user's own vertex group on every vertex (a mask for a modifier, a pin group): must survive the build
if CASE != "stand":
    g = body.vertex_groups.new(name="user_mask")
    g.add(list(range(len(body.data.vertices))), 1.0, 'REPLACE')
defn = drop.read_definition_from_file(os.path.join(W, "bfa_rigging", "parts.blend"), "Part Arm")
dg = bpy.context.evaluated_depsgraph_get()
aim = J[side]["shoulder"].lerp(J[side]["elbow"], 0.5)
if CASE == "stand":
    aim = [s for s in drop.find_sockets(bpy.context.scene, "limb_root") if s["bone"] == "spine_3"][0]["pos"]
fwd = (body.matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized()          # the character's front
o = aim + fwd * 3.0
d = -fwd
st = drop.make_state(dg, bpy.context.scene, defn, "arm", o, d)
out["state"] = dict(kind=st["kind"], reason=st.get("reason"), socket=st.get("socket_index"), hinted=(st.get("tube") or {}).get("hinted"))
if st["kind"] != "ok":
    print("H2", json.dumps(out)); raise SystemExit(0)
mesh = body
verts_before = [mesh.matrix_world @ v.co for v in mesh.data.vertices]
t0 = time.perf_counter()
rep = drop.build_from_state(bpy.context, st, defn)
out["build_ms"] = round((time.perf_counter() - t0) * 1000, 1)
out["report_bind"] = rep.get("bind")
rig = bpy.data.objects[rep["armature"]]
suf = rep["suffix"]
# joints
P = {k: rig.matrix_world @ rig.data.bones[n + suf].head_local for k, n in (("shoulder", "DEF-upper_arm"), ("elbow", "DEF-forearm"), ("wrist", "DEF-hand"))}
out["joint_err_mm"] = {k: round((P[k] - J[side][k]).length * 1000, 1) for k in P}
# the user's group
if CASE != "stand":
    ug = mesh.vertex_groups["user_mask"].index
    vals = []
    for v in mesh.data.vertices:
        w = [x.weight for x in v.groups if x.group == ug]
        vals.append(w[0] if w else 0.0)
    out["user_group"] = dict(vertices=len(vals), kept_at_1=sum(1 for x in vals if x > 0.999), changed=sum(1 for x in vals if 0.0 < x < 0.999), removed=sum(1 for x in vals if x == 0.0))
# weight extent of the new bones
newb = set(rep["deform_bones"])
gi = {g.index: g.name for g in mesh.vertex_groups}
nw = [sum(x.weight for x in v.groups if gi[x.group] in newb) for v in mesh.data.vertices]
out["weights"] = dict(vertices=len(nw), with_new_weight=sum(1 for x in nw if x > 1e-4), full=sum(1 for x in nw if x > 0.999))


def coords(m):
    dg2 = bpy.context.evaluated_depsgraph_get()
    ev = m.evaluated_get(dg2)
    me = ev.to_mesh()
    c = [m.matrix_world @ v.co for v in me.vertices]
    ev.to_mesh_clear()
    return c


def seg_d(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-12)))
    return (p - (a + ab * t)).length


segs = [(rig.matrix_world @ rig.data.bones[n].head_local, rig.matrix_world @ rig.data.bones[n].tail_local) for n in rep["deform_bones"]]
c0 = coords(mesh)
far = [i for i, p in enumerate(c0) if min(seg_d(p, a, b) for a, b in segs) > 0.30]
clothes = [c for c in mesh.children if c.type == 'MESH']
cl0 = {c.name: coords(c) for c in clothes}
pb = rig.pose.bones
ik = pb["ik_hand" + suf]
sh, wr = P["shoulder"], P["wrist"]
el0 = P["elbow"]
# IK bend: move the IK hand toward the shoulder by 35 % of the shoulder-wrist distance
M0 = ik.matrix.copy()
Mi = rig.matrix_world.inverted()
ik.matrix = Matrix.Translation(Mi.to_3x3() @ ((sh - wr) * 0.35)) @ M0
rig.update_tag(); bpy.context.view_layer.update()
el1 = rig.matrix_world @ pb["DEF-forearm" + suf].head
mv = el1 - el0
back = (body.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()          # the character's back
out["ik_bend"] = dict(elbow_moved_mm=round(mv.length * 1000, 1), backward_share=round(mv.normalized().dot(back), 3) if mv.length > 1e-6 else None,
                      down_share=round(mv.normalized().dot(Vector((0, 0, -1))), 3) if mv.length > 1e-6 else None)
c1 = coords(mesh)
dm = [(c1[i] - c0[i]).length * 1000 for i in far]
out["far_vertices"] = dict(far=len(far), moved_over_1mm=sum(1 for x in dm if x > 1.0), max_mm=round(max(dm), 2) if dm else 0.0)
arm_v = [i for i, p in enumerate(c0) if seg_d(p, *segs[0]) < 0.08]
out["arm_vertices_moved_mm_median"] = round(sorted((c1[i] - c0[i]).length * 1000 for i in arm_v)[len(arm_v) // 2], 1) if arm_v else None
if clothes:
    out["clothes"] = {}
    for c in clothes:
        cc = coords(c)
        mvv = [(a - b).length * 1000 for a, b in zip(cc, cl0[c.name])]
        out["clothes"][c.name] = dict(vertices=len(mvv), moved_over_1mm=sum(1 for x in mvv if x > 1.0), bound=any(m.type == 'ARMATURE' for m in c.modifiers))
ik.matrix = M0
rig.update_tag(); bpy.context.view_layer.update()
# description ids
ids = {}
for b in rig.data.bones:
    if "bfa_rig_id" in b:
        ids.setdefault(int(b["bfa_rig_id"]), []).append(b.name)
for c in rig.data.collections_all:
    if "bfa_rig_id" in c:
        ids.setdefault(int(c["bfa_rig_id"]), []).append("coll:" + c.name)
pool = {int(b["bfa_rig_id"]) for b in rig.data.bones if "bfa_rig_id" in b}
bad = []
for b in rig.data.bones:
    for f in ("bfa_rig_deform", "bfa_rig_ik_target", "bfa_rig_follow_bone"):
        if f in b and int(b[f]) not in pool:
            bad.append((b.name, f))
out["description"] = dict(version=rig.data.get("bfa_rig_version"), ids=len(ids), duplicate_ids=[v for v in ids.values() if len(v) > 1], unresolved=bad,
                          parts=[c.name for c in rig.data.collections_all if "bfa_rig_kind" in c])
# #7179 operators on the built arm
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')
rig.data.bones.active = rig.data.bones["ik_hand" + suf]


def deform_world():
    rig.update_tag(); bpy.context.view_layer.update()
    return {b.name: (rig.matrix_world @ b.matrix) for b in pb if b.bone.use_deform and b.name.endswith(suf)}


def resid(a, b):
    mm = max((a[k].translation - b[k].translation).length * 1000 for k in a)
    deg = max(math.degrees(a[k].to_quaternion().rotation_difference(b[k].to_quaternion()).angle) for k in a)
    return round(mm, 3), round(deg, 3)


res7179 = {}
ik.matrix = Matrix.Translation(Mi.to_3x3() @ Vector((0.05, -0.10, -0.15))) @ M0
before = deform_world()
with bpy.context.temp_override(object=rig, active_object=rig, active_pose_bone=ik):
    r1 = bpy.ops.bfa_rig.switch_ikfk(mode='FK')
after = deform_world()
res7179["switch_to_fk"] = dict(result=list(r1), residual_mm_deg=resid(before, after))
pb["fk_forearm" + suf].rotation_euler = (0.7, 0.0, 0.1)
before = deform_world()
with bpy.context.temp_override(object=rig, active_object=rig, active_pose_bone=ik):
    r2 = bpy.ops.bfa_rig.switch_ikfk(mode='IK')
after = deform_world()
res7179["switch_to_ik"] = dict(result=list(r2), residual_mm_deg=resid(before, after))
out["ops_7179"] = res7179
bpy.ops.object.mode_set(mode='OBJECT')
for p in pb:
    p.location = (0, 0, 0); p.rotation_euler = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0)
if "ik" in ik:
    ik["ik"] = 1.0
mesh.vertex_groups.remove(mesh.vertex_groups["user_mask"]) if "user_mask" in mesh.vertex_groups else None
path = os.path.join(R, "tmp", "h2_%s_%s.blend" % (CASE, SIDE))
bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
out["saved"] = os.path.basename(path)
json.dump(out, open(os.path.join(R, "results", "h2_%s_%s.json" % (CASE, SIDE)), "w"), indent=1, default=str)
print("H2", json.dumps(out, default=str))
