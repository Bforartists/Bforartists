"""Review diagnostic: why does the press-prior solver drift on the hips cycle? Per solve: iterations, rejected steps, capped, pin error, prior distance."""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import bpy
import rv
from rv import pp
from drags_gen import character_frame
from skel import log_b, exp_b
R = pp.Rig(rv.MAP, os.path.join(HERE, "tmp")); S = R.S
fwd, lat, up = character_frame(S); H = R.height
for sname, slv in (("rest", R.make_solver()), ("mu0", R.make_solver(mu=0.0)), ("press", rv.make_ref_solver(R))):
    pose = R.rest_pose(); pins = R.pins_at(pose); base = S.P0[0].copy(); disp = -up * 0.04 * H
    for c in range(3):
        for leg in ("out", "back"):
            tg0 = pose.P[0].copy(); tg1 = base + disp if leg == "out" else base
            if sname == "press": slv.ref = pose.rv.copy()
            info = []
            for k in np.linspace(0, 1, 6)[1:]:
                pose = slv.solve(pose, pins, (0, tg0 + (tg1 - tg0) * k))
                info.append((pose.iters, pose.info.get("rejected"), pose.info.get("capped")))
            pin = max(np.linalg.norm(pose.P[j] - p) for j, p in pins) * 1e3
            hd = np.linalg.norm(pose.P - S.P0, axis=1).max() * 1e3 if leg == "back" else float("nan")
            # which joints rotated most vs rest
            ang = np.degrees(np.linalg.norm(pose.rv, axis=1)); top = np.argsort(-ang)[:4]
            print("DIAG %-5s c%d %-4s its/rej/capped %s | pin %.3f mm | dist from rest %.1f mm | top joint angles %s" % (
                sname, c + 1, leg, info, pin, hd, [(S.names[i], round(float(ang[i]), 1)) for i in top]), flush=True)
