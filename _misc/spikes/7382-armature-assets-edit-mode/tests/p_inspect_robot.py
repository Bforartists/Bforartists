# SPDX-License-Identifier: GPL-2.0-or-later
"""World bounding boxes of the robot arm pieces and of each empty's direct mesh children."""
import bpy
from mathutils import Vector
col = bpy.data.collections["NoRig-Arm-RobotParts"]
for o in col.objects:
    if o.type == 'MESH':
        pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        print("PIECE %-40s centre %s size %s parent %s origin %s shells?" % (o.name, tuple(round(x,3) for x in (lo+hi)/2), tuple(round(x,3) for x in (hi-lo)), o.parent.name, tuple(round(x,2) for x in o.matrix_world.translation)))
print("matrix_world of Cybernetic_Arm", bpy.data.objects["Cybernetic_Arm"].matrix_world)
print("matrix_world of Elbow_Joint", bpy.data.objects["Elbow_Joint"].matrix_world)
print("matrix_local of Elbow_Joint", bpy.data.objects["Elbow_Joint"].matrix_basis, bpy.data.objects["Elbow_Joint"].matrix_parent_inverse)
print("empty display", bpy.data.objects["Elbow_Joint"].empty_display_type, bpy.data.objects["Elbow_Joint"].empty_display_size)
