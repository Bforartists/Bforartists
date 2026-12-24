# SPDX-License-Identifier: GPL-2.0-or-later
"""Makes blend/wz_arm_driver.blend: the hand-made arm with one driver that reads a bone's length (a save warning: that value does not follow when the asset is refitted)."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "wz_arm.blend"))
info = json.load(open(os.path.join(W, "blend", "wz_arm.json")))
rig = bpy.data.objects[info["rig"]]
first = rig.pose.bones[0]
first["stretch_read"] = 0.0
var = first.driver_add('["stretch_read"]').driver
v = var.variables.new()
v.targets[0].id = rig
v.targets[0].data_path = 'pose.bones["%s"].length' % first.name
var.expression = v.name
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(W, "blend", "wz_arm_driver.blend"), compress=True)
json.dump(info, open(os.path.join(W, "blend", "wz_arm_driver.json"), "w"))
print("DRIVER rig saved", rig.name, first.name)
