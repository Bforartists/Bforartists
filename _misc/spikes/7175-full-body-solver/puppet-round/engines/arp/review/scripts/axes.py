"""Local axes of the body controls in world space at rest, and the puppet read pose after the same yaw through c_root_master.x and c_traj."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
from rv import np, bpy, log, pp, math
C = rv.Ctx(); R = C.R; ob = C.ob
for n in ("c_traj", "c_pos", "c_root_master.x", "c_root.x", "c_foot_ik.l", "c_hand_fk.r", "c_head.x"):
    M = np.array(ob.data.bones[n].matrix_local)[:3, :3]
    log("AX %-16s x %s y %s z %s mode %s" % (n, np.round(M[:, 0], 3), np.round(M[:, 1], 3), np.round(M[:, 2], 3), ob.pose.bones[n].rotation_mode))
poses = {}
for ctl in ("c_traj", "c_root_master.x"):
    C.reset("fk"); C.rot(ctl, 2, 120.0); C.update(); p = R.read_pose()[0]; poses[ctl] = p
    log("READ %s root %s rv0 %s" % (ctl, np.round(p.P[0], 4), np.round(np.degrees(p.rv[0]), 1)))
a, b = poses["c_traj"], poses["c_root_master.x"]
log("joint position difference max %.3f mm; rv difference per joint (deg) %s" % (np.linalg.norm(a.P - b.P, axis=1).max() * 1e3, {R.S.names[i]: round(float(np.degrees(np.linalg.norm(a.rv[i] - b.rv[i]))), 2) for i in range(R.S.N) if np.linalg.norm(a.rv[i] - b.rv[i]) > 1e-4}))
# solver alone from each read pose, hips drag
for ctl, p in poses.items():
    j = R.role("hips"); s = pp.DragSession(R, C.SLV, "keep").press(p.copy(), j); t0 = p.P[j].copy(); d = -R.up * 0.05 * R.height
    for k in np.linspace(0, 1, 21)[1:]: s.move(t0 + d * k)
    log("SOLVE %s miss %.2f mm" % (ctl, np.linalg.norm(s.pose.P[j] - (t0 + d)) * 1e3))
# the same pose: rv of the root through log map, and a pose with root rotation re-expressed (rv of the same rotation, other branch)
log("DONE")
