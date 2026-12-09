"""Why the knee and foot starts fail: the puppet's read pose against the rig at press (positions), the clamp per joint, the ankle angle."""
import sys; sys.path.insert(0, "<work>/engines/mixamo/review/scripts")
from rv import *

CASES = [("fk knee X+30 (back-bent 24.5)", 1.0, [("Ctrl_Leg_FK_Left", "X", 30.0)]), ("fk knee Z+30 (off hinge)", 1.0, [("Ctrl_Leg_FK_Left", "Z", 30.0)]),
         ("fk knee natural X-30", 1.0, [("Ctrl_Leg_FK_Left", "X", -30.0)]), ("fk knee natural X-40 + twist Y40", 1.0, [("Ctrl_Leg_FK_Left", "X", -40.0), ("Ctrl_Leg_FK_Left", "Y", 40.0)]),
         ("fk foot X+30", 1.0, [("Ctrl_Foot_FK_Left", "X", 30.0)]), ("fk foot X-30", 1.0, [("Ctrl_Foot_FK_Left", "X", -30.0)]), ("ik foot X+30", 0.0, [("Ctrl_Foot_IK_Left", "X", 30.0)])]
rows = []
for name, sw, ops in CASES:
    zero(sw)
    for c, a, d in ops: rot(c, a, d)
    P, D = R.joint_world(); pc = R.read_pose(clamp=True)[0]; pu = R.read_pose(clamp=False)[0]
    err_c = np.linalg.norm(pc.P - P, axis=1) * 1e3; err_u = np.linalg.norm(pu.P - P, axis=1) * 1e3
    cl = np.degrees(np.linalg.norm(pu.rv - pc.rv, axis=1))
    fj = S.idx["foot_L"]; toe = S.idx["toe_end_L"]
    # ankle pitch: angle of the foot (ankle to toe tip) above the horizontal, and the shin direction
    v = P[toe] - P[fj]; pitch = math.degrees(math.atan2(v @ UP, v @ FWD))
    hp = drag("hips")
    rows.append(dict(case=name, read_error_clamped_mm=float(err_c.max()), at=S.names[int(err_c.argmax())], read_error_unclamped_mm=float(err_u.max()),
                     clamp={S.names[i]: round(float(cl[i]), 1) for i in range(S.N) if cl[i] > 0.5}, foot_pitch_deg=round(pitch, 1), foot_rv_deg=[round(math.degrees(x), 1) for x in pu.rv[fj]], hips=hp))
    log("DIAG %-34s puppet read vs rig at press: clamped %6.1f mm (%s), unclamped %5.2f mm | clamp %s | foot pitch %5.1f deg, foot rv %s | hips drag: pins %6.2f skel miss %5.2f" % (
        name, err_c.max(), S.names[int(err_c.argmax())], err_u.max(), rows[-1]["clamp"], pitch, rows[-1]["foot_rv_deg"], hp["pin_max_mm"], hp["skel_miss_mm"]))
dump("diag2.json", dict(rows=rows))
