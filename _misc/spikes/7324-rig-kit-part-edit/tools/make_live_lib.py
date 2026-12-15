# SPDX-License-Identifier: GPL-2.0-or-later
"""Makes the user parts library of the live tests (#7324): the four test parts of make_test_parts.py are opened in Part Edit, marked as parts and saved into ../library/live as
one .blend each, through the same functions the buttons call. Run: bforartists -b --factory-startup --python make_live_lib.py   Plain Python in Blender, no GPU."""
import bpy, os, sys, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, W)
import bfa_rigging
from bfa_rigging import partedit as P, contract as C
bfa_rigging.register()
OUT = os.path.join(W, "library", "live")
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT)
PARTS = [("test_part_arm.blend", "Arm FKIK", "Hand arm", "Hand arm"), ("test_part_tail.blend", "Tail Six", "Tail six", "Tail"),
         ("test_part_torso.blend", "Torso Simple", "Torso simple", "Torso"), ("test_part_leg_rigify.blend", "Leg Rigify L", "Rigify leg", "Rigify leg")]
for blend, obj, name, label in PARTS:
    bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", blend))
    rig = bpy.data.objects[obj]
    c = C.read(rig)
    del rig["bfa_rigging_part"], rig["bfa_rigging_part_version"]          # an ordinary armature again: the first guess is made like an artist's
    bpy.context.view_layer.objects.active = rig
    P.begin(bpy.context, rig, c if blend != "test_part_arm.blend" else None)
    if blend == "test_part_arm.blend":
        P.add_socket("DEF-hand.L", "tail", "digit_root", "L")
    P.PE["c"]["name"], P.PE["c"]["label"] = name, label
    ok, msgs = P.mark_as_part(bpy.context)
    print("MARK", name, ok, msgs)
    bpy.context.window_manager.bfa_rig_library_folder = OUT
    ok2, path = P.save_to_library(bpy.context)
    print("SAVED", name, ok2, path)
    P.end_session()
