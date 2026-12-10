"""Q4: the same drag repeated (tester: first drag of a session differs from its repeats by 4.6 mm in the stored state). Repeats of one hand drag with the window pattern, then the
same through move() (exact, no clock), each from reset. Records release info, steps, coalesced events, and the mesh difference to the first repeat.
bforartists -b <blend> --python rep.py -- <map> <out.json> - [n=4]"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import drg as G
import numpy as np
R, S, IJ, MM = G.R, G.S, G.IJ, G.MM
n = int(G.OPT.get("n", 4)); out = dict(window=[], exact=[], warm=[])
def reset(): R.clear_animation(); R.reset_pose(None); R.vl.update()
JN = G.OPT.get("j", "hand_end_R"); HEAD = JN == "head_end"
def events(drop=-1):
    a = G.pt(JN); rng = np.random.default_rng(5); m = 1.0 * G.K
    off = (0.10 * G.FWD - 0.12 * G.UP) if HEAD else (0.3 * G.UP + 0.3 * G.FWD)
    ev = G.hand_events(a, [a + off * m], rng)
    if drop >= 0:
        mv = [i for i, e in enumerate(ev) if e[0] == "mv"]; ev = [e for i, e in enumerate(ev) if i != mv[drop]]
    return ev
meshes = []
for k in range(n):
    reset(); r, sess = G.run_drag(JN, events(), pins=G.HB); X = G.mesh_world(); meshes.append(X)
    rr = dict(k=k, steps=r["steps"], release=r["release"], miss=r["miss_mm"], vs_first_mm=round(float(np.linalg.norm(X - meshes[0], axis=1).max() * 1e3), 3), iters=list(map(int, sess.iters[:6])), n_sub=sess.n_substeps)
    out["window"].append(rr); print("WIN", rr, flush=True)
# exact: same targets through move() (no clock), from reset each time
mx = []
for k in range(3):
    reset(); pose = R.read_pose()[0]; dj = IJ[JN]
    sess = G.pp.DragSession(R, G.SOLV, "keep").press(pose.copy(), dj, pin_specs=[dict(joint="hips", kind="both")], authored=False)
    for e in events(drop=(-1 if k == 0 else 5 * k)):
        if e[0] == "mv": sess.move(G.R.to_puppet(e[1]))
    sess.write_step(); sess.release(); X = G.mesh_world(); mx.append(X)
    rr = dict(k=k, vs_first_mm=round(float(np.linalg.norm(X - mx[0], axis=1).max() * 1e3), 3), vs_window_first_mm=round(float(np.linalg.norm(X - meshes[0], axis=1).max() * 1e3), 3), vs_window_last_mm=round(float(np.linalg.norm(X - meshes[-1], axis=1).max() * 1e3), 3))
    out["exact"].append(rr); print("EXACT", rr, flush=True)
json.dump(out, open(G.OUT, "w"), indent=1, default=str)
