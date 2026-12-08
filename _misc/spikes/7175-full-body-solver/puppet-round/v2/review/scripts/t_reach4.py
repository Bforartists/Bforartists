"""Is the jump a step-size effect? Each mouse move split into n sub-targets (the solver runs n times per move)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rvc
from rvc import np, bpy, pp
R = rvc.rig(); S = R.S; H = R.height; res = {}
hj = S.idx["hand_R"]; P0 = R.rest_pose().P; t = np.linspace(0, 1, 200); sm = (t * t * (3 - 2 * t))[:, None]
for lab, disp in (("hand up 0.35 H", R.up * 0.35 * H + R.fwd * 0.1 * H), ("hand forward 0.5 H", R.fwd * 0.5 * H)):
    tg = P0[hj] + sm * disp[None, :]
    for n in (1, 5, 20):
        for it in (15, 60):
            slv = R.make_solver(max_iter=it); sess = pp.DragSession(R, slv, "fk").press(R.rest_pose(), hj); prev = sess.pose.P.copy(); last = sess.pose.P[hj].copy(); st = []
            for x in tg:
                for k in np.linspace(0, 1, n + 1)[1:]: sess.move(last + (x - last) * k)
                last = x.copy(); st.append(float(np.linalg.norm(sess.pose.P - prev, axis=1).max() * 1e3)); prev = sess.pose.P.copy()
            st = np.array(st); res["%s|%d|%d" % (lab, n, it)] = float(st.max())
            print("SUBSTEP %-20s n=%2d max_iter=%2d step max %.1f mm (move %d), miss %.1f mm" % (lab, n, it, st.max(), int(st.argmax()), np.linalg.norm(sess.pose.P[hj] - tg[-1]) * 1e3), flush=True)
rvc.dump("reach4.json", res)
