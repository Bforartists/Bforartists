"""FK and IK fit through the absolute write (no press base): puppet poses solved from rest by the review's own drags, written with R.fit, joint
distance between rig and puppet. Same poses in every version (same solver)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
import starts as ST
F_, U_ = R.fwd, R.up
rows = []
for mode in ("fk", "ik"):
    for role, g, disp in (("hand_L", J["hand_L"], (0.10 * F_ + 0.05 * U_) * H), ("hips", J["hips"], (-0.08 * U_) * H), ("chest", J["spine3"], (0.06 * F_) * H), ("foot_L", J["foot_L"], (0.06 * U_ + 0.05 * F_) * H)):
        R.clear_animation(); zero(); mode_all(mode); R.vl.update()
        pose = R.read_pose()[0]
        sess = pp.DragSession(R, SLV, mode, pinned=pins_for(g)).press(pose.copy(), g); t0 = sess.pose0.P[g].copy()
        for k in np.linspace(0, 1, 21)[1:]: sess.move(t0 + disp * k)
        R.clear_base(); zero(); mode_all(mode); R.vl.update()
        fr = R.fit(sess.pose, mode)
        P, _ = joints(); d = np.linalg.norm(P - sess.pose.P, axis=1) * 1e3
        rows.append(dict(mode=mode, role=role, joint_max_mm=float(d.max()), joint=S.names[int(d.argmax())], updates=fr["updates"], P=P.tolist()))
        log("FIT %s %-6s joint max %.4f mm (%s), updates %d" % (mode, role, d.max(), S.names[int(d.argmax())], fr["updates"]))
dump("fit_%s.json" % VERD, dict(rows=rows))
