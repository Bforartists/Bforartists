# What it is: close-up posed pictures from stored weights, numpy drawing (issue #7356).
# Must never: change stored results or save .blend files.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
sys.path.insert(0, os.path.join(WALLS, "..", "bench"))
import draw
from benchlib import cases as C, poses as PS, metrics as M
W = os.path.join(WALLS, "bench", "results"); O = os.path.join(REV, "bench", "results")
SHOTS = {"arm": ("heavy_arm_touch", "arm_forward90", "DEF-forearm.L.001", "front", (.02, .40, .55, 1.15)), "armup": ("heavy_arm_touch", "arm_up90", "DEF-forearm.L.001", "front", (-.02, .5, .55, 1.6)),
         "pit": ("body_male_realistic", "arm_up90", "DEF-upper_arm.L", "front", (.05, .45, 1.1, 1.75)), "toes": ("body_male_realistic", "ALL-toe", "DEF-toe.L", "top", (0, .28, -.28, .12)),
         "hand": ("hand_closed", "only_index", "DEF-f_index.02.L", None, None)}
for s in args():
    name, pose, bone, view, box = SHOTS[s]; c = C.load(name); bones = c["bones"]; nm = [b["name"] for b in bones]; co = np.vstack([p.co for p in c["pieces"]]); faces, base = [], 0
    for p in c["pieces"]: faces += [[i + base for i in f] for f in p.faces]; base += len(p.co)
    tris = np.array([(f[0], f[i], f[i + 1]) for f in faces for i in range(1, len(f) - 1)]); poses = PS.usable(PS.poses_for(c["kind"]), bones); print("R poses", list(poses))
    if pose == "ALL-toe":
        ops = [("turn", ["DEF-toe.L"], np.cross(np.subtract(bones[nm.index("DEF-toe.L")]["tail"], bones[nm.index("DEF-toe.L")]["head"]), bones[nm.index("DEF-toe.L")]["z_axis"]), 40)]
    else: ops = poses[pose]
    mats = PS.transforms(bones, ops, 1.0, None); imgs = []
    for lab, path in (("today", W + "/native_auto"), ("core", W + "/v_core"), ("walls", W + "/v_surf"), ("gate", O + "/r_gate"), ("full", O + "/r_full")):
        f = path + "/" + name + ".npz"
        if not os.path.exists(f): continue
        z = np.load(f); wt = (z["vi"].astype(np.int64), z["bi"].astype(np.int64), z["w"].astype(float)); w = M.dense(wt, len(co), len(nm)); w /= np.maximum(w.sum(1, keepdims=True), 1e-9); q = PS.skin(co, wt, mats)
        b = None if box is None else (np.array(box[::2]), np.array(box[1::2])); v = view or "side"
        t = tris
        if box is not None:
            u, k = (0, 2) if v == "front" else (0, 1); cen = q[tris].mean(1); t = tris[(cen[:, u] > box[0]) & (cen[:, u] < box[1]) & (cen[:, k] > box[2]) & (cen[:, k] < box[3])]
        im = draw.render(q, t, draw.heat(w[:, nm.index(bone)]), v, 460, b); im = np.pad(im, ((22, 0), (0, 0), (0, 0)), constant_values=255); draw.text(im, 4, 4, lab); imgs.append(im)
    draw.png(os.path.join(REV, "out", "view_%s.png" % s), draw.side_by_side(*imgs))
