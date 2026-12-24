# SPDX-License-Identifier: GPL-2.0-or-later
"""Disable and enable the add-on in one session: is the tile listed, does a drag start?  -- <backend> <tag> <keep|remove|rename>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
import bfa_rigging
from bfa_rigging import drop, shelf
MODE = L.ARGS[-1] if len(L.ARGS) > 2 else "remove"


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    p0 = L.shelf_item_pos(0)
    body = bpy.data.objects["BIPED Light"]
    yield from L.frame_on([body], 'FRONT')
    target = (500, 420)
    yield from L.drag_to(p0, target, steps=6)
    L.check("before: drag started", len(drop.INVOKES) == 1)
    L.send('ESC', 'PRESS', *target); L.send('ESC', 'RELEASE', *target); yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'RELEASE', *target); yield L.sleep(0.4)
    shelf.KEEP_LIBRARY = (MODE == "keep")
    bfa_rigging.unregister()
    yield L.sleep(1.0)
    if MODE == "rename":
        shelf.LIB_NAME = "Rig Kit Assets 2"
    bfa_rigging.register()
    yield L.sleep(0.5)
    wm.bfa_rig_kit = False; yield L.sleep(0.3); wm.bfa_rig_kit = True
    yield L.sleep(2.5)
    L.OUT["libraries"] = [(l.name, l.path) for l in bpy.context.preferences.filepaths.asset_libraries]
    p = L.screenshot("01_after_reregister")
    dots = [(255, 210, 50), (120, 200, 255), (120, 255, 160)]
    n = [L.colour_count(p, c, (0, 673, 200, 748)) for c in dots]
    L.check("tile listed after re-register (dot colours)", min(n) > 8, dots=n)
    n0 = len(drop.INVOKES)
    yield from L.drag_to(p0, target, steps=6)
    L.check("drag started after re-register", len(drop.INVOKES) > n0)
    L.send('ESC', 'PRESS', *target); L.send('ESC', 'RELEASE', *target); yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'RELEASE', *target); yield L.sleep(0.4)


L.run(test)
