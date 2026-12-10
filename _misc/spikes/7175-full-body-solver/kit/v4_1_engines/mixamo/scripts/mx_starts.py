"""(v4.1 engine run, adapted from the earlier review probe) Zero-length drag, hand, hips, chest and foot drag from starts made with the rig's own controls, including starts the tester did not try.
Also the rig alone: the same hips move done by hand on Ctrl_Hips (no puppet), and the IK target to limb end gap at the start.
args: [subset name prefix,...]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mxlib import *

d8 = 0.08 * H


def bend_sign(ctrl, axis, parent_bone, bone):
    """sign of a turn of `ctrl` about `axis` that increases the bend between parent_bone and bone (natural side)"""
    def ang():
        a = tail_w(parent_bone) - head_w(parent_bone); b = tail_w(bone) - head_w(bone)
        return math.degrees(math.acos(np.clip(a @ b / np.linalg.norm(a) / np.linalg.norm(b), -1, 1)))
    snap = rt.snap_all(R); a0 = ang(); rot(ctrl, axis, 10.0); a1 = ang(); rt.restore_all(R, snap)
    return 1.0 if a1 > a0 else -1.0


zero(1.0)
KN = bend_sign("Ctrl_Leg_FK_Left", "X", "mixamorig:LeftUpLeg", "mixamorig:LeftLeg")
EL = bend_sign("Ctrl_ForeArm_FK_Right", "Z", "mixamorig:RightArm", "mixamorig:RightForeArm")
log("natural bend sign: knee X %+d, right elbow Z %+d" % (KN, EL))

ST = []
def add(name, sw, *ops): ST.append((name, sw, ops))
FKs, IKs = 1.0, 0.0
# --- replicas of the tester's failing or headline starts
add("rep|rest_fk", FKs); add("rep|rest_ik", IKs)
add("rep|ik_foot_L_down8", IKs, ("mov", "Ctrl_Foot_IK_Left", -UP * d8))
add("rep|ik_foot_L_fwd8", IKs, ("mov", "Ctrl_Foot_IK_Left", FWD * d8))
add("rep|ik_foot_L_back8", IKs, ("mov", "Ctrl_Foot_IK_Left", -FWD * d8))
add("rep|ik_foot_L_lat8", IKs, ("mov", "Ctrl_Foot_IK_Left", LAT * d8))
add("rep|fk_knee_L_X+30", FKs, ("rot", "Ctrl_Leg_FK_Left", "X", 30.0))
add("rep|fk_knee_L_Z+30", FKs, ("rot", "Ctrl_Leg_FK_Left", "Z", 30.0))
add("rep|fk_foot_L_X+30", FKs, ("rot", "Ctrl_Foot_FK_Left", "X", 30.0))
add("rep|ik_foot_L_turnX+30", IKs, ("rot", "Ctrl_Foot_IK_Left", "X", 30.0))
# --- reachability: the same foot target pulled down by less
add("reach|ik_foot_L_down2", IKs, ("mov", "Ctrl_Foot_IK_Left", -UP * 0.02 * H))
add("reach|ik_foot_L_down4", IKs, ("mov", "Ctrl_Foot_IK_Left", -UP * 0.04 * H))
# --- more: body control turned 90, hips raised
for ax in "XYZ": add("hips|fk_CtrlHips_%s90" % ax, FKs, ("rot", "Ctrl_Hips", ax, 90.0))
add("hips|ik_CtrlHips_Z90", IKs, ("rot", "Ctrl_Hips", "Z", 90.0))
add("hips|ik_CtrlHips_up30", IKs, ("mov", "Ctrl_Hips", UP * 0.03))
add("hips|ik_CtrlHips_up10", IKs, ("mov", "Ctrl_Hips", UP * 0.01))
# --- the main body control turned (written as translate only)
for ax in "XYZ": add("hips|fk_CtrlHips_%s30" % ax, FKs, ("rot", "Ctrl_Hips", ax, 30.0))
add("hips|ik_CtrlHips_X20", IKs, ("rot", "Ctrl_Hips", "X", 20.0))
add("hips|ik_CtrlHips_Z30", IKs, ("rot", "Ctrl_Hips", "Z", 30.0))
add("hips|fk_double_Hips_Z25_Free_X15", FKs, ("rot", "Ctrl_Hips", "Z", 25.0), ("rot", "Ctrl_Hips_Free", "X", 15.0))
add("hips|ik_double_Hips_Z25_Free_X15", IKs, ("rot", "Ctrl_Hips", "Z", 25.0), ("rot", "Ctrl_Hips_Free", "X", 15.0))
# --- FK controls moved (their location channels are free)
for c, v in (("Ctrl_Hips_Free", FWD * 0.05), ("Ctrl_Spine", FWD * 0.05), ("Ctrl_Spine2", UP * 0.03), ("Ctrl_Neck", FWD * 0.04), ("Ctrl_Head", FWD * 0.04), ("Ctrl_Shoulder_Left", UP * 0.04)):
    add("loc|fk_%s_moved" % c, FKs, ("mov", c, v))
add("loc|ik_Ctrl_Hips_Free_moved", IKs, ("mov", "Ctrl_Hips_Free", FWD * 0.05))
add("loc|ik_Ctrl_Shoulder_Right_moved", IKs, ("mov", "Ctrl_Shoulder_Right", UP * 0.04))
# --- unwritten IK foot helpers, in IK mode (the tester probed them in FK mode, where they do nothing)
add("roll|ik_FootRoll_L_fwd5", IKs, ("mov", "Ctrl_FootRoll_Cursor_Left", FWD * 0.05))
add("roll|ik_FootRoll_L_back5", IKs, ("mov", "Ctrl_FootRoll_Cursor_Left", -FWD * 0.05))
add("roll|ik_FootRoll_L_lat5", IKs, ("mov", "Ctrl_FootRoll_Cursor_Left", LAT * 0.05))
add("roll|ik_Foot01_L_X+20", IKs, ("rot", "Ctrl_Foot_01_Left", "X", 20.0))
add("roll|ik_Foot01_L_X-20", IKs, ("rot", "Ctrl_Foot_01_Left", "X", -20.0))
# --- switch state: in-between and mixed
POSE = [("rot", "Ctrl_Arm_FK_Right", "Z", -25.0), ("rot", "Ctrl_ForeArm_FK_Right", "Z", EL * 30.0), ("rot", "Ctrl_Leg_FK_Left", "X", KN * 25.0), ("rot", "Ctrl_UpLeg_FK_Left", "X", 20.0),
        ("mov", "Ctrl_Hand_IK_Right", FWD * 0.10 + LAT * 0.10), ("mov", "Ctrl_Foot_IK_Left", UP * 0.08 + FWD * 0.06), ("mov", "Ctrl_Hand_IK_Left", FWD * 0.10 - LAT * 0.10)]
add("switch|all_0.5_posed", 0.5, *POSE)
add("switch|arms_0.5_legs_IK_posed", dict(arm_L=0.5, arm_R=0.5, leg_L=0.0, leg_R=0.0), *POSE)
add("switch|all_0.3_posed", 0.3, *POSE)
add("switch|all_0.7_posed", 0.7, *POSE)
add("switch|arms_FK_legs_IK_posed", dict(arm_L=1.0, arm_R=1.0, leg_L=0.0, leg_R=0.0), *POSE)
add("switch|arms_IK_legs_FK_posed", dict(arm_L=0.0, arm_R=0.0, leg_L=1.0, leg_R=1.0), *POSE)
# --- twisted or back-bent knees and elbows
add("bend|fk_knee_L_natural40_twistY40", FKs, ("rot", "Ctrl_Leg_FK_Left", "X", KN * 40.0), ("rot", "Ctrl_Leg_FK_Left", "Y", 40.0))
add("bend|fk_knee_L_back20", FKs, ("rot", "Ctrl_Leg_FK_Left", "X", -KN * 20.0))
add("bend|fk_elbow_R_natural60_twistY60", FKs, ("rot", "Ctrl_ForeArm_FK_Right", "Z", EL * 60.0), ("rot", "Ctrl_ForeArm_FK_Right", "Y", 60.0))
add("bend|fk_elbow_R_back25", FKs, ("rot", "Ctrl_ForeArm_FK_Right", "Z", -EL * 25.0))
add("bend|ik_legpole_L_behind", IKs, ("mov", "Ctrl_Foot_IK_Left", UP * 0.10), ("mov", "Ctrl_LegPole_IK_Left", -FWD * 1.4))
add("bend|ik_legpole_L_side", IKs, ("mov", "Ctrl_Foot_IK_Left", UP * 0.10), ("mov", "Ctrl_LegPole_IK_Left", LAT * 0.7 - FWD * 0.5))
add("bend|ik_legpole_L_bent_front", IKs, ("mov", "Ctrl_Foot_IK_Left", UP * 0.10))
add("bend|ik_armpole_R_behind_bent", IKs, ("mov", "Ctrl_Hand_IK_Right", LAT * 0.15 + FWD * 0.05))
add("bend|ik_armpole_R_front_bent", IKs, ("mov", "Ctrl_Hand_IK_Right", LAT * 0.15 + FWD * 0.05), ("mov", "Ctrl_ArmPole_IK_Right", FWD * 0.6))
add("bend|ik_armpole_R_down_bent", IKs, ("mov", "Ctrl_Hand_IK_Right", LAT * 0.15 + FWD * 0.05), ("mov", "Ctrl_ArmPole_IK_Right", -UP * 0.5 - (-FWD) * 0.0))

sel = ARGS[0].split(",") if ARGS else None
if sel: ST = [s for s in ST if any(s[0].startswith(p) for p in sel)]


def apply(sw, ops):
    zero(sw)
    for op in ops:
        if op[0] == "rot": rot(op[1], op[2], op[3])
        else: mov(op[1], op[2])
    R.vl.update()


def gaps():
    out = {}
    for side, S_ in (("L", "Left"), ("R", "Right")):
        out["leg_" + side] = float(np.linalg.norm(head_w("Foot_IK_target_" + S_) - head_w("mixamorig:%sFoot" % S_)) * 1e3)
        out["arm_" + side] = float(np.linalg.norm(head_w("Ctrl_Hand_IK_" + S_) - head_w("mixamorig:%sHand" % S_)) * 1e3)
    return out


def knee_angles():
    out = {}
    for a, b, k in (("mixamorig:LeftUpLeg", "mixamorig:LeftLeg", "knee_L"), ("mixamorig:RightArm", "mixamorig:RightForeArm", "elbow_R")):
        u = tail_w(a) - head_w(a); v = tail_w(b) - head_w(b); out[k] = round(math.degrees(math.acos(np.clip(u @ v / np.linalg.norm(u) / np.linalg.norm(v), -1, 1))), 2)
    return out


def rig_alone_hips(v):
    """move Ctrl_Hips by v (m) as an animator would; how far the ankles move (mm). Restores."""
    snap = rt.snap_all(R); P0, _ = R.joint_world(); mov("Ctrl_Hips", v); P1, _ = R.joint_world(); rt.restore_all(R, snap)
    return {n: float(np.linalg.norm(P1[S.idx[n]] - P0[S.idx[n]]) * 1e3) for n in ("foot_L", "foot_R")}


rows = []
for name, sw, ops in ST:
    apply(sw, ops)
    cl = clamp_loss(); g = gaps(); ka = knee_angles()
    modes = {ln: R.limb_mode_found(ln) for ln in R.limbs}
    alone = rig_alone_hips(-UP * 0.05 * H)
    t = touch()
    hd = drag("hand"); hp = drag("hips")
    hc = drag("chest", disp=(FWD * 0.05 - UP * 0.02) * H); hf = drag("foot", disp=(FWD * 0.06 + UP * 0.02) * H, pinned=["foot_R"])
    row = dict(start=name, switch=sw, modes_found=modes, clamp_deg=cl[0], clamp_joint=cl[1], gaps_mm=g, angles=ka, rig_alone_hips_down_ankles_mm=alone, touch=t, hand=hd, hips=hp, chest=hc, foot=hf)
    rows.append(row)
    log("START %-38s clamp %5.1f %-7s gapsLeg %.1f/%.1f arm %.1f/%.1f | TOUCH mesh %8.3f rig %8.3f ctl %.2f mm %.2f deg (%s) | HAND miss %6.2f pins %6.2f | HIPS miss %6.2f skel %6.2f pins %6.2f %s | rig alone hips down: ankles %.1f / %.1f" % (
        name, cl[0], cl[1], g["leg_L"], g["leg_R"], g["arm_L"], g["arm_R"], t["worst"]["mesh"], t["worst"]["rig"], t["worst"]["ctl_loc"], t["worst"]["ctl_rot"], t["who"].get("ctl_rot") or t["who"].get("ctl_loc"),
        hd["miss_mm"], hd["pin_max_mm"], hp["miss_mm"], hp["skel_miss_mm"], hp["pin_max_mm"], {k: round(v, 1) for k, v in hp["orient_deg"].items()}, alone["foot_L"], alone["foot_R"]))
    log("      CHEST miss %.2f pins %.2f | FOOT miss %.2f pin(other foot) %.2f" % (hc["miss_mm"], hc["pin_max_mm"], hf["miss_mm"], hf["pin_max_mm"]))
    log("      controls changed by touch:", t["controls_changed_over_0p1"][:6])
dump("starts_%s.json" % ("_".join(sel) if sel else "all").replace("|", ""), dict(knee_sign=KN, elbow_sign=EL, rows=rows))
