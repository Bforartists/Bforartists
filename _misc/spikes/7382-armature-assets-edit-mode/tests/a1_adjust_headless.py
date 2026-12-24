# SPDX-License-Identifier: GPL-2.0-or-later
"""Adjust session API headless: robot arm drop -> begin_drop -> move one anchor -> apply_session (Build) with parenting. Smoke test of adjust.py without a window."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
from bfa_rigging import adjust as A, adjust_ui
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "arms_test.blend"))
drop.register(); ops.register(); adjust_ui.register()
defn = definition()
plate = bpy.data.objects["Plate_Prosthetic_Mat_0"]
from bfa_rigging import guess as G
lo, hi = G._bbox(plate); c = (lo + hi) / 2
view = HV.MatView("front", c, True, dist=6.0)
dg = bpy.context.evaluated_depsgraph_get()
o, d = view.ray_at(view.project(c))
st = drop.make_state(dg, bpy.context.scene, defn, "arm", o, d)
part = A.begin_drop(bpy.context, st, defn)
print("ADJ", A.ADJ["title"], A.ADJ["guess_text"], len(A.ADJ["flat"]), "objs", len(A.ADJ["objs"]), "parent opt", bpy.context.window_manager.bfa_rig_adj_parent, "skin", bpy.context.window_manager.bfa_rig_adj_skin)
e0 = part["pos"]["elbow"].copy()
A.move_anchor(0, "elbow", e0 + Vector((0.05, 0, 0.03)))
print("moved", part["moved"], (part["pos"]["elbow"] - e0).length)
text = A.apply_session(bpy.context)
print(text)
rep = A.ADJ["last_report"]
rig = bpy.data.objects[rep["armature"]]
coll = rig.data.collections_all[rep["part_collection"]]
print({k: (coll[k] if not isinstance(coll[k], str) or len(coll[k]) < 120 else coll[k][:100] + "...") for k in coll.keys() if k.startswith("bfa_rigging")})
print("elbow bone head vs moved anchor", (rig.data.bones[[n for n in rig.data.bones.keys() if n.startswith("fk_forearm")][0]].head_local - (rig.matrix_world.inverted() @ (e0 + Vector((0.05, 0, 0.03))))).length)
A.end_session(bpy.context)
# re-adjust: Adjust Rig
parts = A.begin_rig(bpy.context, rig)
print("re-adjust parts", [p["label"] for p in parts], "anchors", len(A.ADJ["flat"]), "objs", len(A.ADJ["objs"]))
w0 = {o.name: o.matrix_world.copy() for o in bpy.data.objects if o.type == 'MESH' and o.parent == rig or (o.type == 'MESH')}
A.move_anchor(0, "wrist", parts[0]["pos"]["wrist"] + Vector((0.0, -0.05, 0.02)))
before_bones = sorted(b.name for b in rig.data.bones)
ids0 = {b.name: b.get("bfa_rig_id") for b in rig.data.bones}
print(A.apply_session(bpy.context))
ids1 = {b.name: b.get("bfa_rig_id") for b in rig.data.bones}
print("same bone names and ids:", before_bones == sorted(b.name for b in rig.data.bones) and ids0 == ids1)
worst = 0.0
for o in bpy.data.objects:
    if o.type == 'MESH' and o.name in w0:
        worst = max(worst, max(abs(a - b) for r0, r1 in zip(w0[o.name], o.matrix_world) for a, b in zip(r0, r1)))
print("pieces stayed where they were: max abs diff", worst)
A.end_session(bpy.context)
