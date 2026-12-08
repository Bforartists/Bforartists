"""Is the 5 m jump after turning the root control the remembered pose, or does the writer fail on a turned root?"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rvc
from rvc import np, bpy, pp
import t_touch as T
R = rvc.rig(); S = R.S; ob = R.ob; res = {}
for deg in (5, 30, 90):
    for mode in ("fk", "ik"):
        R.clear_animation(); R.reset_pose(None); T.set_mode(R, mode)
        rvc.set_rot(R, "root", "Z", deg); bpy.context.view_layer.update(); R.rebind()
        D0 = rvc.def_points(R)
        pose = R.read_pose()[0]
        rows = {}
        for g in ("hips", "hand_R"):
            snap = rvc.snap_all(R)
            z = rvc.zero_drag(R, R.make_solver(), "keep", S.idx[g], pose=pose.copy())
            rows[g] = rvc.maxd(D0, rvc.def_points(R)); rvc.restore_all(R, snap)
        # a real drag: hand 100 mm forward in the character frame, error of the rig against the solved skeleton
        sess = pp.DragSession(R, R.make_solver(), "keep").press(pose.copy(), S.idx["hand_R"])
        t0 = pose.P[S.idx["hand_R"]].copy()
        for k in np.linspace(0, 1, 11)[1:]: sess.move(t0 + R.fwd * 0.1 * k)
        fr = sess.release(); J, _ = R.joint_world()
        res["%s|%d" % (mode, deg)] = dict(zero_drag_mm=rows, drag_fit_err_mm=float(np.linalg.norm(J - sess.pose.P, axis=1).max() * 1e3), settled=fr["settled"])
        print("ROOT turned %3d deg %s: zero-length drag (fresh read) moves the rig %s mm | 100 mm hand drag: rig vs skeleton %.1f mm, settled %s" % (
            deg, mode, {k: round(v, 1) for k, v in rows.items()}, res["%s|%d" % (mode, deg)]["drag_fit_err_mm"], fr["settled"]), flush=True)
rvc.dump("root_turn.json", res)
