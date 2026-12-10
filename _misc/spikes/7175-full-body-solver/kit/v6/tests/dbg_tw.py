import sys, os
exec(open(os.path.dirname(os.path.abspath(__file__)) + "/t_trunk6.py").read().split("rows = {}")[0])
reset(); pose = R.read_pose()[0]; pt = pose.P[CH] + 0.5 * (pose.P[B.j("Neck")] - pose.P[CH]) + FWD * 0.12 * K; off = R.grab_from_world(pose, CH, R.to_world(pt)); c = pose.P[CH]
tg = smooth(pt, rz(pt, c, 40), 40)
sess = pp.DragSession(R, SOLV, MODE, pinned=[]).press(pose.copy(), CH, pin_specs=hips_pin(), locks=[], authored=False, grab=off)
prev = R.joint_world()[0]
for k, t in enumerate(tg):
    sess.step(R.to_world(t)); P, D = R.joint_world(); mv = np.linalg.norm(P - prev, axis=1) / MM; prev = P
    print("F", k, "maxmove %.1f at %s" % (mv.max(), S.names[int(mv.argmax())]), "stage", SOLV.last.get("stage"), "short", [round(x, 2) for x in SOLV.last.get("shortfall", [])], "part", [round(x, 3) for x in SOLV.last.get("participation", [])], "tw", round(signed_twist(D[CH], UP), 1), flush=True)
