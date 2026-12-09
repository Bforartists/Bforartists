"""R1/R2 check: a zero-length drag through the whole tool path (read pose from the rig, press, one move to where the joint is,
write, release fit) must leave the rig unchanged. Measured on the RIG (all deform bone heads/tails and the evaluated mesh), not on
the puppet skeleton. Starts made by setting the rig's controls directly (as an animator would), not by the solver.
args: <phase> where phase = live | save | reload"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rvc
from rvc import np, bpy, pp

A = rvc.args(); phase = A[0] if A else "live"
BL = rvc.RV + "/tmp/touch_saved.blend"

FK_ON = [("upper_arm_parent.L", "IK_FK", 1.0), ("upper_arm_parent.R", "IK_FK", 1.0), ("thigh_parent.L", "IK_FK", 1.0), ("thigh_parent.R", "IK_FK", 1.0)]

# user poses in the rig's own controls: (control, local axis, degrees) or (control, 'loc', xyz in the control's local space)
ASYM = [("torso", "loc", (0.0, 0.0, -0.0)), ("spine_fk.001", "X", 12), ("spine_fk.002", "Z", 10), ("spine_fk.003", "Y", 12), ("neck", "Y", -15), ("head", "X", -10), ("head", "Y", 25),
        ("shoulder.L", "X", -8), ("upper_arm_fk.L", "X", -50), ("upper_arm_fk.L", "Z", 30), ("forearm_fk.L", "X", 70),
        ("upper_arm_fk.R", "Z", -60), ("forearm_fk.R", "X", 30),
        ("thigh_fk.R", "X", 35), ("shin_fk.R", "X", 50), ("foot_fk.R", "X", -20),
        ("thigh_fk.L", "X", -10), ("thigh_fk.L", "Z", 8)]
WRIST = [("hand_fk.L", "X", 40), ("hand_fk.R", "Z", 25)]                          # wrists bent (puppet hand is 'fixed')
FTWIST = [("forearm_fk.L", "Y", 35)]                                           # forearm twist (puppet elbow is a hinge)
NEAR = [("spine_fk.001", "Y", 24), ("spine_fk.002", "Y", 24), ("spine_fk.003", "Y", 24),   # 0.42 rad each, limit 0.45
        ("neck", "X", 31), ("head", "Y", 43), ("thigh_fk.L", "X", -62), ("shin_fk.L", "X", 140), ("toe_fk.R", "X", 42)]
BEYOND = [("spine_fk.001", "Y", 35), ("head", "Y", 55)]                         # 0.61 / 0.96 rad, box limits 0.45 / 0.8
STRAIGHT_ARM = [("upper_arm_fk.R", "Z", 80)]                                    # straight arm turned forward-ish, forearm straight
IK_POSE = [("foot_ik.L", "loc", (0.0, 0.10, 0.0)), ("foot_ik.L", "X", 20), ("hand_ik.R", "loc", (0.0, -0.15, 0.1)), ("hand_ik.R", "Z", 30),
           ("torso", "loc", (0.0, 0.0, -0.08)), ("spine_fk.002", "Z", 12), ("thigh_ik_target.R", "loc", (0.1, 0.0, 0.0)), ("hand_ik.L", "loc", (-0.05, -0.1, -0.25))]

STARTS = [
    ("rest_fk", "fk", []),
    ("rest_ik", "ik", []),
    ("asym_fk", "fk", ASYM),
    ("asym_wrist_fk", "fk", ASYM + WRIST),
    ("asym_forearm_twist_fk", "fk", ASYM + FTWIST),
    ("near_limits_fk", "fk", NEAR),
    ("beyond_box_fk", "fk", BEYOND),
    ("straight_arm_fk", "fk", STRAIGHT_ARM),
    ("ik_user_pose", "ik", IK_POSE),
    ("ik_user_pose_wrist", "ik", IK_POSE + [("hand_ik.R", "X", 35)]),
    ("keyed_mid_fk", "fk", "KEYED"),
    ("only_elbow_70_fk", "fk", [("forearm_fk.L", "X", 70)]),
    ("only_elbow_30_fk", "fk", [("forearm_fk.R", "X", 30)]),
    ("only_knee_50_fk", "fk", [("thigh_fk.R", "X", 30), ("shin_fk.R", "X", 50)]),
    ("only_wrist_30_fk", "fk", [("hand_fk.L", "X", 30)]),
    ("only_head_turn_30_fk", "fk", [("head", "Y", 30)]),
    ("only_ik_hand_moved_ik", "ik", [("hand_ik.R", "loc", (0.0, -0.10, 0.0))]),
    ("only_ik_foot_raised_ik", "ik", [("foot_ik.L", "loc", (0.0, 0.0, 0.08))]),
]
GRABS = ["hips", "spine2", "head", "uarm_L", "hand_R", "shin_L", "foot_L", "thigh_R"]


def set_mode(R, m):
    for b, p, v in FK_ON: R.ob.pose.bones[b][p] = v if m == "fk" else 0.0
    bpy.context.view_layer.update()


def make_start(R, name, m, spec):
    R.clear_animation(); R.reset_pose(None); set_mode(R, m)
    if spec == "KEYED":
        sc = bpy.context.scene
        rvc.apply_pose(R, ASYM)
        ctr = [p.name for p in R.ob.pose.bones if not p.name.startswith(("MCH", "ORG", "DEF", "VIS"))]
        for c in ctr:
            for dp in ("location", "rotation_quaternion" if R.ob.pose.bones[c].rotation_mode == 'QUATERNION' else "rotation_euler"):
                R.ob.pose.bones[c].keyframe_insert(dp, frame=1)
        R.reset_pose(None); set_mode(R, m); rvc.apply_pose(R, NEAR)
        for c in ctr:
            for dp in ("location", "rotation_quaternion" if R.ob.pose.bones[c].rotation_mode == 'QUATERNION' else "rotation_euler"):
                R.ob.pose.bones[c].keyframe_insert(dp, frame=21)
        sc.frame_set(11)
    else:
        bpy.context.scene.frame_set(1)
        rvc.apply_pose(R, spec)


def touch_all(R, label, res):
    slv = R.make_solver()                     # the default (press_e)
    snap = rvc.snap_all(R); D0 = rvc.def_points(R); M0 = rvc.mesh_points(R); fr = bpy.context.scene.frame_current
    pose_read, _, _ = R.read_pose()
    # what the read pose loses before anything is written: write it back once (no solve)
    R.fit(pose_read, "keep"); D1 = rvc.def_points(R); M1 = rvc.mesh_points(R)
    rewrite = dict(def_mm=rvc.maxd(D0, D1), mesh_mm=rvc.maxd(M0, M1))
    rvc.restore_all(R, snap); bpy.context.scene.frame_set(fr)
    rows = []
    for g in GRABS:
        rvc.restore_all(R, snap); bpy.context.scene.frame_set(fr)
        j = R.S.idx[g]
        pose, _, _ = R.read_pose()
        sess = rvc.zero_drag(R, slv, "keep", j, pose=pose)
        skel = float(np.linalg.norm(sess.pose.P - pose.P, axis=1).max() * 1e3)
        D = rvc.def_points(R); M = rvc.mesh_points(R)
        rows.append(dict(grab=g, skeleton_mm=skel, rig_def_mm=rvc.maxd(D0, D), mesh_mm=rvc.maxd(M0, M)))
    rvc.restore_all(R, snap); bpy.context.scene.frame_set(fr)
    worst = max(rows, key=lambda r: r["mesh_mm"])
    res[label] = dict(rewrite_once=rewrite, rows=rows, worst_mesh_mm=worst["mesh_mm"], worst_grab=worst["grab"],
                      worst_def_mm=max(r["rig_def_mm"] for r in rows), worst_skeleton_mm=max(r["skeleton_mm"] for r in rows))
    print("TOUCH %-24s rewrite def %.2f mesh %.2f | zero drag: skeleton max %.3f mm, rig def max %.2f mm, mesh max %.2f mm (worst grab %s)" % (
        label, rewrite["def_mm"], rewrite["mesh_mm"], res[label]["worst_skeleton_mm"], res[label]["worst_def_mm"], worst["mesh_mm"], worst["grab"]), flush=True)


if __name__ != "__main__": phase = "import"
if phase == "live":
    R = rvc.rig(); res = {}
    for name, m, spec in STARTS:
        make_start(R, name, m, spec)
        touch_all(R, name, res)
    rvc.dump("touch_live%s.json" % os.environ.get("REVIEW_TAG", ""), res)
    if os.environ.get("REVIEW_TAG"): raise SystemExit(0)
    # save one asymmetric keyed + one IK start for the reload phase
    make_start(R, "keyed_mid_fk", "fk", "KEYED")
    bpy.ops.wm.save_as_mainfile(filepath=BL, copy=True)
    print("saved", BL)
elif phase == "reload":
    bpy.ops.wm.open_mainfile(filepath=BL)
    R = rvc.rig(); res = {}
    touch_all(R, "reloaded_keyed_mid_fk", res)
    rvc.dump("touch_reload.json", res)
