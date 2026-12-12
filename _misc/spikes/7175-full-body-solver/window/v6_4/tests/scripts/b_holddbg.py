"""review v5.7 B7 probe: is the holder result in the range the same whatever frame the playback came from (IK evaluation order), and per-frame knee difference to the puppet's solve, ramp 0 vs 4.
bforartists -b <copy> --python b_holddbg.py -- <code> <plain|tube> <out> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import b_common as B
from b_common import G
import r5
A = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]; OPT = dict(a.split("=", 1) for a in A[4:] if "=" in a); ORDER = [int(x) for x in OPT.get("order", "0,4").split(",")]; NOREF = OPT.get("noref") == "1"
B.init(CODE, KIND, OUT); C, R, S, J, CT, V57 = G["C"], G["R"], G["S"], G["J"], G["CT"], G["V57"]
TUBE = KIND == "tube"; body = CT["body"]; PINJ = [J["tip"]] if TUBE else [J["foot_L"], J["foot_R"]]; MID = [S.idx["t06"], S.idx["t09"]] if TUBE else [S.idx[J["knee_L"]], S.idx[J["knee_R"]]]
def scene():
    B.reset("fk"); B.keyctrl(body, 1); B.at(24); r5.move(body, (B.lat() * 0.25) if TUBE else (B.lat() * 0.30 - R.up * 0.15)); B.keyctrl(body, 24); B.at(1)
    for jn in PINJ: B.pin_range(jn, 3, 20)
    B.autokey(False); B.at(1)
scene(); V57.bake_pins(C, None, None, 1); ref = B.series(range(1, 31)); V57.remove_baked(C)
if NOREF: scene(); ref0 = B.series(range(1, 31))
out = dict(kind=KIND)
for ki, ramp in enumerate(ORDER):
    scene(); V57.hold_pins(C, "HOLDERS", ramp=ramp)
    fw = B.series(range(1, 31))                                     # forward playback 1..30
    bw = {};
    for f in range(30, 0, -1): B.at(f); bw[f] = B.P_()              # backward 30..1
    jumps = {}
    for f in (5, 10, 15, 20):
        B.at(30); B.at(f); a = B.P_(); B.at(f - 1); B.at(f); b = B.P_(); jumps[f] = round(float(np.linalg.norm(a - b, axis=1).max()) * 1e3, 2)
    out["run %d ramp %d" % (ki, ramp)] = dict(knee_vs_anim_frame3_mm=round(float(np.linalg.norm(fw[3][MID] - ref0[3][MID], axis=1).max()) * 1e3, 1) if NOREF else None, mid_diff_per_frame=[(f, round(float(np.linalg.norm(fw[f][MID] - ref[f][MID], axis=1).max()) * 1e3, 1)) for f in range(3, 21)],
                                  forward_vs_backward_worst_mm=round(max(float(np.linalg.norm(fw[f] - bw[f], axis=1).max()) for f in fw) * 1e3, 2), same_frame_from_30_vs_from_prev_mm=jumps,
                                  ik_solver=R.ob.pose.ik_solver)
    V57.remove_holders(C)
print(TAG, json.dumps(out)); B.dump("b_holddbg_%s_%s.json" % (KIND, "_".join(map(str, ORDER))), out)
