# What it is: connected siblings on one tip: the shared written radius, a drag of one, and what Edit Mode does to the
#   others (#7356 review). Must never: save files. usage: siblings.py <final|patched>
import os, sys
REV = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FINAL = os.path.dirname(REV); impl = sys.argv[-1]
sys.path.insert(0, os.path.join(FINAL, "methods") if impl == "final" else os.path.join(FINAL, "methods")); import controls, volume_weights as VW
sys.path.insert(1, os.path.join(FINAL, "tests"))
from common import reset, tube, join, mesh, armature
import bpy, numpy as np
def build():
    reset(); parts = [tube((-1, 0, 0), (0, 0, 0), .2, 20, 30), tube((0, -.13, 0), (1, -.39, 0), .10, 16, 30), tube((0, 0, 0), (1, 0, 0), .05, 16, 30), tube((0, .13, 0), (1, .39, 0), .07, 16, 30)]
    ob = mesh("hand", *join(*parts)); arm = armature([("p", (-1, 0, 0), (0, 0, 0)), ("x", (0, 0, 0), (1, -.39, 0)), ("y", (0, 0, 0), (1, 0, 0)), ("z", (0, 0, 0), (1, .39, 0))])
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT")
    for n in "xyz": arm.data.edit_bones[n].parent = arm.data.edit_bones["p"]; arm.data.edit_bones[n].use_connect = True
    bpy.ops.object.mode_set(mode="OBJECT"); return ob, arm
ob, arm = build(); r = VW.compute_weights(ob, arm); R = controls.Rings([ob], arm, VW.DEFAULTS)
print(impl, "measured", {j["name"]: round(j["body"], 4) for j in R.joints}, "written", {j["name"]: round(j["written"], 4) for j in R.joints}, "kept", r["rings_kept_names"])
s = controls.Session([ob], arm, VW.DEFAULTS); s.drag("y", 2 * next(j for j in s.joints if j["name"] == "y")["body"]); w = s.weights(); k = VW.compute_weights(ob, arm)["rings_kept_names"]
bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT"); arm.data.edit_bones["p"].tail_radius = arm.data.edit_bones["p"].tail_radius; bpy.ops.object.mode_set(mode="OBJECT")
r = VW.compute_weights(ob, arm); print(impl, "y dragged to 2x keeps", k, "; after the shared radius was touched in Edit Mode keeps", r["rings_kept_names"], "weights off by %.3f" % np.abs(controls.read_groups([ob], [b.name for b in arm.data.bones]) - w).max())
