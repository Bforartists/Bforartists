"""T8: register and unregister cleanly, twice: no leftover menu entries, classes, operators, properties or handlers.
Run: run_bfa.sh - tests/t8_register.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *


def snapshot():
    h = bpy.app.handlers
    handlers = {n: len(getattr(h, n)) for n in dir(h) if not n.startswith('_') and isinstance(getattr(h, n), list)}
    menus = {}
    for m in ("VIEW3D_MT_edit_armature", "VIEW3D_MT_pose"):
        t = getattr(bpy.types, m)
        menus[m] = sum(1 for f in getattr(t.draw, "_draw_funcs", []) if getattr(f, "__module__", "").startswith("bfa_quick_bendy"))   # entries added by the add-on
    return dict(
        menu_draw_funcs=menus, handlers=handlers,
        op_types=sorted(n for n in dir(bpy.types) if "bfa_quick_bendy" in n.lower() or "QuickBendy" in n or "QUICK_BENDY" in n),
        wm_prop=hasattr(bpy.types.WindowManager, "bfa_quick_bendy"),
        timers=len(bpy.app.timers._funcs) if hasattr(bpy.app.timers, "_funcs") else None,
        panels=sorted(n for n in dir(bpy.types) if n.startswith("VIEW3D_PT_bfa_quick")))

base = snapshot()
qb = load_addon()
log = [("start", base)]
for i in (1, 2):
    qb.register()
    during = snapshot()
    # the operator really exists and shows in the menu list
    ok_op = hasattr(bpy.types, "ARMATURE_OT_bfa_quick_bendy_bone")
    qb.unregister()
    after = snapshot()
    log.append(("round %d during" % i, during)); log.append(("round %d after" % i, after))
    print("round", i, "operator present while registered:", ok_op, "| after unregister equals the start state:", after == base)
    if after != base:
        for k in base:
            if base[k] != after[k]:
                print("  differs:", k, base[k], after[k])
# a third register must also still work (and then leave the state clean)
qb.register(); qb.unregister()
final = snapshot()
res = dict(clean=(final == base), start=base, during=during, final=final)
print("T8 clean after 2 rounds + 1:", res["clean"])
print("during:", during)
save_json("t8_register.json", res)
