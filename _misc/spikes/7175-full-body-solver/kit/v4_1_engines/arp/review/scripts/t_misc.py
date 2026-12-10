"""Checks of the 'not fixed' and 'worse' attributions with own starts. usage: run.sh <ver> <tag> t_misc.py
  fit    : absolute FK fit (no press base) of solved puppet poses: joint position error and angle error (the kit's FK fit measure, own code)
  switch : in-between IK/FK switch values, hand and hips drags
  scale  : c_root.x scaled 1.2, hips and foot drags
  clamp  : shin FK control turned 200 deg (knee folded past the puppet's hinge range), hips drag
  reach  : IK foot target moved below the straight leg's reach, hips drag: pinned foot against the gap at press; auto_stretch 1"""
import os, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *

out = {}


def fit_err(pose):
    P, D = R.joint_world(); S_ = R.S
    pe = float(np.linalg.norm(P - pose.P, axis=1).max() * 1e3)
    ae = max(pp.rot_angle_deg(D[i], pose.W[i]) for i in range(S_.N) if not S_.is_end[i])
    aj = max(((pp.rot_angle_deg(D[i], pose.W[i]), S_.names[i]) for i in range(S_.N) if not S_.is_end[i]))[1]
    return pe, ae, aj


# ---- fit: solve without writing, then the absolute write (base None), as the kit's fit step does
rows = []
for d in ("hand", "hips", "chest", "foot"):
    for start in ("rest", "twist"):
        try:
            zero(); set_limbs(1, 1)
            if start == "twist": rot("c_arm_fk.r", 1, 30); rot("c_thigh_fk.l", 1, 25); rot("c_arm_fk.l", 1, -20)
            upd()
            pose0 = R.read_pose()[0]; jn, dfun = DRAGS[d]; g = J[jn]
            sess = pp.DragSession(R, SLV, "fk").press(pose0.copy(), g); t0 = sess.pose0.P[g].copy()
            for k in np.linspace(0, 1, 11)[1:]: sess.move(t0 + dfun() * k)
            R.clear_base(); pose = sess.pose
            fr = R.fit(pose, "fk"); pe, ae, aj = fit_err(pose)
            rows.append(dict(drag=d, start=start, pos_err_mm=pe, ang_err_deg=ae, ang_joint=aj, updates=fr["updates"]))
            log("fit %-5s %-5s pos %.4f mm ang %.3f deg (%s)" % (d, start, pe, ae, aj))
        except Exception:
            traceback.print_exc()
out["fit"] = rows


def run_drags(name, setup, drags=("hand", "hips"), **kw):
    rr = []
    for d in drags:
        try:
            zero(); setup(); upd()
            r = drag_measure(d, **kw); r.pop("final_P", None); r["start"] = name; rr.append(r)
            log("%-22s %-5s miss %7.2f pup %7.2f pinned %7.2f clamp %6.1f %-7s gaps %s" % (name, d, r["miss_mm"], r["puppet_miss_mm"], r["pinned_moved_mm"], r["clamp_deg"], r["clamp_joint"],
                {k: round(v, 1) for k, v in r["reach_gap_mm_at_press"].items() if v > 0.5}))
        except Exception:
            traceback.print_exc()
    return rr


sw = []
for v in (1.0, 0.75, 0.5, 0.25, 0.0):
    sw += run_drags("arms_switch_%.2f" % v, lambda v=v: (set_limbs(v, 1)), drags=("hand",))
for v in (0.0, 0.3, 0.7, 1.0):
    sw += run_drags("legs_switch_%.2f_ikpose" % v, lambda v=v: (set_limbs(1, 0), ik_pose(), set_limbs(1, v)), drags=("hips",))
out["switch"] = sw
out["scale"] = run_drags("root_scaled_1.2", lambda: (set_limbs(1, 1), setattr(PB["c_root.x"], "scale", (1.2, 1.2, 1.2))), drags=("hips", "foot"))
out["clamp"] = run_drags("shin_fk_r_200", lambda: (set_limbs(1, 1), rot("c_leg_fk.r", 2, 200)), drags=("hips", "hand"))
out["clamp"] += run_drags("shin_fk_r_m200", lambda: (set_limbs(1, 1), rot("c_leg_fk.r", 2, -200)), drags=("hips",))
rc = []
for mmv in (20, 60, 143):
    rc += run_drags("ik_foot_down_%d" % mmv, lambda mmv=mmv: (set_limbs(0, 0), loc_world("c_foot_ik.l", -mmv * 0.001 * UP)), drags=("hips",))
    rc += run_drags("ik_foot_down_%d_autostretch" % mmv, lambda mmv=mmv: (set_limbs(0, 0), loc_world("c_foot_ik.l", -mmv * 0.001 * UP), PB["c_foot_ik.l"].__setitem__("auto_stretch", 1.0), tag_pose()), drags=("hips",))
out["reach"] = rc
dump("misc_%s.json" % TAG, out)
log("done")
