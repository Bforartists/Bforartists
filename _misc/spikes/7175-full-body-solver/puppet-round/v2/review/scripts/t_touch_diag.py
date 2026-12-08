"""Which joints lose what when the tool reads a user-made pose. Per joint: angle (deg) between the rig's deform orientation and the
puppet's read orientation (clamped), split into: lost by the clamp (limits / hinge projection) and by the joint kind (fixed)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rvc
from rvc import np, bpy, pp
import t_touch as T
from skel_gen import rot_angle_deg, Pose

R = rvc.rig(); S = R.S; out = {}
for name, m, spec in T.STARTS:
    T.make_start(R, name, m, spec)
    P, D = R.joint_world()
    W = D.copy()
    for i in range(S.N):
        if S.is_end[i]: W[i] = W[S.parent[i]]
    rv_raw = S.local_from_world(W)
    rv_dof = rv_raw.copy(); rv_dof[~S.dof_mask] = 0
    rv_cl = S.clamp(rv_dof)
    p_raw = Pose(S, P[0].copy(), rv_raw); p_dof = Pose(S, P[0].copy(), rv_dof); p_cl = Pose(S, P[0].copy(), rv_cl)
    rows = []
    for i in range(S.N):
        if S.is_end[i]: continue
        a_kind = rot_angle_deg(p_raw.L[i], p_dof.L[i]); a_clamp = rot_angle_deg(p_dof.L[i], p_cl.L[i])
        pos = float(np.linalg.norm(p_cl.P[i] - P[i]) * 1e3)
        if a_kind > 0.05 or a_clamp > 0.05 or pos > 0.5:
            # hinge: flexion sign check (bend of parent->joint->child against the map's range)
            rows.append(dict(joint=S.names[i], kind=S.kind[i], lost_by_kind_deg=round(a_kind, 2), lost_by_clamp_deg=round(a_clamp, 2), joint_pos_err_mm=round(pos, 1)))
    out[name] = rows
    print("DIAG %-24s " % name + "; ".join("%s(%s) kind %.1f clamp %.1f pos %.0fmm" % (r["joint"], r["kind"], r["lost_by_kind_deg"], r["lost_by_clamp_deg"], r["joint_pos_err_mm"]) for r in rows), flush=True)
# hinge directions: which way is 'flexion' for the knees and elbows (positive local X of the FK control)
R.clear_animation(); R.reset_pose(None); T.set_mode(R, "fk")
for c, j in (("shin_fk.R", "shin_R"), ("forearm_fk.L", "farm_L"), ("forearm_fk.R", "farm_R"), ("shin_fk.L", "shin_L")):
    for sg in (+1, -1):
        R.reset_pose(None); T.set_mode(R, "fk"); rvc.apply_pose(R, [(c, "X", 30 * sg)])
        pr, _, _ = R.read_pose(clamp=False); jj = S.idx[j]
        ang = float(np.sum(pr.rv[jj] * S.hinge_axis_loc[jj]))
        print("HINGE %s X %+d deg -> puppet hinge angle %.3f rad, allowed [%.3f, %.3f]" % (c, 30 * sg, ang, S.hlo[jj], S.hhi[jj]))
rvc.dump("touch_diag.json", out)
# angle between the puppet hinge axis and the FK control's local X axis at rest (deg)
R.clear_animation(); R.reset_pose(None); T.set_mode(R, "fk")
import math
for c, j in (("shin_fk.L", "shin_L"), ("shin_fk.R", "shin_R"), ("forearm_fk.L", "farm_L"), ("forearm_fk.R", "farm_R")):
    jj = S.idx[j]; ax_p = S.Q[jj] @ S.hinge_axis_loc[jj]
    xb = np.array(R.ob.data.bones[c].matrix_local)[:3, 0]; xb = R.Rn @ xb
    print("AXIS %s vs puppet %s: %.2f deg" % (c, j, math.degrees(math.acos(min(1, abs(float(ax_p @ xb) / np.linalg.norm(xb)))))))
