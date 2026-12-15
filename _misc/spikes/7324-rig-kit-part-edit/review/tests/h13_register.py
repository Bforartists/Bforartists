# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H13: register / unregister cycles (register, unregister, register, unregister, register) with Part Edit open in between: errors, keymap items, handlers, timers, classes,
window manager properties left behind. Headless, rv_parts.blend."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
import bfa_rigging
from bfa_rigging import partedit as P, partedit_ui as PU


def count():
    wm = bpy.context.window_manager
    kc = wm.keyconfigs.addon
    kmi = sum(1 for km in kc.keymaps for k in km.keymap_items if k.idname.startswith("bfa_rig.part_")) if kc else -1
    return dict(keymap_items=kmi, load_post=sum(1 for h in bpy.app.handlers.load_post if getattr(h, "__name__", "") == "_alive_handler"),
                undo_post=sum(1 for h in bpy.app.handlers.undo_post if getattr(h, "__name__", "") == "_alive_handler"),
                ops=hasattr(bpy.types, "BFA_RIG_OT_part_make"), gizmo=hasattr(bpy.types, "BFA_RIG_GGT_part"), wm_prop=hasattr(bpy.types.WindowManager, "bfa_rig_pe_name"),
                menu_funcs=sum(1 for f in getattr(bpy.types.VIEW3D_MT_object, "_dyn_ui_initialize", lambda: [])() if getattr(f, "__name__", "") == "_menu_entries"),
                timer=bpy.app.timers.is_registered(P._menus_tick), active=P.active())


out = []
for step in ("register", "open", "unregister", "register", "open", "unregister", "register"):
    try:
        if step == "register":
            bfa_rigging.register()
        elif step == "unregister":
            bfa_rigging.unregister()
        else:
            P.begin(bpy.context, bpy.data.objects["rv_hindleg"])
        r = "ok"
    except Exception as ex:
        r = "FAILED %s: %s" % (type(ex).__name__, str(ex)[:140])
    c = count()
    out.append(dict(step=step, result=r, **c))
    print("STEP", step, r, json.dumps(c))
write_json("h13_register.json", out)
