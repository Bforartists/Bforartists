"""Hips drag from IK starts where the foot hangs short of its IK target. As frozen, and with a hook that moves the IK foot control at press
by the gap between the rig's real IK target (Foot_IK_target_*) and the ankle, so the target sits on the ankle before the drag (diagnosis only)."""
import sys; sys.path.insert(0, "<work>/engines/mixamo/review/scripts")
from rv import *

d8 = 0.08 * H
ST = [("ik_foot_L_down8", [("mov", "Ctrl_Foot_IK_Left", -UP * d8)]), ("ik_foot_L_down2", [("mov", "Ctrl_Foot_IK_Left", -UP * 0.02 * H)]),
      ("ik_foot_L_fwd8", [("mov", "Ctrl_Foot_IK_Left", FWD * d8)]), ("ik_foot_L_back8", [("mov", "Ctrl_Foot_IK_Left", -FWD * d8)]),
      ("ik_foot_L_lat8", [("mov", "Ctrl_Foot_IK_Left", LAT * d8)]), ("ik_FootRoll_L_lat5", [("mov", "Ctrl_FootRoll_Cursor_Left", LAT * 0.05)]),
      ("ik_Foot01_L_X-20", [("rot", "Ctrl_Foot_01_Left", "X", -20.0)]), ("ik_CtrlHips_Z30", [("rot", "Ctrl_Hips", "Z", 30.0)]),
      ("ik_hips_up3cm (Ctrl_Hips raised 30 mm)", [("mov", "Ctrl_Hips", UP * 0.03)]), ("ik_hips_up1cm", [("mov", "Ctrl_Hips", UP * 0.01)])]
Minv = np.linalg.inv(np.array(ob.matrix_world))


def arm_pt(w): return (Minv @ np.append(w, 1.0))[:3]


def hook(sess):
    for side, Sd in (("L", "Left"), ("R", "Right")):
        c = "Ctrl_Foot_IK_" + Sd
        if c not in R.base["M"]: continue
        g = arm_pt(head_w("mixamorig:%sFoot" % Sd)) - arm_pt(head_w("Foot_IK_target_" + Sd))
        if np.linalg.norm(g) > 1e-4: R.base["M"][c][:3, 3] += g


def hook_abs(sess):
    """the kit's own absolute write for the foot IK control (remove it from the press base), only where the end is off its target"""
    for side, Sd in (("L", "Left"), ("R", "Right")):
        c = "Ctrl_Foot_IK_" + Sd
        if c in R.base["M"] and np.linalg.norm(head_w("mixamorig:%sFoot" % Sd) - head_w("Foot_IK_target_" + Sd)) > 1e-3: del R.base["M"][c]


def zdrag(h):
    snap = rt.snap_all(R); D0 = rt.def_points(R); M0 = rt.mesh_points(R); pose = R.read_pose()[0]; g_ = R.role("hips")
    s_ = pp.DragSession(R, SLV, "keep").press(pose.copy(), g_); h(s_); s_.move(pose.P[g_].copy()); s_.write_step(); s_.release()
    out = (rt.maxd(D0, rt.def_points(R)), rt.maxd(M0, rt.mesh_points(R))); rt.restore_all(R, snap); return out


rows = []
for name, ops in ST:
    zero(0.0)
    for op in ops:
        if op[0] == "rot": rot(op[1], op[2], op[3])
        else: mov(op[1], op[2])
    gap = float(np.linalg.norm(head_w("Foot_IK_target_Left") - head_w("mixamorig:LeftFoot")) * 1e3)
    a = drag("hips"); b = drag("hips", hook=hook)
    t = touch([R.role("hips"), S.idx["foot_L"], S.idx["hand_R"]])
    # the same zero-length drag with the hook: does closing the gap move anything at press?
    snap = rt.snap_all(R); D0 = rt.def_points(R); pose = R.read_pose()[0]; g_ = R.role("hips")
    s_ = pp.DragSession(R, SLV, "keep").press(pose.copy(), g_); hook(s_); s_.move(pose.P[g_].copy()); s_.write_step(); s_.release(); zt = rt.maxd(D0, rt.def_points(R)); rt.restore_all(R, snap)
    c = drag("hips", hook=hook_abs); za = zdrag(hook_abs)
    rows.append(dict(start=name, gap_mm=gap, frozen=a, gap_closed=b, touch_frozen=t["worst"], touch_gap_closed_rig_mm=zt, absolute_target=c, touch_absolute_rig_mesh_mm=za))
    log("GAPABS %-40s absolute target where off: hips drag pins %6.2f orient %s miss %5.2f | zero drag rig %.3f mesh %.3f | translate-only closing: orient %s" % (name, c["pin_max_mm"], {k: round(v, 1) for k, v in c["orient_deg"].items()}, c["miss_mm"], za[0], za[1], {k: round(v, 1) for k, v in b["orient_deg"].items()}))
    log("GAP %-40s gap %6.1f | frozen: pins %6.2f miss %5.2f | gap closed at press: pins %6.2f miss %5.2f | zero drag with gap closed: rig %.3f mm" % (name, gap, a["pin_max_mm"], a["miss_mm"], b["pin_max_mm"], b["miss_mm"], zt))
dump("gapfix.json", dict(rows=rows))
