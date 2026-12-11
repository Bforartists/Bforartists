# SPDX-License-Identifier: GPL-2.0-or-later
"""M8 (review round 4): Remove Last Built Part after a spine built into a rig with an arm: bones, parents and weights are back; the button is not offered after the rig is gone. Light biped."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
import numpy as np
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "mesh__biped_light.blend"))
drop.register(); ops.register()
body = bpy.data.objects["BIPED Light"]; R = refs("light", body)
D = {n: drop.read_definition_from_file(os.path.join(W, "bfa_rigging", "parts.blend"), n) for n in ("Part Spine", "Part Arm")}
view = HV.MatView("front", body.matrix_world @ Vector((0, 0, 0.9)), True)
def go(part, var, pt):
    dg = bpy.context.evaluated_depsgraph_get(); o, d = view.ray_at(view.project(pt))
    st = drop.make_state(dg, bpy.context.scene, D[part], var, o, d); assert st["kind"] == "ok", st["reason"]
    return drop.build_from_state(bpy.context, st, D[part])
go("Part Arm", "arm", (R["L"]["shoulder"] + R["L"]["elbow"]) / 2)
rig = bpy.data.objects["BIPED Light Rig"]
names0, W0 = build_part_dense = __import__("bfa_rigging.build", fromlist=["x"]).read_dense_weights(body)
par0 = {b.name: (b.parent.name if b.parent else None) for b in rig.data.bones}
nb0 = len(rig.data.bones)
rep = go("Part Spine", "spine", (R["L"]["shoulder"] + R["R"]["shoulder"]) / 2 - Vector((0, 0, 0.18)))
print("REPARENTED", rep.get("reparented"))
msg = drop.remove_last_built()
names1, W1 = __import__("bfa_rigging.build", fromlist=["x"]).read_dense_weights(body)
col = {n: k for k, n in enumerate(names1)}
diff = max((np.abs(W1[:, col[n]] - W0[:, k]).max() for k, n in enumerate(names0) if n in col), default=0)
par1 = {b.name: (b.parent.name if b.parent else None) for b in rig.data.bones}
res = dict(message=msg, bones_before=nb0, bones_after=len(rig.data.bones), max_weight_difference=float(diff), parents_equal=par0 == par1,
           parents_diff={k: (par0.get(k), par1.get(k)) for k in par0 if par0.get(k) != par1.get(k)}, button_offered_after_removal=drop.last_built_valid())
go("Part Arm", "arm", (R["R"]["shoulder"] + R["R"]["elbow"]) / 2)
res["button_offered_after_build"] = drop.last_built_valid()
bpy.data.objects.remove(bpy.data.objects["BIPED Light Rig"])      # as an undo of a new armature would
res["button_offered_after_rig_gone"] = drop.last_built_valid()
print("M8", json.dumps(res)); write_json("m8_remove.json", res)
