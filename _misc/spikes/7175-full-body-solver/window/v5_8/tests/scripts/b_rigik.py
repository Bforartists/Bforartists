"""review v5.7 B8: "Rig IK" on Rigify: leg, arm, pole, IK stretch, an IK/FK switch inside a range between the three sampled frames, the FK message, Remove exact.
bforartists -b <copy> --python b_rigik.py -- <code> rigify <out> <tag>"""
import sys, os, json, math, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import b_common as B
from b_common import G
import r5
A = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
B.init(CODE, KIND, OUT); C, R, S, J, CT, V57 = G["C"], G["R"], G["S"], G["J"], G["CT"], G["V57"]
res = dict(kind=KIND, cases={})
def case(n, d): res["cases"][n] = d; B.log(TAG, n, d); B.dump("b_rigik%s.json" % ("_" + ONLY[0][5:] if ONLY else ""), res)
FR = list(range(1, 31)); fL = J["foot_L"]; hL = J["hand_L"]; body = CT["body"]
def keyprop(bone, prop, f, v): R.pb[bone][prop] = v; R.pb[bone].keyframe_insert('["%s"]' % prop, frame=f)
def slide(jn, pl, P, a, b): return round(max(B.mm(P[f][S.idx[jn]], R.to_world(pl)) for f in range(a, b + 1)), 2)
ONLY = [x for x in A[4:] if x.startswith("only=")]
def run(label, setup, jn, a, b, extra=None):
    if ONLY and not label.startswith(ONLY[0][5:]): return
    try:
        B.reset("ik"); setup(); B.pin_range(jn, a, b); B.autokey(False); pl = np.array(C.tracks[jn][0]["loc"]); pre = B.curves(full=True); P0 = B.series(FR)
        modes = {ln: R.limb_mode_found(ln) for ln in R.limbs}
        rep = V57.hold_pins(C, "IK", ramp=0); P1 = B.series(FR); j = S.idx[jn]
        d = dict(limb_modes_at_last_frame=modes, used={k: v for k, v in rep["per_joint"].items()}, slide_before_mm=slide(jn, pl, P0, a, b), slide_after_mm=slide(jn, pl, P1, a, b),
                 per_frame_slide_after=[(f, round(B.mm(P1[f][j], R.to_world(pl)), 1)) for f in range(a - 1, b + 3)],
                 jump_start_mm=round(B.mm(P1[a][j], P1[a - 1][j]), 1), jump_end_mm=round(B.mm(P1[b + 1][j], P1[b][j]), 1), anim_jumps=(round(B.mm(P0[a][j], P0[a - 1][j]), 1), round(B.mm(P0[b + 1][j], P0[b][j]), 1)),
                 frames_after_range_changed_mm=round(max(float(np.linalg.norm(P1[f] - P0[f], axis=1).max()) for f in range(b + 1, 31)) * 1e3, 1))
        if extra: d.update(extra(P0, P1, pl))
        rm = V57.remove_baked(C); d["remove"] = rm; d["curves_differing_after_remove"] = len(B.curves_diff(pre, B.curves(full=True)))
        case(label, d)
    except Exception: case(label, dict(error=traceback.format_exc()))

def leg_slide():
    c = CT["footik_L"]; B.keyctrl(c, 1); B.keyctrl(body, 1); B.at(24); r5.move(c, R.fwd * 0.20); r5.move(body, R.fwd * 0.15 - R.up * 0.08); B.keyctrl(c, 24); B.keyctrl(body, 24); B.at(1)
run("K1 leg in IK, IK foot keyed sliding 200 mm, pin 5-18", leg_slide, fL, 5, 18)

def arm_move():
    c = CT["handik_L"]; B.keyctrl(c, 1); B.at(24); r5.move(c, R.up * 0.20 + R.fwd * 0.1); B.keyctrl(c, 24); B.at(1)
run("K2 arm in IK, IK hand keyed moving, pin 5-18", arm_move, hL, 5, 18)

def leg_pole():
    lm = R.limbs["leg_L"]; en = lm["ik"]["pole"]["enable"]; cur = R.pb[en["bone"]][en["prop"]]; R.pb[en["bone"]][en["prop"]] = type(cur)(en["on"]); R.vl.update(); pc = lm["ik"]["pole"]["control"]
    leg_slide(); B.keyctrl(pc, 1); B.at(24); r5.move(pc, B.lat() * 0.3); B.keyctrl(pc, 24); B.at(1)
def knee_dir(P0, P1, pl):
    k = S.idx[J["knee_L"]]; return dict(knee_moved_by_hold_max_mm=round(max(B.mm(P1[f][k], P0[f][k]) for f in range(5, 19)), 1))
run("K3 leg in IK with pole on (pole keyed moving), pin 5-18", leg_pole, fL, 5, 18, knee_dir)

def leg_stretch():
    B.keyctrl(body, 1); B.at(24); r5.move(body, R.up * 0.25); B.keyctrl(body, 24); B.at(1)
def stretch(P0, P1, pl):
    t, s, f_ = S.idx[J["thigh_L"]], S.idx[J["knee_L"]], S.idx[fL]
    L0 = float(np.linalg.norm(P0[1][s] - P0[1][t]) + np.linalg.norm(P0[1][f_] - P0[1][s]))
    Lmax = max(float(np.linalg.norm(P1[f][s] - P1[f][t]) + np.linalg.norm(P1[f][f_] - P1[f][s])) for f in range(5, 19))
    return dict(ik_stretch_prop=R.pb["thigh_parent.L"].get("IK_Stretch"), leg_length_rest_mm=round(L0 * 1e3, 1), leg_length_max_in_range_mm=round(Lmax * 1e3, 1), stretch_percent=round((Lmax / L0 - 1) * 100, 1))
run("K4 leg in IK, body keyed 250 mm UP (beyond reach), pin 5-18", leg_stretch, fL, 5, 18, stretch)

def leg_switch():
    leg_slide(); sw = R.limbs["leg_L"]["switch"]
    for f, v in ((1, 0.0), (9, 1.0), (12, 0.0)): keyprop(sw["bone"], sw["prop"], f, v)
    for fc, _ in V57.all_fcurves(R.ob):
        if sw["prop"] in fc.data_path and sw["bone"] in fc.data_path:
            for k in fc.keyframe_points: k.interpolation = 'CONSTANT'
def modes_per_frame(P0, P1, pl):
    out = []
    for f in range(5, 22): B.at(f); out.append((f, R.limb_mode_found("leg_L")))
    return dict(mode_per_frame=[m for m in out if m[1] != "ik"])
run("K5 leg switched to FK on frames 9-11 inside the range 5-21 (samples 5, 13, 21)", leg_switch, fL, 5, 21, modes_per_frame)

def leg_fk():
    B.reset("fk"); B.keyctrl(body, 1); B.at(24); r5.move(body, B.lat() * 0.3); B.keyctrl(body, 24); B.at(1)
run("K6 leg in FK: message", leg_fk, fL, 5, 18)
