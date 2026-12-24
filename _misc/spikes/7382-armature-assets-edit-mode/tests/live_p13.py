# SPDX-License-Identifier: GPL-2.0-or-later
"""P13 (live): the keys and the Test button of Part Edit. Ctrl+Z steps back a handle edit, Esc cancels (nothing kept), Enter is Done (the draft is kept on the armature), and the header's
Test button leaves the mode and starts the drop of the part: a click on the light biped's forearm builds it there. -- <backend> <tag>"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_p as LP
import bpy
from mathutils import Vector
from bfa_rigging import drop, adjust as A, partedit as P, contract as C

TEST_BTN = LP.hdr("test")


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(0.8)
    with bpy.data.libraries.load(os.path.join(L.W, "library", "live", "hand_arm.blend"), link=False) as (src, dst):
        dst.objects = ["Hand arm"]
    rig = dst.objects[0]
    bpy.context.scene.collection.objects.link(rig)
    rig.location = (2.2, 0.0, 0.0)
    bpy.context.view_layer.update()
    body = bpy.data.objects["BIPED Light"]
    L.set_selected([rig])
    pts = [rig.matrix_world @ b.head_local for b in rig.data.bones] + [rig.matrix_world @ b.tail_local for b in rig.data.bones]
    yield from LP.frame_points(pts, 430, (470, 430))
    yield from LP.settle_view()
    with L.override():
        bpy.ops.bfa_rig.part_edit()
    yield L.sleep(0.8)
    L.check("Edit Part opened the made part", P.active() and len(P.view()["joints"]) == 4)
    # --- Ctrl+Z
    j = P.view()["joints"][3]
    pos = LP.end_px(rig, j["bone"], j["end"])
    yield from LP.click(pos, settle=0.5)
    yield from LP.key('X', pos[0] + 70, pos[1] + 70)
    L.check("X removed a joint", len(P.view()["joints"]) == 3)
    yield from LP.key('Z', pos[0] + 70, pos[1] + 70, ctrl=True)
    L.check("Ctrl+Z inside the mode steps back the handle edit (the joint is back; the file's undo was not used)", len(P.view()["joints"]) == 4 and P.active(), joints=len(P.view()["joints"]), msg=P.PE.get("last_message"))
    L.screenshot("01_after_ctrl_z")
    # --- Esc cancels: an edit is made, Esc, the armature's contract is as it was
    before = json.dumps(C.read(rig), sort_keys=True)
    P.rename_joint(1, "Elbow renamed")
    yield from LP.key('ESC', 600, 400)
    L.check("Esc cancelled the mode and kept nothing", not P.active() and json.dumps(C.read(rig), sort_keys=True) == before)
    # --- Enter is Done: the draft is kept
    with L.override():
        bpy.ops.bfa_rig.part_edit()
    yield L.sleep(0.6)
    P.rename_joint(1, "Elbow renamed")
    yield from LP.key('RET', 600, 400)
    c = C.read(rig)
    L.check("Enter is Done: the mode ended and the draft is on the armature", not P.active() and c["variants"][0]["joints"][1]["label"] == "Elbow renamed", label=c["variants"][0]["joints"][1]["label"])
    # --- the Test button
    with L.override():
        bpy.ops.bfa_rig.part_edit()
    yield L.sleep(0.6)
    L.screenshot("02_before_test")
    yield from LP.click(TEST_BTN, settle=1.2)
    L.check("the Test button ended Part Edit and started the drop of the part", not P.active() and bool(drop._session_handles), session=len(drop._session_handles))
    # frame the biped (the drop goes on while the view changes) and click on its left forearm
    R = json.load(open(os.path.join(L.W, "blend", "ref_light.json")))
    J = {k: body.matrix_world @ Vector(v) for k, v in R["L"].items() if v}
    yield from L.frame_on([body], 'FRONT', height_px=430, centre_px=(500, 400))
    yield from LP.settle_view()
    target = L.view_to_window((J["elbow"] + J["wrist"]) / 2)
    L.send('MOUSEMOVE', 'NOTHING', target[0] - 6, target[1] - 6)
    yield L.sleep(0.4)
    L.send('MOUSEMOVE', 'NOTHING', *target)
    yield L.sleep(0.8)
    st = L.state()
    L.screenshot("03_test_drop_preview")
    L.check("the test drop's preview finds the limb", st.get("kind") == "ok", kind=st.get("kind"), reason=st.get("reason"))
    L.send('LEFTMOUSE', 'PRESS', *target)
    yield L.sleep(0.15)
    L.send('LEFTMOUSE', 'RELEASE', *target)
    yield L.until(lambda: not drop._session_handles, 10.0)
    yield L.sleep(1.2)
    r2 = next((o for o in bpy.data.objects if o.type == 'ARMATURE' and o.data.get("bfa_rigging_kit")), None)
    L.check("a click on the forearm built the part there", r2 is not None and any(c.name.startswith("Hand arm") for c in r2.data.collections_all), colls=[c.name for c in r2.data.collections_all][:6] if r2 else None)
    L.screenshot("04_test_built")

L.run(test, limit=150.0)
