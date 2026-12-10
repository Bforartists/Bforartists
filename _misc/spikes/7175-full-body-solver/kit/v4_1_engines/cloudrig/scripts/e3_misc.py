"""E3: twist, beyond-reach foot, memory edits, stretch on, follow sliders / parent switches, Euler flips. Own measurements; the kit
(Rig, solver, DragSession) only as the thing under test.
usage: ... --python e3_misc.py -- <code dir> <map> <out json> [parts]"""
import sys, os, json, math
A = sys.argv[sys.argv.index("--") + 1:]
CODE, MAP, OUT = A[0], A[1], A[2]; PARTS = (A[3] if len(A) > 3 else "twist,reach,memory,stretch,follow,euler,torso").split(",")
sys.path.insert(0, CODE); sys.path.insert(0, CODE + "/solver")
import bpy
import numpy as np
from mathutils import Matrix, Euler
import puppet as pp

ob = bpy.data.objects['CLOUD RIG BIPED Light']; pb = ob.pose.bones; vl = bpy.context.view_layer; sc = bpy.context.scene
mesh = bpy.data.objects['CLD BIPED Light']
R = pp.Rig(MAP, os.path.dirname(OUT) + "/../tmp"); S = R.S; H = R.height; HR = R.height / R.K
SLV = R.make_solver()
DEFB = [b.name for b in ob.data.bones if b.use_deform]
LIMBP = ('ik_left_arm', 'ik_right_arm', 'ik_left_leg', 'ik_right_leg')
PROPS0 = {k: pb['Properties'][k] for k in pb['Properties'].keys() if isinstance(pb['Properties'][k], (int, float))}
FWD, UP, LAT = R.fwd, R.up, R.lat
res = {}
def deform_pts():
    Mw = np.array(ob.matrix_world); return np.array([Mw[:3, :3] @ np.array(v) + Mw[:3, 3] for n in DEFB for v in (pb[n].head, pb[n].tail)])
def mesh_pts():
    dg = bpy.context.evaluated_depsgraph_get(); ev = mesh.evaluated_get(dg); n = len(ev.data.vertices)
    a = np.empty(n * 3, np.float32); ev.data.vertices.foreach_get("co", a); Mo = np.array(mesh.matrix_world)
    return a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3]
def joint_pts():
    Mw = np.array(ob.matrix_world); out = []
    for n in S.names:
        e = R.map["joints"][n]; p = pb[e["bone"]]; v = p.head if e["end"] == "head" else p.tail
        out.append(Mw[:3, :3] @ np.array(v) + Mw[:3, 3])
    return np.array(out)
def bone_head(n): return np.array(ob.matrix_world)[:3, :3] @ np.array(pb[n].head) + np.array(ob.matrix_world)[:3, 3]
def bone_rot(n): M = np.array((ob.matrix_world @ pb[n].matrix).to_3x3()); return M / np.linalg.norm(M, axis=0)
def maxd(a, b): return float(np.linalg.norm(a - b, axis=1).max() * 1e3)
def zero():
    for p in pb:
        p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.scale = (1, 1, 1)
def set_state(spine_ik, limbs_ik, extra=None):
    for k, v in PROPS0.items(): pb['Properties'][k] = v
    pb['Properties']['Spine_ik'] = float(spine_ik)
    for k in LIMBP: pb['Properties'][k] = float(limbs_ik)
    for k, v in (extra or {}).items(): pb['Properties'][k] = type(pb['Properties'][k])(v)
def rot(c, ax, deg):
    p = pb[c]; m = Matrix.Rotation(math.radians(deg), 3, "XYZ"[ax]); p.rotation_euler = (p.rotation_euler.to_matrix() @ m).to_euler(p.rotation_mode, p.rotation_euler)
def head_w(c): return np.array(ob.matrix_world)[:3, :3] @ np.array(pb[c].head) + np.array(ob.matrix_world)[:3, 3]
def move_world(c, dw):
    p = pb[c]; vl.update(); l0 = np.array(p.location); h0 = head_w(c); J = np.zeros((3, 3))
    for i in range(3):
        v = l0.copy(); v[i] += 0.01; p.location = tuple(v); vl.update(); J[:, i] = (head_w(c) - h0) / 0.01
    p.location = tuple(l0 + np.linalg.solve(J, np.array(dw, float))); vl.update()
def drag(pose, j, disp, n=20, mode="keep", pinned=None):
    sess = pp.DragSession(R, SLV, mode, pinned=pinned).press(pose.copy(), j); t0 = pose.P[j].copy()
    for k in np.linspace(0, 1, n + 1)[1:]: sess.move(t0 + disp * k); sess.write_step()
    sess.release(); return sess
def twist_about(Rd, axis):
    """signed twist angle (deg) of rotation Rd about unit axis"""
    q = Matrix(Rd.tolist()).to_quaternion(); v = np.array(q[1:]); a = np.array(axis) / np.linalg.norm(axis)
    return math.degrees(2 * math.atan2(float(v @ a), q[0]))
J = S.idx

# ---------------------------------------------------------------------------------------------
if "twist" in PARTS:
    out = {}
    for side, ctl, chain, fkf in (("arm", "FK-UpperArm.R", ["DEF-UpperArm_1.R", "DEF-UpperArm_2.R", "DEF-Forearm_1.R", "DEF-Forearm_2.R", "DEF-Hand.R"], "FK-Forearm.R"),
                                  ("leg", "FK-Thigh.R", ["DEF-Thigh_1.R", "DEF-Thigh_2.R", "DEF-Knee_1.R", "DEF-Knee_2.R", "DEF-Foot.R"], "FK-Knee.R")):
        zero(); set_state(0, 0); vl.update()
        ax = np.array((ob.matrix_world @ ob.data.bones[ctl].matrix_local).to_3x3())[:, 1]
        r0 = {n: bone_rot(n) for n in chain}
        rot(ctl, 1, 30.0); vl.update()
        tw = {n: round(twist_about(bone_rot(n) @ r0[n].T, ax), 2) for n in chain}
        out[side + "_rig_twist_for_30deg_control_roll"] = tw
        # read: control rolled 30 plus the middle joint bent 60: puppet read vs rig joints
        zero(); set_state(0, 0); rot(ctl, 1, 30.0); rot(fkf, 0, 60.0); vl.update()
        P0 = joint_pts(); pose = R.read_pose()[0]; err = np.linalg.norm(pose.P - P0 * R.K, axis=1) * 1e3
        out[side + "_read_error_mm_roll30_bend60"] = dict(max=float(err.max()), worst=S.names[int(err.argmax())])
        # no roll, bend only (control)
        zero(); set_state(0, 0); rot(fkf, 0, 60.0); vl.update()
        P0b = joint_pts(); poseb = R.read_pose()[0]; errb = np.linalg.norm(poseb.P - P0b * R.K, axis=1) * 1e3
        out[side + "_read_error_mm_bend60_only"] = dict(max=float(errb.max()), worst=S.names[int(errb.argmax())])
        # write: puppet pose with the upper segment rolled 30 deg about its own bone axis and the middle joint bent 60 deg
        zero(); set_state(0, 0); R.set_mode("fk"); vl.update(); R.clear_base()
        jr = J["uarm_R" if side == "arm" else "thigh_R"]; jm = J["farm_R" if side == "arm" else "shin_R"]
        rv = np.zeros((S.N, 3)); rv[jr] = np.array([0, 1.0, 0]) * math.radians(30); rv[jm] = S.hinge_axis_loc[jm] * math.radians(60) if S.is_hinge[jm] else 0
        p = pp.Pose(S, S.P0[0].copy(), rv)
        for sgn in (1, -1):
            rv2 = rv.copy(); rv2[jm] = S.hinge_axis_loc[jm] * math.radians(60) * sgn; p2 = pp.Pose(S, S.P0[0].copy(), S.clamp(rv2))
            if np.abs(S.clamp(rv2)[jm]).sum() > 0.5: p = p2; break
        R.fit(p, "fk"); P1 = joint_pts(); e1 = np.linalg.norm(P1 * R.K - p.P, axis=1) * 1e3
        jw = R.joint_world()[1]; tw_seg = twist_about(jw[jr] @ p.W[jr].T, S.Q[jr][:, 1]); tw_mid = rot_mid = pp.rot_angle_deg(jw[jm], p.W[jm])
        out[side + "_write_rolled_pose"] = dict(joint_max_mm=float(e1.max()), worst=S.names[int(e1.argmax())], upper_deform_bone_angle_off_deg=float(pp.rot_angle_deg(jw[jr], p.W[jr])),
                                                middle_deform_bone_angle_off_deg=float(tw_mid), control_roll_written_deg=float(math.degrees(pb[ctl].rotation_euler.to_matrix().to_quaternion().angle)))
        # real drag of the hand / foot from the rolled and bent start
        zero(); set_state(0, 0); rot(ctl, 1, 30.0); rot(fkf, 0, 60.0); vl.update()
        P0 = joint_pts(); pose = R.read_pose()[0]
        if side == "arm":
            j = J["hand_R"]; sess = drag(pose, j, FWD * 0.06 * H)
        else:
            j = J["foot_R"]; sess = drag(pose, j, (FWD * 0.06 + UP * 0.02) * H, pinned=["foot_L"])
        P1 = joint_pts(); disp = (FWD * 0.06 * H) if side == "arm" else (FWD * 0.06 + UP * 0.02) * H
        out[side + "_drag_from_roll30_bend60"] = dict(rig_miss_mm=float(np.linalg.norm(P1[j] * R.K - (P0[j] * R.K + disp)) * 1e3), puppet_miss_mm=float(np.linalg.norm(sess.pose.P[j] - (pose.P[j] + disp)) * 1e3))
        zero(); set_state(0, 0); rot(fkf, 0, 60.0); vl.update(); P0 = joint_pts(); pose = R.read_pose()[0]
        sess = drag(pose, j, disp, pinned=None if side == "arm" else ["foot_L"]); P1 = joint_pts()
        out[side + "_drag_from_bend60_no_roll"] = dict(rig_miss_mm=float(np.linalg.norm(P1[j] * R.K - (P0[j] * R.K + disp)) * 1e3), puppet_miss_mm=float(np.linalg.norm(sess.pose.P[j] - (pose.P[j] + disp)) * 1e3))
    res["twist"] = out; print("TWIST", json.dumps(out, indent=1), flush=True)

# ---------------------------------------------------------------------------------------------
if "reach" in PARTS:
    out = {}
    for label, extra in (("stretch off (stored)", {}), ("ik_stretch_left_leg 1", {"ik_stretch_left_leg": 1.0})):
        for down in (0.04, 0.08):
            zero(); set_state(0, 1, extra); vl.update(); f_rest = bone_head("DEF-Foot.L"); tgt_rest = head_w("IK-Foot.L")
            move_world("IK-Foot.L", -UP * down * HR); vl.update()
            foot0 = bone_head("DEF-Foot.L"); gap = float(np.linalg.norm(head_w("IK-Foot.L") - foot0) * 1e3)
            thigh = bone_head("DEF-Thigh_1.L"); reach = float(np.linalg.norm(foot0 - thigh) * 1e3)
            snapP = {p.name: (tuple(p.location), tuple(p.rotation_euler)) for p in pb}
            # rig alone: lower the body control by 0.05 H
            move_world("TORSO-Spine", -UP * 0.05 * HR); vl.update(); rig_alone = float(np.linalg.norm(bone_head("DEF-Foot.L") - foot0) * 1e3)
            for n, (l, r_) in snapP.items(): pb[n].location = l; pb[n].rotation_euler = r_
            vl.update()
            pose = R.read_pose()[0]; P0 = joint_pts(); sess = drag(pose, R.role("hips"), -UP * 0.05 * H)
            puppet = float(np.linalg.norm(bone_head("DEF-Foot.L") - foot0) * 1e3)
            tgt_moved = float(np.linalg.norm(head_w("IK-Foot.L") - (tgt_rest - UP * down * HR)) * 1e3)
            out["%s | IK-Foot.L down %.2f H" % (label, down)] = dict(target_to_foot_gap_mm=gap, foot_moved_by_rig_alone_mm=rig_alone, foot_moved_by_puppet_hips_drag_mm=puppet, ik_target_moved_by_writer_mm=tgt_moved,
                                                                        hips_drag_rig_miss_mm=float(np.linalg.norm(joint_pts()[R.role("hips")] - (P0[R.role("hips")] - UP * 0.05 * HR)) * 1e3))
    res["reach"] = out; print("REACH", json.dumps(out, indent=1), flush=True)

# ---------------------------------------------------------------------------------------------
if "memory" in PARTS:
    out = []
    ctr = [it[0] for it in R.plan("keep")]
    for label, edit in (("no edit", lambda: None), ("CHST-Spine moved 0.2 m fwd", lambda: move_world("CHST-Spine", FWD * 0.2 * HR)), ("CHST-Spine turned 30", lambda: rot("CHST-Spine", 2, 30)),
                        ("HIP-Spine moved 0.2 m fwd", lambda: move_world("HIP-Spine", FWD * 0.2 * HR)), ("HIP-Spine turned 30", lambda: rot("HIP-Spine", 2, 30))):
        zero(); set_state(0, 0); R.set_mode("fk"); vl.update()
        pose = R.read_pose()[0]; sess = drag(pose, R.role("hand"), FWD * 0.06 * H); mem = (sess.pose.copy(), sess.key_end)
        Dm = deform_pts(); edit(); vl.update(); edit_moved = maxd(Dm, deform_pts())
        key = R.state_key(ctr); used = bool(mem[1].shape == key.shape and np.abs(mem[1] - key).max() < 1e-9)
        D0 = deform_pts(); M0 = mesh_pts(); p = mem[0].copy() if used else R.read_pose()[0]
        z = pp.DragSession(R, SLV, "keep").press(p.copy(), R.role("hips")); z.move(p.P[R.role("hips")].copy()); z.write_step(); z.release()
        out.append(dict(edit=label, spine_state="FK", edit_moved_rig_mm=edit_moved, remembered_pose_used=used, zero_drag_rig_mm=maxd(D0, deform_pts()), zero_drag_mesh_mm=maxd(M0, mesh_pts())))
        print("MEMORY %-30s edit moved rig %7.2f mm | remembered used %-5s | zero-length drag: rig %7.2f mesh %7.2f" % (label, edit_moved, used, out[-1]["zero_drag_rig_mm"], out[-1]["zero_drag_mesh_mm"]), flush=True)
    res["memory"] = out

# ---------------------------------------------------------------------------------------------
def touch_all(label):
    """zero-length drag on every non-tip joint from the current rig state; returns worst mesh, deform mm"""
    snap = {p.name: (tuple(p.location), tuple(p.rotation_euler)) for p in pb}; props = {k: pb['Properties'][k] for k in PROPS0}
    vl.update(); M0 = mesh_pts(); D0 = deform_pts(); wm = wd = 0.0; wg = None
    for g in [j for j in range(S.N) if not S.is_end[j]]:
        for n, (l, r_) in snap.items(): pb[n].location = l; pb[n].rotation_euler = r_
        for k, v in props.items(): pb['Properties'][k] = v
        vl.update(); pose = R.read_pose()[0]
        s_ = pp.DragSession(R, SLV, "keep").press(pose.copy(), g); s_.move(pose.P[g].copy()); s_.write_step(); s_.release()
        dm = maxd(M0, mesh_pts()); dd = maxd(D0, deform_pts())
        if dm > wm: wm, wg = dm, S.names[g]
        wd = max(wd, dd)
    for n, (l, r_) in snap.items(): pb[n].location = l; pb[n].rotation_euler = r_
    for k, v in props.items(): pb['Properties'][k] = v
    vl.update(); return wm, wd, wg

def drags_from_here():
    snap = {p.name: (tuple(p.location), tuple(p.rotation_euler)) for p in pb}; props = {k: pb['Properties'][k] for k in PROPS0}; o = {}
    for role, disp in (("hand", FWD * 0.06 * H), ("hips", -UP * 0.05 * H)):
        for n, (l, r_) in snap.items(): pb[n].location = l; pb[n].rotation_euler = r_
        for k, v in props.items(): pb['Properties'][k] = v
        vl.update(); P0 = joint_pts(); pose = R.read_pose()[0]; j = R.role(role); sess = drag(pose, j, disp); P1 = joint_pts()
        feet = [J["foot_L"], J["foot_R"]]
        o[role] = dict(rig_miss_mm=float(np.linalg.norm(P1[j] * R.K - (P0[j] * R.K + disp)) * 1e3), feet_moved_mm=max(float(np.linalg.norm(P1[k] - P0[k]) * 1e3) for k in feet),
                       hands_moved_mm=max(float(np.linalg.norm(P1[k] - P0[k]) * 1e3) for k in (J["hand_L"],)))
    for n, (l, r_) in snap.items(): pb[n].location = l; pb[n].rotation_euler = r_
    for k, v in props.items(): pb['Properties'][k] = v
    vl.update(); return o

if "stretch" in PARTS:
    out = {}
    for label, extra, ops in (("IK, stretch as stored (off)", {}, []), ("IK, ik_stretch all 1", {"ik_stretch_left_arm": 1.0, "ik_stretch_right_arm": 1.0, "ik_stretch_left_leg": 1.0, "ik_stretch_right_leg": 1.0}, []),
                              ("IK, stretch 1, IK-Hand.R pulled 0.06 H out, IK-Foot.L down 0.04 H", {"ik_stretch_left_arm": 1.0, "ik_stretch_right_arm": 1.0, "ik_stretch_left_leg": 1.0, "ik_stretch_right_leg": 1.0},
                               [("move", "IK-Hand.R", FWD * 0.06 * HR), ("move", "IK-Foot.L", -UP * 0.04 * HR)]),
                              ("IK, stretch off, same targets", {}, [("move", "IK-Hand.R", FWD * 0.06 * HR), ("move", "IK-Foot.L", -UP * 0.04 * HR)])):
        zero(); set_state(0, 1, extra); vl.update()
        for op in ops: move_world(op[1], op[2])
        vl.update(); P0 = joint_pts(); pose = R.read_pose()[0]
        tm, td, tg = touch_all(label); dr = drags_from_here()
        out[label] = dict(touch_mesh_mm=tm, touch_deform_mm=td, worst_grab=tg, drags=dr)
        print("STRETCH %-62s touch mesh %7.2f (grab %s) | hand drag miss %6.2f feet %6.2f | hips drag miss %6.2f feet %6.2f" % (label, tm, tg, dr["hand"]["rig_miss_mm"], dr["hand"]["feet_moved_mm"], dr["hips"]["rig_miss_mm"], dr["hips"]["feet_moved_mm"]), flush=True)
    res["stretch_on"] = out

if "follow" in PARTS:
    out = {}
    for label, sp, li, extra in (("FK, base", 0, 0, {}), ("FK, fk_hinge_left_arm 1, fk_hinge_right_arm 1", 0, 0, {"fk_hinge_left_arm": 1.0, "fk_hinge_right_arm": 1.0}),
                                 ("FK, fk_hinge_neck 1, fk_hinge_head 1", 0, 0, {"fk_hinge_neck": 1.0, "fk_hinge_head": 1.0}),
                                 ("FK, fk_hinge_left_leg 1", 0, 0, {"fk_hinge_left_leg": 1.0}),
                                 ("IK, base", 0, 1, {}), ("IK, ik_parents_left_leg 1 (TORSO)", 0, 1, {"ik_parents_left_leg": 1}), ("IK, ik_parents_left_leg 2 (HIP)", 0, 1, {"ik_parents_left_leg": 2}),
                                 ("IK, ik_parents_right_arm 2 (CHST)", 0, 1, {"ik_parents_right_arm": 2}), ("IK, ik_parents_right_arm 3 (shoulder)", 0, 1, {"ik_parents_right_arm": 3}),
                                 ("IK, ik_pole_follow all 1", 0, 1, {"ik_pole_follow_left_arm": 1.0, "ik_pole_follow_right_arm": 1.0, "ik_pole_follow_left_leg": 1.0, "ik_pole_follow_right_leg": 1.0}),
                                 ("IK spine (stored), base", 1, 1, {}), ("IK spine, ik_parents_right_arm 2 (CHST)", 1, 1, {"ik_parents_right_arm": 2})):
        zero(); set_state(sp, li, extra); vl.update()
        # a small user pose so the switches matter: body moved, a limb turned
        move_world("TORSO-Spine", (FWD * 0.03 - UP * 0.02) * HR)
        if li == 0: rot("FK-Shoulder.R", 2, 10); rot("FK-Thigh.L", 0, 15)
        else: move_world("IK-Hand.R", FWD * 0.05 * HR)
        vl.update(); tm, td, tg = touch_all(label); dr = drags_from_here()
        out[label] = dict(touch_mesh_mm=tm, touch_deform_mm=td, worst_grab=tg, drags=dr)
        print("FOLLOW %-48s touch mesh %7.2f (grab %s) | hand drag miss %6.2f feet %6.2f | hips drag miss %6.2f feet %6.2f" % (label, tm, tg, dr["hand"]["rig_miss_mm"], dr["hand"]["feet_moved_mm"], dr["hips"]["rig_miss_mm"], dr["hips"]["feet_moved_mm"]), flush=True)
    res["follow"] = out

if "torso" in PARTS:
    out = {}
    for label, ops in (("TORSO-Spine Z 30", [("rot", "TORSO-Spine", 2, 30)]), ("TORSO-Spine Z 90", [("rot", "TORSO-Spine", 2, 90)]), ("TORSO-Spine X 15", [("rot", "TORSO-Spine", 0, 15)])):
        zero(); set_state(0, 0); vl.update()
        for op in ops: rot(op[1], op[2], op[3])
        vl.update(); e0 = tuple(pb["TORSO-Spine"].rotation_euler); M0 = mesh_pts(); pose = R.read_pose()[0]
        s_ = pp.DragSession(R, SLV, "keep").press(pose.copy(), J["hand_R"]); s_.move(pose.P[J["hand_R"]].copy()); s_.write_step(); s_.release()
        out[label] = dict(torso_euler_before=[round(math.degrees(v), 2) for v in e0], torso_euler_after=[round(math.degrees(v), 2) for v in pb["TORSO-Spine"].rotation_euler], mesh_mm=maxd(M0, mesh_pts()))
        print("TORSO %-20s euler before %s after %s, zero-length hand drag moves the mesh %.2f mm" % (label, out[label]["torso_euler_before"], out[label]["torso_euler_after"], out[label]["mesh_mm"]), flush=True)
    res["torso_turn"] = out

if "euler" in PARTS:
    out = {}
    for label, ctl, e1, e21 in (("no flip: FK-UpperArm.R (10,20,30)->(30,40,50)", "FK-UpperArm.R", (10, 20, 30), (30, 40, 50)),
                                ("Y past 90: FK-UpperArm.R (40,100,0)->(60,120,10)", "FK-UpperArm.R", (40, 100, 0), (60, 120, 10)),
                                ("X past 180: FK-Hand.R (170,0,0)->(230,0,0)", "FK-Hand.R", (170, 0, 0), (230, 0, 0))):
        R.clear_animation(); zero(); set_state(0, 0); R.set_mode("fk"); sc.frame_set(1); vl.update()
        names = [it[0] for it in R.plan("fk")]
        pb[ctl].rotation_euler = [math.radians(v) for v in e1]; R.key_controls(names, 1, switch_props=False)
        pb[ctl].rotation_euler = [math.radians(v) for v in e21]; R.key_controls(names, 21, switch_props=False)
        sc.frame_set(11); vl.update(); before = {}
        for f in (3, 5, 8, 11, 14, 16, 19): sc.frame_set(f); before[f] = (joint_pts().copy(), mesh_pts().copy())
        sc.frame_set(11); vl.update(); eb = [round(math.degrees(v), 1) for v in pb[ctl].rotation_euler]
        pose = R.read_pose()[0]
        s_ = pp.DragSession(R, SLV, "keep").press(pose.copy(), J["hips"]); s_.move(pose.P[J["hips"]].copy()); s_.write_step(); s_.release()
        ea = [round(math.degrees(v), 1) for v in pb[ctl].rotation_euler]
        R.key_controls(s_.controls, 11, switch_props=False)
        mv = {}
        for f in (3, 5, 8, 11, 14, 16, 19): sc.frame_set(f); mv[f] = dict(joints_mm=maxd(joint_pts(), before[f][0]), mesh_mm=maxd(mesh_pts(), before[f][1]))
        out[label] = dict(euler_frame11_before=eb, euler_frame11_after_zero_drag=ea, moved_after_key=mv)
        print("EULER %-52s frame 11 euler %s -> %s | mesh moved at frames 3/5/8/11/14/16/19: %s" % (label, eb, ea, " ".join("%.1f" % mv[f]["mesh_mm"] for f in (3, 5, 8, 11, 14, 16, 19))), flush=True)
        R.clear_animation()
    res["euler"] = out

json.dump(res, open(OUT, "w"), indent=1, default=float)
print("DONE")
