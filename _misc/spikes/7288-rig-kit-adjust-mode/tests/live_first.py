# SPDX-License-Identifier: GPL-2.0-or-later
"""First drag in a fresh window, no click before it: does it start, and is the start splash the reason?  -- <backend> <tag> <mode splash|nosplash>
mode nosplash: the start-up script closes the splash with bpy.ops.wm.splash_close? (see below) before the drag; mode splash: nothing is done."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from bfa_rigging import drop
MODE = L.ARGS[2] if len(L.ARGS) > 2 else "splash"


def test():
    wm = bpy.context.window_manager
    yield L.sleep(1.0)
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    if MODE == "nosplash":
        ok = False
        for w in wm.windows:
            for a in w.screen.areas:
                pass
        try:
            bpy.ops.wm.splash_close() if hasattr(bpy.ops.wm, "splash_close") else None
        except Exception as ex:
            L.log("splash_close", ex)
        L.OUT["splash_ops"] = [n for n in dir(bpy.ops.wm) if "splash" in n]
        yield L.sleep(0.5)
    L.screenshot("00_before_drag")
    p0 = L.shelf_item_pos(0)
    n0 = len(drop.INVOKES)
    L.send('MOUSEMOVE', 'NOTHING', p0[0] + 3, p0[1] + 3); yield L.sleep(0.25)
    L.send('MOUSEMOVE', 'NOTHING', *p0); yield L.sleep(0.4)
    L.send('LEFTMOUSE', 'PRESS', *p0); yield L.sleep(0.3)
    i = 0
    while len(drop.INVOKES) == n0 and i < 25:
        i += 1
        L.send('MOUSEMOVE', 'NOTHING', p0[0] + i * 6, p0[1] + i * 12); yield L.sleep(0.1)
    L.OUT["wiggles"] = i
    L.OUT["started"] = len(drop.INVOKES) > n0
    L.check("first drag started without any click before it", len(drop.INVOKES) > n0, wiggles=i)
    L.screenshot("01_after_wiggles")
    L.send('LEFTMOUSE', 'RELEASE', 600, 300); yield L.sleep(0.5)


L.run(test)
