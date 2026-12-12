# SPDX-License-Identifier: GPL-2.0-or-later
"""A5 headless: drop an Arm on a body that already has weights from another armature (a Rigify test body). The guess says so, skinning defaults off with the warning, Build makes
bones only and the existing vertex groups, weights and modifiers are identical before and after. Then the opt-in: only the new bones' groups are added. -- <mode: bones|optin>"""
import sys, os, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
import numpy as np
from bfa_rigging import adjust as A
mode = args()[0] if args() else "bones"
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "rigify_biped_light.blend"))
drop.register(); ops.register()
defn = definition()
body = bpy.data.objects["RGF BIPED Light"]
R = json.load(open(os.path.join(W, "blend", "ref_light.json")))
J = {k: body.matrix_world @ Vector(v) for k, v in R["L"].items() if v}


def snapshot(ob):
    names = [g.name for g in ob.vertex_groups]
    n = len(ob.data.vertices)
    Wm = np.zeros((n, len(names)), np.float32)
    for v in ob.data.vertices:
        for g in v.groups:
            Wm[v.index, g.group] = g.weight
    mods = [(m.name, m.type, m.object.name if getattr(m, "object", None) else None, m.show_viewport, m.show_render) for m in ob.modifiers]
    return dict(names=names, W=Wm, mods=mods, parent=(ob.parent.name if ob.parent else None, ob.parent_type, ob.parent_bone), matrix=[list(r) for r in ob.matrix_world])


before = snapshot(body)
rigify_before = (len(bpy.data.objects["RIG BIPED Light"].data.bones), sorted(b.name for b in bpy.data.objects["RIG BIPED Light"].data.bones))
mid = (J["elbow"] + J["wrist"]) / 2
view = HV.MatView("front", mid, True, dist=6.0)
dg = bpy.context.evaluated_depsgraph_get()
o, d = view.ray_at(view.project(mid))
st = drop.make_state(dg, bpy.context.scene, defn, "arm", o, d)
g = st.get("guess") or {}
res = dict(mode=mode, state_kind=st["kind"], guess=g.get("kind"), text=g.get("text"), needs_adjust=st.get("needs_adjust"), target=st.get("target"), reasons=(g.get("notes") or {}).get("reasons"))
skin = (g.get("notes") or {}).get("skin") or {}
res["skin_info"] = {k: v for k, v in skin.items()}
print("STATE", json.dumps(res, default=str))
opts = dict(skin=False) if mode == "bones" else dict(skin=True, skin_foreign_ok=True)
rep = drop.build_from_state(bpy.context, st, defn, opts=opts)
after = snapshot(body)
res["rig"] = rep["armature"]; res["bind"] = (rep.get("bind") or {}).get("mode")
res["groups_before"], res["groups_after"] = len(before["names"]), len(after["names"])
res["modifiers_before"], res["modifiers_after"] = [m[:3] for m in before["mods"]], [m[:3] for m in after["mods"]]
# weights of the original groups, compared by name
col = {n: i for i, n in enumerate(after["names"])}
diff = 0.0
rows_changed = 0
for i, n in enumerate(before["names"]):
    if n not in col:
        diff = 9.9
        continue
    dd = np.abs(after["W"][:, col[n]] - before["W"][:, i])
    diff = max(diff, float(dd.max()))
    rows_changed += int((dd > 0).sum())
res["original_groups_max_weight_difference"] = diff
res["original_group_entries_changed"] = rows_changed
res["new_groups"] = [n for n in after["names"] if n not in before["names"]]
res["parent_same"] = before["parent"] == after["parent"]
res["matrix_same"] = before["matrix"] == after["matrix"]
res["original_modifiers_unchanged"] = [m for m in before["mods"]] == [m for m in after["mods"] if m[0] in [b[0] for b in before["mods"]]]
res["vertex_group_order_same"] = after["names"][:len(before["names"])] == before["names"]
res["rigify_rig_untouched"] = (len(bpy.data.objects["RIG BIPED Light"].data.bones), sorted(b.name for b in bpy.data.objects["RIG BIPED Light"].data.bones)) == rigify_before
print(json.dumps(res, indent=1, default=str))
write_json("a5_foreign_%s.json" % mode, res)
