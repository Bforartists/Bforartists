"""R7 headless part and the remembered pose.
(1) keep mode over existing keys: a hand drag at frame 11 between keys at 1 and 21, auto-key as the operator does it. Which controls
    change, how far the parts the drag did not move go (frame 11 and other frames).
(2) remembered pose after an edit the state key cannot see (the root control, the armature object, a follow property)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rvc
from rvc import np, bpy, pp
import t_touch as T

R = rvc.rig(); S = R.S; ob = R.ob; sc = bpy.context.scene; res = {}


def joints_mine():
    out = np.zeros((S.N, 3)); Mw = np.array(ob.matrix_world)
    for i, n in enumerate(S.names):
        e = R.map["joints"][n]; pb = ob.pose.bones[e["bone"]]
        out[i] = (Mw[:3, :3] @ np.array(pb.head if e["end"] == "head" else pb.tail) + Mw[:3, 3]) * R.K
    return out


def drag(pose, jname, disp, n=10, mode="keep", key=True):
    j = S.idx[jname]; sess = pp.DragSession(R, R.make_solver(), mode).press(pose.copy(), j)
    t0 = pose.P[j].copy()
    for k in np.linspace(0, 1, n + 1)[1:]: sess.move(t0 + disp * k); sess.write_step()
    sess.release()
    if key: R.key_controls(sess.controls, sc.frame_current, switch_props='changed', changed_switches=[])
    return sess


untouched = [S.idx[n] for n in ("thigh_L", "shin_L", "foot_L", "toe_L", "thigh_R", "shin_R", "foot_R", "toe_R")]   # legs: feet pinned, pelvis held
for start in ("keyed_mid_fk", "keyed_mid_solver_pose"):
    if start == "keyed_mid_fk": T.make_start(R, "keyed_mid_fk", "fk", "KEYED")
    else:
        # the same keyed setup, but both keys are poses the puppet made itself (the tester's kind of start)
        R.clear_animation(); R.reset_pose(None); T.set_mode(R, "fk")
        slv = R.make_solver("press")
        for f, (scn, size) in ((1, ("crouch", 0.4)), (21, ("twist", 0.5))):
            R.reset_pose(None); p = pp.solve_drag(R, slv, R.scenario(scn, size))[0]; R.fit(p, "fk")
            for c in [it[0] for it in R.plan("fk")]:
                pb = ob.pose.bones[c]
                for dp in ("location", "rotation_quaternion" if pb.rotation_mode == 'QUATERNION' else "rotation_euler", "scale"): pb.keyframe_insert(dp, frame=f)
        sc.frame_set(11)
    before = {f: None for f in (5, 11, 16)}
    for f in before: sc.frame_set(f); before[f] = (joints_mine(), rvc.mesh_points(R))
    sc.frame_set(11); snap = rvc.snap_all(R)
    pose = R.read_pose()[0]
    sess = drag(pose, "hand_R", R.fwd * 0.06 * R.height)
    sc.frame_set(11); chg = [c for c in sess.controls if np.abs(R.channel_value(c) - np.array(snap[c][0] + (snap[c][1] if ob.pose.bones[c].rotation_mode == 'QUATERNION' else snap[c][2]) + snap[c][4])).max() > 1e-6]
    row = dict(controls_written=len(sess.controls), controls_changed=len(chg), changed=chg)
    for f in before:
        sc.frame_set(f); J = joints_mine(); M = rvc.mesh_points(R)
        row["frame%d_untouched_joints_mm" % f] = float(np.linalg.norm(J[untouched] - before[f][0][untouched], axis=1).max() * 1e3)
        row["frame%d_mesh_mm" % f] = rvc.maxd(M, before[f][1])
    res["keep|" + start] = row
    print("KEEP %-22s controls written %d, changed %d | leg joints (feet pinned, pelvis held): frame 11 %.1f mm, frame 5 %.1f mm, frame 16 %.1f mm" % (
        start, row["controls_written"], row["controls_changed"], row["frame11_untouched_joints_mm"], row["frame5_untouched_joints_mm"], row["frame16_untouched_joints_mm"]), flush=True)

# (2) remembered pose: drag, then edit something the state key does not cover, then a zero-length drag through the memory path
def mem_case(label, edit):
    R.clear_animation(); R.reset_pose(None); T.set_mode(R, "fk"); sc.frame_set(1)
    ob.location = (0, 0, 0); bpy.context.view_layer.update(); R.rebind()
    pose = R.rest_pose()
    sess = drag(pose, "hand_R", R.fwd * 0.06 * R.height, key=False)
    mem = (sess.pose.copy(), sess.key_end)
    edit(); bpy.context.view_layer.update(); R.rebind()
    J0 = joints_mine(); M0 = rvc.mesh_points(R)
    ctr = [it[0] for it in R.plan("keep")]; key = R.state_key(ctr)
    from_mem = bool(mem[1].shape == key.shape and np.abs(mem[1] - key).max() < 1e-9)
    p = mem[0].copy() if from_mem else R.read_pose()[0]
    z = rvc.zero_drag(R, R.make_solver(), "keep", S.idx["hips"], pose=p)
    J1 = joints_mine(); M1 = rvc.mesh_points(R)
    res["memory|" + label] = dict(used_remembered_pose=from_mem, rig_joints_mm=rvc.maxd(J0, J1), mesh_mm=rvc.maxd(M0, M1))
    print("MEMORY %-30s remembered pose used: %s | zero-length drag moves the rig %.1f mm (mesh %.1f mm)" % (label, from_mem, rvc.maxd(J0, J1), rvc.maxd(M0, M1)), flush=True)
    ob.location = (0, 0, 0); bpy.context.view_layer.update(); R.rebind()

mem_case("no edit", lambda: None)
mem_case("root control moved 200 mm", lambda: setattr(ob.pose.bones["root"], "location", (0.0, 0.2, 0.0)))
mem_case("armature object moved 300 mm", lambda: setattr(ob, "location", (0.3, 0.0, 0.0)))
mem_case("root control turned 30 deg", lambda: rvc.set_rot(R, "root", "Z", 30))
mem_case("head_follow 0 -> 1 only", lambda: ob.pose.bones["torso"].__setitem__("head_follow", 1.0))
mem_case("FK_limb_follow.R 0 -> 1, then spine_fk.002 not touched", lambda: ob.pose.bones["upper_arm_parent.R"].__setitem__("FK_limb_follow", 1.0))
mem_case("tweak bone moved (not written)", lambda: setattr(ob.pose.bones["tweak_spine.003"], "location", (0.0, 0.0, 0.05)) if "tweak_spine.003" in ob.pose.bones else None)
rvc.dump("keep_memory.json", res)
