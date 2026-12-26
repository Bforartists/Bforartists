# SPDX-License-Identifier: GPL-2.0-or-later
"""F8 and refusals: register on/off twice; Grease Pencil is refused with one line; a drop beside and on the body; no leftovers after unregister."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flib import *
import addon_utils


def names():
    return sorted([n for n in dir(bpy.types) if n.startswith(("BFA_RIG", "BFA_OT_rig", "VIEW3D_GT_bfa", "VIEW3D_PT_bfa_rig"))]), sorted(n for n in dir(bpy.types.WindowManager) if n.startswith("bfa_rig"))


before = names()
for i in range(2):
    bfa_rigging.register()
    on = names()
    bfa_rigging.unregister()
    off = names()
    print("RES register %d: on %d classes %d properties; off %d %d, same as before %s" % (i + 1, len(on[0]), len(on[1]), len(off[0]), len(off[1]), off == before))
bfa_rigging.register()
for gp in ("flat_gp", "flat_gp_onearm"):
    p = os.path.join(W, "blend", "gp", gp + ".blend")
    open_blend(p)
    T = json.load(open(p[:-6] + ".json"))
    a = Vector(T["joints"]["arm.L"]["shoulder"]).lerp(Vector(T["joints"]["arm.L"]["elbow"]), 0.5)
    st = state(defn("Part Arm"), "arm", a + Vector((0, -20, 0)), Vector((0, 1, 0)))
    print("RES %s kind %s: %s" % (gp, st["kind"], st.get("flat_refused") or st.get("reason")))
T = open_case("hard", "base")
for what, pt in (("torso", (0.0, 0, 1.2)), ("head", (0.0, 0, 1.68)), ("beside", (1.5, 0, 1.0))):
    st = state(defn("Part Arm"), "arm", Vector(pt) + Vector((0, -20, 0)), Vector((0, 1, 0)))
    print("RES drop %s: kind %s flat %s: %s" % (what, st["kind"], st.get("flat") is not None, st.get("flat_refused") or st.get("reason")))
