# SPDX-License-Identifier: GPL-2.0-or-later
"""P1 (live): make part 1 from scratch through the UI. The hand-built arm is an ordinary armature. Make Part from the Object menu, the first guess, a joint selected in the sidebar and
renamed by typing, a joint removed with X and added again by clicking its bone end, the plug marked, a socket added, the Mark as Part button of the header: the tile appears in
the shelf. Mouse and keys are simulated events in the real window; the sidebar Rig tab and the tool shelf Rig tab are opened with clicks.  -- <backend> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_p as LP
import bpy
from mathutils import Vector
from bfa_rigging import partedit as P, contract as C

SOCKET_OK = (918, LP.sy(580))          # the Add Socket button of the question (read off 06b_socket_question)
MARK_BTN, DONE_BTN, CANCEL_BTN = LP.hdr("mark"), LP.hdr("done"), LP.hdr("cancel")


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
    yield from LP.frame_points(pts, 430, (470, 430))
    shelf0 = LP.colour_in_shelf(L.screenshot("00_before"), (255, 210, 50))
    yield from LP.click((1068, LP.sy(337)), settle=0.6)          # sidebar Rig tab
    yield from LP.click((14, LP.sy(282)), settle=0.6)            # tool shelf Rig tab
    # --- Make Part from the Object menu
    with L.override():
        bpy.ops.bfa_rig.part_make('INVOKE_DEFAULT')          # #7382: now inside the Armature Asset sub-menu
    yield L.sleep(1.0)
    L.check("Make Part (Object menu) opened the mode with the first guess", P.active() and P.PE["guessed"] and [j["id"] for j in P.view()["joints"]] == ["shoulder", "elbow", "wrist", "hand_tip"],
            joints=[j["id"] for j in P.view()["joints"]], kind=P.PE["c"]["kind"])
    L.screenshot("01_guess")
    # --- select joint 2 in the sidebar and type a new name
    yield from LP.click((950, LP.sy(439)), settle=0.6)
    L.check("the sidebar row selected joint 2", P.PE["sel"] == ("joint", 1), sel=P.PE["sel"])
    yield from LP.click((985, LP.sy(505)), settle=0.5)          # the joint name field
    L.screenshot("02_field_editing")
    yield from LP.type_text("Elbow joint", 985, LP.sy(505))
    L.check("typed a free text name: the joint is renamed", P.view()["joints"][1]["label"] == "Elbow joint" and P.view()["joints"][1]["id"] == "elbow_joint", joint=P.view()["joints"][1])
    L.screenshot("03_renamed")
    # --- remove joint 4 with X over the viewport, add it again by clicking its bone end
    tip = P.view()["joints"][3]
    pos = LP.end_px(rig, tip["bone"], tip["end"])
    yield from LP.click(pos, settle=0.6)                        # the handle: a click selects it
    L.check("a click on a handle selects the joint", P.PE["sel"] == ("joint", 3), sel=P.PE["sel"])
    yield from LP.key('X', pos[0] + 60, pos[1] + 60)
    L.check("X removed the joint", len(P.view()["joints"]) == 3, n=len(P.view()["joints"]))
    L.screenshot("04_joint_removed")
    yield from LP.click(pos, settle=0.8)                        # now a dot: a click adds a joint
    L.check("a click on the bone end added the joint (named from the list)", len(P.view()["joints"]) == 4 and P.view()["joints"][3]["bone"] == tip["bone"] and P.view()["joints"][3]["end"] == tip["end"],
            joints=[(j["id"], j["bone"], j["end"]) for j in P.view()["joints"]])
    L.screenshot("05_joint_added")
    # --- plug: select joint 1 and press Set as Plug; a socket on the hand
    yield from LP.click((950, LP.sy(420)), settle=0.5)
    L.screenshot("06_joint1_selected")
    yield from LP.click((918, LP.sy(555)), settle=0.6)          # Set as Plug: a real click on the sidebar button
    L.check("the plug is joint 1 (Set as Plug clicked)", P.PE["c"]["plug"]["joint"] == "shoulder")
    yield from LP.click((950, LP.sy(479)), settle=0.5)          # joint 4 (the hand)
    yield from LP.click((962, LP.sy(580)), settle=0.8)          # Add Socket...: a small question opens at the mouse
    L.screenshot("06b_socket_question")
    L.check("the socket question is open (nothing added yet)", len(P.view()["sockets"]) == 0 and P.active())
    yield from LP.click(SOCKET_OK, settle=0.8)
    L.check("a socket sits on the hand's bone end (kind and side were asked)", len(P.view()["sockets"]) == 1 and P.view()["sockets"][0]["bone"] == P.view()["joints"][3]["bone"], sockets=P.view()["sockets"])
    L.screenshot("07_plug_and_socket")
    # --- name and label in the popover are set, then the header button Mark as Part
    P.PE["c"]["name"], P.PE["c"]["label"] = "Hand arm", "Hand arm"
    P.sync_props()
    yield from LP.click(MARK_BTN, settle=1.5)
    L.check("the click on Mark as Part ended the mode and made the asset", not P.active() and rig.asset_data is not None and rig.name == "Hand arm", mode=P.active(), asset=rig.asset_data is not None, asset_name=rig.name)
    yield L.sleep(0.8)
    shot = L.screenshot("08_marked")
    shelf1 = LP.colour_in_shelf(shot, (255, 210, 50))
    L.check("the part tile is in the shelf at once (more tile pixels than before)", shelf1 > shelf0 + 20, before=shelf0, after=shelf1)
    c = C.read(rig)
    L.check("contract on the armature: joints, plug, socket, version", c["version"] == 1 and len(c["variants"][0]["joints"]) == 4 and c["plug"]["joint"] == "shoulder" and len(c["variants"][0]["sockets"]) == 1,
            joints=[j["id"] for j in c["variants"][0]["joints"]], plug=c["plug"])
    L.OUT["contract_joints"] = [(j["id"], j["bone"], j["end"]) for j in c["variants"][0]["joints"]]
    # --- Edit Part reachable from the shelf's context menu is shown in P7; here: the Object menu entry is enabled for a part
    yield from LP.click((406, LP.sy(67)), settle=0.8)
    L.screenshot("09_menu_edit_part_enabled")
    L.send('ESC', 'PRESS', 406, LP.sy(67))
    yield L.sleep(0.4)

L.run(test, limit=120.0)
