# SPDX-License-Identifier: GPL-2.0-or-later
"""P0 (live probe): the hand-built arm, Make Part, screenshots of the header and the dots, to calibrate the pixel positions of the P tests. -- <backend> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_p as LP
import bpy
from bfa_rigging import partedit as P, contract as C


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
    yield from LP.frame_points(pts, 620, (520, 430))
    L.screenshot("00_armature")
    with L.override():
        bpy.ops.bfa_rig.part_make()
    yield L.sleep(0.8)
    L.check("part edit open", P.active(), joints=[j["id"] for j in P.view()["joints"]])
    L.screenshot("01_part_edit")
    for j in P.view()["joints"]:
        L.log("JOINT", j["id"], LP.end_px(rig, j["bone"], j["end"]))
    for n, e, p in P.candidates():
        L.log("DOT", n, e, L.view_to_window(p))
    w, a = L.area3d()
    for r in a.regions:
        L.log("REGION", r.type, r.x, r.y, r.width, r.height)
    with L.override():
        bpy.ops.bfa_rig.part_cancel()

L.run(test, limit=60.0)
