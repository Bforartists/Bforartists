# SPDX-License-Identifier: GPL-2.0-or-later
"""Rigs built and saved by the previous add-on still adjust with this one: its posed files are opened, the tool's session read, a joint moved, applied.
TAG=old: (RV_ADDON = previous) builds and saves; TAG=new adjusts.  run_bfa.sh - tests/t_older.py old|new"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flib import *
register()
D = os.path.join(W, "results", "older")
os.makedirs(D, exist_ok=True)
CASES = [("flat_image", "arm.L", "Part Arm", "arm"), ("flat_mesh", "leg.L", "Part Leg", "leg")]
for case, limb, part, kind in CASES:
    path = os.path.join(D, case + "_" + kind + ".blend")
    if ARGS[0] == "old":
        T = open_case("simple", case)
        v = [Vector(p) for p in T["joints"][limb].values()]
        d = defn(part)
        o, dr = ray(v[0].lerp(v[1], 0.6), T["normal"], T)
        build(state(d, kind, o, dr), d)
        bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
        print("RES old saved", case)
        continue
    open_blend(path)
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    from bfa_rigging import tool
    tool.activate(bpy.context); tool.sync(force=True)
    A.sync_built(bpy.context, rig)
    p = next((x for x in A.parts() if x["kind"] == "built"), None)
    ok = p is not None
    if ok:
        A.select(p["uid"])
        n = p["joint_names"][1]
        before = {b.name: tuple(round(x, 4) for x in b.head) for b in rig.data.edit_bones}
        A.push_history()
        A.move_anchor(p["uid"], n, p["pos"][n] + Vector((0.03, 0, 0.02)))
        print("RES apply", bpy.ops.bfa_rig.adjust_apply(parents='REPLACE'))
        rig = bpy.context.edit_object
        moved = sum(before[b.name] != tuple(round(x, 4) for x in b.head) for b in rig.data.edit_bones if b.name in before)
        ok = moved > 0
    print("RES %s older rig adjusts: %s %s" % ("PASS" if ok else "FAIL", case, p and p["label"]))
