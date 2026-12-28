# SPDX-License-Identifier: GPL-2.0-or-later
"""Mirror to Other Side on a built flat leg, then Build; run_bfa.sh - tests/t_mirror_op.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "t_tool.py")).read().split("@section")[0])
for case in ("flat_image", "flat_mesh"):
    T = open_case("simple", case)
    rig = new_armature()
    tool.activate(bpy.context); tool.sync(force=True)
    add(T, "leg.L")
    bpy.ops.bfa_rig.adjust_apply(parents='REPLACE')
    back_to_edit()
    p = next(x for x in A.parts() if x["kind"] == "built")
    A.select(p["uid"])
    r = bpy.ops.bfa_rig.asset_mirror()
    waiting = [q["label"] for q in A.pending_new()]
    if waiting:
        bpy.ops.bfa_rig.adjust_apply(parents='REPLACE')
        back_to_edit()
    rig = bpy.context.edit_object
    check("%s: Mirror to Other Side" % case, len(A.asset_colls(rig)) == 2, waiting=waiting, colls=[c.name for c in A.asset_colls(rig)])
    A.end_session(bpy.context, quiet=True)
    bpy.ops.object.mode_set(mode='OBJECT')
