"""v5.7 review: plain dot drags of the spine joints (as v5.6), hips pinned, 80 mm sideways and 80 mm forward, window clock: how far do they follow. bforartists -b <copy> --python a_dotdrag.py -- <code> <kind> <out> <tag>"""
import sys, os, json; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, a_common as A
A_ = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A_[:4]
G = A.init(KIND, CODE, OUT); C, R, S = G["C"], G["R"], G["S"]; init = C.snap_all(); up = A.unit(R.up); fwd = A.unit(R.fwd); lat = np.cross(up, fwd)
kids = {j: [c for c in range(S.N) if S.parent[c] == j] for j in range(S.N)}
br = next(j for j in range(1, S.N) if len(kids[j]) >= 3); chain = [br]; j = br
while S.parent[j] > 0: j = S.parent[j]; chain.append(j)
for J in chain:
    for nm, dv in (("side", lat * 0.08), ("fwd", fwd * 0.08)):
        C.restore_all(init); C.pins = {}; C.mem = None; R.vl.update(); C.toggle(S.names[0], "PIN_LOC"); cam = A.Cam(yaw=28); P = A.rigP(); xy = cam.px(P[J])[0]
        o = A.wdrag(cam, xy, A.px_path(xy, cam.px(P[J] + dv)[0], np.random.default_rng(1)), surface=False)
        print(TAG, S.names[J], nm, "dragged", o["dj"], "moved %.1f mm of 80" % o["total_moved_mm"][S.names[J]], "max %.1f" % o["max_moved_mm"], "pops", o["pops"], flush=True)
