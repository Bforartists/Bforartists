import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rvc
from rvc import np, bpy, pp
R = rvc.rig(); S = R.S
R.reset_pose("fk"); R.update()
orig = R._same_basis
log = []
def sb(name, B, *a, **k):
    p = R.pb[name]; cur = R._basis_rot(name); d = cur.T @ B[:3, :3]
    ang = math.acos(max(-1, min(1, (np.trace(d) - 1) / 2))); dl = float(np.linalg.norm(B[:3, 3] - np.array(p.location)))
    r = orig(name, B, *a, **k); log.append((name, ang, dl, r)); return r
R._same_basis = sb
pose = R.read_pose()[0]; slv = R.make_solver()
sess = pp.DragSession(R, slv, "keep").press(pose.copy(), S.idx["hips"]); sess.move(sess.pose0.P[S.idx["hips"]].copy()); sess.write_step(); sess.release()
print("DBG changed", sorted(R.changed)[:10], len(R.changed), "filter", R.pending_key_filter[1], len(R.pending_key_filter[0]))
for n, a, d, r in sorted(log, key=lambda t: -t[1])[:6]: print("DBG", n, a, d, r)
