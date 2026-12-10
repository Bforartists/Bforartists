import sys, os
exec(open(os.path.dirname(os.path.abspath(__file__)) + "/t_trunk6.py").read().split("rows = {}")[0])
import solve_puppet as SP
DEG = float(os.environ.get("DEG", "18"))
reset(); pose = R.read_pose()[0]; pt = pose.P[CH] + 0.5 * (pose.P[B.j("Neck")] - pose.P[CH]) + FWD * 0.12 * K; off = R.grab_from_world(pose, CH, R.to_world(pt)); c = pose.P[CH]
tgt = rz(pt, c, DEG)
sess = pp.DragSession(R, SOLV, MODE, pinned=[]).press(pose.copy(), CH, pin_specs=hips_pin(), locks=[], authored=False, grab=off)
sess.move(tgt); p = sess.pose
print("DEG", DEG, "stage", SOLV.last.get("stage"), "short", SOLV.last.get("shortfall"), "part", SOLV.last.get("participation"))
for j in SPINE + [B.j("Neck"), B.j("Head"), B.j("LeftShoulder"), B.j("RightShoulder")]:
    print("  ", S.names[j], "rv deg", np.round(np.degrees(p.rv[j]), 1), "(rest frame axes)", "Q cols", )
print("   miss grab mm", np.linalg.norm(pp.DragSession._pt(sess, p) - tgt) / MM)
