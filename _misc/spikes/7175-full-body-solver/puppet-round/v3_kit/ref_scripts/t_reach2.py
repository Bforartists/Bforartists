"""Knee drag out and back as two drags (200 moves each), steps; and drift of the candidate rule root_w 0 (pelvis position free)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rvc
from rvc import np, bpy, pp
R = rvc.rig(); S = R.S; H = R.height; res = {}


def solver(root_w=None):
    return R.make_solver() if root_w is None else R.make_solver(root_w=root_w)


for rw in (None, 0.0, 0.3):
    for name in ("knee", "reach", "crouch"):
        sc = R.scenario(name, 0.5, steps=200); slv = solver(rw); pose = R.rest_pose(); steps = []; where = []
        for legi, tg in enumerate((sc["targets"], sc["targets"][::-1])):
            sess = pp.DragSession(R, slv, "fk", pinned=sc["pinned"]).press(pose, sc["drag_joint"]); prev = pose.P.copy()
            for k, t in enumerate(tg):
                p = sess.move(t); steps.append(float(np.linalg.norm(p.P - prev, axis=1).max() * 1e3)); where.append((legi, k)); prev = p.P.copy()
            pose = sess.pose
        st = np.array(steps); i = int(st.argmax())
        res["smooth|%s|%s" % (rw, name)] = dict(median=float(np.median(st)), max=float(st.max()), where=where[i])
        print("SMOOTH root_w=%s %-6s step median %.2f max %.1f mm at leg %d move %d" % (rw, name, np.median(st), st.max(), where[i][0], where[i][1]), flush=True)

# drift with the pelvis position free, posed start crouch:0.4, 200 cycles
import t_drift as D
for rw in (None, 0.0):
    slv = solver(rw); p0 = D.start_pose("crouch:0.4")
    for role in ("hand", "hips", "foot", "chest"):
        dj, pinned, disp = D.job(role); base = p0.P[dj].copy(); pose = p0.copy()
        for c in range(200):
            pose = D.leg(slv, pose, dj, pinned, base + disp).pose; pose = D.leg(slv, pose, dj, pinned, base).pose
        res["drift|%s|%s" % (rw, role)] = D.dev(pose, p0)
        print("DRIFT root_w=%s crouch:0.4 %-5s c200 %.1f mm" % (rw, role, D.dev(pose, p0)), flush=True)
rvc.dump("reach2.json", res)
