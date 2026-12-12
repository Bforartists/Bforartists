# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H5: the envelope comparison made like-for-like. The builder compared the kit's heat bind (weights only around the part, the rest of the body held still by a
hold bone) with Blender's envelope weights on the whole body WITHOUT a hold bone (the armature modifier then makes a torso vertex with a tiny arm weight follow the arm fully).
Here: envelope weights from the envelopes the build set (bone.evaluate_envelope), capped at 1, the rest of each vertex given to the same hold bone. Same poses and measure.
-- <light|heavy|female|male> <heat|envelope_hold|envelope_raw>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
S = {"light": ("mesh__biped_light.blend", "BIPED Light", "ref_light.json"), "heavy": ("mesh__biped_heavy.blend", "BIPED Heavy", "ref_heavy.json"),
     "female": ("mesh__body_female_stylized.blend", "GEO-body_female_stylized", "ref_body_female_stylized.json"),
     "male": ("mesh__body_male_stylized.blend", "GEO-body_male_stylized", "ref_body_male_stylized.json")}
subj, method = args()[0], args()[1]
f, on, rf = S[subj]
bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND, f))
register_all()
body = bpy.data.objects[on]
REF = json.load(open(os.path.join(BLEND, rf)))
J = {k: body.matrix_world @ Vector(v) for k, v in REF["L"].items() if v}
d = defn()
view = View((0, 1, 0), focus=body.matrix_world @ Vector((0, 0, 0.9)), dist=5.0, persp=True)
st = state_at(d, "arm", (J["shoulder"] + J["elbow"]) / 2, view)
assert st["kind"] == "ok", st.get("reason")
ctx = bpy.context
rep = drop.build_from_state(ctx, st, d, opts=dict(skin=(method == "heat")))
rig = bpy.data.objects[rep["armature"]]
res = dict(subject=subj, method=method, envelopes=rep.get("envelopes"))
if method.startswith("envelope"):
    dnames = rep["deform_bones"]
    hold = build.ensure_hold(rig) if method == "envelope_hold" else None
    mw = rig.matrix_world.inverted() @ body.matrix_world
    groups = {n: body.vertex_groups.new(name=n) for n in dnames}
    hg = body.vertex_groups.new(name=hold) if hold else None
    nz = 0
    for v in body.data.vertices:
        p = mw @ v.co                                              # rig space
        w = {n: rig.data.bones[n].evaluate_envelope(p) for n in dnames}
        s = sum(w.values())
        if s > 1.0:
            w = {k: x / s for k, x in w.items()}; s = 1.0
        for n, x in w.items():
            if x > 0:
                groups[n].add([v.index], x, 'REPLACE')
        if s > 0:
            nz += 1
        if hg is not None and s < 1.0:
            hg.add([v.index], 1.0 - s, 'REPLACE')
    m = body.modifiers.new("Armature", 'ARMATURE'); m.object = rig
    res["vertices_with_envelope_weight"] = nz
ctx.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')
rig.pose.bones["ik_hand.L"]["ik"] = 0.0
bpy.ops.object.mode_set(mode='OBJECT')


def tear(label, rot):
    n = len(body.data.vertices)
    ne = len(body.data.edges); ed = np.empty(ne * 2, np.int32); body.data.edges.foreach_get("vertices", ed); ed = ed.reshape(ne, 2)
    def co():
        ev = body.evaluated_get(ctx.evaluated_depsgraph_get()); me = ev.to_mesh()
        c = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", c); ev.to_mesh_clear(); return c.reshape(-1, 3).astype(np.float64)
    # the measure on the base mesh edges: modifiers stack may subdivide; use the evaluated mesh only when its size matches
    c0 = co()
    if len(c0) != n:
        # evaluated mesh is subdivided: measure on its own edges
        ev = body.evaluated_get(ctx.evaluated_depsgraph_get()); me = ev.to_mesh()
        ne = len(me.edges); ed = np.empty(ne * 2, np.int32); me.edges.foreach_get("vertices", ed); ed = ed.reshape(ne, 2); ev.to_mesh_clear()
    l0 = np.linalg.norm(c0[ed[:, 0]] - c0[ed[:, 1]], axis=1)
    ctx.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    for k, e in rot.items():
        rig.pose.bones[k].rotation_mode = 'XYZ'; rig.pose.bones[k].rotation_euler = e
    ctx.view_layer.update()
    c1 = co()
    r = np.linalg.norm(c1[ed[:, 0]] - c1[ed[:, 1]], axis=1) / np.maximum(l0, 1e-9)
    for k in rot:
        rig.pose.bones[k].rotation_euler = (0, 0, 0)
    ctx.view_layer.update()
    bpy.ops.object.mode_set(mode='OBJECT')
    return dict(pose=label, over2x=int((r > 2).sum()), over4x=int((r > 4).sum()), max=round(float(r.max()), 1), edges=len(ed))


T = [tear("elbow 0.7", {"fk_forearm.L": (0.7, 0, 0)}), tear("wrist 0.9", {"fk_hand.L": (0.0, 0.9, 0.0)}), tear("shoulder 0.5", {"fk_upper_arm.L": (0.0, 0.0, 0.5)}),
     tear("elbow+wrist", {"fk_forearm.L": (0.6, 0, 0.3), "fk_hand.L": (0.0, 0.7, 0.0)})]
res["tears"] = T
res["sum"] = dict(over2x=sum(t["over2x"] for t in T), over4x=sum(t["over4x"] for t in T), max=max(t["max"] for t in T), edges=T[0]["edges"])
print("RESULT", subj, method, json.dumps(res["sum"]), res.get("vertices_with_envelope_weight"))
write("h5_envelope_%s_%s" % (subj, method), res)
