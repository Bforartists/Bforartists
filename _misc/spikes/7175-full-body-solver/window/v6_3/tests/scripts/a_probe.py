import sys, os, json; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, a_common as A
A_ = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A_[:4]
G = A.init(KIND, CODE, OUT); C, R, S, J, V57 = G["C"], G["R"], G["S"], G["J"], G["V57"]
cam = A.Cam(yaw=28); P = C.joint_positions()
for k in ("chest", "hips", "uarm_R", "head"):
    j = S.idx[J[k]]
    for ta in (0.2, 0.45, 0.7):
        pix, hit = A.section_pixel(cam, j, t_along=ta)
        if pix is None: print(k, ta, "none"); continue
        m = V57.main_child(S, j); a0 = hit["hit"] - P[j]; L = P[m] - P[j]; ll = np.linalg.norm(L); t = a0 @ L / ll**2; perp = np.linalg.norm(a0 - t * L)
        pl = V57.plan_surface(S, P, j, hit["hit"], "auto")
        print(TAG, k, ta, "main", S.names[m], "bone len %.3f" % ll, "t %.2f perp %.3f" % (t, perp), pl["kind"], "|a0| %.3f" % np.linalg.norm(a0))
