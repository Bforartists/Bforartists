"""keep mode over keys made with the rig's own controls: which joints move at other frames and why; Euler flips; the body control's keyed turn;
keyed FK control locations. Hand drag 0.06 of height at frame 11 between keys at 1 and 21, every planned control keyed at 11 as the operator does."""
import sys; sys.path.insert(0, "<work>/engines/mixamo/review/scripts")
from rv import *

FR = (5, 11, 16)
LEGS = [S.idx[j] for j in ("thigh_L", "shin_L", "foot_L", "toe_L", "thigh_R", "shin_R", "foot_R", "toe_R")]
ARM_R = [S.idx[j] for j in ("uarm_R", "farm_R", "hand_R", "hand_end_R")]


def keyall(names, f):
    for c in names: R.key_controls([c], f, switch_props=False)


def do(o):
    if o[0] == "rot": rot(o[1], o[2], o[3])
    elif o[0] == "eul": e = PB[o[1]].rotation_euler; e["XYZ".index(o[2])] = math.radians(o[3]); R.vl.update()     # an Euler channel set directly, as typed in the panel
    else: mov(o[1], o[2])


def build(sw, ops1, ops2):
    zero(sw)
    names = list(dict.fromkeys(list(rt.written_controls(R)) + [o[1] for o in ops1 + ops2]))
    for o in ops1: do(o)
    keyall(names, 1)
    R.reset_pose(None); set_sw(sw)
    for o in ops2: do(o)
    keyall(names, 21); sc.frame_set(11); R.vl.update()
    return names


def sample():
    out = {}
    for f in FR: sc.frame_set(f); R.vl.update(); out[f] = (R.joint_world()[0].copy(), rt.mesh_points(R).copy())
    return out


def euler_at(c, f):
    sc.frame_set(f); R.vl.update(); return [round(math.degrees(a), 1) for a in PB[c].rotation_euler]


def case(label, sw, ops1, ops2, drag_it=True, watch=()):
    names = build(sw, ops1, ops2)
    before = sample(); eul0 = {c: {f: euler_at(c, f) for f in FR} for c in watch}
    sc.frame_set(11); R.vl.update()
    if drag_it:
        pose = R.read_pose()[0]; j = R.role("hand"); disp = FWD * 0.06 * H
        sess = pp.DragSession(R, SLV, "keep").press(pose.copy(), j); t0 = pose.P[j].copy()
        for k in np.linspace(0, 1, 11)[1:]: sess.move(t0 + disp * k); sess.write_step()
        sess.release(); ctr = sess.controls
    else:
        ctr = [it[0] for it in R.plan("keep")]
    R.key_controls(ctr, 11, switch_props='changed', changed_switches=[])
    after = sample(); eul1 = {c: {f: euler_at(c, f) for f in FR} for c in watch}
    row = dict(case=label, controls_keyed=len(ctr))
    for f in FR:
        dP = np.linalg.norm(after[f][0] - before[f][0], axis=1) * 1e3
        others = [i for i in range(S.N) if i not in ARM_R]
        top = [(S.names[i], round(float(dP[i]), 1)) for i in np.argsort(-dP)[:4]]
        row["f%d" % f] = dict(all_joints=float(dP.max()), legs=float(dP[LEGS].max()), outside_right_arm=float(dP[others].max()), mesh=rt.maxd(after[f][1], before[f][1]), top=top)
    row["euler_before"] = eul0; row["euler_after"] = eul1
    log("KEEP %-58s keyed %2d | f5 all %6.1f legs %5.2f not-arm %6.2f | f11 all %6.1f legs %5.2f not-arm %6.2f | f16 all %6.1f legs %5.2f not-arm %6.2f | top f16 %s" % (
        label, len(ctr), row["f5"]["all_joints"], row["f5"]["legs"], row["f5"]["outside_right_arm"], row["f11"]["all_joints"], row["f11"]["legs"], row["f11"]["outside_right_arm"],
        row["f16"]["all_joints"], row["f16"]["legs"], row["f16"]["outside_right_arm"], row["f16"]["top"]))
    for c in watch: log("      Euler %s before %s after %s" % (c, eul0[c], eul1[c]))
    return row


A1 = [("rot", "Ctrl_Spine1", "X", 10.0), ("rot", "Ctrl_Arm_FK_Right", "Z", -30.0), ("rot", "Ctrl_ForeArm_FK_Right", "Z", -20.0), ("rot", "Ctrl_UpLeg_FK_Left", "X", 15.0), ("rot", "Ctrl_Leg_FK_Left", "X", -20.0), ("rot", "Ctrl_Head", "Z", 15.0)]
A2 = [("rot", "Ctrl_Spine1", "X", -10.0), ("rot", "Ctrl_Arm_FK_Right", "Z", -50.0), ("rot", "Ctrl_ForeArm_FK_Right", "Z", -40.0), ("rot", "Ctrl_UpLeg_FK_Right", "X", 20.0), ("rot", "Ctrl_Leg_FK_Right", "X", -30.0), ("rot", "Ctrl_Head", "Z", -15.0)]
rows = []
rows.append(case("FK keys, hand drag", 1.0, A1, A2))
rows.append(case("FK keys, keys at 11, no drag", 1.0, A1, A2, drag_it=False))
rows.append(case("FK keys + Ctrl_Hips turned Z 0 -> 60 (body turn), hand drag", 1.0, A1, A2 + [("rot", "Ctrl_Hips", "Z", 60.0)], watch=("Ctrl_Hips", "Ctrl_Hips_Free", "Ctrl_Spine")))
rows.append(case("FK keys + Ctrl_Hips turned Z 0 -> 60, keys at 11, no drag", 1.0, A1, A2 + [("rot", "Ctrl_Hips", "Z", 60.0)], drag_it=False, watch=("Ctrl_Hips",)))
rows.append(case("IK keys + Ctrl_Hips turned Z 0 -> 60, hand drag", 0.0, [("mov", "Ctrl_Hand_IK_Right", FWD * 0.1)], [("mov", "Ctrl_Hand_IK_Right", UP * 0.1), ("rot", "Ctrl_Hips", "Z", 60.0)], watch=("Ctrl_Hips",)))
rows.append(case("FK keys + hand FK twisted Y 120 (palm over) both keys, hand drag", 1.0, A1 + [("rot", "Ctrl_Hand_FK_Right", "Y", 120.0)], A2 + [("rot", "Ctrl_Hand_FK_Right", "Y", 120.0)], watch=("Ctrl_Hand_FK_Right",)))
rows.append(case("FK keys + hand FK twisted Y 120 both keys, keys at 11, no drag", 1.0, A1 + [("rot", "Ctrl_Hand_FK_Right", "Y", 120.0)], A2 + [("rot", "Ctrl_Hand_FK_Right", "Y", 120.0)], drag_it=False, watch=("Ctrl_Hand_FK_Right",)))
rows.append(case("FK keys + forearm FK twisted Y 100 both keys, hand drag", 1.0, A1 + [("rot", "Ctrl_ForeArm_FK_Right", "Y", 100.0)], A2 + [("rot", "Ctrl_ForeArm_FK_Right", "Y", 100.0)], watch=("Ctrl_ForeArm_FK_Right",)))
rows.append(case("FK keys + Ctrl_Head Z keyed 170 -> 200, hand drag", 1.0, A1 + [("eul", "Ctrl_Head", "Z", 170.0)], A2 + [("eul", "Ctrl_Head", "Z", 200.0)], watch=("Ctrl_Head",)))
rows.append(case("FK keys + Ctrl_Hips_Free Z keyed 0 -> 400 (a turn), hand drag", 1.0, A1, A2 + [("eul", "Ctrl_Hips_Free", "Z", 400.0)], watch=("Ctrl_Hips_Free",)))
rows.append(case("FK keys + Ctrl_Hips Z keyed 0 -> 400 (a turn), hand drag", 1.0, A1, A2 + [("eul", "Ctrl_Hips", "Z", 400.0)], watch=("Ctrl_Hips", "Ctrl_Hips_Free")))
rows.append(case("FK keys + Ctrl_Hips Z keyed 0 -> 400, keys at 11, no drag", 1.0, A1, A2 + [("eul", "Ctrl_Hips", "Z", 400.0)], drag_it=False, watch=("Ctrl_Hips",)))
rows.append(case("FK keys + Ctrl_Hips_Free moved fwd 50 mm both keys, hand drag", 1.0, A1 + [("mov", "Ctrl_Hips_Free", FWD * 0.05)], A2 + [("mov", "Ctrl_Hips_Free", FWD * 0.05)]))
rows.append(case("FK keys + shoulder shrug (Ctrl_Shoulder_Right up 40 mm) both keys, hand drag", 1.0, A1 + [("mov", "Ctrl_Shoulder_Right", UP * 0.04)], A2 + [("mov", "Ctrl_Shoulder_Right", UP * 0.04)]))
dump("keep_euler_%s.json" % os.environ.get("RV_CODE", "frozen"), dict(rows=rows))
