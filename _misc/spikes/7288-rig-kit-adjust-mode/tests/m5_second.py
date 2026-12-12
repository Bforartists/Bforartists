# SPDX-License-Identifier: GPL-2.0-or-later
"""M5 (point 4 of the first hands-on): a second arm on the other side of a mesh that already got one. Headless, through the release path.
Left arm, then right arm, both with the cursor on the upper arm (no socket). Expected: one armature, two arms, both deform, the first arm's weights
are the same outside the second arm's neighbourhood. -- <subject light|female|heavy|male>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
subject = args()[0]
S = SUBJECTS[subject]
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", S["blend"]))
drop.register(); ops.register()
body = bpy.data.objects[S["obj"]]
defn = definition()
R = refs(subject, body)
view = HV.MatView("front", body.matrix_world @ Vector((0, 0, 0.9)), True)
res = dict(subject=subject)
def go(side):
    dg = bpy.context.evaluated_depsgraph_get()
    pt = (R[side]["shoulder"] + R[side]["elbow"]) / 2
    o, d = view.ray_at(view.project(pt))
    st = drop.make_state(dg, bpy.context.scene, defn, "arm", o, d)
    rec = dict(side=side, kind=st["kind"], reason=st["reason"], attach=None if not st.get("attach") else {k: v for k, v in st["attach"].items() if k != "point"}, target=st.get("target"))
    if st["kind"] == "ok":
        rep = drop.build_from_state(bpy.context, st, defn)
        rec.update(bones=len(rep["bones"]), suffix=rep["suffix"], attach_text=rep["attach"], new_armature=rep["new_armature"], bind=rep["bind"].get("mode"))
    return st, rec
st1, r1 = go("L")
rig = bpy.data.objects[body.name + " Rig"]
W1 = weights(body)
st2, r2 = go("R")
W2 = weights(body)
res["first"], res["second"] = r1, r2
rigs = [o.name for o in bpy.data.objects if o.type == 'ARMATURE']
res["armatures"] = rigs
res["parts"] = validate(rig)["parts"]
res["errors"] = validate(rig)["errors"]
# first arm's groups intact outside the second arm's neighbourhood
second_bones = [n for n in ("DEF-upper_arm.R", "DEF-upper_arm.twist.R", "DEF-forearm.R", "DEF-forearm.twist.R", "DEF-hand.R") if n in rig.data.bones]
segs = [(rig.matrix_world @ rig.data.bones[n].head_local, rig.matrix_world @ rig.data.bones[n].tail_local) for n in second_bones]
first_groups = [g.name for g in body.vertex_groups if g.name.endswith(".L") or ".L." in g.name]
ch = []
for vi, v in enumerate(body.data.vertices):
    p = body.matrix_world @ v.co
    if min(seg_dist(p, a, b) for a, b in segs) < 0.30:
        continue
    for gname in first_groups:
        ch.append(abs(W1[vi].get(gname, 0.0) - W2[vi].get(gname, 0.0)))
res["first_arm_weight_change_outside_0.30m"] = dict(values=len(ch), max=round(max(ch), 6) if ch else None, changed=sum(1 for x in ch if x > 1e-6))
# both deform: move each IK hand, count near vertices that follow
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')
def coords():
    ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); c = [body.matrix_world @ v.co for v in me.vertices]; ev.to_mesh_clear(); return c
for side in ("L", "R"):
    bones = ["DEF-upper_arm." + side, "DEF-forearm." + side, "DEF-hand." + side]
    c0 = coords()
    segs = [(rig.matrix_world @ rig.data.bones[n].head_local, rig.matrix_world @ rig.data.bones[n].tail_local) for n in bones]
    pb = rig.pose.bones["ik_hand." + side]
    pb.location = Vector(pb.location) + (pb.matrix.to_3x3().inverted() @ rig.matrix_world.to_3x3().inverted() @ Vector((0, -0.15, 0.15)))
    rig.update_tag(); bpy.context.view_layer.update()
    c1 = coords()
    near = [i for i, p in enumerate(c0) if min(seg_dist(p, a, b) for a, b in segs) <= 0.08]
    far = [i for i, p in enumerate(c0) if min(seg_dist(p, a, b) for a, b in segs) >= 0.30]
    res["pose_" + side] = dict(near=len(near), near_moved_over_5mm=sum(1 for i in near if (c1[i] - c0[i]).length > 0.005), far=len(far), far_moved_over_1mm=sum(1 for i in far if (c1[i] - c0[i]).length > 0.001))
    pb.location = (0, 0, 0); rig.update_tag(); bpy.context.view_layer.update()
bpy.ops.object.mode_set(mode='OBJECT')
write_json("m5_second_%s.json" % subject, res)
print("M5", subject, json.dumps(res, default=str)[:1500])
