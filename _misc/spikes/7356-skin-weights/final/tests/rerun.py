# What it is: rings over several runs (issue #7356): a second run, an Edit Mode round trip with several connected
#   children on one tip, a drag followed by a new run, "with rings off" and a character that was already weighted.
# Must never: save .blend files.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import volume_weights


def build():
    reset()
    parts = [tube((-1, 0, 0), (0, 0, 0), 0.2, 20, 30)]
    parts += [tube((0, y, 0), (1, y * 3, 0), 0.07, 16, 30) for y in (-0.13, 0.0, 0.13)]
    v, f = join(*parts)
    ob = mesh("hand", v, f)
    arm = armature([("p", (-1, 0, 0), (0, 0, 0)), ("x", (0, 0, 0), (1, -0.39, 0)), ("y", (0, 0, 0), (1, 0, 0)),
                    ("z", (0, 0, 0), (1, 0.39, 0))])
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for n in "xyz":
        arm.data.edit_bones[n].parent = arm.data.edit_bones["p"]
        arm.data.edit_bones[n].use_connect = True
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob, arm


def edit_round_trip(arm):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.object.mode_set(mode="OBJECT")


def radii(arm):
    return {b.name: (round(b.head_radius, 4), round(b.tail_radius, 4)) for b in arm.data.bones}


ob, arm = build()
names = [b.name for b in arm.data.bones]
r1 = volume_weights.compute_weights(ob, arm)
w1 = read_weights([ob], names)
a = radii(arm)
edit_round_trip(arm)
print("radii after run 1:", a, "\n  after an Edit Mode round trip:", radii(arm))
r2 = volume_weights.compute_weights(ob, arm)
w2 = read_weights([ob], names)
print("run 2: path %s, rings kept %d, weights changed by at most %.6f" % (r2["path"], r2["rings_kept"], np.abs(w1 - w2).max()))

s = volume_weights.controls.Session([ob], arm, volume_weights.DEFAULTS)
body = next(j for j in s.joints if j["name"] == "y")["body"]
s.drag("y", 2.0 * body)
wd = read_weights([ob], names)
r3 = volume_weights.compute_weights(ob, arm)
w3 = read_weights([ob], names)
print("after dragging y to 2x: moved by %.3f; a new run: path %s, kept %s, differs from the drag by at most %.4f"
      % (np.abs(wd - w2).max(), r3["path"], r3["rings_kept_names"], np.abs(w3 - wd).max()))
edit_round_trip(arm)
r4 = volume_weights.compute_weights(ob, arm)
print("after another Edit Mode round trip: kept %s" % r4["rings_kept_names"])
print("warnings:", r4["warnings"])
r5 = volume_weights.compute_weights(ob, arm, {"radii": "measure"})
print("radii = measure: kept %d, back to run 1 within %.6f" % (r5["rings_kept"], np.abs(read_weights([ob], names) - w1).max()))
r6 = volume_weights.compute_weights(ob, arm, {"ring": False})
print("ring off: differs from run 1 by at most %.6f" % np.abs(read_weights([ob], names) - w1).max())
