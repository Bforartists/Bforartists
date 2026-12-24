# SPDX-License-Identifier: GPL-2.0-or-later
"""T7 (#7324): costs in plain numbers. Part Edit on the 222-bone Rigify rig: opening (first guess), the bone-end candidates (what a draw and a click walk), a pick; Mark as Part (contract,
asset, tile picture) on the hand-built arm; the contract's definition read (cached) and the build of the part. Headless; ms are wall clock on this machine."""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import contract as C, refit, partedit as P, drop
from mathutils import Vector
bfa_rigging.register()
res = {}


def tm(f, n=1):
    t = time.perf_counter()
    for _ in range(n):
        r = f()
    return (time.perf_counter() - t) * 1000 / n, r


bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "rigify_biped_light.blend"))
rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith("RIG"))
res["rigify_bones"] = len(rig.data.bones)
bpy.context.view_layer.objects.active = rig
ms, _ = tm(lambda: C.guess_from_armature(rig))
res["guess_ms"] = round(ms, 2)
ms, _ = tm(lambda: P.begin(bpy.context, rig))
res["begin_ms"] = round(ms, 2)
res["guess_joints"] = [(j["id"], j["bone"]) for j in P.view()["joints"]]
res["guess_kind"] = P.PE["c"]["kind"]
ms, cands = tm(lambda: P.candidates(), 20)
res["candidates_ms"] = round(ms, 3)
res["candidates"] = len(cands)
ms, _ = tm(lambda: P._items(), 200)
res["items_ms"] = round(ms, 4)
P.end_session()
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "test_part_arm.blend"))
rig = bpy.data.objects["Arm FKIK"]
del rig["bfa_rigging_part"], rig["bfa_rigging_part_version"]
bpy.context.view_layer.objects.active = rig
P.begin(bpy.context, rig)
ms, r = tm(lambda: P.mark_as_part(bpy.context))
res["mark_as_part_ms"] = round(ms, 1)
P.end_session()
defn = drop.definition_from_object(rig)
ms, _ = tm(lambda: drop.definition_from_object(rig), 50)
res["definition_ms_each"] = round(ms, 3)
c = C.read(rig)
v = c["variants"][0]
rest = refit.joint_rest_positions(rig, v)
lm = {k: Vector(p) for k, p in rest.items()}
ms, rep = tm(lambda: refit.build_armature_part(c, v["id"], rig, lm, side="L", name="Cost Rig"))
res["build_ms_total"] = round(ms, 1)
res["build_ms_reported"] = round(rep["ms"], 1)
res["fits"] = rep["fits"]
write_json("t7_costs.json", res)
print("COSTS", json.dumps(res))
