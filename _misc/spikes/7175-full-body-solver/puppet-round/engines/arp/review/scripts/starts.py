"""My own user-made starts (rig's own controls and properties, each set by hand here), including the starts the tester did not try.
For each start: zero-length drag on every non-tip joint (rig and mesh change), a hand drag (0.06 H forward) and a hips drag (0.05 H down),
feet pinned: pinned feet moved (deform foot and toe bones), the dragged deform joint's miss. Measurements are my own."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
from rv import np, bpy, log, pp, math

A_ = rv.args(); MAPP = A_[1] if len(A_) > 1 and A_[1] != "-" else rv.MAP
C = rv.Ctx(MAPP); R = C.R; ob = C.ob; H = R.height; HR = C.HR; S = R.S
only = A_[0] if A_ and A_[0] != "-" else None
TAGO = A_[2] if len(A_) > 2 else ""
up, fwd, lat = R.up, R.fwd, R.lat


def P(b, k, v): C.prop(b, k, v)
def T(c, a, d): C.rot(c, a, d)
def M(c, v): C.move_world(c, np.array(v) * HR)


def fk_asym():
    T("c_spine_01.x", 0, 12); T("c_spine_02.x", 2, -10); T("c_neck.x", 0, 10); T("c_head.x", 2, 20)
    T("c_shoulder.l", 2, 10); T("c_arm_fk.l", 0, 40); T("c_arm_fk.l", 2, -20); T("c_forearm_fk.l", 2, -45); T("c_hand_fk.l", 0, 25); T("c_hand_fk.l", 1, 20)
    T("c_arm_fk.r", 0, -30); T("c_forearm_fk.r", 2, 60); T("c_hand_fk.r", 2, -20)
    T("c_thigh_fk.l", 0, -35); T("c_leg_fk.l", 2, 40); T("c_foot_fk.l", 0, 15); T("c_thigh_fk.r", 0, 15); T("c_leg_fk.r", 2, -15)


def ik_pose():
    M("c_root_master.x", -0.04 * up + 0.02 * fwd); M("c_foot_ik.l", 0.06 * fwd + 0.03 * up); T("c_foot_ik.l", 0, 15); M("c_foot_ik.r", -0.04 * fwd)
    M("c_hand_ik.l", 0.1 * fwd + 0.15 * up); T("c_hand_ik.l", 1, 25); M("c_hand_ik.r", -0.05 * lat + 0.05 * fwd + 0.1 * up); M("c_leg_pole.l", 0.05 * lat); M("c_arms_pole.r", -0.05 * up)


STARTS = [
    ("rest fk", "fk", lambda: None),
    ("rest ik", "ik", lambda: None),
    ("fk asymmetric (mine)", "fk", fk_asym),
    ("ik pose (mine)", "ik", ik_pose),
    # not tried by the tester
    ("auto_stretch 1, IK feet 0.08 H down, hands pulled out", "ik", lambda: ([P(c, "auto_stretch", 1.0) for c in ("c_foot_ik.l", "c_foot_ik.r", "c_hand_ik.l", "c_hand_ik.r")], M("c_foot_ik.l", -0.08 * up), M("c_foot_ik.r", -0.08 * up), M("c_hand_ik.r", -0.12 * lat))),
    ("auto_stretch 1, IK pose (mine)", "ik", lambda: ([P(c, "auto_stretch", 1.0) for c in ("c_foot_ik.l", "c_foot_ik.r", "c_hand_ik.l", "c_hand_ik.r")], ik_pose())),
    ("IK/FK switch 0.5 all limbs, FK and IK posed differently", "ik", lambda: (ik_pose(), fk_asym(), [P(c, "ik_fk_switch", 0.5) for c in ("c_foot_ik.l", "c_foot_ik.r", "c_hand_ik.l", "c_hand_ik.r")])),
    ("IK/FK switch 0.5 all limbs, rest", "ik", lambda: [P(c, "ik_fk_switch", 0.5) for c in ("c_foot_ik.l", "c_foot_ik.r", "c_hand_ik.l", "c_hand_ik.r")]),
    ("IK/FK switch 0.3 legs, IK pose (mine)", "ik", lambda: (ik_pose(), [P(c, "ik_fk_switch", 0.3) for c in ("c_foot_ik.l", "c_foot_ik.r")])),
    ("c_thigh_b.l turned X 25 (fk)", "fk", lambda: T("c_thigh_b.l", 0, 25)),
    ("c_thigh_b.l turned X 25 (ik)", "ik", lambda: T("c_thigh_b.l", 0, 25)),
    ("c_thigh_b.l turned Y 25 (ik)", "ik", lambda: T("c_thigh_b.l", 1, 25)),
    ("c_root_bend.x turned X 15 (hidden control)", "fk", lambda: T("c_root_bend.x", 0, 15)),
    ("foot roll: c_foot_roll_cursor.l moved", "ik", lambda: M("c_foot_roll_cursor.l", 0.03 * up)),
    ("foot roll: c_foot_roll_cursor.l turned X 20", "ik", lambda: T("c_foot_roll_cursor.l", 0, 20)),
    ("foot bank: c_foot_01.l turned Y 20", "ik", lambda: T("c_foot_01.l", 1, 20)),
    ("c_traj moved 0.1 H fwd and turned Z 30 (fk)", "fk", lambda: (M("c_traj", 0.1 * fwd), T("c_traj", 2, 30))),
    ("c_traj moved 0.1 H fwd and turned Z 30 (ik)", "ik", lambda: (M("c_traj", 0.1 * fwd), T("c_traj", 2, 30))),
    ("c_pos turned Z 90 + ik pose", "ik", lambda: (T("c_pos", 2, 90), ik_pose())),
    ("c_arm_twist_offset.l turned Y 30", "fk", lambda: T("c_arm_twist_offset.l", 1, 30)),
    ("arm_twist 0.5 (c_shoulder.l), thigh_twist 0.5 (c_thigh_b.l)", "fk", lambda: (P("c_shoulder.l", "arm_twist", 0.5), P("c_thigh_b.l", "thigh_twist", 0.5))),
    ("c_thigh_ik.l and c_arm_ik.r turned Y 30 (pole angle)", "ik", lambda: (T("c_thigh_ik.l", 1, 30), T("c_arm_ik.r", 1, 30))),
    ("c_stretch_leg.l moved fwd 0.03 H", "fk", lambda: M("c_stretch_leg.l", 0.03 * fwd)),
    ("c_stretch_leg.l moved fwd 0.03 H (ik)", "ik", lambda: M("c_stretch_leg.l", 0.03 * fwd)),
    ("c_leg_fk.r Z +15 (knee bent backwards 15 deg)", "fk", lambda: T("c_leg_fk.r", 2, 15)),
    ("c_leg_fk.r Z -15 (knee bent 15 deg)", "fk", lambda: T("c_leg_fk.r", 2, -15)),
    ("pole_parent 0 (legs, arms) + body moved + IK pose", "ik", lambda: ([P(c, "pole_parent", 0.0) for c in ("c_leg_pole.l", "c_leg_pole.r", "c_arms_pole.l", "c_arms_pole.r")], ik_pose())),
    ("head_free 0 + neck turned", "fk", lambda: (P("c_head.x", "head_free", 0.0), T("c_neck.x", 0, 20))),
    ("leg_pin 1 + elbow_pin 1, fk pose", "fk", lambda: ([P(c, "leg_pin", 1.0) for c in ("c_stretch_leg.l", "c_stretch_leg.r")], [P(c, "elbow_pin", 1.0) for c in ("c_stretch_arm.l", "c_stretch_arm.r")], fk_asym())),
    ("stretch_length 1.3 on c_hand_fk.r and c_foot_fk.l (fk)", "fk", lambda: (P("c_hand_fk.r", "stretch_length", 1.3), P("c_foot_fk.l", "stretch_length", 1.3), fk_asym())),
    ("stretch_length 1.3 on c_foot_ik.l (ik)", "ik", lambda: (P("c_foot_ik.l", "stretch_length", 1.3), ik_pose())),
    ("fingers_grasp 1 + bend_all", "fk", lambda: (P("c_hand_fk.r", "fingers_grasp", 1.0), P("c_index1_base.r", "bend_all", 1.0))),
    ("c_hand_fk.r scaled 1.3", "fk", lambda: setattr(ob.pose.bones["c_hand_fk.r"], "scale", (1.3, 1.3, 1.3)) or C.update()),
    ("c_root_master.x turned Z 175 (facing back)", "fk", lambda: T("c_root_master.x", 2, 175)),
    ("c_root_master.x turned Z 175 + ik pose", "ik", lambda: (T("c_root_master.x", 2, 175), ik_pose())),
    ("extra: c_stretch_arm.l moved back 0.03 H (elbow)", "fk", lambda: M("c_stretch_arm.l", -0.03 * fwd)),
    ("extra: c_root.x scaled 1.2", "fk", lambda: setattr(ob.pose.bones["c_root.x"], "scale", (1.2, 1.2, 1.2)) or C.update()),
    ("extra: c_foot_fk.l scaled 1.2", "fk", lambda: setattr(ob.pose.bones["c_foot_fk.l"], "scale", (1.2, 1.2, 1.2)) or C.update()),
    ("extra: finger controls turned (c_index1.r, c_thumb1.r X 30)", "fk", lambda: (T("c_index1.r", 0, 30), T("c_thumb1.r", 0, 30))),
    ("extra: c_root.x moved fwd 0.03 H", "fk", lambda: M("c_root.x", 0.03 * fwd)),
    ("extra: c_head.x moved fwd 0.03 H", "fk", lambda: M("c_head.x", 0.03 * fwd)),
    ("extra: c_root_master.x yaw 35 (its Y)", "fk", lambda: T("c_root_master.x", 1, 35)),
    ("extra: c_root_master.x yaw 35 (its Y) (ik)", "ik", lambda: T("c_root_master.x", 1, 35)),
    ("extra: elbow_pin 1 + leg_pin 1 alone", "fk", lambda: ([P(c, "leg_pin", 1.0) for c in ("c_stretch_leg.l", "c_stretch_leg.r")], [P(c, "elbow_pin", 1.0) for c in ("c_stretch_arm.l", "c_stretch_arm.r")])),
    ("extra: IK foot target down 0.08 H (kit start)", "ik", lambda: M("c_foot_ik.l", -0.08 * up)),
    ("extra: IK hand target out 0.08 H (beyond reach)", "ik", lambda: M("c_hand_ik.r", -0.08 * lat)),
]

if only: STARTS = [s for s in STARTS if only in s[0]]
GRABS = [j for j in range(S.N) if not S.is_end[j]]


def foot_pts():
    return {s: C.foot_state(s) for s in "lr"}


rows = []
for name, mode, fn in STARTS:
    props = C.snap_props(); C.reset(mode); bpy.context.scene.frame_set(1); fn(); C.update()
    st = {p.name: (tuple(p.location), tuple(p.rotation_euler), tuple(p.rotation_quaternion), tuple(p.scale)) for p in ob.pose.bones}
    def back():
        for p in ob.pose.bones: p.location, p.rotation_euler, p.rotation_quaternion, p.scale = st[p.name]
        C.update()
    D0 = C.def_pts(); M0 = C.mesh_pts()
    u = R.read_pose(clamp=False)[0]; c_ = R.read_pose(clamp=True)[0]; dd = np.degrees(np.linalg.norm(u.rv - c_.rv, axis=1)); kk = int(dd.argmax())
    modes = {ln: R.limb_mode_found(ln) for ln in R.limbs}
    worst = (0.0, 0.0, None)
    for g in GRABS:
        back(); pose = C.read(); s = pp.DragSession(R, C.SLV, "keep").press(pose.copy(), g); s.move(pose.P[g].copy()); s.write_step(); s.release()
        dm = float(np.linalg.norm(C.mesh_pts() - M0, axis=1).max() * 1e3); dr = float(np.linalg.norm(C.def_pts() - D0, axis=1).max() * 1e3)
        if dm > worst[0]: worst = (dm, dr, S.names[g])
    res = dict(start=name, mode=mode, limb_modes=modes, clamp_deg=float(dd[kk]), clamp_joint=S.names[kk], touch_mesh_mm=worst[0], touch_rig_mm=worst[1], touch_worst_grab=worst[2])
    for role, disp, deform in (("hand", fwd * 0.06 * H, ("hand.r", "head")), ("hips", -up * 0.05 * H, ("root.x", "head"))):
        back(); F0 = foot_pts(); j = R.role(role); x0 = C.bone_world(*deform)
        sess, pose = C.drag(j, disp)
        F1 = foot_pts(); mv = [C.foot_moved(F0[s], F1[s]) for s in "lr"]
        miss = float(np.linalg.norm(C.bone_world(*deform) - (x0 + disp / R.K)) * 1e3)
        res[role] = dict(pinned_feet_mm=max(m[0] for m in mv), pinned_feet_deg=max(m[1] for m in mv), miss_mm=miss, skeleton_miss_mm=float(np.linalg.norm(sess.pose.P[j] - (pose.P[j] + disp)) * 1e3))
    back(); C.restore_props(props)
    rows.append(res)
    log("START %-58s clamp %5.1f %-7s | touch mesh %8.3f rig %8.3f (%s) | hand: feet %7.2f mm %5.1f deg miss %6.2f (skel %5.2f) | hips: feet %7.2f mm %5.1f deg miss %6.2f (skel %5.2f) | modes %s" % (
        name, res["clamp_deg"], res["clamp_joint"], res["touch_mesh_mm"], res["touch_rig_mm"], res["touch_worst_grab"], res["hand"]["pinned_feet_mm"], res["hand"]["pinned_feet_deg"], res["hand"]["miss_mm"], res["hand"]["skeleton_miss_mm"],
        res["hips"]["pinned_feet_mm"], res["hips"]["pinned_feet_deg"], res["hips"]["miss_mm"], res["hips"]["skeleton_miss_mm"], "".join(v[0] for v in modes.values())))
rv.dump("starts%s%s.json" % (TAGO, "_" + only.replace(" ", "_") if only else ""), dict(rows=rows, map=MAPP))
log("DONE")
