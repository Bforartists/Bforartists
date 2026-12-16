# SPDX-License-Identifier: GPL-2.0-or-later
"""FIX1 (live, #7324 fix round): Part Edit on a POSED armature entered from Edit Mode. While the mode is on the armature shows its rest position and the handles and dots are on the bones
the viewport shows (item 2d); the settings popover opens by a click on the header arrow (item 5); the Names menu has icons; Done (Enter) returns to Edit Mode and the pose setting comes
back. -- <backend> <tag>"""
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
from bfa_rigging import partedit as P


def lum(path, box):
    import numpy as np
    return float(L._load_rgb(path)[box[1]:box[3], box[0]:box[2]].mean())


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    yield L.sleep(0.8)
    rig = bpy.data.objects["Arm FKIK"]
    for k in ("bfa_rigging_part", "bfa_rigging_part_version"):
        del rig[k]
    L.set_selected([rig])
    bpy.ops.object.mode_set(mode='POSE')
    pb = rig.pose.bones["ik_hand.L"]
    pb.location = (0.0, -0.1, -0.25)          # a pose: the IK hand and with it the arm move away from the rest bones
    pb["ik"] = 1.0
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.update()
    posed_off = max((rig.pose.bones[n].head - rig.data.bones[n].head_local).length for n in ("DEF-fore.L", "DEF-hand.L")) * 1000
    L.OUT["posed_off_mm"] = round(posed_off, 1)
    L.check("the test armature is posed (a deform bone is far from its rest bone)", posed_off > 30, mm=round(posed_off, 1))
    pts = [rig.matrix_world @ b.head_local for b in rig.data.bones] + [rig.matrix_world @ b.tail_local for b in rig.data.bones]
    yield from LP.frame_points(pts, 430, (470, 430))
    yield from LP.settle_view()
    yield from LP.click((1068, LP.sy(337)), settle=0.5)
    bpy.ops.object.mode_set(mode='EDIT')
    yield L.sleep(0.4)
    L.check("entered from Armature Edit Mode", bpy.context.mode == 'EDIT_ARMATURE')
    with L.override():
        bpy.ops.bfa_rig.part_make()
    yield L.sleep(0.8)
    shown = max((rig.pose.bones[n].head - rig.data.bones[n].head_local).length for n in rig.data.bones.keys()) * 1000
    L.check("Part Edit shows the armature in its rest position: the viewport's bones are where the handles and dots are (max distance, mm)", P.active() and rig.data.pose_position == 'REST' and shown < 0.01,
            pose_position=rig.data.pose_position, mm=round(shown, 4))
    shot = L.screenshot("01_rest_shown")
    # the popover: a click on the arrow at the start of the block
    before = lum(shot, (240, 330, 690, 400))
    yield from LP.click(LP.hdr("arrow"), settle=1.0)
    shot2 = L.screenshot("02_popover_open")
    after = lum(shot2, (240, 330, 690, 400))
    L.check("the settings popover opened by a click on the header arrow (the area below it went dark)", after < before - 12, before=round(before, 1), after=round(after, 1))
    L.send('ESC', 'PRESS', *LP.hdr("arrow"))
    yield L.sleep(0.6)
    # Names menu with icons
    yield from LP.click((962, LP.sy(530)), settle=0.8)
    L.screenshot("03_names_menu")
    L.send('ESC', 'PRESS', 962, LP.sy(530))
    yield L.sleep(0.5)
    # Done with Enter: back to Armature Edit Mode, the pose setting restored
    yield from LP.key('RET', 500, 450)
    L.check("Enter (Done) put the artist back in Armature Edit Mode", not P.active() and bpy.context.mode == 'EDIT_ARMATURE', mode=bpy.context.mode)
    L.check("the armature's pose setting is back (Pose Position)", rig.data.pose_position == 'POSE', pose_position=rig.data.pose_position)
    L.screenshot("04_back_in_edit")

L.run(test, limit=100.0)
