"""Open item: limbs whose mode the tool flips are written with the absolute write. Zero-length drag with write mode ik from user FK starts and write mode fk from user IK starts,
as the operator does it: press, flip the switches, write, release. Rig and mesh movement against the start (the flip itself changes the rig by what the puppet cannot hold)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rvc
from rvc import np, bpy, pp
import t_touch as T
R = rvc.rig(); S = R.S; res = {}
for start, m, spec, wm in (("asym_fk", "fk", T.ASYM, "ik"), ("asym_wrist_fk", "fk", T.ASYM + T.WRIST, "ik"), ("keyed_mid_fk", "fk", "KEYED", "ik"), ("only_wrist_30_fk", "fk", T.__dict__["STARTS"][14][2], "ik"),
                           ("ik_user_pose", "ik", T.IK_POSE, "fk"), ("ik_user_pose_wrist", "ik", T.IK_POSE + [("hand_ik.R", "X", 35)], "fk"), ("rest_fk", "fk", [], "ik"), ("rest_ik", "ik", [], "fk")):
    T.make_start(R, start, m, spec); fr = bpy.context.scene.frame_current
    D0 = rvc.def_points(R); M0 = rvc.mesh_points(R); pose = R.read_pose()[0]; g = S.idx["hips"]
    sess = pp.DragSession(R, R.make_solver(), wm).press(pose.copy(), g)
    R.set_mode(wm); R.update()
    sess.move(pose.P[g].copy()); sess.write_step(); sess.release()
    res[start + "->" + wm] = dict(rig_mm=rvc.maxd(D0, rvc.def_points(R)), mesh_mm=rvc.maxd(M0, rvc.mesh_points(R)))
    print("FLIP %-20s write mode %s: zero-length drag moves the rig %.1f mm, mesh %.1f mm" % (start, wm, res[start + "->" + wm]["rig_mm"], res[start + "->" + wm]["mesh_mm"]), flush=True)
rvc.dump("flip.json", res)
