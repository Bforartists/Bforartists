"""Single-feature starts, then touch and real drags (see t_family_starts.py for the starts). PUPPET_DIAG=nolimits opens the puppet limits (diagnosis)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
from t_family_starts import FAM

F_, U_ = R.fwd, R.up
DRAGS = dict(hand_L=(J["hand_L"], (0.07 * F_ + 0.03 * U_) * H), hand_R=(J["hand_R"], (0.06 * F_ - 0.02 * U_) * H), hips=(J["hips"], (-0.05 * U_ + 0.015 * F_) * H),
             chest=(J["spine3"], (0.10 * F_ - 0.02 * U_) * H), foot_L=(J["foot_L"], (0.04 * U_ + 0.04 * F_) * H))

args = sys.argv[sys.argv.index("--") + 1:]
sel = args[0].split(",") if args and args[0] != "all" else list(FAM)
rows = []
for name in sel:
    R.clear_animation(); zero(); sc.frame_set(1); FAM[name](); R.vl.update(); s0 = snap(); cl = clamp_deg()
    # touch, all grabs
    M0 = mesh(); wt = (0.0, None)
    for g in GRABS:
        restore(s0); touch(g); d = mm(M0, mesh())
        if d > wt[0]: wt = (d, S.names[g])
    restore(s0)
    P0, _ = joints(); rd = R.read_pose()[0]; a = P0[J["spine2"]] - rd.P[J["spine2"]]
    row = dict(start=name, clamp_deg=cl[0], clamp_joint=cl[1], touch_mesh_mm=wt[0], touch_grab=wt[1], anchor_offset_at_press_mm=float(np.linalg.norm(a) * 1e3), drags={})
    for role, (g, disp) in DRAGS.items():
        restore(s0); r = drag_measure(g, disp, pinned=pins_for(g)); row["drags"][role] = r
    restore(s0)
    rows.append(row)
    log("FAM %-30s clamp %6.1f %-7s anchor offset %6.2f mm | touch %.4f mm | " % (name, cl[0], cl[1], row["anchor_offset_at_press_mm"], wt[0]) +
        " | ".join("%s miss %.1f (pup %.1f) pin %.2f gap %.1f" % (k, v["miss_mm"], v["puppet_miss_mm"], v["pinned_moved_mm"], v["rig_vs_puppet_change_mm"]) for k, v in row["drags"].items()))
dump("family_%s.json" % VERD, dict(rows=rows))
