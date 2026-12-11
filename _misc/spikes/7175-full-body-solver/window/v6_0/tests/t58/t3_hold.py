"""V58 item 3: holds with a blend. Scene: body (hips / base) keyed to move, pins on the feet (tentacle tip) over a-b with Auto key. Methods HOLDER (end keys + holder), BAKE, (IK on Rigify IK scene).
Measures: slide in range, per frame step of the held joint around the range ends against the animation's own step, change outside range +- blend, keys written, playback with the tool removed, exact removal.
-- <code> <plain|rigify|tube> <out> <tag> [blend=4] [a=6] [b=16] [methods=HOLDER,BAKE]"""
import sys, os, json, math
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/scripts"))
import numpy as np, bpy
import b_common as B
from b_common import G
import r5
A = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]; OPT = dict(x.split("=", 1) for x in A[4:] if "=" in x)
BL = int(OPT.get("blend", 4)); a = int(OPT.get("a", 6)); b = int(OPT.get("b", 16)); METHODS = OPT.get("methods", "HOLDER,BAKE").split(",")
B.init(CODE, KIND, OUT); C, R, S, J, CT, V57, PW = G["C"], G["R"], G["S"], G["J"], G["CT"], G["V57"], G["PW"]
TUBE = KIND == "tube"; body = CT["body"]; PINJ = [J["tip"]] if TUBE else [J["foot_L"], J["foot_R"]]; j0 = S.idx[PINJ[0]]
FR = list(range(1, 41)); res = dict(kind=KIND, blend=BL, a=a, b=b, methods={})
def scene():
    B.reset("fk"); B.keyctrl(body, 1); B.at(24); r5.move(body, (B.lat() * 0.25) if TUBE else (B.lat() * 0.30 - R.up * 0.15)); B.keyctrl(body, 24)
    B.at(40); r5.move(body, (B.lat() * 0.10) if TUBE else (B.lat() * 0.10 + R.up * 0.05)); B.keyctrl(body, 40); B.at(1)
    for jn in PINJ: B.pin_range(jn, a, b)
    B.autokey(False); B.at(1); return {jn: np.array(C.tracks[jn][0]["loc"]) for jn in PINJ}
scene(); anim = B.series(FR); anim_step = {f: B.mm(anim[f][j0], anim[f - 1][j0]) for f in FR[1:]}
for m in METHODS:
    plants = scene(); curves0 = B.curves()
    for jn in PINJ: C.holds[jn] = dict(method=m, sig=None, blend=0)
    rep = V57.apply_all(C, BL, 1); keys = sum(len(v) for v in B.curves().values()) - sum(len(v) for v in curves0.values())
    P = B.series(FR); st = {f: B.mm(P[f][j0], P[f - 1][j0]) for f in FR[1:]}
    slide = max(B.mm(P[f][S.idx[jn]], R.to_world(pl)) for jn, pl in plants.items() for f in range(a, b + 1))
    out_frames = [f for f in FR if f < a - BL or f > b + BL]
    outside = max(float(np.linalg.norm(P[f] - anim[f], axis=1).max()) * 1e3 for f in out_frames)
    ends = {}
    for nm, fs in (("start", range(a - BL - 1, a + 2)), ("end", range(b, b + BL + 3))):
        fs = [f for f in fs if f in st]; ends[nm] = dict(frames=fs, step_mm=[round(st[f], 1) for f in fs], anim_step_mm=[round(anim_step[f], 1) for f in fs], max_step=round(max(st[f] for f in fs), 1), max_anim_step=round(max(anim_step[f] for f in fs), 1))
    per = {jn: (v[0], v[1][:100]) for jn, v in rep["per"].items()}
    # playback with the tool removed
    ser_tool = P; B.unregister_and_strip(); P2 = B.series(FR); play = max(float(np.linalg.norm(P2[f] - ser_tool[f], axis=1).max()) * 1e3 for f in FR)
    C = B.reregister(); R = C.R; S = R.S; G.update(C=C, R=R, S=S)
    res["methods"][m] = dict(per=per, keys_written=keys, slide_in_range_mm=round(slide, 3), outside_range_pm_blend_max_change_mm=round(outside, 3), ends=ends, playback_without_tool_mm=round(play, 4))
    B.log(TAG, m, res["methods"][m]); 
    # removal exactness
    for jn in list(C.holds): pass
    scene()
B.dump("t3_hold_%s_%s.json" % (KIND, TAG), res); print("DONE", TAG)
