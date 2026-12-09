"""Real yaw (turning around about world up). c_root_master.x yaw axis is its local Y; c_traj, c_pos and c_foot_ik yaw about local Z.
(a) the body control's own rotation after a touch; (b) Euler keys near 180 deg; (c) hips drag from posed starts after a yaw, tester map and the map without the ankle rule."""
import sys, os, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
from rv import np, bpy, log, pp
import rigtools as rt

C = rv.Ctx(); R = C.R; ob = C.ob; H = R.height; HR = C.HR; sc = bpy.context.scene
up, fwd, lat = R.up, R.fwd, R.lat
out = dict(bodyrot=[], euler=[], yaw=[])


def T(c, a, d): C.rot(c, a, d)
def M(c, v): C.move_world(c, np.array(v) * HR)


def ik_pose():
    M("c_root_master.x", -0.04 * up + 0.02 * fwd); M("c_foot_ik.l", 0.06 * fwd + 0.03 * up); T("c_foot_ik.l", 0, 15); M("c_foot_ik.r", -0.04 * fwd)
    M("c_hand_ik.l", 0.1 * fwd + 0.15 * up); T("c_hand_ik.l", 1, 25); M("c_hand_ik.r", 0.05 * lat + 0.05 * fwd + 0.1 * up); M("c_leg_pole.l", 0.05 * lat); M("c_arms_pole.r", -0.05 * up)


def fk_asym():
    T("c_spine_01.x", 0, 12); T("c_spine_02.x", 2, -10); T("c_neck.x", 0, 10); T("c_head.x", 2, 20)
    T("c_shoulder.l", 2, 10); T("c_arm_fk.l", 0, 40); T("c_arm_fk.l", 2, -20); T("c_forearm_fk.l", 2, -45); T("c_hand_fk.l", 0, 25); T("c_hand_fk.l", 1, 20)
    T("c_arm_fk.r", 0, -30); T("c_forearm_fk.r", 2, 60); T("c_hand_fk.r", 2, -20)
    T("c_thigh_fk.l", 0, -35); T("c_leg_fk.l", 2, 40); T("c_foot_fk.l", 0, 15); T("c_thigh_fk.r", 0, 15); T("c_leg_fk.r", 2, -15)


# (a)
for mode, deg in (("fk", 35.0), ("ik", 35.0), ("fk", 175.0)):
    C.reset(mode); T("c_root_master.x", 1, deg)
    ctr = rt.written_controls(R); B0 = {c: rt.matrix_basis(R, c) for c in ctr}; M0 = C.mesh_pts()
    pose = C.read(); s = pp.DragSession(R, C.SLV, "keep").press(pose.copy(), R.role("hand")); s.move(pose.P[R.role("hand")].copy()); s.write_step(); s.release()
    ch = {c: rt.basis_change(B0[c], rt.matrix_basis(R, c)) for c in ctr}; moved = {c: (round(v[0], 2), round(v[1], 2)) for c, v in ch.items() if v[0] > 0.01 or v[1] > 0.01}
    mesh = float(np.linalg.norm(C.mesh_pts() - M0, axis=1).max() * 1e3)
    out["bodyrot"].append(dict(mode=mode, yaw_deg=deg, mesh_mm=mesh, controls_changed=moved))
    log("BODYROT yaw %s %g: mesh %.4f mm, controls changed (mm, deg) %s" % (mode, deg, mesh, moved))


# (b)
def steps(frames):
    prevR = None; prevM = None; wr = 0.0; wm = 0.0; at = None
    for f in frames:
        sc.frame_set(f); C.vl.update(); Rs = [C.bone_rot(n) for n in C.defs]; Mx = C.mesh_pts()
        if prevR is not None:
            a = max(math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(x.T @ y) - 1) / 2)))) for x, y in zip(prevR, Rs)); m = float(np.linalg.norm(Mx - prevM, axis=1).max() * 1e3)
            if a > wr: wr, at = a, f
            wm = max(wm, m)
        prevR, prevM = Rs, Mx
    return wr, wm, at


CASES = [("turning around: c_root_master.x yaw 150 -> 230 deg, FK", "fk", [("c_root_master.x", 1, 150.0, 230.0)]),
         ("turning around: c_root_master.x yaw and both c_foot_ik yaw 150 -> 230, IK", "ik", [("c_root_master.x", 1, 150.0, 230.0), ("c_foot_ik.l", 2, 150.0, 230.0), ("c_foot_ik.r", 2, 150.0, 230.0)]),
         ("small turn: c_root_master.x yaw 10 -> 60, FK", "fk", [("c_root_master.x", 1, 10.0, 60.0)]),
         ("head turn: c_head.x yaw (its Y) 60 -> 100, FK", "fk", [("c_head.x", 1, 60.0, 100.0)])]
for label, mode, chans in CASES:
    for kind in ("keys only", "zero-length drag, keyed", "hand drag 0.06 H, keyed"):
        props = C.snap_props(); R.clear_animation(); C.reset(mode); sc.frame_set(1)
        names = list(dict.fromkeys([it[0] for it in R.plan("keep")] + [c for c, *_ in chans]))
        for f, k in ((1, 0), (21, 1)):
            C.reset(mode)
            for c, ax, a0, a1 in chans:
                e = list(ob.pose.bones[c].rotation_euler); e[ax] = math.radians((a0, a1)[k]); ob.pose.bones[c].rotation_euler = e
            C.update(); R.key_controls(names, f, switch_props=False)
        sc.frame_set(11); C.vl.update(); M11 = C.mesh_pts()
        b_r, b_m, _ = steps(range(1, 22)); sc.frame_set(11); C.vl.update()
        if kind == "keys only": R.key_controls(names, 11, switch_props=False)
        else:
            d = R.fwd * 0.06 * H if kind.startswith("hand") else R.fwd * 0.0
            sess, pose = C.drag(R.role("hand"), d); R.key_controls(sess.controls, 11, switch_props='changed', changed_switches=[])
        sc.frame_set(11); C.vl.update(); at11 = {c: [round(math.degrees(x), 1) for x in ob.pose.bones[c].rotation_euler] for c in ("c_root_master.x", "c_root.x", "c_spine_01.x")}
        r_, m_, at = steps(range(1, 22))
        out["euler"].append(dict(case=label, kind=kind, baseline_step_deg=b_r, baseline_step_mm=b_m, step_deg=r_, step_mm=m_, at=at, euler_at_11=at11))
        log("EULER %-72s %-24s step before %.1f deg %.1f mm | after %.1f deg %.1f mm (frame %s) | at 11 %s" % (label, kind, b_r, b_m, r_, m_, at, at11))
        R.clear_animation(); C.restore_props(props)

# (c)
maps = {"tester": rv.MAP, "no ankle rule": rv.OUT + "/map_var_norule.json"}
for mname, mp in maps.items():
    Rv = pp.Rig(mp, rv.REV + "/tmp"); slv = Rv.make_solver()
    for pname, mode, fn in (("ik pose (mine)", "ik", ik_pose), ("fk asymmetric (mine)", "fk", fk_asym), ("rest", "fk", lambda: None)):
        for deg in (0, 45, 90, 135, 180):
            C.reset(mode); fn(); T("c_traj", 2, float(deg))
            j = Rv.role("hips"); p = Rv.read_pose()[0]; s = pp.DragSession(Rv, slv, "keep").press(p.copy(), j); t0 = p.P[j].copy(); d = -Rv.up * 0.05 * Rv.height
            for k in np.linspace(0, 1, 21)[1:]: s.move(t0 + d * k)
            miss = float(np.linalg.norm(s.pose.P[j] - (t0 + d)) * 1e3)
            jh = Rv.role("hand"); s2 = pp.DragSession(Rv, slv, "keep").press(p.copy(), jh); t2 = p.P[jh].copy(); d2 = Rv.fwd * 0.06 * Rv.height
            for k in np.linspace(0, 1, 21)[1:]: s2.move(t2 + d2 * k)
            miss2 = float(np.linalg.norm(s2.pose.P[jh] - (t2 + d2)) * 1e3)
            out["yaw"].append(dict(map=mname, start=pname, yaw=deg, hips_skeleton_miss_mm=miss, hand_skeleton_miss_mm=miss2))
            log("YAW %-14s %-22s c_traj yaw %3d: hips drag miss (puppet) %.2f mm, hand drag miss %.2f mm" % (mname, pname, deg, miss, miss2))
rv.dump("yaw2.json", out)
log("DONE")
