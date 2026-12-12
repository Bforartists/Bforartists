# SPDX-License-Identifier: GPL-2.0-or-later
"""Review live probe: the robot arm, a real drag of the Arm tile, release, the adjust mode; screenshots to find the header and gizmo positions. -- <backend> <tag>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lv_lib as L
import bpy
from mathutils import Vector


def test():
    wm = bpy.context.window_manager
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    col = bpy.data.collections["NoRig-Arm-RobotParts"]
    pieces = [o for o in col.objects if o.type == 'MESH']
    yield from L.frame(pieces, 'FRONT', px=460)
    L.note("regions", {r.type: (r.x, r.y, r.width, r.height) for r in L.area3d()[1].regions})
    L.note("ui_scale", bpy.context.preferences.view.ui_scale)
    L.screenshot("00_ready")
    up = bpy.data.objects["Arm_Prosthetic_Mat_0"]
    tgt = L.to_win(sum((up.matrix_world @ Vector(c) for c in up.bound_box), Vector()) / 8)
    yield from L.drag_tile(0, tgt)
    L.screenshot("01_mid_drag")
    yield from L.release_drop()
    L.check("adjust opened", L.A.active(), title=L.A.ADJ.get("title"), guess=L.A.ADJ.get("guess_kind"))
    yield L.sleep(0.5)
    L.screenshot("02_adjust")
    L.note("anchors_px", {n: L.to_win(p) for (pi, n), p in L.anchors().items()})


L.run(test)
