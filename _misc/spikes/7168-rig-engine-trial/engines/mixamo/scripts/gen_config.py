"""Write a harness config for a Mixamo-control-rig file. World-space motion list is the same as for the other engines:
leg IK: foot up 0.15 m, pitch 25 deg, pole 0.1 m outward, toe 30 deg; FK: thigh 30, shin 40, foot 20, toe 30 deg;
biped adds torso 0.05 m, hips 15 deg about the vertical, chest 15, neck 20, head 20, shoulders 15, hands, per-limb FK.
Each world-space move is turned into the control's own local axis (sign included) from the bone axes."""
import bpy, sys, json
from mathutils import Vector
cid, armature, kind, out = sys.argv[sys.argv.index("--")+1:][:4]
rig = bpy.data.objects[armature]
def local_axis(bone, wvec):
    m = (rig.matrix_world @ rig.pose.bones[bone].bone.matrix_local).to_3x3()
    best = None
    for i in range(3):
        d = Vector(m.col[i]).normalized().dot(Vector(wvec).normalized())
        if best is None or abs(d) > abs(best[1]): best = (i, d)
    if abs(best[1]) < 0.7: print("WARN axis", bone, wvec, best)
    return "XYZ"[best[0]], (1 if best[1] > 0 else -1)
def loc(bone, wvec, amt):
    a, s = local_axis(bone, wvec); return {"bone": bone, "channel": "location", "axis": a, "amount": round(amt*s, 4)}
def rot(bone, wvec, deg):
    a, s = local_axis(bone, wvec); return {"bone": bone, "channel": "rotation", "axis": a, "amount": round(deg*s, 3)}
X, Y, Z = (1,0,0), (0,1,0), (0,0,1)
def side_x(side): return (1 if side == "Left" else -1)
sw = lambda n: 'pose.bones["%s"]["ik_fk_switch"]' % n
legs = ["Left"] if kind == "leg" else ["Left", "Right"]
arms = [] if kind == "leg" else ["Left", "Right"]
ik, fk = [], []
if kind != "leg":
    ik += [loc("Ctrl_Hips", Z, 0.05), rot("Ctrl_Hips_Free", Z, 15), rot("Ctrl_Spine2", X, 15), rot("Ctrl_Neck", X, 20), rot("Ctrl_Head", X, 20)]
    fk += [loc("Ctrl_Hips", Z, 0.05), rot("Ctrl_Hips_Free", Z, 15), rot("Ctrl_Spine2", X, 15), rot("Ctrl_Neck", X, 20), rot("Ctrl_Head", X, 20)]
    for s in arms:
        ik.append(rot("Ctrl_Shoulder_"+s, Z, 15*side_x(s))); fk.append(rot("Ctrl_Shoulder_"+s, Z, 15*side_x(s)))
    for s in arms:
        # hand inside reach: 0.1 up and 0.1 towards the shoulder, pitch 25 about the world Y axis (mirrored)
        ik += [loc("Ctrl_Hand_IK_"+s, Z, 0.1), loc("Ctrl_Hand_IK_"+s, (-side_x(s),0,0), 0.1), rot("Ctrl_Hand_IK_"+s, Y, 25*side_x(s)),
               loc("Ctrl_ArmPole_IK_"+s, Z, 0.1)]
        fk += [rot("Ctrl_Arm_FK_"+s, Z, 25*side_x(s)), rot("Ctrl_ForeArm_FK_"+s, Z, 25*side_x(s)), rot("Ctrl_Hand_FK_"+s, Z, 25*side_x(s))]
for s in legs:
    up = 0.15 if s == "Left" else 0.10
    ik += [loc("Ctrl_Foot_IK_"+s, Z, up), rot("Ctrl_Foot_IK_"+s, X, 25 if s == "Left" else 0), loc("Ctrl_LegPole_IK_"+s, (side_x(s),0,0), 0.1), rot("Ctrl_Toe_IK_"+s, (-1,0,0), 30)]
    fk += [rot("Ctrl_UpLeg_FK_"+s, X, 30), rot("Ctrl_Leg_FK_"+s, X, 40), rot("Ctrl_Foot_FK_"+s, X, 20), rot("Ctrl_Toe_FK_"+s, (-1,0,0), 30)]
ik = [c for c in ik if c["amount"] != 0]
setfk = [{"path": sw("Ctrl_Foot_IK_"+s), "value": 1.0} for s in legs] + [{"path": sw("Ctrl_Hand_IK_"+s), "value": 1.0} for s in arms]
setik = [{"path": sw("Ctrl_Foot_IK_"+s), "value": 0.0} for s in legs] + [{"path": sw("Ctrl_Hand_IK_"+s), "value": 0.0} for s in arms]
drag_ik = next(i for i, c in enumerate(ik) if c["bone"].startswith("Ctrl_Foot_IK") and c["channel"] == "location")
drag_fk = next(i for i, c in enumerate(fk) if c["bone"].startswith("Ctrl_Leg_FK") or c["bone"].startswith("Ctrl_UpLeg_FK"))
cfg = {"id": cid, "armature": armature, "meshes": None, "n_controls": None,
       "variants": [{"name": "ik", "set": setik, "drag": drag_ik, "controls": ik}, {"name": "fk", "set": setfk, "drag": drag_fk, "controls": fk}],
       "rebuild": {"engine": "mixamo", "operator": "mr.make_rig"}}
json.dump(cfg, open(out, "w"), indent=1)
print("GEN DONE", cid, len(ik), len(fk))
