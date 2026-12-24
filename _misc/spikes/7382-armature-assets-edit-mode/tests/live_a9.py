# SPDX-License-Identifier: GPL-2.0-or-later
"""A9 (live): Ctrl+Z while the adjust mode is on puts back the last handle move and never undoes the build underneath. Offer > Adjust (header click), drag the elbow handle twice, then
Ctrl+Z (key events over the viewport and over the header), Ctrl+Z with nothing left, Ctrl+Shift+Z, Cancel. -- <backend> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector
from bfa_rigging import drop, adjust as A

OFFER_BTN = (1037, 707)


def key(t, x, y, **kw):
    L.send(t, 'PRESS', x, y, **kw)
    yield L.sleep(0.1)
    L.send(t, 'RELEASE', x, y, **kw)
    yield L.sleep(0.5)


def drag_handle(name, d_px):
    part = A.ADJ["parts"][0]
    p0 = L.view_to_window(part["pos"][name])
    L.send('MOUSEMOVE', 'NOTHING', p0[0] + 2, p0[1] + 2); yield L.sleep(0.3)
    L.send('MOUSEMOVE', 'NOTHING', *p0); yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'PRESS', *p0); yield L.sleep(0.2)
    for k in range(1, 7):
        L.send('MOUSEMOVE', 'NOTHING', p0[0] + d_px[0] * k / 6, p0[1] + d_px[1] * k / 6); yield L.sleep(0.06)
    L.send('LEFTMOUSE', 'RELEASE', p0[0] + d_px[0], p0[1] + d_px[1]); yield L.sleep(0.5)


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
    yield L.sleep(0.8)
    bx, by = OFFER_BTN
    L.send('MOUSEMOVE', 'NOTHING', bx, by); yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'PRESS', bx, by); yield L.sleep(0.1); L.send('LEFTMOUSE', 'RELEASE', bx, by); yield L.sleep(0.8)
    L.check("Offer > Adjust opened the part session", A.active() and A.ADJ.get("kind") == "part", kind=A.ADJ.get("kind"))
    rig = bpy.data.objects["BIPED Light Rig"]
    n_bones = len(rig.data.bones); coll_name = A.ADJ["parts"][0]["coll"]
    part = A.ADJ["parts"][0]
    e0 = part["pos"]["elbow"].copy()
    yield from drag_handle("elbow", (-14, 0))
    e1 = part["pos"]["elbow"].copy()
    yield from drag_handle("elbow", (-10, 0))
    e2 = part["pos"]["elbow"].copy()
    L.check("two handle moves are in the history", len(A.ADJ.get("undo", [])) == 2 and (e1 - e0).length > 0.005 and (e2 - e1).length > 0.005, history=len(A.ADJ.get("undo", [])))
    L.screenshot("01_two_moves")
    yield from key('Z', 700, 500, ctrl=True)
    L.check("Ctrl+Z over the viewport put back the last move (elbow at the first move)", (part["pos"]["elbow"] - e1).length < 1e-6 and A.active(), back_mm=round((part["pos"]["elbow"] - e1).length * 1000, 4), msg=A.ADJ.get("last_message"))
    L.check("the build underneath is still there", "BIPED Light Rig" in bpy.data.objects and len(bpy.data.objects["BIPED Light Rig"].data.bones) == n_bones and coll_name in bpy.data.objects["BIPED Light Rig"].data.collections_all, bones=len(rig.data.bones))
    L.screenshot("02_after_ctrl_z_viewport")
    yield from key('Z', 300, 733, ctrl=True)           # over the header
    L.check("Ctrl+Z over the header put back the first move", (part["pos"]["elbow"] - e0).length < 1e-6 and A.active(), back_mm=round((part["pos"]["elbow"] - e0).length * 1000, 4))
    yield from key('Z', 700, 500, ctrl=True)
    L.check("Ctrl+Z with no move left does nothing and says so", (part["pos"]["elbow"] - e0).length < 1e-6 and "nothing to undo" in (A.ADJ.get("last_message") or "") and "BIPED Light Rig" in bpy.data.objects and A.active(), msg=A.ADJ.get("last_message"))
    L.screenshot("03_nothing_to_undo")
    yield from key('Z', 700, 500, ctrl=True, shift=True)
    L.check("Ctrl+Shift+Z redid the first move", (part["pos"]["elbow"] - e1).length < 1e-6, back_mm=round((part["pos"]["elbow"] - e1).length * 1000, 4), msg=A.ADJ.get("last_message"))
    with L.override():
        bpy.ops.bfa_rig.adjust_cancel()
    yield L.sleep(0.4)
    L.check("Cancel left the rig as built", "BIPED Light Rig" in bpy.data.objects and len(bpy.data.objects["BIPED Light Rig"].data.bones) == n_bones and not A.active())

L.run(test, limit=100.0)
