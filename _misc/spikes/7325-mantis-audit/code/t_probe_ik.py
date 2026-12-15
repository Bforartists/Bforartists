# SPDX-License-Identifier: GPL-3.0-or-later
# probe: rest error of the IK chain of the graph arm and the pole angle Mantis found, for both roll conventions
import os, sys, json, math
W = os.environ.get("MANTIS_WORK")
sys.path.insert(0, os.path.join(W, "code"))
import bpy
from mathutils import Vector
import mantis_boot, arm_graph
mantis_boot.enable(verbose=False)
tree, g, bones = arm_graph.build_arm_tree()
arm_graph.execute(tree)
ob = bpy.data.objects["Arm"]
bpy.context.view_layer.update()
c = ob.pose.bones["mch_ik_forearm.L"].constraints[0]
print("POLE ANGLE deg", round(math.degrees(c.pole_angle), 3))
for n in ("DEF-upper_arm.L", "DEF-forearm.L", "DEF-hand.L", "mch_ik_forearm.L"):
    pb = ob.pose.bones[n]
    print("REST ERR", n, round((pb.head - ob.data.bones[n].head_local).length * 1000, 5), round((pb.tail - ob.data.bones[n].tail_local).length * 1000, 5))
for n in ("fk_forearm.L", "ik_arm_pole.L"):
    b = ob.data.bones[n]
    print("AXES", n, [tuple(round(x, 3) for x in b.matrix_local.to_3x3().col[i]) for i in range(3)])
