# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H6: register / unregister twice (directly and through addon_utils, which reloads the module): is the wrapped header method the original afterwards, are the
handlers, timers, keymap items, menu entries, WindowManager properties and classes gone; and an adjust session or an offer left open at unregister."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
import addon_utils, importlib
res = dict(steps=[])
H = bpy.types.VIEW3D_HT_header
orig = H.draw_xform_template
orig_code = orig.__code__


def probe(label):
    f = H.draw_xform_template
    from bfa_rigging import adjust_ui as AU, adjust as AA
    hs = {k: [h.__name__ for h in getattr(bpy.app.handlers, k)] for k in ("undo_post", "redo_post", "load_post", "depsgraph_update_post", "save_pre")}
    kc = bpy.context.window_manager.keyconfigs.addon
    kmi = []
    if kc:
        for km in kc.keymaps:
            for it in km.keymap_items:
                if it.idname.startswith("bfa_rig"):
                    kmi.append((km.name, it.idname, it.type))
    menus = {}
    for m in ("VIEW3D_MT_object", "VIEW3D_MT_pose", "VIEW3D_MT_edit_armature"):
        cls = getattr(bpy.types, m)
        fs = getattr(cls.draw, "_draw_funcs", [])
        menus[m] = sum(1 for x in fs if getattr(x, "__name__", "") == "_menu_entries")
    s = dict(label=label, header_is_original=(f is orig or getattr(f, "__code__", None) is orig_code), header_func=getattr(f, "__qualname__", str(f)),
             handlers={k: [n for n in v if n.startswith("_")] for k, v in hs.items()}, keymap_items=kmi, menu_entries=menus,
             wm_props=[p for p in ("bfa_rig_adj_parent", "bfa_rig_adj_skin", "bfa_rig_adj_snap", "bfa_rig_kit") if hasattr(bpy.types.WindowManager, p)],
             classes=[c for c in ("BFA_RIG_GGT_adjust", "BFA_RIG_OT_adjust_apply", "VIEW3D_PT_bfa_rig_adjust", "BFA_RIG_OT_drop_part") if hasattr(bpy.types, c)],
             offer_timer=bpy.app.timers.is_registered(AA._offer_tick), adj_active=AA.active(), offer=bool(AA.OFFER))
    res["steps"].append(s)
    print("PROBE", json.dumps(s))


probe("start (module imported, not registered)")
bfa_rigging.register(); probe("register 1")
# an offer and an adjust session left open
from bfa_rigging import adjust as AA
AA.show_offer("x", "y", "Arm.L"); probe("offer shown")
bfa_rigging.unregister(); probe("unregister 1")
bfa_rigging.register(); probe("register 2")
bfa_rigging.unregister(); probe("unregister 2")
# through addon_utils (the Preferences checkbox): enable, disable, enable, disable
for i in (1, 2):
    m = addon_utils.enable("bfa_rigging", default_set=False, persistent=False)
    probe("addon_utils enable %d (module %s)" % (i, getattr(m, "__name__", m)))
    addon_utils.disable("bfa_rigging", default_set=False)
    probe("addon_utils disable %d" % i)
# a reload while registered (a developer's Reload Scripts calls unregister first; a bare importlib.reload of adjust_ui while registered does not)
bfa_rigging.register()
import bfa_rigging.adjust_ui as AU
importlib.reload(AU)
probe("adjust_ui reloaded while registered (no unregister)")
try:
    AU.unregister()
except Exception as ex:
    res["reload_unregister_error"] = repr(ex)
probe("after unregister of the reloaded module")
res["header_restored_at_end"] = res["steps"][-1]["header_is_original"]
write("h6_register", res)
