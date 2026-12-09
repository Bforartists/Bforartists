"""Candidate rule: the pelvis position hold (root_w 3) fades to 0 while the drag target goes from 0.95 to 1.05 of the limb's reach
around the chain root of the current pose; inside reach the default is untouched (so drift is unchanged)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rvc
from rvc import np, bpy, pp
R = rvc.rig(); S = R.S; H = R.height; res = {}
LIMB = {}
for lm in R.limbs.values():
    js = [S.idx[n] for n in lm["joints"][:3]]
    LIMB[js[2]] = (js[0], S.rest_len[(js[0], js[1])] + S.rest_len[(js[1], js[2])]); LIMB[js[1]] = (js[0], S.rest_len[(js[0], js[1])])


def drag(targets, dj, pinned, ramp, pose):
    slv = R.make_solver(); sess = pp.DragSession(R, slv, "fk", pinned=pinned).press(pose.copy(), dj); prev = pose.P.copy(); st = []
    for t in targets:
        if ramp and dj in LIMB:
            r, L = LIMB[dj]; f = np.linalg.norm(t - sess.pose.P[r]) / L; a = min(max((f - 0.95) / 0.10, 0.0), 1.0)
            slv.root_w = 3.0 * (1.0 - a * a * (3 - 2 * a))
        p = sess.move(t); st.append(float(np.linalg.norm(p.P - prev, axis=1).max() * 1e3)); prev = p.P.copy()
    return sess, np.array(st)


hj = S.idx["hand_R"]; P0 = R.rest_pose().P; t = np.linspace(0, 1, 200); sm = (t * t * (3 - 2 * t))[:, None]
cases = {"hand forward 0.5 H": (P0[hj] + sm * (R.fwd * 0.5 * H)[None, :], hj, list(R.map["pins"]["default"])),
         "hand up 0.35 H": (P0[hj] + sm * (R.up * 0.35 * H + R.fwd * 0.1 * H)[None, :], hj, list(R.map["pins"]["default"]))}
fj = S.idx["foot_L"]
cases["foot forward 0.4 H"] = (P0[fj] + sm * ((R.fwd * 0.4 + R.up * 0.1) * H)[None, :], fj, ["foot_R"])
for lab, (tg, dj, pins) in cases.items():
    for ramp in (False, True):
        sess, st = drag(tg, dj, pins, ramp, R.rest_pose())
        miss = float(np.linalg.norm(sess.pose.P[dj] - tg[-1]) * 1e3)
        res["%s|%s" % (lab, ramp)] = dict(step_max=float(st.max()), step_median=float(np.median(st)), miss=miss)
        print("RAMP %-20s ramp=%-5s step median %.2f max %.1f mm | miss at end %.1f mm" % (lab, ramp, np.median(st), st.max(), miss), flush=True)
rvc.dump("reach3.json", res)
