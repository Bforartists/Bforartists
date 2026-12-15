# SPDX-License-Identifier: GPL-3.0-or-later
# probe: where does the IK-to-FK snap of the graph arm miss? per bone, in mm
import os, sys
W = os.environ.get("MANTIS_WORK")
sys.path.insert(0, os.path.join(W, "bridge")); sys.path.insert(0, os.path.join(W, "code"))
import bpy
from mathutils import Vector
from bfa_rigging import ops as KOPS
KOPS.register()
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
pbs = rig.pose.bones
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')
ik = pbs["ik_hand.L"]


def st():
    bpy.context.view_layer.update()
    return {n: (rig.matrix_world @ pbs[n].head, rig.matrix_world @ pbs[n].tail) for n in ("DEF-upper_arm.L", "DEF-forearm.L", "DEF-hand.L", "mch_ik_forearm.L", "ik_arm_pole.L")}


ik["ik"] = 0.0
for n in ("fk_upper_arm.L", "fk_forearm.L", "fk_hand.L"):
    pbs[n].rotation_mode = 'XYZ'; pbs[n].rotation_euler = (0, 0, 0)
pbs["fk_forearm.L"].rotation_euler = (0.7, 0, 0)
rig.update_tag(); a = st()
with bpy.context.temp_override(active_object=rig, object=rig, selected_objects=[rig], active_pose_bone=ik):
    bpy.ops.bfa_rig.snap_ik_to_fk()
rig.update_tag(); ik["ik"] = 1.0; rig.update_tag(); b = st()
for n in a:
    print("DIFF", n, round((a[n][0] - b[n][0]).length * 1000, 3), round((a[n][1] - b[n][1]).length * 1000, 3))
print("pole at", [round(x, 3) for x in pbs["ik_arm_pole.L"].head], "FK elbow", [round(x, 3) for x in a["DEF-forearm.L"][0]])
print("ik loc", tuple(round(x, 4) for x in ik.location), tuple(round(x, 4) for x in ik.rotation_euler))

import math
con = pbs["mch_ik_forearm.L"].constraints[0]
print("PA stored deg", round(math.degrees(con.pole_angle), 2))
for bend in (0.7, -0.7):
    for pa in (-180, -90, 0, 90, 180):
        con.pole_angle = math.radians(pa)
        ik["ik"] = 0.0
        for n in ("fk_upper_arm.L", "fk_forearm.L", "fk_hand.L"):
            pbs[n].rotation_euler = (0, 0, 0)
        pbs["fk_forearm.L"].rotation_euler = (bend, 0, 0)
        ik.location = (0, 0, 0); ik.rotation_euler = (0, 0, 0); pbs["ik_arm_pole.L"].location = (0, 0, 0)
        rig.update_tag(); a = st()
        with bpy.context.temp_override(active_object=rig, object=rig, selected_objects=[rig], active_pose_bone=ik):
            bpy.ops.bfa_rig.snap_ik_to_fk()
        ik["ik"] = 1.0; rig.update_tag(); b = st()
        print("SWEEP bend", bend, "pole_angle", pa, "elbow err mm", round((a["DEF-forearm.L"][0] - b["DEF-forearm.L"][0]).length * 1000, 2))

print("---- detail at bend 0.7, pole angle stored")
con.pole_angle = math.radians(-90)
ik["ik"] = 0.0
for n in ("fk_upper_arm.L", "fk_forearm.L", "fk_hand.L"):
    pbs[n].rotation_euler = (0, 0, 0)
pbs["fk_forearm.L"].rotation_euler = (0.7, 0, 0)
ik.location = (0, 0, 0); ik.rotation_euler = (0, 0, 0); pbs["ik_arm_pole.L"].location = (0, 0, 0)
rig.update_tag(); a = st()
with bpy.context.temp_override(active_object=rig, object=rig, selected_objects=[rig], active_pose_bone=ik):
    bpy.ops.bfa_rig.snap_ik_to_fk()
ik["ik"] = 1.0; rig.update_tag(); bpy.context.view_layer.update()
M = rig.matrix_world
print("DETAIL ik_hand head", [round(x, 4) for x in M @ ik.head], "FK hand head", [round(x, 4) for x in a["DEF-hand.L"][0]])
print("DETAIL mch_ik_forearm tail", [round(x, 4) for x in M @ pbs["mch_ik_forearm.L"].tail])
print("DETAIL mch upper head", [round(x, 4) for x in M @ pbs["mch_ik_upper_arm.L"].head], "shoulder", [round(x, 4) for x in a["DEF-upper_arm.L"][0]])
print("DETAIL lens", round((pbs["mch_ik_upper_arm.L"].tail - pbs["mch_ik_upper_arm.L"].head).length, 4), round((pbs["mch_ik_forearm.L"].tail - pbs["mch_ik_forearm.L"].head).length, 4),
      "fk", round((pbs["fk_upper_arm.L"].tail - pbs["fk_upper_arm.L"].head).length, 4), round((pbs["fk_forearm.L"].tail - pbs["fk_forearm.L"].head).length, 4))
print("DETAIL ik elbow", [round(x, 4) for x in M @ pbs["mch_ik_forearm.L"].head], "FK elbow", [round(x, 4) for x in a["DEF-forearm.L"][0]])
print("DETAIL c", con.chain_count, con.use_tail, con.use_stretch, con.iterations, con.pole_target, con.pole_subtarget, con.target, con.subtarget, con.influence, con.mute)
print("DETAIL ik_stretch", pbs["mch_ik_forearm.L"].ik_stretch, pbs["mch_ik_upper_arm.L"].ik_stretch, [tuple(pbs[n].lock_ik_x for n in ("mch_ik_forearm.L",))])

print("---- bend sweep at stored pole angle")
con.pole_angle = math.radians(-90)
for bend in (0.0, 0.05, 0.1, 0.2, 0.4, 0.7, 1.2, -0.05, -0.1, -0.4):
    ik["ik"] = 0.0
    for n in ("fk_upper_arm.L", "fk_forearm.L", "fk_hand.L"):
        pbs[n].rotation_euler = (0, 0, 0)
    pbs["fk_forearm.L"].rotation_euler = (bend, 0, 0)
    ik.location = (0, 0, 0); ik.rotation_euler = (0, 0, 0); pbs["ik_arm_pole.L"].location = (0, 0, 0)
    rig.update_tag(); a = st()
    with bpy.context.temp_override(active_object=rig, object=rig, selected_objects=[rig], active_pose_bone=ik):
        bpy.ops.bfa_rig.snap_ik_to_fk()
    ik["ik"] = 1.0; rig.update_tag(); b = st()
    print("BENDSWEEP", bend, round((a["DEF-forearm.L"][0] - b["DEF-forearm.L"][0]).length * 1000, 2))
