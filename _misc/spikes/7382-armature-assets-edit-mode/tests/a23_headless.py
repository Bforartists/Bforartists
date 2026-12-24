# SPDX-License-Identifier: GPL-2.0-or-later
"""A2 / A3 headless: the alien arm (two meshes: the group guess) and the skeleton arm (one open mesh: the shape guess). Drop Arm through make_state, open the adjust session, move two anchors,
Build with skinning (heat weights) or with envelope weights, pose the elbow and the wrist, measure the edge stretch (round 4's measure).  -- <alien|bones> <heat|envelope|none>"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
from bfa_rigging import adjust as A, adjust_ui, guess as G, attach
subj, method = args()[0], args()[1]
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "arms_test.blend"))
drop.register(); ops.register(); adjust_ui.register()
defn = definition()
objs = {"alien": ["Volume173_Volume172_0", "Volume173_Volume81_copy000_0"], "bones": ["Object_4"]}[subj]
meshes = [bpy.data.objects[n] for n in objs]
P = G.world_points(bpy.context.evaluated_depsgraph_get(), meshes)
ctr = Vector(P.mean(axis=0))
# cursor: the vertex nearest to the thicker end region: use the centre of the mesh's nearest surface along the front view
view = HV.MatView("front", ctr, True, dist=8.0)
dg = bpy.context.evaluated_depsgraph_get()
res = dict(subject=subj, method=method)
best = None
for fx in (0.0, 0.15, -0.15, 0.3, -0.3):
    for fz in (0.0, 0.2, -0.2, 0.4, -0.4):
        pt = ctr + Vector((fx, 0, fz)) * 1.0
        o, d = view.ray_at(view.project(pt))
        hits = drop.placement.all_hits(dg, o, d, 1e4)
        if hits and hits[0]["obj"] in meshes:
            best = (o, d, hits[0]["location"])
            break
    if best:
        break
o, d, loc = best
st = drop.make_state(dg, bpy.context.scene, defn, "arm", o, d, max_radius=0.12)
g = st.get("guess") or {}
res["state"] = dict(kind=st["kind"], guess=g.get("kind"), text=g.get("text"), needs_adjust=st.get("needs_adjust"), reason=st.get("reason"), targets=st.get("targets"), notes={k: v for k, v in (g.get("notes") or {}).items() if k != "skin"})
print("STATE", json.dumps(res["state"], default=str)[:700])
part = A.begin_drop(bpy.context, st, defn)
res["skin_info"] = A.ADJ.get("skin_info")
res["anchors_guessed"] = {n: [round(c, 3) for c in v] for n, v in part["pos"].items()}
# two anchors moved by hand (as the artist would): the elbow and the wrist, a few cm
for n, dv in (("elbow", Vector((0.03, 0, 0.04))), ("wrist", Vector((-0.02, 0, 0.03)))):
    A.move_anchor(0, n, part["pos"][n] + dv * (P.max(axis=0) - P.min(axis=0)).max() / 2.0)
wm = bpy.context.window_manager
res["options_at_start"] = dict(parent=wm.bfa_rig_adj_parent, skin=wm.bfa_rig_adj_skin)
wm.bfa_rig_adj_skin = method == "heat"
wm.bfa_rig_adj_parent = False
t0 = time.perf_counter()
text = A.apply_session(bpy.context)
res["build_ms"] = round((time.perf_counter() - t0) * 1000, 1)
res["build_text"] = text
rep = A.ADJ["last_report"]
rig = bpy.data.objects[rep["armature"]]
A.end_session(bpy.context)
if method == "envelope":
    # envelope weights from the envelope distances the build set: the alternative to heat weights (measured, not part of the add-on)
    for m in meshes:
        for o_ in bpy.context.view_layer.objects:
            o_.select_set(False)
        m.select_set(True); rig.select_set(True)
        bpy.context.view_layer.objects.active = rig
        with bpy.context.temp_override(active_object=rig, object=rig, selected_objects=[m, rig], selected_editable_objects=[m, rig]):
            bpy.ops.object.parent_set(type='ARMATURE_ENVELOPE')
res["envelopes"] = rep.get("envelopes")
res["bind"] = rep.get("bind_extra") or (rep.get("bind") or {}).get("mode")
suf = rep["bones"][1].split("fk_upper_arm")[1]
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')
rig.pose.bones["ik_hand" + suf]["ik"] = 0.0
bpy.ops.object.mode_set(mode='OBJECT')
tears = [tear_probe(meshes, rig, "elbow 0.7", {"fk_forearm" + suf: (0.7, 0, 0)}), tear_probe(meshes, rig, "wrist 0.9", {"fk_hand" + suf: (0.0, 0.9, 0.0)}),
         tear_probe(meshes, rig, "shoulder 0.5", {"fk_upper_arm" + suf: (0.0, 0.0, 0.5)}), tear_probe(meshes, rig, "elbow+wrist", {"fk_forearm" + suf: (0.6, 0, 0.3), "fk_hand" + suf: (0.0, 0.7, 0.0)})]
res["tears"] = tears
res["tears_summary"] = dict(over2x=sum(t["edges_over_2x"] for t in tears), over4x=sum(t["edges_over_4x"] for t in tears), max_stretch=max(t["max_stretch"] for t in tears), edges=tears[0]["edges"])
print(json.dumps({k: res[k] for k in ("subject", "method", "build_ms", "build_text", "tears_summary", "skin_info", "bind")}, default=str, indent=1))
write_json("a23_%s_%s.json" % (subj, method), res)
