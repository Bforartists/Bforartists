# SPDX-License-Identifier: GPL-2.0-or-later
"""Fix round: spine with head, chain visibility, quadruped, two touching characters. -> results/t_fix.json   run_bfa.sh - fix/t_fix.py"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests"))
from flib import *
register()
FU, FC = sys.modules["bfa_rigging.flat_ui"], sys.modules["bfa_rigging.flat_chain"]
PART = dict(arm="Part Arm", leg="Part Leg", spine="Part Spine")


def at(T, limb, i=0, f=.6):
    v = [Vector(p) for p in T["joints"][limb].values()]
    return v[i].lerp(v[i + 1], f)


def drop_at(T, kind, p):
    d = defn(PART[kind])
    return d, state(d, kind, *ray(p, T["normal"], T))


def shown(rig):
    return sorted(pb.name for pb in rig.pose.bones if not pb.hide and any(c.name in ("FK", "IK") for c in pb.bone.collections))


def vis(rig, label):
    print("RES", label, "shown FK/IK", shown(rig))


for folder, case in (("new", "front_clothes"), ("new", "quadruped")):
    for order in ("spine_first", "legs_first"):
        T = open_case(folder, case)
        limbs = [l for l in T["joints"] if l != "spine"]
        order_ = ["spine"] + limbs if order == "spine_first" else limbs + ["spine"]
        rig = None
        for limb in order_:
            kind = "spine" if limb == "spine" else limb[:3]
            if limb == "spine":
                p = Vector(dict(front_clothes=(0.0, 0.0, 1.15), quadruped=(0.0, 0.0, 0.8))[case])
            else:
                p = at(T, limb)
            d, st = drop_at(T, kind, p)
            if st.get("flat") is None:
                print("RES", case, order, limb, "REFUSED", st.get("flat_refused") or st.get("reason")); continue
            m = st["flat"]
            if limb == "spine":
                print("RES", case, order, "spine chosen", m["chosen"], "front", m.get("front"))
            rep, rig = build(st, d, edit_rig=None) if False else build(st, d)
        if rig is None:
            continue
        print("RES", case, order, "armatures", sum(o.type == 'ARMATURE' for o in bpy.context.scene.objects), "colls", [c.name for c in rig.data.collections_all])
        for pb in rig.pose.bones:
            if pb.parent and (pb.name.startswith("fk_thigh") or pb.name.startswith("fk_upper")):
                print("RES    ", pb.name, "hangs from", pb.parent.name)
        vis(rig, "IK")
        set_ik(rig, 0.0); vis(rig, "FK")
        set_ik(rig, 0.5); print("RES half shown", len(shown(rig)))
        set_ik(rig, 1.0)
