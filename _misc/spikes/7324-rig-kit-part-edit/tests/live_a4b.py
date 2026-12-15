# SPDX-License-Identifier: GPL-2.0-or-later
"""A4b (live): the offer goes away at the next action, not only after the time. Drop Arm on the light biped (a confident drop builds at once and offers Adjust), then select something else: the
offer is gone within a second; ignoring it changed nothing (the rig is as built).  -- <backend> <tag>"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector
from bfa_rigging import drop, adjust as A


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    body = bpy.data.objects["BIPED Light"]
    ref = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    J = {k: body.matrix_world @ Vector(v) for k, v in ref["L"].items() if v}
    L.set_selected([body])
    yield from L.frame_on([body], 'FRONT', height_px=430)
    yield from L.drag_part("arm", L.view_to_window((J["elbow"] + J["wrist"]) / 2))
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful"), 3.0)
    yield L.sleep(0.4)
    yield from L.release_and_wait()
    yield L.sleep(1.2)
    L.check("the offer is up after the confident drop", A.offer_active(), offer=bool(A.OFFER))
    L.screenshot("01_offer_up")
    rig = bpy.data.objects["BIPED Light Rig"]
    heads = {b.name: tuple(round(c, 6) for c in b.head_local) for b in rig.data.bones}
    # the next action: a click on empty space in the viewport (deselects)
    t0 = time.perf_counter()
    L.send('MOUSEMOVE', 'NOTHING', 700, 560); yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'PRESS', 700, 560); yield L.sleep(0.1); L.send('LEFTMOUSE', 'RELEASE', 700, 560)
    yield L.until(lambda: not A.OFFER, 3.0)
    dt = time.perf_counter() - t0
    L.OUT["offer_dropped_after_s"] = round(dt, 2)
    L.check("the offer went away at the next action (a click in the viewport), well before the six seconds", not A.OFFER and dt < 3.0, seconds=round(dt, 2))
    L.screenshot("02_offer_gone_after_click")
    rig = bpy.data.objects["BIPED Light Rig"]
    L.check("ignoring the offer changed nothing: the rig is as built", heads == {b.name: tuple(round(c, 6) for c in b.head_local) for b in rig.data.bones} and not A.active())

L.run(test, limit=90.0)
