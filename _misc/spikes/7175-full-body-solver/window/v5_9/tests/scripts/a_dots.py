"""v5.7 review: how far apart the joint dots are on screen (emulated default view: 1400 x 900 region, 50 mm lens, the character 75 % of the height; and a close view at 150 %), against the 18 px dot radius of v5.7 (90 px in v5.6).
bforartists -b <copy> --python a_dots.py -- <code> <kind> <out> <tag>"""
import sys, os, json; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, a_common as A
A_ = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A_[:4]
G = A.init(KIND, CODE, OUT); C, R, S = G["C"], G["R"], G["S"]; res = dict(kind=KIND, joints=S.N, height_m=float(R.height_world), views={})
P = C.joint_positions()
for fill in (0.75, 1.5):
    for yaw in (0, 28, 90):
        cam = A.Cam(yaw=yaw, fill=fill); X = cam.px(P); D = np.linalg.norm(X[:, None] - X[None], axis=2); np.fill_diagonal(D, 1e9); nn = D.min(1)
        res["views"]["fill %.2f yaw %d" % (fill, yaw)] = dict(nn_px_median=round(float(np.median(nn)), 1), nn_px_min=round(float(nn.min()), 1), under_36px=int((nn < 36).sum()), under_18px=int((nn < 18).sum()),
            closest=[(S.names[j], S.names[int(D[j].argmin())], round(float(nn[j]), 1)) for j in np.argsort(nn)[:6]], px_per_100mm=round(float(np.linalg.norm(cam.px(P[0] + A.unit(R.up) * 0.1) - cam.px(P[0]))), 1))
        print(TAG, fill, yaw, json.dumps(res["views"]["fill %.2f yaw %d" % (fill, yaw)]), flush=True)
A.dumpj("a_dots_%s.json" % KIND, res)
