# SPDX-License-Identifier: GPL-2.0-or-later
"""Review 2, item 9 on a flat character: a built leg is posed, its knee moved in Edit Mode, built again: the pieces stand where they were drawn and follow the leg. run_bfa.sh - tests/r2_reflat.py"""
import sys, os
HERE_ = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE_, "t_tool.py")).read().split("@section")[0])
for f in ("flat_image", "flat_mesh"):
    for how in ("posed", "not posed"):
        try:
            T = open_case("simple", f)
            A.end_session(quiet=True); new_armature(); tool.sync(force=True)
            limb_ = next(k for k in T["joints"] if k.startswith("leg")); base = {o.name: o.matrix_world.copy() for o in bpy.data.objects if o.type in ('MESH', 'EMPTY')}
            p = add(T, limb_)[0]; A.ADJ["replace_parents"] = True; A.apply(bpy.context); rig = bpy.context.edit_object or bpy.context.object
            if rig.mode != 'POSE': bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='POSE')
            ik = next(b for b in rig.pose.bones if b.name.startswith("ik_foot.") ); ik.location = (0, 0.15, 0.2) if how == "posed" else (0, 0, 0); bpy.context.view_layer.update()
            bpy.ops.object.mode_set(mode='EDIT'); tool.sync(force=True); p = next(x for x in A.parts() if x["kind"] == "built"); A.select(p["uid"]); k = p["joint_names"][1]
            A.move_anchor(p["uid"], k, p["pos"][k] + Vector((0.02, 0, 0))); said = A.apply(bpy.context); rig = bpy.context.edit_object or bpy.context.object
            if rig.mode != 'POSE': bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='POSE')
            for b in rig.pose.bones: b.matrix_basis = Matrix()
            bpy.context.view_layer.update(); off = max(max((o.matrix_world.translation - m.translation).length, max((o.matrix_world.to_3x3().col[i] - m.to_3x3().col[i]).length for i in range(3))) for n, m in base.items() for o in [bpy.data.objects[n]])
            check("%s, %s: at rest every piece stands where it was drawn" % (f, how), off < 1e-4, off=round(off, 5), said=said)
        except Exception: traceback.print_exc(); check(f + how, False, err=traceback.format_exc()[-300:])
print("RES TOTAL", sum(c["ok"] for c in CHECKS), "of", len(CHECKS))
