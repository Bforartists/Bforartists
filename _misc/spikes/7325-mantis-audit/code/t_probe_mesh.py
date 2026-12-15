# SPDX-License-Identifier: GPL-3.0-or-later
# probe: does the arm mesh survive the poses of the live screenshots? evaluated vertex extents of the arm half, DEF bone scales.
import os, sys
import bpy, numpy as np
from mathutils import Vector
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
body = bpy.data.objects["BIPED Light"]
pbs = rig.pose.bones
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')


def ext(label):
    rig.update_tag(); bpy.context.view_layer.update()
    ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh()
    P = np.array([tuple(body.matrix_world @ v.co) for v in me.vertices]); ev.to_mesh_clear()
    arm = P[P[:, 0] > P[:, 0].mean() + 0.35 + 0.0]
    print("EXT", label, "verts>x", len(arm), "nan", int(np.isnan(P).sum()), "min", np.round(P.min(0), 3), "max", np.round(P.max(0), 3), "arm xmax", round(float(arm[:, 0].max()), 3) if len(arm) else None)
    for n in ("DEF-upper_arm.L", "DEF-forearm.L", "DEF-hand.L"):
        print("   ", n, "scale", np.round(np.array(pbs[n].matrix.to_scale()), 3), "head", np.round(np.array(rig.matrix_world @ pbs[n].head), 3))


ext("rest")
ik = pbs["ik_hand.L"]
ik["ik"] = 1.0
ik.location = Vector(ik.location) + (ik.matrix.to_3x3().inverted() @ rig.matrix_world.to_3x3().inverted() @ Vector((0.0, -0.05, -0.14)))
ext("ik moved")
ik.location = (0, 0, 0); ik["ik"] = 0.0
pbs["fk_forearm.L"].rotation_mode = 'XYZ'; pbs["fk_forearm.L"].rotation_euler = (0.9, 0, 0)
ext("fk forearm 0.9")
