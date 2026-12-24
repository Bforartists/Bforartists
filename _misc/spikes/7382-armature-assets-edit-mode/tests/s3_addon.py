# SPDX-License-Identifier: GPL-2.0-or-later
"""S3 (headless): the add-on enabled and disabled twice through the preferences operators leaves nothing but the asset library entry. With `swap` as argument the changed
interface script is swapped in first, so the hooks are filled and must empty again."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, W)
import bpy
swapped = "swap" in sys.argv
if swapped:
    import intree_swap
    intree_swap.swap(quiet=True)
import bl_ui.space_view3d as sv
sys.path.insert(0, os.path.join(W, "bfa_rigging", "tests"))
from test_register import snapshot


def state():
    c, p, h, k = snapshot()
    hooks = [len(getattr(getattr(sv, a, None), b, ())) for a, b in (("VIEW3D_MT_object_mode", "draw_hooks"), ("VIEW3D_MT_object_mode", "label_hooks"), ("VIEW3D_HT_header", "overlay_hooks"),
                                                                    ("VIEW3D_AST_object", "hidden_tags"))]
    menus = {m: len(getattr(bpy.types, m)._dyn_ui_initialize()) for m in ("VIEW3D_MT_object", "VIEW3D_MT_pose", "VIEW3D_MT_edit_armature", "VIEW3D_MT_armature_add", "VIEW3D_HT_tool_header")}
    return dict(classes=c, props=p, handlers=h, keys=k, hooks=hooks, menus=menus, libraries=[l.name for l in bpy.context.preferences.filepaths.asset_libraries])


before = state()
for cycle in range(2):
    bpy.ops.preferences.addon_enable(module="bfa_rigging")
    on = state()
    print("S3 cycle", cycle, "on: +classes", len(on["classes"] - before["classes"]), "hooks", on["hooks"], "keys", len(on["keys"]) - len(before["keys"]), "menus",
          {m: on["menus"][m] - before["menus"][m] for m in on["menus"]})
    bpy.ops.preferences.addon_disable(module="bfa_rigging")
    off = state()
    print("S3 cycle", cycle, "off leftover:", {k: (sorted(set(off[k]) - set(before[k])) if isinstance(off[k], (set, list)) and k not in ("hooks",) else off[k]) for k in off if off[k] != before[k]})
