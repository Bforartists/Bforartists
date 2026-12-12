# SPDX-License-Identifier: GPL-2.0-or-later
"""M7 (review round 4): a body scaled 1.3 or 0.5 behaves like the original (spine, arms, legs found from the sockets); a mesh turned in its data is refused with a reason about
the frame; a mesh with a Mirror modifier is refused with a reason. Light biped. -- no args"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
res = {}
D = None
def run(case, scale=1.0, turn=False, mirror=False):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "mesh__biped_light.blend"))
    if not getattr(bpy, '_m7reg', False):
        drop.register(); ops.register(); bpy._m7reg = True
    global D
    D = {n: drop.read_definition_from_file(os.path.join(W, "bfa_rigging", "parts.blend"), n) for n in ("Part Spine", "Part Arm", "Part Leg")}
    body = bpy.data.objects["BIPED Light"]
    if scale != 1.0:
        body.scale = (scale,) * 3
    if turn:
        body.rotation_euler = (0, 0, 1.5708); bpy.context.view_layer.objects.active = body; body.select_set(True)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    if mirror:
        body.modifiers.new("Mirror", 'MIRROR')
    bpy.context.view_layer.update()
    R = refs("light", body)
    view = HV.MatView("front", body.matrix_world @ Vector((0, 0, 0.9 * scale)), True)
    dg = bpy.context.evaluated_depsgraph_get()
    rec = []
    chest = (R["L"]["shoulder"] + R["R"]["shoulder"]) / 2 - Vector((0, 0, 0.18 * scale))
    if turn:
        view = HV.MatView("top", body.matrix_world @ Vector((0, 0, 0.9)), True)
        chest = (R["L"]["shoulder"] + R["R"]["shoulder"]) / 2
    o, d = view.ray_at(view.project(chest))
    st = drop.make_state(dg, bpy.context.scene, D["Part Spine"], "spine", o, d)
    rec.append(("spine", st["kind"], st["reason"][:160]))
    if st["kind"] == "ok":
        drop.build_from_state(bpy.context, st, D["Part Spine"])
        S_ = {s["bone"]: s for s in drop.find_sockets(bpy.context.scene, "limb_root,leg_root,head_root")}
        for part, fmt, var in (("Part Arm", "SOCK-shoulder.%s", "arm"), ("Part Leg", "SOCK-hip.%s", "leg")):
            for side in "LR":
                dg = bpy.context.evaluated_depsgraph_get()
                o, d = view.ray_at(view.project(S_[fmt % side]["pos"]))
                st2 = drop.make_state(dg, bpy.context.scene, D[part], var, o, d)
                rec.append((var + "." + side, st2["kind"], st2["reason"][:120], round(st2["tube"].get("length", 0), 2)))
                if st2["kind"] == "ok":
                    drop.build_from_state(bpy.context, st2, D[part])
    res[case] = rec
    print("M7", case, json.dumps(rec))
run("scaled_1.3", 1.3)
run("scaled_0.5", 0.5)
run("data_turned_90", turn=True)
run("mirror_modifier", mirror=True)
write_json("m7_scale.json", res)
