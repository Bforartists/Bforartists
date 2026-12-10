"""review v5.7 B6/B7 probe: the knee at the first frame of a range: clean scene, after a bake + Remove, after holders + Remove. Which state is the animation?
bforartists -b <copy> --python b_leak.py -- <code> <plain> <out> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import b_common as B
from b_common import G
import r5
A = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
B.init(CODE, KIND, OUT); C, R, S, J, CT, V57 = G["C"], G["R"], G["S"], G["J"], G["CT"], G["V57"]
body = CT["body"]; PINJ = [J["foot_L"], J["foot_R"]]; K = [S.idx[J["knee_L"]], S.idx[J["knee_R"]]]; FT = [S.idx[j] for j in PINJ]
legs = [CT[k] for k in ("thigh_L", "shin_L", "foot_L", "thigh_R", "shin_R", "foot_R")]
def scene():
    B.reset("fk"); B.keyctrl(body, 1); B.at(24); r5.move(body, B.lat() * 0.30 - R.up * 0.15); B.keyctrl(body, 24); B.at(1)
    for jn in PINJ: B.pin_range(jn, 3, 20)
    B.autokey(False); B.at(1)
def st(lbl):
    B.at(3); P = B.P_(); ch = {c: [round(x, 4) for x in R.pb[c].rotation_quaternion] for c in legs[:2]}; return lbl, P, ch
rows = []
scene(); rows.append(st("clean 1")); scene(); rows.append(st("clean 2"))
V57.bake_pins(C, None, None, 1); rows.append(st("baked")); B.at(1); frame_at_remove = bpy.context.scene.frame_current
B.at(25); V57.remove_baked(C); rows.append(st("after Remove (pressed at 25), no reset"))
scene(); rows.append(st("scene() after bake+Remove"))
V57.hold_pins(C, "HOLDERS", ramp=0); rows.append(st("holders")); V57.remove_holders(C); rows.append(st("after remove holders"))
scene(); rows.append(st("scene() after holders"))
base = rows[0][1]
out = [dict(state=l, knee_vs_clean1_mm=round(float(np.linalg.norm(P[K] - base[K], axis=1).max()) * 1e3, 1), feet_vs_clean1_mm=round(float(np.linalg.norm(P[FT] - base[FT], axis=1).max()) * 1e3, 1), thigh_shin_L_quat=ch) for l, P, ch in rows]
for o in out: print(TAG, json.dumps(o))
B.dump("b_leak_%s.json" % KIND, out)
