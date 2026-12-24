# SPDX-License-Identifier: GPL-2.0-or-later
"""S1: the changed interface script swaps in headless; the hooks exist and are inert with no add-on."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import intree_swap
ok = intree_swap.swap()
import bl_ui.space_view3d as m
res = dict(swap_ok=ok, menu=hasattr(bpy.types, "VIEW3D_MT_object_mode"), draw_hooks=len(m.VIEW3D_MT_object_mode.draw_hooks), label_hooks=len(m.VIEW3D_MT_object_mode.label_hooks),
           hidden=sorted(bpy.types.VIEW3D_AST_object.hidden_tags))
print("S1", json.dumps(res))
