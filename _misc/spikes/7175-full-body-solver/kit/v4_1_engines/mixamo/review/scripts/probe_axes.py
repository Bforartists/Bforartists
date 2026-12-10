"""Probe: local axes of the controls in world, signs of natural knee and elbow bend, IK gaps of candidate starts (own starts)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *

for c in ["Ctrl_Hips", "Ctrl_Hips_Free", "Ctrl_Spine", "Ctrl_Spine2", "Ctrl_Head", "Ctrl_Shoulder_Right", "Ctrl_Arm_FK_Right", "Ctrl_ForeArm_FK_Right", "Ctrl_UpLeg_FK_Left",
          "Ctrl_Leg_FK_Left", "Ctrl_Foot_FK_Left", "Ctrl_Foot_IK_Left", "Ctrl_Hand_IK_Right", "Ctrl_FootRoll_Cursor_Left", "Ctrl_Foot_01_Left", "Ctrl_LegPole_IK_Left", "Ctrl_ArmPole_IK_Right"]:
    M = np.array(ob.data.bones[c].matrix_local)[:3, :3]
    b = PB[c]
    log("AXES %-28s x=%s y=%s z=%s locks loc=%s rot=%s mode=%s" % (c, np.round(M[:, 0], 2), np.round(M[:, 1], 2), np.round(M[:, 2], 2), tuple(b.lock_location), tuple(b.lock_rotation), b.rotation_mode))
log("fwd", R.fwd, "lat", R.lat, "up", R.up, "H", H, "K", R.K)


def gap(side="Left"):
    tg = PB["Foot_IK_target_" + side]; ft = PB["mixamorig:" + side + "Foot"]
    return float(np.linalg.norm(np.array(tg.head) - np.array(ft.head)) * 1e3)


for name, mode, ops in [
        ("knee+30X", "fk", [("rot", "Ctrl_Leg_FK_Left", (30, 0, 0))]), ("knee-30X", "fk", [("rot", "Ctrl_Leg_FK_Left", (-30, 0, 0))]),
        ("elbow+40Z", "fk", [("rot", "Ctrl_ForeArm_FK_Right", (0, 0, 40))]), ("elbow-40Z", "fk", [("rot", "Ctrl_ForeArm_FK_Right", (0, 0, -40))]),
        ("elbowL+40Z", "fk", [("rot", "Ctrl_ForeArm_FK_Left", (0, 0, 40))]), ("elbowL-40Z", "fk", [("rot", "Ctrl_ForeArm_FK_Left", (0, 0, -40))]),
        ("thigh+30X", "fk", [("rot", "Ctrl_UpLeg_FK_Left", (30, 0, 0))]), ("thigh-30X", "fk", [("rot", "Ctrl_UpLeg_FK_Left", (-30, 0, 0))]),
        ("ikfoot up80 fwd100", "ik", [("loc", "Ctrl_Foot_IK_Left", (0, 0, 0))]),
        ("roll x+50", "ik", [("loc", "Ctrl_FootRoll_Cursor_Left", (0.05, 0, 0))]), ("roll x-50", "ik", [("loc", "Ctrl_FootRoll_Cursor_Left", (-0.05, 0, 0))]),
        ("roll z+50", "ik", [("loc", "Ctrl_FootRoll_Cursor_Left", (0, 0, 0.05))]), ("roll z-50", "ik", [("loc", "Ctrl_FootRoll_Cursor_Left", (0, 0, -0.05))]),
        ("foot01 x+20", "ik", [("rot", "Ctrl_Foot_01_Left", (20, 0, 0))]), ("foot01 x-20", "ik", [("rot", "Ctrl_Foot_01_Left", (-20, 0, 0))]),
        ("hips z-40mm", "ik", [("loc", "Ctrl_Hips", (0, 0, -0.04))]), ("hips y-40mm", "ik", [("loc", "Ctrl_Hips", (0, -0.04, 0))]), ("hips y+40mm", "ik", [("loc", "Ctrl_Hips", (0, 0.04, 0))]),
]:
    reset(mode); a = cap(); apply(ops); b = cap()
    cl = clamp_loss()
    toeL = S.idx["toe_end_L"]; footL = S.idx["foot_L"]
    log("START %-20s clamp %.1f deg at %s | gap L %.1f mm | foot_L moved %.1f mm (z %.1f) toe_end_L moved %s | hips moved %s" % (
        name, cl[0], cl[1], gap(), np.linalg.norm(b["P"][footL] - a["P"][footL]), b["P"][footL][2] - a["P"][footL][2], np.round(b["P"][toeL] - a["P"][toeL], 1),
        np.round(b["P"][0] - a["P"][0], 1)))
