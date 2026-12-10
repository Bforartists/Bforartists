"""diagnosis: which bones change at frame 31 after a 0.1 mm keyed hand drag at frame 16 (euler_fk case); sequential sweeps as t_keyed does"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
from t_keyed_build import *

case = ARGS[0] if ARGS else "euler_fk"
def bones_seq():
    out = {}
    for f in FR:
        sc.frame_set(f); upd(); out[f] = ({p.name: np.array(p.matrix) for p in PB}, mesh())
    return out
build(case); A = bones_seq(); A2 = bones_seq()
log("repeat sweep: worst mesh per frame", max(mm(A[f][1], A2[f][1]) for f in FR))
build(case); A3 = bones_seq()
log("rebuild sweep: worst mesh per frame", max((mm(A[f][1], A3[f][1]), f) for f in FR))
build(case); sc.frame_set(16); upd()
drag_measure("hand", size_m=0.0001, key=True)
B = bones_seq()
wf = max((mm(A[f][1], B[f][1]), f) for f in FR); log("after tiny drag worst mesh", wf)
f = wf[1]
d = sorted(((float(np.linalg.norm(B[f][0][n][:3, 3] - A[f][0][n][:3, 3]) * 1e3), rot_deg(A[f][0][n], B[f][0][n]), n) for n in A[f][0]), reverse=True)
for x in d[:12]: log("f%d %8.3f mm %8.3f deg %s" % ((f,) + x))
d2 = sorted(((rot_deg(A[f][0][n], B[f][0][n]), n) for n in A[f][0]), reverse=True)
for x in d2[:12]: log("turn %8.3f deg %s" % x)
sc.frame_set(f); upd()
for c in ("c_arm_fk.r", "c_head.x", BODY, "c_spine_01.x", "c_spine_02.x", "c_neck.x", "c_root.x", "c_shoulder.r"):
    log(c, [round(math.degrees(v), 3) for v in PB[c].rotation_euler], [round(v * 1e3, 3) for v in PB[c].location])
# same frame reached directly (no sequence)
sc.frame_set(1); upd(); sc.frame_set(f); upd(); m_direct = mesh()
log("frame %d reached directly vs in sequence after the drag: %.3f mm; vs before %.3f mm" % (f, mm(m_direct, B[f][1]), mm(m_direct, A[f][1])))
