# SPDX-License-Identifier: GPL-2.0-or-later
"""M5b: bind from the proxy against the automatic bind, on the same arm of the same mesh: time, and the deformation when the arm is posed
(max and 99th percentile vertex difference, mm). Headless. -- <case light|female|sculpt3k|sculpt198k> <mode auto|proxy>
The result of each run is written; tests/m5_bind_compare.py reads both and prints the difference (it needs both vertex dumps)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
import numpy as np
case, mode = args()[0], args()[1]
FILES = dict(light=("mesh__biped_light.blend", "BIPED Light"), female=("mesh__body_female_stylized.blend", "GEO-body_female_stylized"),
             sculpt3k=("Arm-Sculpt-CC0.blend", "Mirrored skin modifier mesh__0.001"), sculpt198k=("Arm-Sculpt-CC0.blend", "Mirrored skin modifier mesh.001__0.001"))
blend, oname = FILES[case]
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", blend))
drop.register(); ops.register()
body = bpy.data.objects[oname]
defn = definition()
maxr = 0.3 if case.startswith("sculpt") else 0.12
dg = bpy.context.evaluated_depsgraph_get()
drop.FORCE_BIND = mode
# aim at the middle of the arm: a surface point near the patch centre for the sculpts, the reference upper arm for the bodies
if case.startswith("sculpt"):
    nv = len(body.data.vertices); co = np.empty(nv * 3, np.float32); body.data.vertices.foreach_get("co", co); co = co.reshape(nv, 3)
    c = co.mean(axis=0); i = int(np.argmin(np.linalg.norm(co - c, axis=1) + 0.0)); p = body.matrix_world @ Vector(co[i])
    view = HV.MatView("front", p, False); o, d = view.ray_at(view.project(p))
else:
    R = refs(case, body)["L"]
    view = HV.MatView("front", body.matrix_world @ Vector((0, 0, 0.9)), True)
    o, d = view.ray_at(view.project((R["shoulder"] + R["elbow"]) / 2))
t0 = time.perf_counter()
st = drop.make_state(dg, bpy.context.scene, defn, "arm", o, d, max_radius=maxr)
t_state = (time.perf_counter() - t0) * 1000
res = dict(case=case, mode=mode, kind=st["kind"], reason=st["reason"], state_ms=round(t_state, 1))
if st["kind"] == "ok":
    t0 = time.perf_counter()
    rep = drop.build_from_state(bpy.context, st, defn)
    res.update(release_ms=round((time.perf_counter() - t0) * 1000, 1), bind=rep["bind"], build_ms=round(rep["ms"], 1))
    rig = bpy.data.objects[rep["armature"]]
    suf = rep["suffix"]
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones["ik_hand" + suf]
    pb.location = Vector(pb.location) + (pb.matrix.to_3x3().inverted() @ rig.matrix_world.to_3x3().inverted() @ Vector((0.0, -0.15, 0.15)) * (4.0 if case.startswith("sculpt") else 1.0))
    rig.update_tag(); bpy.context.view_layer.update()
    ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); n = len(me.vertices)
    c1 = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", c1); ev.to_mesh_clear()
    np.save(os.path.join(W, "tmp", "m5bind_%s_%s.npy" % (case, mode)), c1.reshape(n, 3))
    bpy.ops.object.mode_set(mode='OBJECT')
    # how many vertices got any weight from the new bones
    names = {g.index: g.name for g in body.vertex_groups}
    res["vertices"] = n
    res["weighted_vertices"] = sum(1 for v in body.data.vertices if any(names[g.group] in rep["deform_bones"] and g.weight > 0 for g in v.groups))
write_json("m5_bind_%s_%s.json" % (case, mode), res)
print("M5B", json.dumps(res, default=str)[:900])
