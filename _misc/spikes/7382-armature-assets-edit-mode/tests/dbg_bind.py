import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import drop, contract as C, refit, build as B
from mathutils import Vector
import numpy as np
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "two_meshes.blend"))
body = bpy.data.objects["BIPED Light"]
R = json.load(open(os.path.join(W, "blend", "ref_light.json")))
lm = {k: body.matrix_world @ Vector(v) for k, v in R["L"].items() if v}
def coords():
    ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); c = np.array([tuple(body.matrix_world @ v.co) for v in me.vertices]); ev.to_mesh_clear(); return c
c0 = coords()
with bpy.data.libraries.load(os.path.join(W, "library", "live", "hand_arm.blend"), link=False) as (s, d):
    d.objects = ["Hand arm"]
src = d.objects[0]
c = C.read(src)
v = c["variants"][0]
rep = refit.build_armature_part(c, v["id"], src, lm, side="L", mesh=body, name="Dbg Rig")
rig = bpy.data.objects[rep["armature"]]
bpy.context.view_layer.update()
c1 = coords()
mv = np.linalg.norm(c1 - c0, axis=1) * 1000
print("BIND", rep.get("bind"), "weights", rep.get("weights"))
print("MOVED over 1mm:", int((mv > 1).sum()), "max", float(mv.max()))
print("deform", rep["deform_bones"])
for n in rep["deform_bones"]:
    pb = rig.pose.bones[n]
    print(n, "head diff mm", round((pb.head - rig.data.bones[n].head_local).length*1000,3), "tail", round((pb.tail - rig.data.bones[n].tail_local).length*1000,3))
