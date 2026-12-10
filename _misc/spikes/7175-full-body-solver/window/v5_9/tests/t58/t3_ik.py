"""V58 item 3 (a): the rig's own IK, applied silently when the pin range of an IK limb is made (Rigify IK leg). Also the FK case (offer), blend, outside change, remove exact. -- <code> rigify <out> <tag> [blend=4]"""
import sys, os, json
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_9/tests/scripts"))
import numpy as np, bpy
import b_common as B
from b_common import G
import r5
A = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]; OPT = dict(x.split("=", 1) for x in A[4:] if "=" in x); BL = int(OPT.get("blend", 4))
B.init(CODE, KIND, OUT); C, R, S, J, CT, V57 = G["C"], G["R"], G["S"], G["J"], G["CT"], G["V57"]
bpy.context.window_manager.puppet_w5.hold_blend = BL if hasattr(bpy.context.window_manager, "puppet_w5") else None
FR = list(range(1, 41)); fL = J["foot_L"]; body = CT["body"]; a, b = 6, 16; j = S.idx[fL]; res = {}
def scene(mode):
    B.reset(mode); c = CT["footik_L"]; B.keyctrl(c, 1); B.keyctrl(body, 1); B.at(24); r5.move(c, R.fwd * 0.20); r5.move(body, R.fwd * 0.15 - R.up * 0.08); B.keyctrl(c, 24); B.keyctrl(body, 24)
    B.at(40); r5.move(c, R.fwd * 0.05); B.keyctrl(c, 40); B.at(1)
scene("ik"); anim = B.series(FR); ast = {f: B.mm(anim[f][j], anim[f - 1][j]) for f in FR[1:]}; pre = B.curves(full=True)
B.pin_range(fL, a, b); B.autokey(False); pl = np.array(C.tracks[fL][0]["loc"])
res["holds_after_toggle"] = {k: v["method"] for k, v in C.holds.items()}; res["hold_state"] = V57.hold_state(C, fL); res["report"] = C.hold_report
P = B.series(FR); st = {f: B.mm(P[f][j], P[f - 1][j]) for f in FR[1:]}
res["slide_in_range_mm"] = round(max(B.mm(P[f][j], R.to_world(pl)) for f in range(a, b + 1)), 3)
res["outside_change_mm"] = round(max(float(np.linalg.norm(P[f] - anim[f], axis=1).max()) for f in FR if f < a - BL or f > b + BL) * 1e3, 3)
res["end_steps"] = [round(st[f], 1) for f in range(b, b + BL + 3)]; res["end_anim_steps"] = [round(ast[f], 1) for f in range(b, b + BL + 3)]; res["start_steps"] = [round(st[f], 1) for f in range(max(2, a - BL - 1), a + 2)]; res["start_anim_steps"] = [round(ast[f], 1) for f in range(max(2, a - BL - 1), a + 2)]
res["keys_written"] = sum(len(v) for v in B.curves().values()) - sum(len(v) for v in pre.values())
# stale: move the plant by a hand edit of the range data (as a re-plant would) -> out of date; refresh never silent
C.tracks[fL][0]["loc"] = C.tracks[fL][0]["loc"] + np.array([0.0, 0.0, 0.01 * R.K]); res["state_after_plant_moved"] = V57.hold_state(C, fL)
C.tracks[fL][0]["loc"] = pl
rm = V57.apply_all(C, BL, 1) if False else None
C.holds.pop(fL); rep = V57.apply_all(C, BL, 1); res["after_remove_curves_differing"] = len(B.curves_diff(pre, B.curves(full=True)))
# FK case: an offer, nothing written
scene("fk"); C.holds = {}; B.pin_range(fL, a, b); B.autokey(False)
C.refresh_offers(); res["fk_case"] = dict(holds=list(C.holds), offer=C.offers[fL]["info"] if fL in C.offers else None)
B.dump("t3_ik_%s.json" % TAG, res); print(TAG, json.dumps(res, default=str)); print("DONE", TAG)
