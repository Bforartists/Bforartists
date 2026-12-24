# SPDX-License-Identifier: GPL-2.0-or-later
"""Exploration: open the file, Add > Armature Assets, drop the Arm on the left forearm, screenshot."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_e as E
import bpy
from mathutils import Vector
from bfa_rigging import drop, adjust as A


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    T = json.load(open(bpy.data.filepath[:-6] + ".json"))
    obs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    w, a = L.area3d()
    with L.override():
        pass
    a.spaces[0].shading.type = 'MATERIAL'
    yield from L.frame_on(obs, 'FRONT', height_px=430)
    yield from E.add_armature_assets()
    yield L.sleep(0.8)
    L.screenshot("00_shelf")
    J = {k: Vector(v) for k, v in T["joints"]["arm.L"].items()}
    p = L.view_to_window(J["elbow"].lerp(J["wrist"], 0.5))
    yield from L.drag_part("arm", p)
    yield L.sleep(1.0)
    L.screenshot("01_mid_drag")
    yield from L.release_at(p)
    yield L.sleep(1.5)
    L.screenshot("02_adjust")
    L.check("adjust mode open", A.active(), flat=A.ADJ.get("flat_model") is not None)

L.run(test)
