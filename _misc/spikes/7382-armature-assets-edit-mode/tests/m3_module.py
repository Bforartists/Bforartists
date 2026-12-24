# SPDX-License-Identifier: GPL-2.0-or-later
"""M3: register / unregister of the add-on headless. #7382: the kit switch and the wrap of the built-in shelves are gone, so this checks the opposite of what it did: the built-in
shelves' poll and asset_poll are never replaced, the properties and classes go away, the library entry stays, a second register works."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import shelf
res = {}
cls = bpy.types.VIEW3D_AST_object
pose = bpy.types.VIEW3D_AST_pose_library
orig = (cls.__dict__["poll"], cls.__dict__["asset_poll"], pose.__dict__["poll"])
NAMES = ("bfa_rig_kit", "bfa_rig_variant", "bfa_rig_flip_root", "bfa_rig_max_radius")
untouched = lambda: [cls.__dict__["poll"] is orig[0], cls.__dict__["asset_poll"] is orig[1], pose.__dict__["poll"] is orig[2]]
bfa_rigging.register()
res["shelves_untouched_while_registered"] = untouched()
res["library_registered"] = any(l.name == shelf.LIB_NAME for l in bpy.context.preferences.filepaths.asset_libraries)
res["props"] = [hasattr(bpy.types.WindowManager, n) for n in NAMES]
bfa_rigging.unregister()
res["shelves_untouched_after"] = untouched()
res["props_after"] = [hasattr(bpy.types.WindowManager, n) for n in NAMES]
res["library_kept_after"] = any(l.name == shelf.LIB_NAME for l in bpy.context.preferences.filepaths.asset_libraries)
res["shelf_class_gone"] = not hasattr(bpy.types, "VIEW3D_AST_bfa_rig_parts")
bfa_rigging.register()
bfa_rigging.unregister()
res["second_cycle_untouched"] = untouched()
assert all(res["shelves_untouched_while_registered"] + res["shelves_untouched_after"] + res["second_cycle_untouched"]) and res["props"] == [False, True, True, True], res
assert not any(res["props_after"]) and res["shelf_class_gone"] and res["library_registered"], res
write_json("m3_module.json", res)
print("M3", json.dumps(res))
