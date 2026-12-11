"""review v5.7 B6: is a bake reproducible? Bake three times in a row (each re-bake removes the last first) and compare the joints per frame; which joint / frame differs.
bforartists -b <copy> --python b_idem.py -- <code> <plain|rigify> <out> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import b_common as B
from b_common import G
import r5
A = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]; OPT = dict(a.split("=", 1) for a in A[4:] if "=" in a); FRESH = OPT.get("fresh") == "1"; PREDRAG = OPT.get("predrag") == "1"
B.init(CODE, KIND, OUT); C, R, S, J, CT, V57 = G["C"], G["R"], G["S"], G["J"], G["CT"], G["V57"]
B.reset(); body = CT["body"]; B.keyctrl(body, 1); B.at(24); r5.move(body, B.lat() * 0.30 - R.up * 0.15); B.keyctrl(body, 24); B.at(1)
B.pin_range(J["foot_L"], 1, 24); B.pin_range(J["foot_R"], 1, 24); B.autokey(False)
FR = list(range(1, 25)); runs = []; P0 = B.series(FR)
if PREDRAG:      # the animator drags the right hand around at frame 12 (and Ctrl+Z's it) before baking
    B.at(12); bpy.ops.ed.undo_push(message="pre"); o = r5.drag(J["hand_R"], R.up * 0.25 + R.fwd * 0.2, n=12); bpy.ops.ed.undo_push(message="drag"); bpy.ops.ed.undo(); G["C"] = C = __import__("puppet_window").CORE; R = C.R; B.at(1)
    P0 = B.series(FR)
for k in range(3):
    if FRESH: C.set_solver(C.solver_name)          # reviewer's probe: a fresh solver object before every bake
    r = V57.bake_pins(C, None, None, 1); runs.append(B.series(FR))
B.at(1); C.mem = None
def cmp(a, b):
    worst = (0, None, None)
    for f in FR:
        d = np.linalg.norm(a[f] - b[f], axis=1) * 1e3; j = int(d.argmax())
        if d[j] > worst[0]: worst = (float(d[j]), f, S.names[j])
    per_frame = [round(float((np.linalg.norm(a[f] - b[f], axis=1) * 1e3).max()), 1) for f in FR]
    return dict(worst_mm=round(worst[0], 2), frame=worst[1], joint=worst[2], per_frame=per_frame)
tl = S.idx[[n for n in S.names if "toe" in n.lower() and ("end" in n.lower() or "tip" in n.lower()) and ("L" in n.split(":")[-1][:5] or n.endswith("_L"))][0]]
res = dict(kind=KIND, toe_joint=S.names[tl], toe_vs_animation_mm={"bake%d" % (k + 1): [round(B.mm(runs[k][f][tl], P0[f][tl]), 1) for f in (1, 2, 6, 12, 24)] for k in range(3)},
           all_joints_vs_animation_frame1_mm={"bake%d" % (k + 1): round(float(np.linalg.norm(runs[k][1] - P0[1], axis=1).max()) * 1e3, 2) for k in range(3)}, bake1_vs_2=cmp(runs[0], runs[1]), bake2_vs_3=cmp(runs[1], runs[2]), bake1_vs_3=cmp(runs[0], runs[2]))
print(TAG, json.dumps(res)); B.dump("b_idem_%s%s%s.json" % (KIND, "_fresh" if FRESH else "", "_predrag" if PREDRAG else ""), res)
