# SPDX-License-Identifier: GPL-2.0-or-later
"""P10 (live): the validation messages in plain words. The hand-built arm is opened in Part Edit; every joint is removed (click a handle, press X); Mark as Part says there are no joints;
four joints are added by clicking bone ends; the plug joint is removed; Mark as Part says there is no plug. The words are in the viewport and in the popover. -- <backend> <tag>"""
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
from bfa_rigging import partedit as P, contract as C

MARK_BTN = LP.hdr("mark")


def orange_text(path):
    return L.colour_count(path, (255, 217, 77), (0, 76, 700, 104), 40)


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
    yield from LP.settle_view()
    yield from LP.click((1068, LP.sy(337)), settle=0.5)
    with L.override():
        bpy.ops.bfa_rig.part_make()
    yield L.sleep(0.8)
    chain = [(j["bone"], j["end"]) for j in P.view()["joints"]]
    # remove all joints: click the handle, press X (the mouse stays near the handle)
    for k in range(4):
        j = P.view()["joints"][0]
        pos = LP.end_px(rig, j["bone"], j["end"])
        yield from LP.click(pos, settle=0.5)
        yield from LP.key('X', pos[0] + 70, pos[1] + 70)
    L.check("P10: all joints removed with X", len(P.view()["joints"]) == 0, n=len(P.view()["joints"]))
    shot0 = L.screenshot("00_no_joints_before")
    yield from LP.click(MARK_BTN, settle=1.0)
    shot1 = L.screenshot("01_no_joints_message")
    msgs = list(P.PE.get("messages", []))
    L.OUT["messages_no_joints"] = msgs
    L.check("P10: Mark as Part says there are no joints (plain words)", any("no joints" in m for m in msgs) and P.active(), msgs=msgs)
    L.check("P10: the message is drawn in the viewport (orange text pixels)", orange_text(shot1) > 150 and orange_text(shot0) < 30, before=orange_text(shot0), after=orange_text(shot1))
    # add four joints by clicking the chain's bone ends
    for bone, end in chain:
        pos = LP.end_px(rig, bone, end)
        yield from LP.click(pos, settle=0.6)
    L.check("P10: four joints added by clicking bone ends", len(P.view()["joints"]) == 4 and P.PE["c"]["plug"]["joint"] == "shoulder", joints=[j["id"] for j in P.view()["joints"]], plug=P.PE["c"]["plug"]["joint"])
    # remove the plug joint: joint 1
    j = P.view()["joints"][0]
    pos = LP.end_px(rig, j["bone"], j["end"])
    yield from LP.click(pos, settle=0.5)
    yield from LP.key('X', pos[0] + 70, pos[1] + 70)
    L.check("P10: the plug joint is removed: the part has no plug", P.PE["c"]["plug"]["joint"] == "" and len(P.view()["joints"]) == 3, plug=P.PE["c"]["plug"])
    yield from LP.click(MARK_BTN, settle=1.0)
    shot2 = L.screenshot("02_no_plug_message")
    msgs = list(P.PE.get("messages", []))
    L.OUT["messages_no_plug"] = msgs
    L.check("P10: Mark as Part says there is no plug (plain words)", any("No plug" in m for m in msgs) and P.active(), msgs=msgs)
    yield from LP.click(LP.hdr("arrow"), settle=0.8)          # the popover shows the same words under "What is missing"
    L.screenshot("03_popover_missing")
    L.send('ESC', 'PRESS', *LP.hdr('arrow'))
    yield L.sleep(0.4)
    with L.override():
        bpy.ops.bfa_rig.part_cancel()
    L.check("P10: nothing was marked (no asset) and Cancel left the armature unchanged", rig.asset_data is None and "bfa_rigging_part" not in rig.keys(), asset=rig.asset_data is not None)

L.run(test, limit=140.0)
