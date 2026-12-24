# SPDX-License-Identifier: GPL-2.0-or-later
"""W9 (live, #7382 fix round): the warnings on screen. two_arms: a chest with a second arm (the one-limb warning at "What is it?", at the name step and in Asset Edit Mode).
wz_arm_driver: a driver that reads a bone's length (the save warning the wizard passes on). Both: Enter at the name step saves. -- <backend> <tag> <rig>"""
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
from bfa_rigging import wizard as Z, partedit as P, contract as C

NAME = L.ARGS[2]
INFO = json.load(open(os.path.join(L.W, "blend", NAME + ".json")))
TWO = NAME == "two_arms"


def test():
    yield L.sleep(2.0)
    yield from E.escape_splash()
    rig = bpy.data.objects[INFO["rig"]]
    truth = [Vector(t) for t in INFO["truth"]]
    L.set_selected([rig])
    yield from L.frame_on([rig], 'FRONT', height_px=260, centre_px=(520, 450))
    yield from E.click((63, 733))
    yield from E.click((100, 660), settle=1.2)
    L.check("the wizard opens on the first try", Z.active())
    if not Z.active():
        L.screenshot("0_not_open")
        return
    L.send('MOUSEMOVE', 'NOTHING', 600, 300)
    yield L.sleep(0.5)
    L.screenshot("1_what")
    L.OUT["warn_what"] = Z.limb_warning()
    L.check("What is it: the warning as expected", bool(Z.limb_warning()) == TWO, text=Z.limb_warning())
    with L.override():
        cards = Z.cards(bpy.context.area, bpy.context.region)
        ox, oy = bpy.context.region.x, bpy.context.region.y
    x, y, w, h = next((x, y, w, h) for t, x, y, w, h in cards if t == "arm")
    yield from E.click((int(ox + x + w / 2), int(oy + y + h / 2)))
    for i, t in enumerate(truth):
        o = Z.places()
        Z.set_joint(i, *o[min(range(len(o)), key=lambda q: (o[q][2] - t).length)][:2])
    for _ in range(10):
        if Z.active() and Z.step() != "name":
            yield from E.key('RET', 600, 300)
    L.check("Enter is Next up to the name step", Z.active() and Z.step() == "name", step=Z.step() if Z.active() else None)
    yield L.sleep(0.5)
    L.screenshot("2_name_step")
    L.OUT["warn_name"] = Z.limb_warning()
    L.check("name step: the warning as expected", bool(Z.limb_warning()) == TWO, text=Z.limb_warning())
    yield from E.key('RET', 600, 300)
    yield L.sleep(1.0)
    L.check("Enter at the name step saves", not Z.active() and P.active() and rig.asset_data is not None and C.has(rig), wizard=Z.active(), asset_edit=P.active())
    L.OUT["messages"] = list(P.PE.get("messages") or [])
    L.screenshot("3_saved")
    want = "not part of this limb" if TWO else "read a bone's length"
    L.check("after the save: the warning is in Asset Edit Mode's lines", any(want in m for m in L.OUT["messages"]) or want in P.limb_warning(), messages=L.OUT["messages"], limb=P.limb_warning())
    # Save Armature Asset from Asset Edit Mode: the warning report
    got = None
    if TWO:
        with L.override():
            got = bpy.ops.bfa_rig.part_mark('INVOKE_DEFAULT')
    yield L.sleep(1.2)
    if TWO:
        L.screenshot("4_asset_edit_save_report")
        L.check("Save in Asset Edit Mode saves and ends the mode", not P.active() and rig.asset_data is not None, result=str(got))


L.run(test, limit=120)
