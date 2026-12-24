# SPDX-License-Identifier: GPL-2.0-or-later
"""Fix round: a built arm (with the chain-visibility drivers) saved as an armature asset: Asset Edit Mode on the built part, Mark. -> run_bfa.sh - fix/t_asset.py"""
import sys, os
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, W)
sys.dont_write_bytecode = True
import bpy
from mathutils import Vector
import bfa_rigging
from bfa_rigging import build, partedit, contract as C
bpy.ops.wm.read_factory_settings(use_empty=True)
bfa_rigging.register()
P = dict(shoulder=(0.2, 0, 1.4), elbow=(0.45, 0.03, 1.2), wrist=(0.65, 0, 1.0), hand_tip=(0.75, 0, 0.9))
rep = build.build_part("arm", {k: Vector(v) for k, v in P.items()}, variant="arm", seed=1)
rig = bpy.data.objects[rep["armature"]]
from bfa_rigging import refit
names = [b.name for b in rig.data.bones]
new, stats = refit.extract_armature(rig, names, "copy")
hide = [f for f in new.animation_data.drivers if f.data_path.endswith(".hide")]
new.pose.bones["ik_hand.L"]["ik"] = 0.0; new.update_tag(); bpy.context.view_layer.update()
print("RES extract: drivers", stats["drivers"], "hide drivers", len(hide), "errors", refit.DRIVER_ERRORS, "outside", stats["external_refs"], "IK hidden after ik=0", new.pose.bones["ik_hand.L"].hide, "FK shown", not new.pose.bones["fk_hand.L"].hide)
