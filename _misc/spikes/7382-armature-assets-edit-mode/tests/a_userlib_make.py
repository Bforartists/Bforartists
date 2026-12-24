# SPDX-License-Identifier: GPL-2.0-or-later
"""A (headless, #7382 fix round): make a wizard-saved armature asset for the custom-library tests: the wizard on the arm test rig with its true joints, then
(1) Save to library (the armature alone) into <out>, (2) the whole file saved as a copy into <out>/../whole. -- <out folder>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
from mathutils import Vector
import bfa_rigging
from bfa_rigging import wizard as Z, partedit as P
bfa_rigging.register()
X = bpy.context
out = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "wz_arm.blend"))
info = json.load(open(os.path.join(W, "blend", "wz_arm.json")))
rig = bpy.data.objects[info["rig"]]
X.view_layer.objects.active = rig
rig.select_set(True)
Z.begin(X, rig)
truth = [Vector(t) for t in info["truth"]]
Z.set_template("arm", None)
for i, t in enumerate(truth):
    o = Z.places()
    Z.set_joint(i, *o[min(range(len(o)), key=lambda q: (o[q][2] - t).length)][:2])
Z.WZ["step"] = Z.steps().index("name")
Z.WZ["name"] = "User Arm"
ok, msgs = Z.save(X)
rig = bpy.data.objects["User Arm"]
print("A wizard save", ok, msgs, "tags", [t.name for t in rig.asset_data.tags], "catalog", rig.asset_data.catalog_id)
X.window_manager.bfa_rig_library_folder = out
ok2, msg2 = P.save_to_library(X, overwrite=True)
print("A save to library", ok2, os.path.basename(str(msg2)))
if P.PE.get("active"):
    P.end_session(quiet=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.dirname(out), "whole", "my_arm_file.blend"), copy=True)
