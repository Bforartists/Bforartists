# SPDX-License-Identifier: GPL-3.0-or-later
# E: do the #7179 snap operators work on a rig whose bones came from a Mantis graph? Opens the first build (no rebuild, no keys),
# for each FK bend: FK pose -> Snap IK to FK -> switch to IK -> compare the deform bones (head and tail, mm). And IK pose -> Snap FK to IK.
#   run_open.sh <core> <blend> t_e_snap.py -- <out.json>
import os, sys, json, math
W = os.environ.get("MANTIS_WORK")
sys.path.insert(0, os.path.join(W, "bridge"))
import bpy
from bfa_rigging import ops as KOPS
KOPS.register()
OUT = sys.argv[sys.argv.index("--") + 1]
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
pbs = rig.pose.bones
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='POSE')
ik = pbs["ik_hand.L"]
DEF = ("DEF-upper_arm.L", "DEF-forearm.L", "DEF-hand.L")


def st():
    bpy.context.view_layer.update()
    return {n: (rig.matrix_world @ pbs[n].head, rig.matrix_world @ pbs[n].tail) for n in DEF}


def dmax(a, b):
    return max(max((a[n][0] - b[n][0]).length, (a[n][1] - b[n][1]).length) for n in a) * 1000


def reset():
    for n in ("fk_upper_arm.L", "fk_forearm.L", "fk_hand.L"):
        pbs[n].rotation_mode = 'XYZ'; pbs[n].rotation_euler = (0, 0, 0)
    ik.location = (0, 0, 0); ik.rotation_euler = (0, 0, 0); pbs["ik_arm_pole.L"].location = (0, 0, 0)
    if rig.animation_data:
        rig.animation_data.action = None


R = {"program": bpy.app.version_string, "ik_to_fk_mm": {}, "fk_to_ik_mm": {}}
ov = dict(active_object=rig, object=rig, selected_objects=[rig], active_pose_bone=ik)
for bend in (0.1, 0.3, 0.7, 1.2, -0.1, -0.4):
    reset(); ik["ik"] = 0.0
    pbs["fk_forearm.L"].rotation_euler = (bend, 0, 0)
    pbs["fk_upper_arm.L"].rotation_euler = (0.2, 0.0, 0.1)
    rig.update_tag(); a = st()
    with bpy.context.temp_override(**ov):
        bpy.ops.bfa_rig.snap_ik_to_fk()
    ik["ik"] = 1.0; rig.update_tag(); b = st()
    R["ik_to_fk_mm"][str(bend)] = round(dmax(a, b), 4)
for loc in ((0.03, 0.05, -0.05), (0.0, 0.0, 0.1), (-0.05, 0.02, 0.0)):
    reset(); ik["ik"] = 1.0
    ik.location = loc
    rig.update_tag(); a = st()
    with bpy.context.temp_override(**ov):
        bpy.ops.bfa_rig.snap_fk_to_ik()
    ik["ik"] = 0.0; rig.update_tag(); b = st()
    R["fk_to_ik_mm"][str(loc)] = round(dmax(a, b), 4)
R["ik_to_fk_worst_mm"] = max(R["ik_to_fk_mm"].values()); R["fk_to_ik_worst_mm"] = max(R["fk_to_ik_mm"].values())
json.dump(R, open(OUT, "w"), indent=1)
print("SNAP", R["ik_to_fk_worst_mm"], R["fk_to_ik_worst_mm"])
