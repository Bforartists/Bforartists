"""Defect 5.6 (gain other than 1). Rigify has no gained control, so one is made in memory: the Copy Transforms that drives ORG-spine.006 from the head control gets influence 0.5
(the head control must turn twice as far as the head joint), and the map says gain 2.0 for the head. Never saved.
Measures (1) the absolute fit of a head turn, (2) predicted against evaluated orientation of the written control (what the children are predicted from), (3) a zero-length drag
from a start with the head control turned 30 deg (4) a real head drag: miss of the head joint, pinned feet."""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rvc
from rvc import np, bpy, pp
import rigtools as rt
rvc.MAP = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1/code/maps/rigify__biped_light__gain2_test.json")
R = rvc.rig(); S = R.S; ob = R.ob
ob.pose.bones["ORG-spine.006"].constraints["Copy Transforms"].influence = 0.5
R.reset_pose("fk"); R.update()
res = {}
H = R.height
# 1+2: absolute fit of a head turn (puppet pose), residual of the written control
for ax in range(3):
    rv = np.zeros((S.N, 3)); j = S.idx["head"]; v = np.zeros(3); v[ax] = 0.4; rv[j] = S.Q[j] @ v
    pose = pp.Pose(S, S.P0[0].copy(), rv)
    R.reset_pose("fk"); fit = R.fit(pose, "fk"); dist, ang = R.shift(pose); resid = R.control_residuals()
    res["fit_head_turn_axis%d" % ax] = dict(joint_max_mm=float(dist.max() * 1e3), joint_angle_deg_max=float(max(ang[i] for i in range(S.N) if not S.is_end[i])),
                                          head_control_orientation_predicted_vs_evaluated_deg=float(resid["head"][1]), updates=fit["updates"])
    print("GAIN fit head turn 0.4 rad axis %d: joint error max %.3f mm, orientation error %.3f deg, written head control: predicted against evaluated orientation %.2f deg" % (
        ax, dist.max() * 1e3, res["fit_head_turn_axis%d" % ax]["joint_angle_deg_max"], resid["head"][1]), flush=True)
# 3: zero-length drag from a start with the head control turned 30 deg about its three axes
slv = R.make_solver()
for ax in range(3):
    R.reset_pose("fk"); rt.set_rot(R, "head", ax, 30.0); R.update()
    D0 = rt.def_points(R); M0 = rt.mesh_points(R); snap = rt.snap_all(R); rows = []
    for g in ("hips", "head", "hand_R", "foot_L"):
        rt.restore_all(R, snap); pose = R.read_pose()[0]
        sess = pp.DragSession(R, slv, "keep").press(pose.copy(), S.idx[g]); sess.move(sess.pose0.P[S.idx[g]].copy()); sess.write_step(); sess.release()
        rows.append((g, rt.maxd(M0, rt.mesh_points(R))))
    res["touch_head30_axis%d" % ax] = dict(mesh_mm=dict(rows), worst=max(r[1] for r in rows))
    print("GAIN touch head control turned 30 deg axis %d: mesh max %.3f mm %s" % (ax, res["touch_head30_axis%d" % ax]["worst"], dict((k, round(v, 3)) for k, v in rows)), flush=True)
# 4: real drag of the head joint (forward 0.05 H), feet pinned
for ax in range(3):
    for start_deg in (0.0, 30.0):
        R.reset_pose("fk")
        if start_deg: rt.set_rot(R, "head", ax, start_deg)
        R.update(); P0, _ = R.joint_world(); pose = R.read_pose()[0]; j = S.idx["head"]; disp = R.fwd * 0.05 * H
        sess = pp.DragSession(R, slv, "keep").press(pose.copy(), j); t0 = sess.pose0.P[j].copy()
        for k in np.linspace(0, 1, 11)[1:]: sess.move(t0 + disp * k); sess.write_step()
        sess.release(); P1, _ = R.joint_world()
        miss = float(np.linalg.norm(P1[j] - (t0 + disp)) * 1e3); feet = max(float(np.linalg.norm(P1[S.idx[n]] - P0[S.idx[n]]) * 1e3) for n in ("foot_L", "foot_R"))
        res["drag_head_axis%d_start%d" % (ax, start_deg)] = dict(head_miss_mm=miss, feet_moved_mm=feet)
        print("GAIN drag head 0.05 H forward, head control start turn %d deg axis %d: head joint misses its target by %.2f mm, feet moved %.3f mm" % (start_deg, ax, miss, feet), flush=True)
rvc.dump("gain.json", res)
