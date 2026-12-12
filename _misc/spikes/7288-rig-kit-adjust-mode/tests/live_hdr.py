# SPDX-License-Identifier: GPL-2.0-or-later
"""HDR (live): the header block at four header widths and three UI scales. Adjust Rig on the five-part light biped; the 3D View is split (or the window is made wider or
narrower) so the header region is about 538, 700, 897 and 1247 px wide; at UI scale 1, 1.25 and 0.8 a screenshot is taken and the header widths are logged.
-- <backend> <tag> <label> [split factor]"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from bfa_rigging import adjust as A

LABEL = L.ARGS[2] if len(L.ARGS) > 2 else "full"
SPLIT = float(L.ARGS[3]) if len(L.ARGS) > 3 else None


def test():
    prefs = bpy.context.preferences
    yield from L.dismiss_splash()
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.data.get("bfa_rigging_kit"))
    body = bpy.data.objects["BIPED Light"]
    L.set_selected([rig])
    yield from L.frame_on([body], 'FRONT', height_px=430)
    with L.override():
        bpy.ops.bfa_rig.adjust_rig()
    yield L.sleep(0.6)
    if SPLIT:
        with L.override():
            bpy.ops.screen.area_split(direction='VERTICAL', factor=SPLIT)
        yield L.sleep(1.0)
    areas = [x for x in L.win().screen.areas if x.type == 'VIEW_3D']
    for sc in (1.0, 1.25, 0.8):
        prefs.view.ui_scale = sc
        yield L.sleep(0.9)
        hw = [(x.x, [r.width for r in x.regions if r.type == 'HEADER'][0]) for x in areas]
        L.OUT.setdefault("header_widths", {})[str(sc)] = hw
        L.log("HEADER", LABEL, "scale", sc, "areas (x, header width px)", hw, "units", [round(w / sc) for _x, w in hw])
        L.screenshot("%s_scale_%s" % (LABEL, str(sc).replace(".", "_")))
    prefs.view.ui_scale = 1.0
    yield L.sleep(0.4)
    L.check("adjust still on", A.active(), kind=A.ADJ.get("kind"))
    with L.override():
        bpy.ops.bfa_rig.adjust_cancel()

L.run(test, limit=90.0)
