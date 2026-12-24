# SPDX-License-Identifier: GPL-2.0-or-later
"""Fix round: two characters that touch get one armature each (Object Mode, and dropping on the second while editing the first). -> run_bfa.sh - fix/t_two.py"""
import sys, os
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(W, "tests"))
from flib import *
register()
FU, FC = sys.modules["bfa_rigging.flat_ui"], sys.modules["bfa_rigging.flat_chain"]
PART = dict(arm="Part Arm", leg="Part Leg", spine="Part Spine")
spots = lambda T, who: [("arm", who + "_arm.L"), ("spine", who), ("leg", who + "_leg.L"), ("arm", who + "_arm.R"), ("leg", who + "_leg.R")]


def go(mode, order):
    T = json.load(open(os.path.join(W, "second_check/my/blend/two_close.json")))
    open_blend(os.path.join(W, "second_check/my/blend/two_close.blend"))
    rigs = {}
    edit_name = None
    for who in order:
        for kind, limb in spots(T, who):
            if kind == "spine":
                p = Vector((0.0 if who == "A" else 0.92, 0.0, 1.2))
            else:
                v = [Vector(x) for x in T["joints"][limb].values()]
                p = v[0].lerp(v[1], .6)
            d = defn(PART[kind])
            st = state(d, kind, *ray(p, T["normal"], T))
            if st.get("flat") is None:
                print("RES", mode, who, limb, "REFUSED", st.get("flat_refused")); continue
            foreign = sorted({i for i in st["flat"]["chosen"] if not i.startswith(who + "_")})
            try:
                rep, rig = build(st, d)
            except Exception as ex:
                print("RES", mode, who, limb, "ERROR", ex); continue
            rigs.setdefault(who, set()).add(rig.name)
            if foreign:
                print("RES", mode, who, limb, "took pieces of the other", foreign)
            if mode == "edit" and edit_name is None:
                edit_name = rig.name
                bpy.context.view_layer.objects.active = rig; rig.select_set(True); bpy.ops.object.mode_set(mode='EDIT')
    if bpy.context.mode != 'OBJECT':
        print("RES", mode, "still in", bpy.context.mode, "of", bpy.context.object.name)
        bpy.ops.object.mode_set(mode='OBJECT')
    print("RES", mode, order, "rigs", {k: sorted(v) for k, v in rigs.items()}, "armatures", sum(o.type == 'ARMATURE' for o in bpy.context.scene.objects))


for mode in ("object", "edit"):
    for order in ("AB", "BA"):
        go(mode, order)
