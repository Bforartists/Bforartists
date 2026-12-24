# SPDX-License-Identifier: GPL-2.0-or-later
"""S2 (headless): the add-on registers with the changed interface script swapped in; hooks filled; the shelf polls; the object shelf hides the tag; unregister cleans up."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bpy
import intree_swap
swap = intree_swap.swap(quiet=True)
import bfa_rigging
from bfa_rigging import shelf, entry
import bl_ui.space_view3d as sv
res = dict(swap=swap)
bfa_rigging.register()
res["draw_hooks"] = len(sv.VIEW3D_MT_object_mode.draw_hooks)
res["label_hooks"] = len(sv.VIEW3D_MT_object_mode.label_hooks)
res["overlay_hooks"] = len(sv.VIEW3D_HT_header.overlay_hooks)
res["hidden_tags"] = sorted(sv.VIEW3D_AST_object.hidden_tags)
res["shelf"] = hasattr(bpy.types, "VIEW3D_AST_bfa_rig_parts")
res["no_kit_prop"] = not hasattr(bpy.types.WindowManager, "bfa_rig_kit")
res["ops"] = [hasattr(bpy.ops.bfa_rig, n) for n in ("armature_assets_add", "asset_edit_mode", "mode_set")]
bfa_rigging.unregister()
res["draw_hooks_after"] = len(sv.VIEW3D_MT_object_mode.draw_hooks)
res["hidden_after"] = sorted(sv.VIEW3D_AST_object.hidden_tags)
res["props_after"] = [hasattr(bpy.types.WindowManager, n) for n in ("bfa_rig_variant", "bfa_rig_disp_labels")]
bfa_rigging.register(); bfa_rigging.unregister()
res["second_cycle_hooks"] = len(sv.VIEW3D_MT_object_mode.draw_hooks)
print("S2", json.dumps(res))
