# SPDX-License-Identifier: GPL-2.0-or-later
"""Review live probe: where things are on screen in the dog file (screenshots and region positions only, no edits).  -- <backend> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import rv_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_p as LP
import bpy


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    rig = bpy.data.objects["rv_hindleg"]
    L.set_selected([rig])
    L.OUT["regions"] = L.regions_info()
    L.log("REGIONS", json.dumps(L.OUT["regions"]))
    L.screenshot("00_start")
    pts = [rig.matrix_world @ b.head_local for b in rig.data.bones] + [rig.matrix_world @ b.tail_local for b in rig.data.bones]
    yield from LP.frame_points(pts, 360, (470, 430))
    L.screenshot("01_framed")
    w, a = L.area3d()
    hdr = L.region(a, 'HEADER')
    L.log("HEADER", hdr.x, hdr.y, hdr.width, hdr.height)


L.run(test, limit=60.0)
