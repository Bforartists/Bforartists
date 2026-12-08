import sys, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import puppet as pp
W = os.path.dirname(HERE)
R = pp.Rig(os.path.join(HERE, "maps", "rigify__biped_light.json"), os.path.join(W, "tmp"))
pb = R.pb
np.set_printoptions(precision=3, suppress=True)
for n in ("hand_ik.R", "MCH-hand_ik.parent.R", "foot_ik.L", "MCH-foot_ik.parent.L"):
    print(n, "R4 rot\n", R.R4[n][:3, :3], "\n posed rot\n", np.array(pb[n].matrix)[:3, :3])
p = pb["hand_ik.R"]
for loc in ((0.1, 0, 0), (0, 0.1, 0), (0, 0, 0.1)):
    p.location = loc; R.vl.update()
    print("loc", loc, "-> head delta", np.array(p.head) - np.array(R.bones["hand_ik.R"].head_local), "rb@loc", R.R4["hand_ik.R"][:3,:3] @ np.array(loc))
p.location = (0,0,0)
p = pb["foot_ik.L"]
for loc in ((0.1, 0, 0), (0, 0.1, 0), (0, 0, 0.1)):
    p.location = loc; R.vl.update()
    print("foot loc", loc, "-> head delta", np.array(p.head) - np.array(R.bones["foot_ik.L"].head_local), "rb@loc", R.R4["foot_ik.L"][:3,:3] @ np.array(loc))
