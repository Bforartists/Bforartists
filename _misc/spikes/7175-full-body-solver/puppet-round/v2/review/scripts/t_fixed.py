"""Checks of code_fixed (run with REVIEW_CODE=code_fixed; also runs on the frozen code for comparison).
(1) real drags still land: from rest and from user-made poses, a 100 mm hand drag and a crouch: rig joints the puppet represents vs the solved
    skeleton (hand target, pinned feet, hips), FK and IK.
(2) remembered pose after unseen edits (root moved, object moved).
(3) drift through the rig, remembered pose, posed start crouch:0.4, hand and foot, 200 cycles."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rvc
from rvc import np, bpy, pp
import t_touch as T
R = rvc.rig(); S = R.S; ob = R.ob; res = {}; tag = os.environ.get("REVIEW_CODE", "frozen")
print("CODE", tag, pp.__file__, flush=True)


def jw(): return R.joint_world()[0]


def real_drag(pose, jn, disp, mode="keep", n=20):
    j = S.idx[jn]; sess = pp.DragSession(R, R.make_solver(), mode).press(pose.copy(), j); t0 = pose.P[j].copy()
    for k in np.linspace(0, 1, n + 1)[1:]: sess.move(t0 + disp * k); sess.write_step()
    sess.release(); return sess


H = R.height
for start, m, spec in (("rest_fk", "fk", []), ("rest_ik", "ik", []), ("asym_wrist_fk", "fk", T.ASYM + T.WRIST), ("ik_user_pose", "ik", T.IK_POSE), ("keyed_mid_fk", "fk", "KEYED")):
    for jn, disp in (("hand_R", R.fwd * 0.06 * H), ("hips", -R.up * 0.05 * H)):
        T.make_start(R, start, m, spec)
        pose = R.read_pose()[0]; P_before = jw()
        sess = real_drag(pose, jn, disp); P = jw(); j = S.idx[jn]
        tgt = P_before[j] + disp
        feet = max(float(np.linalg.norm(P[S.idx[f]] - P_before[S.idx[f]]) * 1e3) for f in ("foot_L", "foot_R") if not (jn.startswith("foot")))
        row = dict(drag_joint_miss_rig_mm=float(np.linalg.norm(P[j] - tgt) * 1e3), feet_moved_rig_mm=feet,
                   rig_vs_skeleton_dragged_mm=float(np.linalg.norm(P[j] - sess.pose.P[j]) * 1e3))
        res["drag|%s|%s" % (start, jn)] = row
        print("DRAG %-6s %-14s %-6s rig: dragged joint misses its target by %.1f mm, pinned feet moved %.2f mm" % (tag, start, jn, row["drag_joint_miss_rig_mm"], row["feet_moved_rig_mm"]), flush=True)


def mem_case(label, edit):
    R.clear_animation(); R.reset_pose(None); T.set_mode(R, "fk"); bpy.context.scene.frame_set(1)
    ob.location = (0, 0, 0); bpy.context.view_layer.update(); R.rebind()
    sess = real_drag(R.read_pose()[0], "hand_R", R.fwd * 0.06 * H)
    mem = (sess.pose.copy(), sess.key_end)
    edit(); bpy.context.view_layer.update(); R.rebind()
    D0 = rvc.def_points(R); ctr = [it[0] for it in R.plan("keep")]; key = R.state_key(ctr)
    use = bool(mem[1].shape == key.shape and np.abs(mem[1] - key).max() < 1e-9)
    p = mem[0].copy() if use else R.read_pose()[0]
    rvc.zero_drag(R, R.make_solver(), "keep", S.idx["hips"], pose=p)
    res["memory|" + label] = dict(used=use, rig_mm=rvc.maxd(D0, rvc.def_points(R)))
    print("MEMORY %-6s %-28s remembered pose used %s, zero-length drag moves the rig %.1f mm" % (tag, label, use, res["memory|" + label]["rig_mm"]), flush=True)
    ob.location = (0, 0, 0); ob.pose.bones["root"].location = (0, 0, 0); bpy.context.view_layer.update(); R.rebind()


mem_case("no edit", lambda: None)
mem_case("root moved 200 mm", lambda: setattr(ob.pose.bones["root"], "location", (0.0, 0.2, 0.0)))
mem_case("object moved 300 mm", lambda: setattr(ob, "location", (0.3, 0.0, 0.0)))

# drift through the rig with the remembered pose
import t_drift as D
for role in ("hand", "foot"):
    R.clear_animation(); R.reset_pose("fk"); T.set_mode(R, "fk")
    dj, pinned, disp = D.job(role)
    p0 = D.start_pose("crouch:0.4"); R.fit(p0, "fk"); P_init = jw(); pose = R.read_pose()[0]; base = pose.P[dj].copy(); mem = None; rereads = 0
    slv = R.make_solver(); ctr = [it[0] for it in R.plan("fk")]
    for c in range(200):
        for tgt in (base + disp, base):
            key = R.state_key(ctr)
            if mem is not None and mem[1].shape == key.shape and np.abs(mem[1] - key).max() < 1e-9: pose = mem[0].copy()
            else: pose = R.read_pose()[0]; rereads += 1
            sess = pp.DragSession(R, slv, "fk", pinned=pinned).press(pose, dj); t0 = pose.P[dj].copy()
            for k in np.linspace(0, 1, 7)[1:]: sess.move(t0 + (tgt - t0) * k)
            sess.release(); mem = (sess.pose.copy(), R.state_key(ctr))
    d = float(np.linalg.norm(jw() - P_init, axis=1).max() * 1e3)
    res["rigdrift|" + role] = dict(mm=d, rereads=rereads)
    print("RIGDRIFT %-6s %-5s 200 cycles through the rig, remembered pose: %.1f mm, re-reads %d" % (tag, role, d, rereads), flush=True)
rvc.dump("fixed_checks_%s.json" % tag, res)
