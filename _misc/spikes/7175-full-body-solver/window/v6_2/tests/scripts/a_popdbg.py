"""v5.7 review: what flips in the Rigify spine1 skin drag pop: per frame the largest joint step, the chest orientation change, the hands relative to the chest, the kind of call. bforartists -b <copy> --python a_popdbg.py -- <code> rigify <out> <tag>"""
import sys, os, json, math; sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, a_common as A
A_ = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A_[:4]
G = A.init(KIND, CODE, OUT); C, R, S, V57, J = G["C"], G["R"], G["S"], G["V57"], G["J"]
up = A.unit(R.up); fwd = A.unit(R.fwd); lat = np.cross(up, fwd); init = C.snap_all()
sec = OPT = sys.argv[-1] if sys.argv[-1] in S.idx else "spine1"
Jx = S.idx[sec]; C.restore_all(init); C.pins = {}; C.mem = None; R.vl.update(); C.toggle(S.names[0], "PIN_LOC")
cam = A.Cam(yaw=28); pix, hit = A.section_pixel(cam, Jx, t_along=0.45, wmin=0.4)
ev = A.px_path(np.array(pix), cam.px(hit["hit"] + lat * 0.08)[0], np.random.default_rng(1))
# record the chest frame per call by wrapping rigP
rec = []; orig = A.rigP
def rigP2():
    P = orig(); D = R.joint_world()[1]; ch = S.idx[J["chest"]]; rec.append(dict(P=P.copy(), D=D.copy())); return P
A.rigP = rigP2
o = A.wdrag(cam, pix, ev, surface=True)
A.rigP = orig
ch = S.idx[J["chest"]]; prev = None
for k, r in enumerate(rec):
    P, D = r["P"], r["D"]
    if prev is not None:
        st = np.linalg.norm(P - prev["P"], axis=1) * 1e3; j = int(st.argmax())
        rel = {h: float(np.linalg.norm(D[ch].T @ (P[S.idx[J[h]]] - P[ch]) - prev["D"][ch].T @ (prev["P"][S.idx[J[h]]] - prev["P"][ch])) * 1e3) for h in ("hand_L", "hand_R")}
        print(TAG, k, "max step %.1f %s" % (st.max(), S.names[j]), "chest turn %.1f deg" % A.rot_deg(prev["D"][ch], D[ch]), "sec turn %.1f" % A.rot_deg(prev["D"][Jx], D[Jx]), "uarm_L local %.1f" % A.rot_deg(prev["D"][S.parent[S.idx[J['uarm_L']]]].T @ prev["D"][S.idx[J['uarm_L']]], D[S.parent[S.idx[J['uarm_L']]]].T @ D[S.idx[J['uarm_L']]]), "hands vs chest", {a: round(b, 1) for a, b in rel.items()})
    prev = r
