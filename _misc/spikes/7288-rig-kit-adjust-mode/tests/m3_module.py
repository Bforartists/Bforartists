# SPDX-License-Identifier: GPL-2.0-or-later
"""M3: register / unregister of the add-on headless: the built-in shelves' poll and asset_poll come back, the properties and classes go away, a second register works."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import shelf
res = {}
cls = bpy.types.VIEW3D_AST_object
pose = bpy.types.VIEW3D_AST_pose_library
orig = (cls.__dict__["poll"], cls.__dict__["asset_poll"], pose.__dict__["poll"])
bfa_rigging.register()
res["wrapped_while_registered"] = [cls.__dict__["poll"] is not orig[0], cls.__dict__["asset_poll"] is not orig[1], pose.__dict__["poll"] is not orig[2]]
res["library_registered"] = any(l.name == shelf.LIB_NAME for l in bpy.context.preferences.filepaths.asset_libraries)
res["props"] = [hasattr(bpy.types.WindowManager, n) for n in ("bfa_rig_kit", "bfa_rig_variant", "bfa_rig_flip_root", "bfa_rig_max_radius")]
res["header_draw_appended"] = shelf.draw_header_toggle in [f for f in bpy.types.VIEW3D_HT_header.draw._draw_funcs] if hasattr(bpy.types.VIEW3D_HT_header.draw, "_draw_funcs") else None
bfa_rigging.unregister()
res["restored_after_unregister"] = [cls.__dict__["poll"] is orig[0], cls.__dict__["asset_poll"] is orig[1], pose.__dict__["poll"] is orig[2]]
res["props_after"] = [hasattr(bpy.types.WindowManager, n) for n in ("bfa_rig_kit", "bfa_rig_variant", "bfa_rig_flip_root", "bfa_rig_max_radius")]
res["library_kept_after"] = any(l.name == shelf.LIB_NAME for l in bpy.context.preferences.filepaths.asset_libraries)
res["shelf_class_gone"] = not hasattr(bpy.types, "VIEW3D_AST_bfa_rig_parts")
bfa_rigging.register()
bfa_rigging.unregister()
res["second_cycle_restored"] = cls.__dict__["poll"] is orig[0]
write_json("m3_module.json", res)
print("M3", json.dumps(res))
