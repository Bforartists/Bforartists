# SPDX-License-Identifier: GPL-2.0-or-later
"""A8 (live): the header block at two window widths (the run is started with -p ... <width> 800). Drops Arm on the robot arm so the adjust mode opens with its options (several objects: parent option),
screenshots the header, and (narrow) opens the options popover.  -- <backend> <tag> <width>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector
from bfa_rigging import drop, adjust as A, guess as G

WIDTH = int(L.ARGS[2]) if len(L.ARGS) > 2 else 1300


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    col = bpy.data.collections["NoRig-Arm-RobotParts"]
    pieces = [o for o in col.objects if o.type == 'MESH']
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    yield from L.frame_on(pieces, 'FRONT', height_px=470, centre_px=(450, 390))
    lo, hi = G._bbox(bpy.data.objects["Rotator_Prosthetic_Mat_0"])
    yield from L.drag_part("arm", L.view_to_window((lo + hi) / 2))
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.6)
    yield from L.release_and_wait()
    yield L.sleep(1.0)
    L.check("adjust open", A.active(), title=A.ADJ.get("title"))
    w, a = L.area3d()
    L.OUT["area_width"] = a.width
    L.OUT["window_width"] = w.width
    hdr = [r for r in a.regions if r.type == 'HEADER'][0]
    L.OUT["header_region"] = (hdr.x, hdr.width)
    L.screenshot("01_adjust_header_%d" % WIDTH)
    # the offer / edit mode blocks are the same code path; the options popover at the narrow width
    if WIDTH < 1250:
        yield L.sleep(0.2)
    L.log("WIDTHS window", w.width, "area", a.width, "header", hdr.width)

L.run(test, limit=90.0)
