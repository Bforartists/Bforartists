# copy of the reviewer's r6_symmetrize.py, only the two operator ids swapped
"""Review R6: the other side. Make a right arm the way a user would (Edit Mode > Symmetrize on the left arm bones),
then check the rig description (duplicate ids?) and whether the operators still act on the left arm.
  <program> -b -Y --factory-startup <arm_noscript.blend> --python r6_symmetrize.py -- <code dir> <out.json>
"""
import bpy, sys, json, math
from mathutils import Euler
argv = sys.argv[sys.argv.index("--") + 1:]
sys.path.insert(0, argv[0])
import bfa_rig_ops as ops
ops.register()
R = math.radians
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
before = len(rig.data.bones)
bpy.ops.object.mode_set(mode='EDIT')
for e in rig.data.edit_bones:
    sel = e.name.endswith(".L")
    e.select = e.select_head = e.select_tail = sel
bpy.ops.armature.symmetrize(direction='NEGATIVE_X')
bpy.ops.object.mode_set(mode='POSE')
res = {"bones_before": before, "bones_after": len(rig.data.bones)}
ids = {}
for b in rig.data.bones:
    if "bfa_rig_id" in b:
        ids.setdefault(int(b["bfa_rig_id"]), []).append(b.name)
res["duplicate_ids"] = {str(k): v for k, v in ids.items() if len(v) > 1}
res["right_bones_with_description"] = sorted(b.name for b in rig.data.bones if b.name.endswith(".R") and any(k.startswith("bfa_rig_") for k in b.keys()))
res["right_bones_in_part_Arm.L"] = sorted(b.name for b in rig.data.bones if b.name.endswith(".R") and "Arm.L" in [c.name for c in b.collections])
res["right_pose_props"] = {b.name: list(rig.pose.bones[b.name].keys()) for b in rig.data.bones if b.name.endswith(".R") and rig.pose.bones[b.name].keys()}
pb = rig.pose.bones


def upd():
    rig.update_tag(); bpy.context.view_layer.update()


# FK pose on the LEFT arm, then Snap IK to FK with the LEFT hand control active
pb["ik_hand.L"]["ik"] = 0.0
for n, e in (("fk_upper_arm.L", (30, 0, 0)), ("fk_forearm.L", (40, 0, 0)), ("fk_hand.L", (20, 0, 0))):
    pb[n].rotation_euler = Euler([R(x) for x in e])
upd()
hand_fk = pb["fk_hand.L"].matrix.copy()
L0 = {n: pb[n].matrix_basis.copy() for n in ("ik_hand.L", "ik_arm_pole.L")}
R0 = {n: pb[n].matrix_basis.copy() for n in ("ik_hand.R", "ik_arm_pole.R") if n in pb}
rig.data.bones.active = rig.data.bones["ik_hand.L"]
with bpy.context.temp_override(object=rig, active_object=rig, active_pose_bone=pb["ik_hand.L"]):
    try:
        r = bpy.ops.bfa_rig.snap_ik_to_fk()
    except Exception as e:           # the patched copy refuses (poll false) when ids are duplicated
        r = "refused: " + repr(e)[:120]
upd()
moved = lambda d: {n: round(sum(abs(a - b) for ra, rb in zip(d[n], pb[n].matrix_basis) for a, b in zip(ra, rb)), 5) for n in d}
res["snap_ik_to_fk_on_left"] = {"result": str(r), "left_controls_changed": moved(L0), "right_controls_changed": moved(R0)}
pb["ik_hand.L"]["ik"] = 1.0
upd()
res["left_ik_hand_vs_fk_hand_mm"] = round((pb["DEF-hand.L"].matrix.translation - hand_fk.translation).length * 1000, 3)
json.dump(res, open(argv[1], "w"), indent=1)
print("R6", json.dumps(res))
