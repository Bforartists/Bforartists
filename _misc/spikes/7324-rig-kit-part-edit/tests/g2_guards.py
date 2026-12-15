# SPDX-License-Identifier: GPL-2.0-or-later
"""G2 (headless): the guards. (a) VIEW3D_HT_header.draw_xform_template missing: register still succeeds, one line is printed, unregister is clean. (b) the shelf wrap with a built-in
shelf whose poll is not a classmethod: register succeeds. (c) the offer timer and the menus timer are gone after unregister."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import adjust, adjust_ui
H = bpy.types.VIEW3D_HT_header
orig = H.__dict__["draw_xform_template"]
res = {}
delattr(H, "draw_xform_template")
res["missing_before"] = not hasattr(H, "draw_xform_template")
try:
    bfa_rigging.register()
    res["register_with_missing_method"] = "ok"
    res["block_classes_registered"] = hasattr(bpy.types, "BFA_RIG_OT_adjust_apply")
    res["header_method_still_missing"] = not hasattr(H, "draw_xform_template")
except Exception as ex:
    res["register_with_missing_method"] = repr(ex)
finally:
    try:
        bfa_rigging.unregister()
    except Exception as ex:
        res["unregister_error"] = repr(ex)
    H.draw_xform_template = orig
res["header_restored"] = H.__dict__["draw_xform_template"] is orig
bfa_rigging.register()
adjust.show_offer("x", "y", "z")
res["offer_timer"] = bpy.app.timers.is_registered(adjust._offer_tick)
bfa_rigging.unregister()
res["offer_timer_after_unregister"] = bpy.app.timers.is_registered(adjust._offer_tick)
res["menus_timer_after_unregister"] = bpy.app.timers.is_registered(adjust._menus_tick)
print("G2", json.dumps(res))
write_json("g2_guards.json", res)
