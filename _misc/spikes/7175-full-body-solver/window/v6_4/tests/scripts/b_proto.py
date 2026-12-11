"""review v5.7 B7: clean, one method per process order (no bake removed before a measurement): holders ramp 4 and the reviewer's prototype (FK keyed from the puppet's solve at the range ends + holders, ramp 0 / 4);
the puppet's solve (bake) last, as the reference. bforartists -b <copy> --python b_proto.py -- <code> <plain|tube> <out> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import b_common as B
from b_common import G
import r5
A = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]; OPT = dict(a.split("=", 1) for a in A[4:] if "=" in a)
B.init(CODE, KIND, OUT); C, R, S, J, CT, V57 = G["C"], G["R"], G["S"], G["J"], G["CT"], G["V57"]
TUBE = KIND == "tube"; body = CT["body"]; PINJ = [J["tip"]] if TUBE else [J["foot_L"], J["foot_R"]]; MID = [S.idx["t06"], S.idx["t09"]] if TUBE else [S.idx[J["knee_L"]], S.idx[J["knee_R"]]]
FR = list(range(1, 31)); a, b = 3, 20; j0 = S.idx[PINJ[0]]
def scene():
    B.reset("fk"); B.keyctrl(body, 1); B.at(24); r5.move(body, (B.lat() * 0.25) if TUBE else (B.lat() * 0.30 - R.up * 0.15)); B.keyctrl(body, 24); B.at(1)
    for jn in PINJ: B.pin_range(jn, a, b)
    B.autokey(False); B.at(1); return {jn: np.array(C.tracks[jn][0]["loc"]) for jn in PINJ}
runs = {}
order = OPT.get("order", "proto4,holders4,proto0").split(",")
for m in order:
    plants = scene()
    if m.startswith("proto"):
        V57.bake_pins(C, a, b, b - a); V57.add_holders(C, list(C.tracks), ramp=int(m[5:]))
    elif m == "anim": pass
    else: V57.hold_pins(C, "HOLDERS", ramp=int(m[7:]))
    P = B.series(FR); runs[m] = (P, plants)
    B.at(1); V57.remove_holders(C); V57.remove_baked(C)
scene(); scene(); V57.bake_pins(C, None, None, 1); ref = B.series(FR); runs["bake"] = (ref, None)
out = dict(kind=KIND, order=order)
for m, (P, plants) in runs.items():
    out[m] = dict(slide_in_range_mm=round(max(B.mm(P[f][S.idx[jn]], R.to_world(pl)) for jn, pl in (plants or {}).items() for f in range(a, b + 1)), 3) if plants else None,
                  jump_end_mm=round(B.mm(P[b + 1][j0], P[b][j0]), 1), steps_after_end=[round(B.mm(P[f][j0], P[f - 1][j0]), 1) for f in range(b + 1, b + 7)],
                  in_range_diff_all_mm=round(max(float(np.linalg.norm(P[f] - ref[f], axis=1).max()) for f in range(a, b + 1)) * 1e3, 1),
                  in_range_diff_mid_mm_per_frame=[round(float(np.linalg.norm(P[f][MID] - ref[f][MID], axis=1).max()) * 1e3, 1) for f in (a, 8, 12, 16, b)],
                  after_range_diff_to_bake_mm=round(max(float(np.linalg.norm(P[f] - ref[f], axis=1).max()) for f in range(b + 1, 31)) * 1e3, 1))
print(TAG, json.dumps(out)); B.dump("b_proto_%s%s.json" % (KIND, OPT.get("suffix", "")), out)
json.dump({m: dict(plant=(R.to_world(pl[PINJ[0]]).tolist() if pl else None), traj={str(f): P[f][j0].tolist() for f in FR}) for m, (P, pl) in runs.items()}, open(os.path.join(OUT, "b_proto_traj_%s%s.json" % (KIND, OPT.get("suffix", ""))), "w"))
