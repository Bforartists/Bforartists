# SPDX-License-Identifier: GPL-2.0-or-later
"""Review 2: what the drop says of the flat test files my_flat stops on, and whether the add-on itself ever adds a refused drop. run_bfa.sh - tests/r2_gp.py"""
import sys, os
HERE_ = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE_, "t_tool.py")).read().split("@section")[0])
for case in ("flat_image", "flat_mesh", "flat_gp"):
    T = open_case("simple", case); rig = new_armature(); tool.sync(force=True)
    print("RES", case, "objects", [(o.name, o.type, o.visible_get()) for o in bpy.context.scene.objects][:8], "keys", list(T))
    for limb_ in list(T["joints"]):
        kind = limb_.split(".")[0]; d = defn(PART[kind]); names = list(T["joints"][limb_])
        said = []
        for i, f in ((0, 0.6), (1, 0.5), (1, 0.8), (2, 0.5), (0, 0.85)):
            p = Vector(T["joints"][limb_][names[i]]).lerp(Vector(T["joints"][limb_][names[i + 1]]), f)
            st = state(d, kind, *ray(p, T["normal"], T))
            said.append((st.get("kind"), st.get("flat") is not None, (st.get("reason") or "")[:90], len((st.get("tube") or {}).get("joints") or ()), drop.can_drop(st) if hasattr(drop, "can_drop") else None))
        print("RES", case, limb_, said, flush=True)
