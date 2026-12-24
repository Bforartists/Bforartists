# SPDX-License-Identifier: GPL-2.0-or-later
"""T5a (#7324): builds the hand-made arm into the light biped's left arm with the add-on (bone, constraint, driver, skin), saves tmp/p11_built.blend for T5b (plain Blender)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import contract as C, refit
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "mesh__biped_light.blend"))
body = bpy.data.objects["BIPED Light"]
R = json.load(open(os.path.join(W, "blend", "ref_light.json")))
lm = {k: body.matrix_world @ Vector(v) for k, v in R["L"].items() if v}
with bpy.data.libraries.load(os.path.join(W, "library", "live", "hand_arm.blend"), link=False) as (s, d):
    d.objects = ["Hand arm"]
src = d.objects[0]
c = C.read(src)
rep = refit.build_armature_part(c, c["variants"][0]["id"], src, lm, side="L", mesh=body, name="P11 Rig")
bpy.data.objects.remove(src)
out = os.path.join(W, "tmp", "p11_built.blend")
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
print("SAVED", out, rep["armature"], len(rep["bones"]), rep.get("bind", {}).get("mode"))
