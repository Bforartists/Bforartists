import sys, os, time
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5/code")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5/code/solver"))
import bpy, numpy as np
import puppet as pp
R = pp.Rig((__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5/code/maps/rigify__biped_light.json"), os.environ["TEMP"]); S = R.S
R.reset_pose("fk"); R.vl.update()
print("masses", {S.names[i]: round(float(m), 3) for i, m in enumerate(R.joint_masses()) if m > 0.03}, "sum", R.joint_masses().sum())
st = pp.SP.derive_stages(S, R.up); print("stages", [S.names[j] for j in st["g2"]], [S.names[j] for j in st["g3"]], [S.names[j] for j in st["g4"]], sorted(S.names[j] for j in st["trunk_set"]))
old = R.make_solver(); plus = R.make_solver("press_e+"); pup = R.make_solver("puppet")
for name in ("reach", "crouch", "step"):
    sc = R.scenario(name, 0.5)
    outs = {}
    for lab, sl in (("old", old), ("plus", plus), ("puppet", pup)):
        t0 = time.perf_counter(); pose, pins, ms, _ = pp.solve_drag(R, sl, sc, mode="fk"); outs[lab] = pose
        print(name, lab, "miss %.2f mm pins %.2f mm  %.1f ms/move  stage %s" % (np.linalg.norm(pose.P[sc["drag_joint"]] - sc["targets"][-1]) * 1e3, max([np.linalg.norm(pose.P[j] - p) * 1e3 for j, p in pins] or [0]), np.mean(ms), (sl.stage_used[-1] if hasattr(sl, "stage_used") else "-")))
    print(name, "plus vs old max joint diff", np.abs(outs["plus"].P - outs["old"].P).max())
# pins and locks API through a session
pose = R.read_pose()[0]; j = S.idx["hand_R"]
sess = pp.DragSession(R, pup, "fk", pinned=[]).press(pose.copy(), j)
sess.set_pin("toe_L", "loc", along=("toe_end_L", 0.0)); sess.set_pin("foot_L", "rot"); sess.set_lock("neck", stop=True, rot=True)
print("extra", {k: ([S.names[x] for x in v] if isinstance(v, list) else v) for k, v in sess.extra.items()}, "pins", len(sess.pins))
t0 = pose.P[j].copy()
for k in np.linspace(0, 1, 11)[1:]: sess.move(t0 + R.fwd * 0.05 * R.height * k)
print("session ok", np.linalg.norm(sess.pose.P[j] - (t0 + R.fwd * 0.05 * R.height)) * 1e3)
