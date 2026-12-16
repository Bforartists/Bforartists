# SPDX-License-Identifier: GPL-2.0-or-later
"""Fresh-window first drag (round 4): the window as the launcher starts it (settings folder written first, so no start splash): the kit is switched on by the start-up script
and the VERY FIRST action is a drag from the Spine tile into the viewport. No click, no splash dismissal before it. Does the drag start, and is the trunk found? -- <backend> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector
from bfa_rigging import drop


def test():
    wm = bpy.context.window_manager
    yield L.sleep(1.5)
    body = bpy.data.objects["BIPED Light"]
    L.set_selected([body])
    wm.bfa_rig_kit = True
    for a in wm.windows[0].screen.areas:
        if a.type == 'VIEW_3D':
            a.spaces.active.show_region_asset_shelf = True
    yield L.sleep(1.0)
    ref = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    J = {s: {k: body.matrix_world @ Vector(v) for k, v in ref[s].items() if v} for s in "LR"}
    yield from L.frame_on([body], 'FRONT', height_px=430)
    pchest = L.view_to_window((J["L"]["shoulder"] + J["R"]["shoulder"]) / 2 - Vector((0, 0, 0.18)))
    L.screenshot("00_before_drag")
    L.OUT["shelf"] = L.active_shelf()
    n0 = len(drop.INVOKES)
    yield from L.drag_part("spine", pchest)           # the first and only gesture of the window
    L.OUT["wiggles"] = L.OUT.get("drag_wiggles")
    L.check("the first drag started without any click before it", len(drop.INVOKES) > n0, wiggles=L.OUT["wiggles"])
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.4)
    L.screenshot("01_first_drag_mid")
    L.check("the trunk is found under the cursor", L.state().get("kind") == "ok", kind=L.state().get("kind"), reason=L.state().get("reason"))
    L.send('ESC', 'PRESS', *L.CUR[0])
    yield L.sleep(0.6)


L.run(test)
