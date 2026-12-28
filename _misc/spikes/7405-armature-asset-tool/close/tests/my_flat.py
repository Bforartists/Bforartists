# SPDX-License-Identifier: GPL-2.0-or-later
"""Review: which flat pieces follow after Build, per set of dropped assets; every control of the rig is moved in turn. run_bfa.sh - tests/my_flat.py"""
import sys, os
HERE_ = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE_, "t_tool.py")).read().split("@section")[0])
import numpy as np
def tooled():
    rig = new_armature(); tool.activate(bpy.context) if not bpy.app.background else None; tool.sync(force=True); return rig
def followers(rig):
    """{object: number of pose bones that move it}"""
    out = {o.name: 0 for o in bpy.context.scene.objects if o.type == 'MESH' and o.visible_get()}
    base = points()
    for pb in rig.pose.bones:
        old = pb.matrix_basis.copy()
        pb.location = (0.07, 0.07, 0.07); bpy.context.view_layer.update()
        a = points()
        for n in out:
            if len(a[n]) and np.abs(a[n] - base[n]).max() > 0.004: out[n] += 1
        pb.matrix_basis = old; bpy.context.view_layer.update()
    return out
COMBOS = dict(limbs_L=("arm.L", "leg.L"), limbs_all=("arm.L", "arm.R", "leg.L", "leg.R"), one_arm=("arm.L",), spine_first=("spine", "arm.L", "arm.R", "leg.L", "leg.R"), spine_last=("arm.L", "leg.L", "arm.R", "leg.R", "spine"),
              mirror_L=("M", "arm.L", "leg.L"), mirror_spine=("M", "spine", "arm.R", "leg.R"), spine_only=("spine",))
CASES = ARGS or ["flat_image", "flat_mesh", "flat_gp"]
ONLY = None
for case in CASES:
    for name, seq in COMBOS.items():
        try:
            T = open_case("simple", case)
            rig = tooled()
            notes = []
            for limb_ in seq:
                if limb_ == "M":
                    rig.data.use_mirror_x = True; continue
                if limb_ != "spine" and limb_ not in T["joints"]: continue
                r = add(T, limb_)
            import bfa_rigging.hint as H
            c = H._session(bpy.context)
            print("GUIDE", c["title"], "|", c["next"], "|", [l for _t, l in c["lines"]])
            n_wait = len(A.pending_new())
            text = A.apply(bpy.context)
            rig = bpy.context.edit_object or bpy.context.object
            if bpy.context.mode != 'POSE': bpy.ops.object.mode_set(mode='OBJECT')
            bpy.context.view_layer.update()
            f = followers(rig)
            print("RES", case, name, "waited", n_wait, "loose:", [k for k, v in f.items() if not v], "following", sum(1 for v in f.values() if v), "of", len(f), "| says:", text, flush=True)
        except Exception as ex:
            traceback.print_exc(); print("RES", case, name, "EXC", repr(ex)[:200])
