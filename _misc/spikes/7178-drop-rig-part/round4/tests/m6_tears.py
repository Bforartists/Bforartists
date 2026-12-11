# SPDX-License-Identifier: GPL-2.0-or-later
"""M6 (round 4 review): does posing tear the mesh? Builds the whole flow (spine, arms, legs) headless, then poses each control and measures, per pose, the edges
stretched over 2x and 4x (posed length / rest length), the largest stretch, and where (height band). Also the vertices with no weight, and the weight sum range
over the deform bones. Edges that join vertices both within 12 cm of the bone being moved are counted separately ("joint": the bend itself).
-- <subject light|heavy|female|male> [orders flow|arms_spine|leg_spine] [tag]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
import numpy as np
subject = args()[0]
order = args()[1] if len(args()) > 1 else "flow"
tag = args()[2] if len(args()) > 2 else ""
S = SUBJECTS[subject]
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", S["blend"]))
drop.register(); ops.register()
body = bpy.data.objects[S["obj"]]
RF = {"light": "biped_light", "heavy": "biped_heavy", "female": "body_female_stylized", "male": "body_male_stylized"}[subject]
RR = json.load(open(os.path.join(W, "results", "ref_rigify_%s.json" % RF)))
OFF = Vector(RR["DEF-upper_arm.L"]["head"]) - refs(subject, body)["L"]["shoulder"]
g = lambda n, k="head": Vector(RR[n][k]) - OFF
pel, neck = g("DEF-spine"), g("DEF-spine.004")
view = HV.MatView("front", body.matrix_world @ Vector((0, 0, 0.9)), True)
D = {n: drop.read_definition_from_file(os.path.join(W, "bfa_rigging", "parts.blend"), n) for n in ("Part Spine", "Part Arm", "Part Leg")}
res = dict(subject=subject, order=order, steps=[])
def drop_at(label, part, variant, point, **kw):
    dg = bpy.context.evaluated_depsgraph_get()
    o, d = view.ray_at(view.project(point))
    st = drop.make_state(dg, bpy.context.scene, D[part], variant, o, d, **kw)
    rec = dict(label=label, kind=st["kind"], reason=st["reason"], socket=(st["sockets"][st["socket_index"]]["label"] if st.get("socket_index") is not None else None))
    if st["kind"] == "ok":
        rep = drop.build_from_state(bpy.context, st, D[part]); rec.update(built=True, attach=rep.get("attach"), bones=len(rep["bones"]))
    else:
        rec["built"] = False
    res["steps"].append(rec); print("STEP", json.dumps(rec, default=str)[:300])
    if os.environ.get("WATCH"):
        vv = body.data.vertices[int(os.environ["WATCH"])]; nm_ = {g.index: g.name for g in body.vertex_groups}
        print("WATCH after", label, {nm_[g.group]: round(g.weight, 2) for g in vv.groups})
    return st
def sockets_now():
    return {s["bone"]: s for s in drop.find_sockets(bpy.context.scene, "limb_root,leg_root,head_root")}
rig = None
if order == "flow":
    drop_at("spine", "Part Spine", "spine", pel * 0.35 + neck * 0.65)
    rig = bpy.data.objects.get(body.name + " Rig")
    S_ = sockets_now()
    for part, fmt, variant in (("Part Arm", "SOCK-shoulder.%s", "arm"), ("Part Leg", "SOCK-hip.%s", "leg")):
        for side in "LR":
            if fmt % side in S_:
                drop_at(part[5:].lower() + "." + side, part, variant, S_[fmt % side]["pos"])
else:       # parts first, spine last: arms (cursor on the upper arm) or one leg, then the spine
    R_ = refs(subject, body)
    for side in "LR":
        if order == "arms_spine":
            drop_at("arm." + side, "Part Arm", "arm", (R_[side]["shoulder"] + R_[side]["elbow"]) / 2)
        else:
            if side == "L" and "hip" in R_[side]:
                drop_at("leg.L", "Part Leg", "leg", (R_[side]["hip"] + R_[side]["knee"]) / 2)
    drop_at("spine", "Part Spine", "spine", pel * 0.35 + neck * 0.65)
rig = bpy.data.objects.get(body.name + " Rig")
res["armatures"] = [o.name for o in bpy.data.objects if o.type == 'ARMATURE']
n = len(body.data.vertices)
c0 = np.empty(n * 3, np.float32); body.data.vertices.foreach_get("co", c0); c0 = c0.reshape(n, 3).astype(np.float64)
ne = len(body.data.edges); ed = np.empty(ne * 2, np.int32); body.data.edges.foreach_get("vertices", ed); ed = ed.reshape(ne, 2)
l0 = np.linalg.norm(c0[ed[:, 0]] - c0[ed[:, 1]], axis=1)
deform = {b.name for b in rig.data.bones if b.use_deform}
names = {gr.index: gr.name for gr in body.vertex_groups}
sums = np.array([sum(gr.weight for gr in v.groups if names[gr.group] in deform) for v in body.data.vertices])
res["weights"] = dict(vertices=n, no_weight=int((sums < 1e-4).sum()), sum_min=round(float(sums.min()), 3), sum_max=round(float(sums.max()), 3), partial_under_0p98=int(((sums > 1e-4) & (sums < 0.98)).sum()))
print("WEIGHTS", json.dumps(res["weights"]))
sc = float(np.mean(body.matrix_world.to_scale()))
zl, zh = c0[:, 2].min(), c0[:, 2].max(); Hh = zh - zl
M = np.array(body.matrix_world)
w0 = c0 @ M[:3, :3].T + M[:3, 3]
def posed():
    ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh()
    c1 = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", c1); ev.to_mesh_clear()
    return c1.reshape(n, 3).astype(np.float64)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')
pb = rig.pose.bones
def reset():
    for p in pb:
        p.location = (0, 0, 0); p.rotation_mode = 'XYZ'; p.rotation_euler = (0, 0, 0)
    bpy.context.view_layer.update()
def move(bn, v):
    p = pb[bn]; p.location = Vector(p.location) + (p.matrix.to_3x3().inverted() @ rig.matrix_world.to_3x3().inverted() @ v)
def rot(bn, e):
    pb[bn].rotation_mode = 'XYZ'; pb[bn].rotation_euler = e
POSES = [("hand L forward+up", lambda: move("ik_hand.L", Vector((0.0, -0.30, 0.35))), "DEF-hand.L"),
         ("hand R down 10cm", lambda: move("ik_hand.R", Vector((0.0, 0.0, -0.10))), "DEF-hand.R"),
         ("foot R lifted", lambda: move("ik_foot.R", Vector((0.0, -0.25, 0.25))), "DEF-foot.R"),
         ("foot L forward", lambda: move("ik_foot.L", Vector((0.0, -0.10, 0.0))), "DEF-foot.L"),
         ("spine_1 turned", lambda: rot("spine_1", (0.25, 0.0, 0.15)), "spine_1"),
         ("chest turned", lambda: rot("spine_chest", (0.0, 0.0, 0.3)), "spine_chest"),
         ("hips turned", lambda: rot("spine_hips", (0.0, 0.0, 0.25)), "spine_hips")]
res["poses"] = []
for label, fn, jb in POSES:
    reset()
    try: fn()
    except KeyError as ex:
        print("SKIP", label, ex); continue
    bpy.context.view_layer.update()
    c1 = posed()
    r = np.linalg.norm(c1[ed[:, 0]] - c1[ed[:, 1]], axis=1) / np.maximum(l0, 1e-9)
    # joint zone: edges whose midpoint is within 12 cm of the head or tail of the bone being posed or of its parent chain's pivot
    b = rig.data.bones[jb]; Mr = np.array(rig.matrix_world)
    hp = Mr[:3, :3] @ np.array(b.head_local) + Mr[:3, 3]; tp = Mr[:3, :3] @ np.array(b.tail_local) + Mr[:3, 3]
    mid = (w0[ed[:, 0]] + w0[ed[:, 1]]) / 2
    joint = (np.linalg.norm(mid - hp, axis=1) < 0.12) | (np.linalg.norm(mid - tp, axis=1) < 0.12)
    o2 = r > 2.0; o4 = r > 4.0
    ev = np.nonzero(o2 & ~joint)[0]
    bands = sorted(set(int(10 * (c0[ed[e, 0], 2] - zl) / Hh) * 10 for e in ev))
    rec = dict(pose=label, edges_over_2x=int(o2.sum()), edges_over_2x_outside_joint=int((o2 & ~joint).sum()), edges_over_4x=int(o4.sum()), max_stretch=round(float(r.max()), 1),
               max_stretch_outside_joint=round(float(r[~joint].max()), 1), bands_pct_height=bands)
    res["poses"].append(rec); print("POSE", json.dumps(rec))
reset()
# parts built before the spine must hang from the spine's sockets now: turn the chest / the hips and see which deform bones move (world head position, mm)
def head(bn):
    rig.update_tag(); bpy.context.view_layer.update(); return np.array((rig.matrix_world @ pb[bn].head)[:])
res["follow"] = {}
for ctl, rotv, probes in (("spine_chest", (0.0, 0.0, 0.4), ["DEF-upper_arm.L", "DEF-upper_arm.R", "DEF-hand.L", "DEF-hand.R"]), ("spine_hips", (0.0, 0.0, 0.4), ["DEF-thigh.L", "DEF-thigh.R", "DEF-foot.L", "DEF-foot.R"])):
    pr = [b for b in probes if b in pb]
    if ctl not in pb or not pr: continue
    reset(); h0 = {b: head(b) for b in pr}; rot(ctl, rotv)
    res["follow"][ctl] = {b: round(float(np.linalg.norm(head(b) - h0[b]) * 1000), 1) for b in pr}
    print("FOLLOW", ctl, res["follow"][ctl])
reset()
res["parents"] = {b.name: (b.parent.name if b.parent else None) for b in rig.data.bones if b.name in ("fk_upper_arm.L", "fk_upper_arm.R", "ik_hand.L", "ik_hand.R", "fk_thigh.L", "fk_thigh.R", "ik_foot.L", "DEF-upper_arm.L", "DEF-thigh.L", "DEF-thigh.R")}
print("PARENTS", res["parents"])
res["worst"] = dict(over_2x_outside_joint=max(p["edges_over_2x_outside_joint"] for p in res["poses"]), over_4x=max(p["edges_over_4x"] for p in res["poses"]), max_stretch=max(p["max_stretch"] for p in res["poses"]))
bpy.ops.object.mode_set(mode='OBJECT')
if tag:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(W, "tmp", "m6_%s_%s_%s.blend" % (subject, order, tag)), compress=True, copy=True)
write_json("m6_tears_%s_%s%s.json" % (subject, order, ("_" + tag) if tag else ""), res)
print("M6", subject, order, json.dumps(res["worst"]), json.dumps(res["weights"]))
