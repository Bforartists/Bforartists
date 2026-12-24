# SPDX-License-Identifier: GPL-2.0-or-later
"""T5b (#7324, P11): the saved built rig opens and poses in PLAIN Blender (no add-on, no kit): the IK hand drives the arm, the mesh follows, the drivers and constraints have no errors, the
custom shapes and bone collections are there. Run with run_blender.sh (-Y: scripts allowed). Writes results/p11_plain_blender.json."""
import bpy, os, sys, json
from mathutils import Vector
import numpy as np
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
res = dict(checks=[], program=bpy.app.version_string)


def check(name, ok, **kw):
    res["checks"].append(dict(name=name, ok=bool(ok), **kw))
    print("CHECK", "PASS" if ok else "FAIL", name, json.dumps(kw, default=str)[:300])


check("no kit loaded: the add-on module is not importable here", "bfa_rigging" not in sys.modules)
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "tmp", "p11_built.blend"))
rig = bpy.data.objects["P11 Rig"]
body = bpy.data.objects["BIPED Light"]
pb = rig.pose.bones
check("the rig opens with its bones, shapes, collections", len(rig.data.bones) >= 16 and sum(1 for p in pb if p.custom_shape) >= 4 and len(rig.data.collections_all) >= 5, bones=len(rig.data.bones))
check("drivers survive and are valid", len(rig.animation_data.drivers) == 3 and all(not fc.driver.is_valid is False for fc in rig.animation_data.drivers) and all(fc.driver.is_valid for fc in rig.animation_data.drivers), drivers=len(rig.animation_data.drivers))
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')
bpy.context.view_layer.update()


def mesh_pts():
    ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh()
    a = np.array([tuple(body.matrix_world @ v.co) for v in me.vertices]); ev.to_mesh_clear(); return a
m0 = mesh_pts()
hand0 = Vector(pb["DEF-hand.L"].head)
ik = pb["ik_hand.L"]
ik.location = (0.0, 0.0, -0.15)
bpy.context.view_layer.update()
hand1 = Vector(pb["DEF-hand.L"].head)
check("posing the IK hand moves the deform hand (IK solved by plain Blender)", (hand1 - hand0).length > 0.05, moved_mm=round((hand1 - hand0).length * 1000, 1))
m1 = mesh_pts()
mv = np.linalg.norm(m1 - m0, axis=1) * 1000
check("the mesh follows the posed arm", int((mv > 5).sum()) > 20, over_5mm=int((mv > 5).sum()), max_mm=round(float(mv.max()), 1))
check("vertices far from the arm stay (legs and head)", float(mv[m0[:, 2] < 0.9].max()) < 1.0, legs_max_mm=round(float(mv[m0[:, 2] < 0.9].max()), 3))
ik.location = (0, 0, 0)
ik["ik"] = 0.0
bpy.context.view_layer.update()
fk = pb["fk_fore.L"]
fk.rotation_mode = 'XYZ'
fk.rotation_euler = (0, 0, -0.8)
bpy.context.view_layer.update()
hand2 = Vector(pb["DEF-hand.L"].head)
check("switching to FK (the driver reads the custom property) and bending the FK forearm moves the hand", (hand2 - hand0).length > 0.05, moved_mm=round((hand2 - hand0).length * 1000, 1))
res["all_ok"] = all(c["ok"] for c in res["checks"])
os.makedirs(os.path.join(W, "results"), exist_ok=True)
json.dump(res, open(os.path.join(W, "results", "p11_plain_blender.json"), "w"), indent=1)
print("P11 all_ok", res["all_ok"])
