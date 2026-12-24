# SPDX-License-Identifier: GPL-2.0-or-later
"""E7 (live, #7382): header and tool settings bar at a given width (window size and split given by the caller) at UI scale 1 and 1.25, in three states: adjust on the kit rig in
Armature Edit Mode, Asset Edit Mode, and Edit Mode with the display popover open. -- <backend> <tag> <label> [split factor]"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_e as E
import bpy
from bfa_rigging import adjust as A, partedit as P

LABEL = L.ARGS[2]
SPLIT = float(L.ARGS[3]) if len(L.ARGS) > 3 else None


def shots(tag):
    prefs = bpy.context.preferences
    areas = [x for x in L.win().screen.areas if x.type == 'VIEW_3D']
    for sc in (1.0, 1.25):
        prefs.view.ui_scale = sc
        yield L.sleep(1.0)
        hw = {t: [r.width for x in areas for r in x.regions if r.type == t] for t in ('HEADER', 'TOOL_HEADER')}
        L.OUT.setdefault("widths", {})["%s_%s" % (tag, sc)] = hw
        L.log("WIDTHS", LABEL, tag, sc, hw)
        L.screenshot("%s_%s_%s" % (LABEL, tag, str(sc).replace(".", "_")))
    prefs.view.ui_scale = 1.0
    yield L.sleep(0.5)


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.data.get("bfa_rigging_kit"))
    body = bpy.data.objects["BIPED Light"]
    L.set_selected([rig])
    yield from L.frame_on([body], 'FRONT', height_px=380)
    if SPLIT:
        with L.override():
            bpy.ops.screen.area_split(direction='VERTICAL', factor=SPLIT)
        yield L.sleep(1.0)
    with L.override():
        bpy.ops.object.mode_set(mode='EDIT')
    yield from shots("edit")
    with L.override():
        bpy.ops.bfa_rig.adjust_rig()
    yield L.sleep(0.8)
    L.check("adjust on in Edit Mode", A.active())
    yield from shots("adjust")
    with L.override():
        bpy.ops.bfa_rig.adjust_cancel()
    yield L.sleep(0.5)
    with L.override():
        bpy.ops.bfa_rig.asset_edit_mode()
    yield L.sleep(0.8)
    L.check("Asset Edit Mode on", P.active())
    yield from shots("asset")
    with L.override():
        bpy.ops.bfa_rig.part_cancel()

L.run(test, limit=120.0)
