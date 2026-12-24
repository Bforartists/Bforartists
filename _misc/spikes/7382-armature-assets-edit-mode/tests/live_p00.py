# SPDX-License-Identifier: GPL-2.0-or-later
"""P00 (live probe): the Object menu, the sidebar Rig tab and the tool shelf Rig tab before and during Part Edit, for the pixel positions of the P tests. -- <backend> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_p as LP
import bpy
from bfa_rigging import partedit as P


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(0.8)
    rig = bpy.data.objects["Arm FKIK"]
    for k in ("bfa_rigging_part", "bfa_rigging_part_version"):
        del rig[k]
    L.set_selected([rig])
    pts = [rig.matrix_world @ b.head_local for b in rig.data.bones] + [rig.matrix_world @ b.tail_local for b in rig.data.bones]
    yield from LP.frame_points(pts, 430, (470, 430))
    w, a = L.area3d()
    # sidebar: switch to the Rig tab (the tab buttons are drawn at the right edge of the sidebar)
    ui = L.region(a, 'UI')
    L.log("UI region", ui.x, ui.y, ui.width, ui.height)
    yield from LP.click((406, 733), settle=0.8)          # the Object menu
    L.screenshot("00_object_menu")
    L.send('ESC', 'PRESS', 406, 733)
    yield L.sleep(0.5)
    # sidebar Rig tab (right edge tab, x about 1068, y about 337)
    yield from LP.click((1068, 463), settle=0.8)
    L.screenshot("01_sidebar_rig_tab")
    # toolshelf Rig tab (left edge tab, x about 14, y about 282)
    yield from LP.click((14, 518), settle=0.8)
    L.screenshot("02_toolshelf_rig_tab")
    yield from LP.click((406, 733), settle=0.8)          # Object menu, then Make Part
    yield from LP.click((441, 63), settle=1.0)
    L.check("Make Part from the Object menu opened Part Edit", P.active())
    L.screenshot("03_part_edit_sidebar")
    # open the popover
    yield from LP.click((463, 733), settle=0.8)
    L.screenshot("04_popover")
    L.send('ESC', 'PRESS', 463, 733)
    yield L.sleep(0.4)
    with L.override():
        bpy.ops.bfa_rig.part_cancel()

L.run(test, limit=70.0)
