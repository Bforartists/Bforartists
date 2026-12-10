"""(v4.1 engine run; adapted from the earlier review probe of the same name) """
"""(1) Remembered pose after edits in IK mode (the kit's memory test runs in FK, where the foot helpers do nothing).
(2) Write mode that flips the limb switches ('ik' from FK starts, 'fk' from IK starts), zero-length drag as the operator does it (press, then flip)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mxlib import *

# ---------------------------------------------------------------- (1)
def memory_case(sw, label, edit):
    zero(sw); snap0 = rt.snap_all(R)
    pose = R.read_pose()[0]; j = R.role("hand")
    sess = pp.DragSession(R, SLV, "keep").press(pose.copy(), j); t0 = pose.P[j].copy()
    for k in np.linspace(0, 1, 21)[1:]: sess.move(t0 + FWD * 0.06 * H * k); sess.write_step()
    sess.release(); mem = (sess.pose.copy(), sess.key_end)
    D_before_edit = rt.def_points(R)
    edit(); R.vl.update(); R.rebind()
    D0 = rt.def_points(R); M0 = rt.mesh_points(R); ctr = [it[0] for it in R.plan("keep")]; key = R.state_key(ctr)
    used = bool(mem[1].shape == key.shape and np.abs(mem[1] - key).max() < 1e-9)
    edit_moved = rt.maxd(D_before_edit, D0)
    p = mem[0].copy() if used else R.read_pose()[0]
    z = pp.DragSession(R, SLV, "keep").press(p.copy(), R.role("hips")); z.move(p.P[R.role("hips")].copy()); z.write_step(); z.release()
    out = dict(mode="FK" if sw == 1.0 else ("IK" if sw == 0.0 else str(sw)), edit=label, edit_moved_rig_mm=edit_moved, remembered_pose_used=used, touch_rig_mm=rt.maxd(D0, rt.def_points(R)), touch_mesh_mm=rt.maxd(M0, rt.mesh_points(R)))
    rt.restore_all(R, snap0)
    log("MEMORY %-3s %-52s the edit moved the rig %7.2f mm | remembered pose used: %-5s | zero-length drag then moves the rig %7.2f mm (mesh %7.2f)" % (out["mode"], label, edit_moved, used, out["touch_rig_mm"], out["touch_mesh_mm"]))
    return out


EDITS = [("no edit", lambda: None),
         ("Ctrl_Foot_01_Left turned X 20", lambda: rot("Ctrl_Foot_01_Left", "X", 20.0)),
         ("Ctrl_FootRoll_Cursor_Left moved forward 50 mm", lambda: mov("Ctrl_FootRoll_Cursor_Left", FWD * 0.05)),
         ("Ctrl_FootRoll_Cursor_Left moved sideways 50 mm", lambda: mov("Ctrl_FootRoll_Cursor_Left", LAT * 0.05)),
         ("Ctrl_Master moved 0.2 m", lambda: mov("Ctrl_Master", FWD * 0.2)),
         ("leg switches set to 0.5", lambda: set_sw(dict(leg_L=0.5, leg_R=0.5))),
         ("Ctrl_Hand_IK_Left moved 0.1 m (written control, other arm)", lambda: mov("Ctrl_Hand_IK_Left", UP * 0.1)),
         ("Ctrl_Arm_FK_Left turned Z 30 (FK control of an IK arm)", lambda: rot("Ctrl_Arm_FK_Left", "Z", 30.0))]
mem_rows = [memory_case(sw, l, e) for sw in (0.0, 1.0) for l, e in EDITS]

# ---------------------------------------------------------------- (2)
zero(1.0)
EL = -1.0      # natural bend sign of Ctrl_ForeArm_FK_Right about Z (found in starts.py)
FLIP = [("FK rest -> write ik", 1.0, [], "ik"),
        ("FK elbow natural 40 -> ik", 1.0, [("rot", "Ctrl_ForeArm_FK_Right", "Z", EL * 40.0)], "ik"),
        ("FK elbow natural 40 + forearm twist Y 60 -> ik", 1.0, [("rot", "Ctrl_ForeArm_FK_Right", "Z", EL * 40.0), ("rot", "Ctrl_ForeArm_FK_Right", "Y", 60.0)], "ik"),
        ("FK elbow back-bent 25 -> ik", 1.0, [("rot", "Ctrl_ForeArm_FK_Right", "Z", -EL * 25.0)], "ik"),
        ("FK knee natural 40 -> ik", 1.0, [("rot", "Ctrl_Leg_FK_Left", "X", -40.0)], "ik"),
        ("FK knee back-bent 20 -> ik", 1.0, [("rot", "Ctrl_Leg_FK_Left", "X", 20.0)], "ik"),
        ("FK wrist turned X 30 -> ik", 1.0, [("rot", "Ctrl_Hand_FK_Right", "X", 30.0)], "ik"),
        ("IK rest -> write fk", 0.0, [], "fk"),
        ("IK hand moved, elbow bent -> fk", 0.0, [("mov", "Ctrl_Hand_IK_Right", LAT * 0.15 + FWD * 0.05)], "fk"),
        ("IK arm pole in front (elbow forward) -> fk", 0.0, [("mov", "Ctrl_Hand_IK_Right", LAT * 0.15 + FWD * 0.05), ("mov", "Ctrl_ArmPole_IK_Right", FWD * 0.6)], "fk"),
        ("IK foot roll used -> fk", 0.0, [("mov", "Ctrl_FootRoll_Cursor_Left", FWD * 0.05)], "fk"),
        ("IK foot target pulled down 148 mm (gap) -> fk", 0.0, [("mov", "Ctrl_Foot_IK_Left", -UP * 0.08 * H)], "fk")]
flip_rows = []
for label, sw, ops, wm in FLIP:
    zero(sw)
    for o in ops: (rot(o[1], o[2], o[3]) if o[0] == "rot" else mov(o[1], o[2]))
    snap = rt.snap_all(R); P0, D0j = R.joint_world(); Dd0 = rt.def_points(R); M0 = rt.mesh_points(R)
    pose = R.read_pose()[0]; g = R.role("hand")
    sess = pp.DragSession(R, SLV, wm).press(pose.copy(), g); fl = R.set_mode(wm); R.update()
    sess.move(pose.P[g].copy()); sess.write_step(); sess.release()
    P1, D1j = R.joint_world()
    ang = {S.names[i]: round(float(pp.rot_angle_deg(D0j[i], D1j[i])), 1) for i in range(S.N) if not S.is_end[i]}
    worst_ang = max(ang.items(), key=lambda kv: kv[1])
    row = dict(case=label, write_mode=wm, switches_flipped=len(fl), rig_mm=rt.maxd(Dd0, rt.def_points(R)), mesh_mm=rt.maxd(M0, rt.mesh_points(R)), worst_joint_turn=worst_ang, clamp=clamp_loss() if False else None)
    flip_rows.append(row); rt.restore_all(R, snap)
    log("FLIP %-48s switches flipped %d | zero-length drag: rig %7.2f mm, mesh %7.2f mm, worst joint turn %s" % (label, len(fl), row["rig_mm"], row["mesh_mm"], worst_ang))
dump("memflip.json", dict(memory=mem_rows, flip=flip_rows))
