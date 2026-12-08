"""(1) Written FK controls whose location the animator can move (c_root.x, spine, neck, head, shoulder): what a zero-length drag does.
(2) Body yaw sweep: c_root_master.x and c_traj turned about Z, hips drag 0.05 H down, feet pinned: miss and feet (FK and IK)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
from rv import np, bpy, log, pp, math
import rigtools as rt

C = rv.Ctx(); R = C.R; ob = C.ob; H = R.height; HR = C.HR
out = dict(loc=[], yaw=[])
for c in ("c_root.x", "c_spine_01.x", "c_spine_02.x", "c_neck.x", "c_head.x", "c_shoulder.l"):
    for mode in ("fk", "ik"):
        C.reset(mode); C.move_world(c, R.fwd * 0.03 * HR); C.update()
        B0 = rt.matrix_basis(R, c); M0 = C.mesh_pts(); worst = (0.0, None)
        snap = rt.snap_all(R)
        for g in [j for j in range(R.S.N) if not R.S.is_end[j]]:
            rt.restore_all(R, snap); pose = C.read(); s = pp.DragSession(R, C.SLV, "keep").press(pose.copy(), g); s.move(pose.P[g].copy()); s.write_step(); s.release()
            d = float(np.linalg.norm(C.mesh_pts() - M0, axis=1).max() * 1e3)
            if d > worst[0]: worst = (d, R.S.names[g])
        l_, r_ = rt.basis_change(B0, rt.matrix_basis(R, c))
        out["loc"].append(dict(control=c, mode=mode, moved_mm=0.03 * HR * 1e3, touch_mesh_mm=worst[0], grab=worst[1], control_loc_change_mm=l_))
        log("LOC %-14s %s moved %.0f mm forward: zero-length drag moves the mesh %.2f mm (grab %s); last touch changed the control's location by %.2f mm" % (c, mode, 0.03 * HR * 1e3, worst[0], worst[1], l_))
for ctl in ("c_root_master.x", "c_traj"):
    for mode in ("fk", "ik"):
        for deg in (0, 30, 60, 90, 120, 150, 165, 175):
            C.reset(mode); C.rot(ctl, 2, float(deg)); C.update()
            F0 = {s: C.foot_state(s) for s in "lr"}; x0 = C.bone_world("root.x"); j = R.role("hips"); disp = -R.up * 0.05 * H
            u = R.read_pose(clamp=False)[0]; c_ = R.read_pose(clamp=True)[0]; dd = np.degrees(np.linalg.norm(u.rv - c_.rv, axis=1)); kk = int(dd.argmax())
            sess, pose = C.drag(j, disp)
            F1 = {s: C.foot_state(s) for s in "lr"}; feet = max(C.foot_moved(F0[s], F1[s])[0] for s in "lr")
            miss = float(np.linalg.norm(C.bone_world("root.x") - (x0 + disp / R.K)) * 1e3); sk = float(np.linalg.norm(sess.pose.P[j] - (pose.P[j] + disp)) * 1e3)
            hips_rv_deg = float(np.degrees(np.linalg.norm(u.rv[0])))
            out["yaw"].append(dict(control=ctl, mode=mode, yaw_deg=deg, hips_miss_mm=miss, skeleton_miss_mm=sk, feet_mm=feet, clamp_deg=float(dd[kk]), clamp_joint=R.S.names[kk], hips_rotvec_deg=hips_rv_deg))
            log("YAW %-16s %s %3d deg: hips rotation vector %.1f deg, read clamp %.1f at %s | hips drag miss %.2f mm (skeleton %.2f), feet %.2f mm" % (ctl, mode, deg, hips_rv_deg, dd[kk], R.S.names[kk], miss, sk, feet))
rv.dump("locyaw.json", out)
log("DONE")
