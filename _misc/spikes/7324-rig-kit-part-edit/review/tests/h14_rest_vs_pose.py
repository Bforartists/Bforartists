# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H14: how far the shown (evaluated) bone ends of the reviewer's hind leg are from the rest bone ends Part Edit draws its handles and dots on (the armature as it
is in the file: the IK with pole angle 0 turns the chain at rest, as a hand-made rig often does before its pole angle is set). Headless, rv_parts.blend."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
rig = bpy.data.objects["rv_hindleg"]
bpy.context.view_layer.update()
out = {}
for n in ("DEF-thigh.L", "DEF-shin.L", "DEF-meta.L", "DEF-toe.L"):
    pb, b = rig.pose.bones[n], rig.data.bones[n]
    out[n] = dict(head_mm=round((pb.head - b.head_local).length * 1000, 1), tail_mm=round((pb.tail - b.tail_local).length * 1000, 1))
print("REST_VS_POSE", json.dumps(out))
write_json("h14_rest_vs_pose.json", out)
