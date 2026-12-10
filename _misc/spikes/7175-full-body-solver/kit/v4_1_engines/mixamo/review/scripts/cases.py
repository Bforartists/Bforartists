"""Own starts and drags for the review (not the tester's starts). usage: cases.py <group> [group ...]
Each start is made with the rig's own controls. Each drag is done as the operator does it (press, moves with a write each, release fit, key step when keyed).
Results: out/<tag>/<group>.json (+ .npz arrays for the v3 / v4.1 comparison)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
import time

A = sys.argv[sys.argv.index("--") + 1:]
F = list(range(1, 22)); KF = [1, 6, 11, 16, 21]
HAND = np.linalg.norm(role_disp("hand")) * 1e3 / R.K           # 111 mm


def st(mode, ops):
    return lambda: (reset(mode), apply(ops))


def tiny(mm): return mm / HAND


STD = [("hand", 1.0, 20), ("hips", 1.0, 20), ("chest", 1.0, 20), ("foot", 1.0, 20), ("hand", tiny(1.0), 1), ("hand", tiny(0.1), 1), ("hips", tiny(0.1) * HAND / (0.05 * H * 1e3), 1)]
SHORT = [("hand", 1.0, 20), ("hips", 1.0, 20), ("hand", tiny(1.0), 1), ("hand", tiny(0.1), 1)]


def K(b, path, idx, vals, interp="BEZIER", frames=KF): return ("key", b, path, idx, list(zip(frames, vals)), interp)


def starts(group):
    out = []
    if group == "clean":
        out += [("rest_fk", st("fk", [])), ("rest_ik", st("ik", [])),
                ("rot_fk", st("fk", [("rot", "Ctrl_Spine", (10, 4, 6)), ("rot", "Ctrl_Spine1", (6, 0, -5)), ("rot", "Ctrl_Head", (-10, 15, 0)),
                                     ("rot", "Ctrl_Arm_FK_Right", (0, 0, -30)), ("rot", "Ctrl_ForeArm_FK_Right", (0, 0, -45)), ("rot", "Ctrl_Arm_FK_Left", (20, 0, 35)),
                                     ("rot", "Ctrl_ForeArm_FK_Left", (0, 0, 30)), ("rot", "Ctrl_UpLeg_FK_Left", (25, 0, 0)), ("rot", "Ctrl_Leg_FK_Left", (-40, 0, 0)),
                                     ("rot", "Ctrl_UpLeg_FK_Right", (-10, 0, 5)), ("rot", "Ctrl_Leg_FK_Right", (-15, 0, 0))])),
                ("rot_ik", st("ik", [("loc", "Ctrl_Hips", (0, -0.06, 0)), ("loc", "Ctrl_Foot_IK_Left", (0.0, -0.10, 0.06)), ("rot", "Ctrl_Foot_IK_Left", (0, 0, 10)),
                                     ("loc", "Ctrl_Hand_IK_Right", (0.05, -0.20, -0.25)), ("loc", "Ctrl_Hand_IK_Left", (-0.10, -0.15, -0.30)), ("rot", "Ctrl_Spine1", (8, 0, 0))]))]
    elif group == "fkloc":
        for c in ["Ctrl_Hips_Free", "Ctrl_Spine", "Ctrl_Spine1", "Ctrl_Spine2", "Ctrl_Neck", "Ctrl_Head", "Ctrl_Shoulder_Left", "Ctrl_Shoulder_Right"]:
            for tagv, v in (("x40", (0.04, 0, 0)), ("z30", (0, 0, 0.03)), ("y50", (0, 0.05, 0)), ("mix", (-0.025, -0.03, 0.02))):
                out.append(("fkloc|%s|%s" % (c, tagv), st("fk", [("loc", c, v)])))
        for c in ["Ctrl_Spine1", "Ctrl_Shoulder_Right", "Ctrl_Hips_Free"]:
            out.append(("fkloc_ik|%s|mix" % c, st("ik", [("loc", c, (-0.025, -0.03, 0.02))])))
    elif group == "body":
        for mode in ("fk", "ik"):
            for tagv, r in (("X30", (30, 0, 0)), ("Y30", (0, 30, 0)), ("Z30", (0, 0, 30)), ("Z90", (0, 0, 90)), ("X90", (90, 0, 0)), ("tilt", (15, 40, 10))):
                if mode == "ik" and tagv in ("X90",): continue
                out.append(("body_%s|%s" % (mode, tagv), st(mode, [("rot", BODY, r)])))
            out.append(("body_%s|tilt+move" % mode, st(mode, [("rot", BODY, (-12, 35, 8)), ("loc", BODY, (0.02, -0.05, -0.03))])))
    elif group == "hips2":
        for mode in ("fk", "ik"):
            out.append(("hips2_%s|bodyY25+freeX15" % mode, st(mode, [("rot", BODY, (0, 25, 0)), ("rot", HFREE, (15, 0, 0))])))
            out.append(("hips2_%s|bodyX-20+freeZ30Y10" % mode, st(mode, [("rot", BODY, (-20, 0, 0)), ("rot", HFREE, (0, 10, 30))])))
            out.append(("hips2_%s|body tilt+free tilt+free loc" % mode, st(mode, [("rot", BODY, (10, 30, 5)), ("rot", HFREE, (-10, -15, 12)), ("loc", HFREE, (0.0, 0.02, 0.03))])))
    elif group == "roll":
        for tagv, ops in (("toe roll z+50", [("loc", "Ctrl_FootRoll_Cursor_Left", (0, 0, 0.05))]), ("toe roll z+25", [("loc", "Ctrl_FootRoll_Cursor_Left", (0, 0, 0.025))]),
                          ("pivot x+20", [("rot", "Ctrl_Foot_01_Left", (20, 0, 0))]), ("roll z+30 & pivot x+10", [("loc", "Ctrl_FootRoll_Cursor_Left", (0, 0, 0.03)), ("rot", "Ctrl_Foot_01_Left", (10, 0, 0))]),
                          ("both feet toe roll z+40", [("loc", "Ctrl_FootRoll_Cursor_Left", (0, 0, 0.04)), ("loc", "Ctrl_FootRoll_Cursor_Right", (0, 0, 0.04))]),
                          ("heel roll z-50 (gap)", [("loc", "Ctrl_FootRoll_Cursor_Left", (0, 0, -0.05))]), ("side roll x+50 (gap)", [("loc", "Ctrl_FootRoll_Cursor_Left", (0.05, 0, 0))]),
                          ("pivot x-20 (gap)", [("rot", "Ctrl_Foot_01_Left", (-20, 0, 0))]),
                          ("toe roll z+50, hips down 40", [("loc", "Ctrl_FootRoll_Cursor_Left", (0, 0, 0.05)), ("loc", BODY, (0, -0.04, 0))])):
            out.append(("roll|" + tagv, st("ik", ops)))
    elif group == "mixed":
        aFK_lIK = {"arm_L": "fk", "arm_R": "fk", "leg_L": "ik", "leg_R": "ik"}; aIK_lFK = {"arm_L": "ik", "arm_R": "ik", "leg_L": "fk", "leg_R": "fk"}
        one = {"arm_L": "ik", "arm_R": "fk", "leg_L": "fk", "leg_R": "ik"}
        arms_fk = [("rot", "Ctrl_Arm_FK_Right", (0, 10, -35)), ("rot", "Ctrl_ForeArm_FK_Right", (0, 0, -50)), ("rot", "Ctrl_Arm_FK_Left", (0, 0, 40)), ("rot", "Ctrl_ForeArm_FK_Left", (0, 0, 30))]
        legs_ik = [("loc", BODY, (0, -0.05, 0)), ("loc", "Ctrl_Foot_IK_Left", (0, -0.08, 0.05)), ("rot", "Ctrl_Foot_IK_Right", (0, 0, -15))]
        arms_ik = [("loc", "Ctrl_Hand_IK_Right", (0.05, -0.2, -0.25)), ("loc", "Ctrl_Hand_IK_Left", (-0.1, -0.15, -0.3))]
        legs_fk = [("rot", "Ctrl_UpLeg_FK_Left", (20, 0, 0)), ("rot", "Ctrl_Leg_FK_Left", (-35, 0, 0)), ("rot", "Ctrl_UpLeg_FK_Right", (-8, 0, 4))]
        out += [("mixed|armsFK legsIK", st(aFK_lIK, arms_fk + legs_ik)), ("mixed|armsIK legsFK", st(aIK_lFK, arms_ik + legs_fk)),
                ("mixed|armL IK armR FK legL FK legR IK", st(one, arms_fk[:2] + arms_ik[1:] + legs_fk[:2] + [("rot", "Ctrl_Foot_IK_Right", (0, 0, -15))]))]
    elif group == "combo":
        ops = [("loc", "Ctrl_Spine1", (0.0, 0.0, 0.03)), ("rot", "Ctrl_Head", (20, 0, 35)), ("rot", BODY, (10, 35, 0)), ("loc", BODY, (0, -0.04, -0.02)),
               ("loc", "Ctrl_Foot_IK_Left", (0.03, -0.06, 0.03)), ("loc", "Ctrl_Hand_IK_Right", (0.0, -0.2, -0.25)),
               ("loc", "Ctrl_Shoulder_Left", (0, 0.02, 0.02)),
               K("Ctrl_Arm_FK_Left", "rotation_euler", -1, [(0, 0, 0), (10, 0, 40), (20, 0, 70), (10, 0, 40), (0, 0, 0)]),
               K("Ctrl_ForeArm_FK_Left", "rotation_euler", -1, [(0, 0, 10), (0, 0, 40), (0, 0, 80), (0, 0, 40), (0, 0, 10)])]
        mode = {"arm_L": "fk", "arm_R": "ik", "leg_L": "ik", "leg_R": "ik"}
        out.append(("combo|loc+rot+body+keyed FK arm, legs IK", st(mode, ops)))
        ops2 = ops + [K(BODY, "rotation_euler", -1, [(10, 0, 0), (10, 20, 0), (10, 35, 0), (10, 50, 0), (10, 60, 0)])]
        out.append(("combo|same + body turn keyed", st(mode, ops2)))
        out.append(("combo|all FK, loc+rot+body+keyed", st("fk", [o for o in ops if "_IK_" not in o[1]] +
                                                           [("rot", "Ctrl_UpLeg_FK_Right", (10, 0, 0)), ("rot", "Ctrl_Leg_FK_Right", (-20, 0, 0))])))
    elif group == "keyed":
        out += [("keyed|head Z 0-100-200-100-0 (Euler past 180)", st("fk", [K("Ctrl_Head", "rotation_euler", -1, [(0, 0, 0), (0, 0, 100), (0, 0, 200), (0, 0, 100), (0, 0, 0)])])),
                ("keyed|body Z 0-400 FK", st("fk", [K(BODY, "rotation_euler", -1, [(0, 0, 0), (0, 0, 100), (0, 0, 200), (0, 0, 300), (0, 0, 400)])])),
                ("keyed|body Z 0-400 IK", st("ik", [K(BODY, "rotation_euler", -1, [(0, 0, 0), (0, 0, 100), (0, 0, 200), (0, 0, 300), (0, 0, 400)])])),
                ("keyed|body turn+tilt 0-60 FK", st("fk", [K(BODY, "rotation_euler", -1, [(0, 0, 0), (10, 30, 0), (20, 60, 0), (10, 30, 0), (0, 0, 0)])])),
                ("keyed|body turn+tilt 0-60 IK", st("ik", [K(BODY, "rotation_euler", -1, [(0, 0, 0), (10, 30, 0), (20, 60, 0), (10, 30, 0), (0, 0, 0)])])),
                ("keyed|hips free Y 0-400 FK", st("fk", [K(HFREE, "rotation_euler", -1, [(0, 0, 0), (0, 100, 0), (0, 200, 0), (0, 300, 0), (0, 400, 0)])])),
                ("keyed|dragged arm X 0-200 FK", st("fk", [K("Ctrl_Arm_FK_Right", "rotation_euler", -1, [(0, 0, 0), (50, 0, 0), (100, 0, 0), (150, 0, 0), (200, 0, 0)])])),
                ("keyed|pinned leg thigh 0-40 FK", st("fk", [K("Ctrl_UpLeg_FK_Left", "rotation_euler", -1, [(0, 0, 0), (20, 0, 0), (40, 0, 0), (20, 0, 0), (0, 0, 0)]),
                                                             K("Ctrl_Leg_FK_Left", "rotation_euler", -1, [(0, 0, 0), (-20, 0, 0), (-40, 0, 0), (-20, 0, 0), (0, 0, 0)])])),
                ("keyed|spine loc 0-40 mm + rot", st("fk", [K("Ctrl_Spine", "location", -1, [(0, 0, 0), (0, 0, 0.02), (0, 0, 0.04), (0, 0, 0.02), (0, 0, 0)]),
                                                           K("Ctrl_Spine", "rotation_euler", -1, [(0, 0, 0), (10, 0, 0), (20, 0, 0), (10, 0, 0), (0, 0, 0)])])),
                ("keyed|IK foot step + body down IK", st("ik", [K("Ctrl_Foot_IK_Left", "location", -1, [(0, 0, 0), (0, -0.1, 0.08), (0, -0.2, 0.0), (0, -0.2, 0), (0, -0.2, 0)]),
                                                               K(BODY, "location", -1, [(0, 0, 0), (0, -0.03, 0), (0, -0.06, -0.1), (0, -0.04, -0.1), (0, -0.03, -0.1)])])),
                ("keyed|head Z 0-480 LINEAR", st("fk", [K("Ctrl_Head", "rotation_euler", -1, [(0, 0, 0), (0, 0, 120), (0, 0, 240), (0, 0, 360), (0, 0, 480)], "LINEAR")])),
                ("keyed|body Z 0-400 CONSTANT", st("fk", [K(BODY, "rotation_euler", -1, [(0, 0, 0), (0, 0, 100), (0, 0, 200), (0, 0, 300), (0, 0, 400)], "CONSTANT")]))]
    elif group == "partial":
        out += [("partial|head rot Z only 0-250", st("fk", [K("Ctrl_Head", "rotation_euler", 2, [0, 60, 250, 120, 0])])),
                ("partial|body rot Z only 0-300", st("fk", [K(BODY, "rotation_euler", 2, [0, 100, 200, 250, 300])])),
                ("partial|body rot Z only 0-300 IK", st("ik", [K(BODY, "rotation_euler", 2, [0, 100, 200, 250, 300])])),
                ("partial|spine1 loc Y only + body loc Z only", st("fk", [K("Ctrl_Spine1", "location", 1, [0, 0.02, 0.04, 0.02, 0]), K(BODY, "location", 2, [0, -0.02, -0.05, -0.02, 0])])),
                ("partial|arm X only past 180", st("fk", [K("Ctrl_Arm_FK_Right", "rotation_euler", 0, [0, 60, 190, 220, 250])])),
                ("partial|IK hand loc X only", st("ik", [K("Ctrl_Hand_IK_Right", "location", 0, [0, 0.05, 0.1, 0.05, 0])]))]
    elif group == "rotmodes":
        # the rig has Euler controls only: switched in memory to quaternion / axis-angle, keyed 0-100-200-300-400 deg (a turn past 180) about a tilted axis
        ax = np.array([0.2, 1.0, 0.3]); ax = ax / np.linalg.norm(ax); deg = [0, 100, 200, 300, 400]
        q = [tuple(Quaternion(Vector(ax), math.radians(d))) for d in deg]; aa = [(math.radians(d), *ax) for d in deg]
        for c, md in ((BODY, "ik"), (BODY, "fk"), (HFREE, "fk"), ("Ctrl_Arm_FK_Right", "fk"), ("Ctrl_Head", "fk")):
            out.append(("rotmodes|quat %s %s" % (c, md), st(md, [("rmode", c, "QUATERNION"), K(c, "rotation_quaternion", -1, q)])))
            out.append(("rotmodes|axis %s %s" % (c, md), st(md, [("rmode", c, "AXIS_ANGLE"), K(c, "rotation_axis_angle", -1, aa)])))
    elif group == "flip":
        ik_pose = [("loc", "Ctrl_Foot_IK_Left", (0, -0.10, 0.08)), ("loc", "Ctrl_Hand_IK_Right", (0.05, -0.2, -0.25)), ("loc", BODY, (0, -0.05, 0))]
        fk_pose = [("rot", "Ctrl_Arm_FK_Right", (0, 10, -35)), ("rot", "Ctrl_ForeArm_FK_Right", (0, 0, -50)), ("rot", "Ctrl_UpLeg_FK_Left", (20, 0, 0)), ("rot", "Ctrl_Leg_FK_Left", (-35, 0, 0))]
        out += [("flip|IK pose dragged in FK", st("ik", ik_pose), "fk"), ("flip|FK pose dragged in IK", st("fk", fk_pose), "ik"),
                ("flip|IK pose dragged in keep (ref)", st("ik", ik_pose), "keep"), ("flip|FK pose dragged in keep (ref)", st("fk", fk_pose), "keep")]
    return out


def drags_for(group):
    if group in ("keyed", "partial", "rotmodes"): return SHORT
    if group == "flip": return [("hand", 1.0, 20), ("hips", 1.0, 20), ("hand", tiny(1.0), 1)]
    return STD


hair = [("hand", 0.003 / HAND, 1), ("hand", 0.001 / HAND, 1)]
for group in A:
    rows = []; arrays = {}; t0 = time.time()
    keyed = group in ("keyed", "partial", "rotmodes") or group == "combo"
    for s in starts(group):
        name, fn = s[0], s[1]; mode = s[2] if len(s) > 2 else "keep"
        dl = drags_for(group) + (hair if group in ("clean", "body", "fkloc") and name.endswith(("rest_fk", "Z30", "|mix")) else [])
        for role, scale, n in dl:
            for df in ((11, 13) if keyed else (None,)):
                cname = "%s|%s|%.4gmm|n%d|%s|f%s" % (name, role, np.linalg.norm(role_disp(role, scale)) * 1e3 / R.K, n, mode, df)
                try:
                    row, arr = run_case(cname, fn, role, scale=scale, n=n, mode=mode, frames=F if keyed else None, df=df)
                except Exception as e:
                    import traceback; traceback.print_exc(); row = dict(case=cname, error=repr(e)); arr = {}
                rows.append(row)
                for k, v in arr.items(): arrays["%d|%s" % (len(rows) - 1, k)] = v
                af = row.get("at_frame", {}); fr = row.get("frames", {})
                log("ROW %-90s miss %7.2f pinned %6.2f mesh %7.2f fkloc %6.2f body %6.2f hfree %6.2f | keys +%s | other-frames mesh %s spin %s legs %s unwr %s" % (
                    cname, row.get("miss_mm", -1), row.get("pinned_mm", -1), af.get("mesh_mm", -1), af.get("fk_loc_change_mm", -1), af.get("body_turn_deg", -1), af.get("hfree_turn_deg", -1),
                    row.get("keys", {}).get("keys_added"), "%.2f" % fr["mesh_other_max"] if fr else "-", "%.1f" % fr["spin_excess_deg"] if fr else "-",
                    "%.2f" % fr["legs_other_max"] if fr else "-", "%.2g" % fr["unwritten_chan_max_all"] if fr else "%.2g" % af.get("unwritten_chan_max", -1)))
    save_rows(group, rows, arrays)
    log("GROUP %s done: %d rows, %.0f s" % (group, len(rows), time.time() - t0))
