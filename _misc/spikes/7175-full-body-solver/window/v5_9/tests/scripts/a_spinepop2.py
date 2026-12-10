"""v5.7 review: the Mixamo spine2 skin drag pop of the regression sweep, with the window clock and hand-like mouse paths (3 seeds, auto and twist), hips pinned. bforartists -b <copy> --python a_mixpop.py -- <code> mixamo <out> <tag>"""
import sys, os, json, math; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, a_common as A
A_ = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A_[:4]
G = A.init(KIND, CODE, OUT); C, R, S, V57 = G["C"], G["R"], G["S"], G["V57"]
up = A.unit(R.up); fwd = A.unit(R.fwd); lat = np.cross(up, fwd); init = C.snap_all(); res = {}; MODE0 = os.environ.get("A_MODE0", "auto")
kids = {j: [c for c in range(S.N) if S.parent[c] == j] for j in range(S.N)}
br = next(j for j in range(1, S.N) if len(kids[j]) >= 3); chain = []; j = br
while S.parent[j] > 0: j = S.parent[j]; chain.append(j)
for J in chain:
    sec = S.names[J]
    for seed in (1, 2, 3):
        for dist in (0.08, 0.15):
            C.restore_all(init); C.pins = {}; C.tracks = {}; C.mem = None; R.vl.update(); C.toggle(S.names[0], "PIN_LOC")
            cam = A.Cam(yaw=28); pix, hit = A.section_pixel(cam, J, t_along=0.45, wmin=0.4)
            if pix is None: print(TAG, sec, "no pixel"); break
            ev = A.px_path(np.array(pix), cam.px(hit["hit"] + lat * dist)[0], np.random.default_rng(seed)); o = A.wdrag(cam, pix, ev, surface=True, mode0=MODE0)
            k = "%s seed %d %d mm" % (sec, seed, dist * 1000); res[k] = A.clean(o)
            print(TAG, k, o.get("plan_kind"), "lever", o.get("lever"), "pops", o["pops"], o["pop_list"][:3], "slip", o["slip_worst_mm"], "pin", o["pin_moved_vs_press_mm"], "angle", o["angle_last"], flush=True)
A.dumpj("a_spinepop_%s_%s.json" % (KIND, MODE0), res)
