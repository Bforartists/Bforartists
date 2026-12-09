import sys, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import puppet as pp
from drags_gen import character_frame
W = os.path.dirname(HERE)
R = pp.Rig(os.path.join(HERE, "maps", "rigify__biped_light.json"), os.path.join(W, "tmp"))
S = R.S
for mu in (0.003, 0.0):
    solver = R.make_solver(mu=mu)
    R.reset_pose("fk")
    pose0, P, D = R.read_pose()
    print("mu", mu, "read pose rv max", np.abs(pose0.rv).max(), "vs rest P", np.linalg.norm(pose0.P - S.P0, axis=1).max()*1e3)
    pins = R.pins_at(pose0)
    dj = S.idx["hand_R"]
    for step in (0.01, 0.03, 0.1):
        tg = pose0.P[dj] + np.array([step, 0, 0.0])
        p = solver.solve(pose0, pins, (dj, tg))
        mv = np.linalg.norm(p.P - pose0.P, axis=1)*1e3
        print("  drag %.2f m: iters %d joints moved max %.1f mm (%s) hand moved %.1f mm" % (step, p.iters, mv.max(), S.names[int(mv.argmax())], mv[dj]))
