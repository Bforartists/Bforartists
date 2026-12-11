# SPDX-License-Identifier: GPL-2.0-or-later
"""L5: a second part on the first arm's wrist socket (torso stand). L6 (click instead of drag) runs in the same window afterwards:
click the shelf item, move, click again to build."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector
from bfa_rigging import drop


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(1.0)
    body = bpy.data.objects["BIPED Light"]; rig = bpy.data.objects["Arm"]
    yield from L.frame_on([body], 'FRONT')
    sock = [s for s in drop.find_sockets(bpy.context.scene, "limb_root,digit_root") if s["bone"] == "spine_3"][0]
    pt = L.view_to_window(sock["pos"])
    p0 = L.shelf_item_pos(0)
    nb0 = len(rig.data.bones)
    yield from L.drag_to(p0, pt, steps=12)
    yield from L.release_at(pt)
    yield L.sleep(0.8)
    nb1 = len(rig.data.bones)
    L.check("first arm built on the stand", nb1 > nb0, before=nb0, after=nb1)
    socks = drop.find_sockets(bpy.context.scene, "limb_root,digit_root")
    L.OUT["sockets_after_first"] = [(s["label"], s["kind"], [round(c, 3) for c in s["pos"]]) for s in socks]
    wrist = [s for s in socks if s["kind"] == "digit_root" and s["armature"] == "Arm" and s["side"] in ("R", "")]
    wrist = [s for s in wrist if s["pos"].x < 0] or wrist       # the new arm is the character's right (-X)
    L.check("the first arm brought a wrist socket", len(wrist) >= 1, sockets=L.OUT["sockets_after_first"])
    L.frame_on  # keep the view
    w = wrist[0]
    pw = L.view_to_window(w["pos"])
    L.OUT["wrist_socket_px"] = pw
    bones_before = set(rig.data.bones.keys())
    yield from L.drag_to(p0, pw, steps=12)
    st = drop._preview["state"]
    L.OUT["state_mid_drag2"] = dict(kind=st.get("kind"), socket=(st["sockets"][st["socket_index"]]["label"] if st.get("socket_index") is not None else None), reason=st.get("reason"))
    L.screenshot("01_second_mid_drag")
    yield from L.release_at(pw)
    yield L.sleep(1.0)
    L.screenshot("02_second_built")
    new = sorted(set(rig.data.bones.keys()) - bones_before)
    L.check("second part built", len(new) > 0, new=len(new), names=new[:6])
    roots = [b for b in new if rig.data.bones[b].parent is not None and rig.data.bones[b].parent.name == w["bone"]]
    L.check("second part's root bones are parented to the wrist socket bone", len(roots) > 0, socket_bone=w["bone"], roots=roots)
    # L6: click instead of drag
    n_inv = len(drop.INVOKES)
    L.send('MOUSEMOVE', 'NOTHING', p0[0] + 3, p0[1] + 3); yield L.sleep(0.3)
    L.send('MOUSEMOVE', 'NOTHING', *p0); yield L.sleep(0.4)
    L.send('LEFTMOUSE', 'PRESS', *p0); yield L.sleep(0.15)
    L.send('LEFTMOUSE', 'RELEASE', *p0); yield L.sleep(0.8)
    L.OUT["click_invokes"] = drop.INVOKES[n_inv:]
    L.check("click invoked the operator", len(drop.INVOKES) > n_inv, invokes=drop.INVOKES[n_inv:])
    # the second socket is the next free: aim at the stand's right shoulder socket again (spine_3 socket is still there: a second arm on the same socket)
    target = L.view_to_window(sock["pos"])
    for i in range(1, 13):
        L.send('MOUSEMOVE', 'NOTHING', *L.lerp(p0, target, i / 12)); yield L.sleep(0.07)
    yield L.sleep(0.4)
    st = drop._preview["state"]
    L.OUT["state_click_mode"] = dict(kind=st.get("kind"), socket_index=st.get("socket_index"))
    L.screenshot("03_click_following")
    nb2 = len(rig.data.bones)
    L.send('LEFTMOUSE', 'PRESS', *target); yield L.sleep(0.2)
    L.send('LEFTMOUSE', 'RELEASE', *target); yield L.sleep(1.2)
    L.screenshot("04_click_built")
    L.check("the next click built the part", len(rig.data.bones) > nb2, before=nb2, after=len(rig.data.bones))
    L.check("no draw handler left", not drop._session_handles, handles=len(drop._session_handles))


L.run(test)
