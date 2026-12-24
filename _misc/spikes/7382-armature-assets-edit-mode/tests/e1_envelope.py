# SPDX-License-Identifier: GPL-2.0-or-later
"""E1 headless: do the envelope sizes the build sets (bone envelope distance and head/tail radius from the measured limb radius) make the automatic weights better? One arm built on a
body, weighted (a) by the kit's heat weights (round 4's bind) or (b) by Blender's envelope weights from those envelopes (parent_set ARMATURE_ENVELOPE on a bones-only build); the arm is
posed (elbow, wrist, shoulder) and the edges stretched over 2x / 4x counted (round 4's measure).  -- <light|heavy|female|male> <heat|envelope>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
subject, method = args()[0], args()[1]
S = SUBJECTS[subject]
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", S["blend"]))
drop.register(); ops.register()
body = bpy.data.objects[S["obj"]]
defn = definition()
R = refs(subject, body)
view = HV.MatView("front", body.matrix_world @ Vector((0, 0, 0.9)), True)
dg = bpy.context.evaluated_depsgraph_get()
pt = (R["L"]["shoulder"] + R["L"]["elbow"]) / 2
o, d = view.ray_at(view.project(pt))
st = drop.make_state(dg, bpy.context.scene, defn, "arm", o, d)
assert st["kind"] == "ok", st["reason"]
rep = drop.build_from_state(bpy.context, st, defn, opts=dict(skin=(method == "heat")))
rig = bpy.data.objects[rep["armature"]]
if method == "envelope":
    for o_ in bpy.context.view_layer.objects:
        o_.select_set(False)
    body.select_set(True); rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    with bpy.context.temp_override(active_object=rig, object=rig, selected_objects=[body, rig], selected_editable_objects=[body, rig]):
        bpy.ops.object.parent_set(type='ARMATURE_ENVELOPE')
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')
rig.pose.bones["ik_hand.L"]["ik"] = 0.0
bpy.ops.object.mode_set(mode='OBJECT')
tears = [tear_probe([body], rig, "elbow 0.7", {"fk_forearm.L": (0.7, 0, 0)}), tear_probe([body], rig, "wrist 0.9", {"fk_hand.L": (0.0, 0.9, 0.0)}), tear_probe([body], rig, "shoulder 0.5", {"fk_upper_arm.L": (0.0, 0.0, 0.5)}),
         tear_probe([body], rig, "elbow+wrist", {"fk_forearm.L": (0.6, 0, 0.3), "fk_hand.L": (0.0, 0.7, 0.0)})]
res = dict(subject=subject, method=method, envelopes=rep.get("envelopes"), over2x=sum(t["edges_over_2x"] for t in tears), over4x=sum(t["edges_over_4x"] for t in tears), max_stretch=max(t["max_stretch"] for t in tears), edges=tears[0]["edges"], tears=tears)
print("E1", subject, method, res["over2x"], res["over4x"], res["max_stretch"], res["edges"])
write_json("e1_envelope_%s_%s.json" % (subject, method), res)
