"""Checks of the tester's "not fixed" attributions with own starts. Run with the best map and with the all-limits-open map (wideall) to separate puppet limits.
Writes out/<tag>/attrib.json"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *

res = {}


def gap(side):
    t = PB["Foot_IK_target_" + side]; f = PB["mixamorig:" + side + "Foot"]
    Mw = np.array(ob.matrix_world)
    return float(np.linalg.norm(Mw[:3, :3] @ (np.array(t.head) - np.array(f.head))) * 1e3)


def drag_case(name, mode, ops, role, wmode="keep", n=20, scale=1.0):
    reset(mode); apply(ops); cl = clamp_loss(); g = (gap("Left"), gap("Right"))
    a = cap(); r, _, ctr = drag(role, role_disp(role, scale), n=n, mode=wmode); b = cap()
    c = compare(a, b, set(ctr))
    row = dict(miss_mm=r["miss_mm"], skel_miss_mm=r["skel_miss_mm"], pinned_mm=r["pinned_mm"], pinned_deg=r["pinned_deg"], clamp_deg=cl[0], clamp_joint=cl[1], gap_L_mm=g[0], gap_R_mm=g[1],
               mesh_mm=c["mesh_mm"], feet_mm=c["feet_mm"])
    res[name] = row
    log("ATTR %-58s miss %7.2f skel %7.2f pinned %7.2f (%.1f deg) | clamp %6.1f %-8s | gap L %.1f R %.1f | mesh %.1f" % (name, r["miss_mm"], r["skel_miss_mm"], r["pinned_mm"], r["pinned_deg"], cl[0], cl[1], g[0], g[1], c["mesh_mm"]))
    return row


def rig_alone(name, mode, ops, extra):
    """the rig by hand, no tool: start, then extra ops (e.g. body down 92.7 mm); how far the feet move"""
    reset(mode); apply(ops); a = cap(); apply(extra); b = cap()
    d = float(np.linalg.norm(a["P"][[S.idx["foot_L"], S.idx["foot_R"]]] - b["P"][[S.idx["foot_L"], S.idx["foot_R"]]], axis=1).max())
    res[name] = dict(feet_moved_mm=d); log("RIGALONE %-50s feet moved %.2f mm" % (name, d))


DOWN = (0, -0.0927, 0)       # Ctrl_Hips local y is world up: 92.7 mm down = the hips drag size
# 1. foot short of its IK target (gap) and the rig alone
for nm, ops in (("ik foot target down 148", [("loc", "Ctrl_Foot_IK_Left", (0, 0, -0.148))]), ("ik foot target down 37", [("loc", "Ctrl_Foot_IK_Left", (0, 0, -0.037))]),
                ("ik heel roll z-50", [("loc", "Ctrl_FootRoll_Cursor_Left", (0, 0, -0.05))]), ("ik pelvis moved (Hips_Free loc mix)", [("loc", HFREE, (-0.025, -0.03, 0.02))]),
                ("ik body roll Z30", [("rot", BODY, (0, 0, 30))])):
    drag_case("gap|" + nm + "|hips", "ik", ops, "hips")
    rig_alone("gap|" + nm + "|rig alone body down 92.7", "ik", ops, [("loc", BODY, DOWN)])
# 2. read clamps: knee back-bent / off hinge, pelvis turned against the chest, body turned in IK (wrist clamp)
for nm, mode, ops, role in (("fk knee back-bent +30X", "fk", [("rot", "Ctrl_Leg_FK_Left", (30, 0, 0))], "hips"),
                            ("fk knee off hinge Z30", "fk", [("rot", "Ctrl_Leg_FK_Left", (0, 0, 30))], "hips"),
                            ("fk pelvis turned Y30", "fk", [("rot", HFREE, (0, 30, 0))], "hand"), ("fk pelvis turned Y30", "fk", [("rot", HFREE, (0, 30, 0))], "hips"),
                            ("fk pelvis turned Y45", "fk", [("rot", HFREE, (0, 45, 0))], "hand"), ("fk pelvis turned Y45", "fk", [("rot", HFREE, (0, 45, 0))], "hips"),
                            ("fk pelvis turned Y60", "fk", [("rot", HFREE, (0, 60, 0))], "hand"), ("fk pelvis turned Y60", "fk", [("rot", HFREE, (0, 60, 0))], "hips"),
                            ("fk pelvis tilted X30", "fk", [("rot", HFREE, (30, 0, 0))], "hand"), ("fk pelvis tilted X30", "fk", [("rot", HFREE, (30, 0, 0))], "hips"),
                            ("ik pelvis turned Y30", "ik", [("rot", HFREE, (0, 30, 0))], "hand"), ("ik pelvis turned Y30", "ik", [("rot", HFREE, (0, 30, 0))], "hips"),
                            ("ik body tilt", "ik", [("rot", BODY, (15, 40, 10))], "hand"), ("ik body tilt", "ik", [("rot", BODY, (15, 40, 10))], "hips"),
                            ("ik body turn Y90", "ik", [("rot", BODY, (0, 90, 0))], "hand"), ("ik body turn Y90", "ik", [("rot", BODY, (0, 90, 0))], "hips"),
                            ("ik body roll Z90", "ik", [("rot", BODY, (0, 0, 90))], "hand"),
                            ("ik body tilt X20 turn Y60", "ik", [("rot", BODY, (20, 60, 0))], "hips"), ("ik body tilt X20 turn Y60", "ik", [("rot", BODY, (20, 60, 0))], "hand")):
    drag_case("clamp|%s|%s" % (nm, role), mode, ops, role)
# 3. in-between switch: hand drag; the chain that is not written keeps its share
posed = [("rot", "Ctrl_Arm_FK_Right", (0, 10, -35)), ("rot", "Ctrl_ForeArm_FK_Right", (0, 0, -50)), ("rot", "Ctrl_Arm_FK_Left", (0, 0, 40)), ("rot", "Ctrl_ForeArm_FK_Left", (0, 0, 30))]
for w in (0.3, 0.5, 0.7):
    sw = [("prop", R.limbs[ln]["switch"]["bone"], "ik_fk_switch", w) for ln in R.limbs]
    row = drag_case("switch|%.1f all limbs, FK arms posed|hand" % w, "fk", posed + sw, "hand")
    nearest = R.limb_mode_found("arm_R")
    row["nearest_mode_written"] = nearest
    row["expected_if_other_chain_ignored_mm"] = (1 - (w if nearest == "fk" else 1 - w)) * float(np.linalg.norm(role_disp("hand")) * 1e3)
    log("   nearest written %s; share of the unwritten chain x drag = %.1f mm" % (nearest, row["expected_if_other_chain_ignored_mm"]))
# 4. flipped limbs: zero-length and real drags, natural and twisted poses
for nm, mode, ops, wm in (("FK elbow bent 40 + twisted 60 -> ik", "fk", [("rot", "Ctrl_ForeArm_FK_Right", (0, 60, -40))], "ik"),
                          ("FK elbow back-bent 25 -> ik", "fk", [("rot", "Ctrl_ForeArm_FK_Right", (0, 0, 25))], "ik"),
                          ("FK knee back-bent 20 -> ik", "fk", [("rot", "Ctrl_Leg_FK_Left", (20, 0, 0))], "ik"),
                          ("IK arm pole in front -> fk", "ik", [("loc", "Ctrl_ArmPole_IK_Right", (0, 0, 0.9))], "fk"),
                          ("FK natural bent arm -> ik", "fk", [("rot", "Ctrl_Arm_FK_Right", (0, 10, -35)), ("rot", "Ctrl_ForeArm_FK_Right", (0, 0, -50))], "ik"),
                          ("IK natural (targets moved) -> fk", "ik", [("loc", "Ctrl_Hand_IK_Right", (0.05, -0.2, -0.25)), ("loc", "Ctrl_Foot_IK_Left", (0, -0.1, 0.08))], "fk")):
    drag_case("flip|%s|zero" % nm, mode, ops, "hand", wmode=wm, n=1, scale=0.0)
    drag_case("flip|%s|hand" % nm, mode, ops, "hand", wmode=wm)
dump("attrib.json", dict(version=VER, map=os.path.basename(R.map_path), rows=res))
