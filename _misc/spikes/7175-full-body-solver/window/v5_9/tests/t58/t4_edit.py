"""V58 item 4: a hand edit of a ranged joint moves the range's plant (one note, one undo step), a frame change never does, joining two ranges keeps the first plant, a moved plant makes a hold stale (never refreshed silently).
-- <code> <plain|rigify> <out> <tag>"""
import sys, os, json, math
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_9/tests/scripts"))
import numpy as np, bpy
import b_common as B
from b_common import G
import r5
A = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
B.init(CODE, KIND, OUT); C, R, S, J, CT, V57, PW = G["C"], G["R"], G["S"], G["J"], G["CT"], G["V57"], G["PW"]
fL = J["foot_L"]; j = S.idx[fL]; body = CT["body"]; res = {}; FR = list(range(1, 31))
def plant(): return R.to_world(C.tracks[fL][0]["loc"]).copy()
def scene():
    B.reset("fk"); B.keyctrl(body, 1); B.at(24); r5.move(body, B.lat() * 0.30 - R.up * 0.15); B.keyctrl(body, 24); B.at(1)
    B.pin_range(fL, 3, 20); B.autokey(False); B.at(8); C.check_pins("test"); C.edit_note = ""
scene(); p0 = plant()
# 1. frame change inside the range: no plant moves
for f in (10, 14, 5): B.at(f); C.check_pins("frame")
res["frame_change_plant_moved_mm"] = round(B.mm(plant(), p0), 4)
# 2. hand edit at the same frame, then the next press
B.at(8); C.check_pins("press"); thigh = CT["thigh_L"]; foot_before = r5.rigP_world()[j].copy()
r5.rot(thigh, R.lat, 25.0); foot_edit = r5.rigP_world()[j].copy(); res["edit_moved_foot_mm"] = round(B.mm(foot_edit, foot_before), 1)
bpy.ops.ed.undo_push(message="hand edit")
C.check_pins("press"); res["plant_after_follow_vs_foot_mm"] = round(B.mm(plant(), foot_edit), 3); res["plant_moved_mm"] = round(B.mm(plant(), p0), 1); res["note"] = C.edit_note
# first drag after: no yank
d = r5.drag(J["hips"], R.lat * 0.02, n=6); res["foot_L_first_step_of_next_drag_mm"] = round(float(d["steps"][0][j]), 3); res["foot_L_moved_by_drag_mm"] = round(B.mm(d["P_after"][j], foot_edit), 2)
res["range_still_in_force"] = [(r["a"], r["b"]) for r in C.tracks[fL]]
# 3. undo restores the plant
bpy.ops.ed.undo(); C.check_pins("undo-check")
res["after_undo_plant_vs_original_mm"] = round(B.mm(plant(), p0), 3); res["note_after_undo"] = C.edit_note
# 4. join two ranges
B.reset("fk"); B.keyctrl(body, 1); B.at(11); r5.move(body, B.lat() * 0.2); B.keyctrl(body, 11); B.at(1)
B.pin_range(fL, 3, 8); B.at(11); B.pin_range(fL, 12, 20) if False else None
B.autokey(True); B.at(12)
C.check_pins("t")
st = C.pins.get(fL)
B.at(12); C.toggle(fL, "PIN_LOC"); B.at(21); C.toggle(fL, "PIN_LOC"); B.autokey(False)
p1 = [R.to_world(r["loc"]).copy() for r in C.tracks[fL]]; res["two_ranges"] = [(r["a"], r["b"]) for r in C.tracks[fL]]; res["plants_apart_mm"] = round(B.mm(p1[0], p1[1]), 1) if len(p1) > 1 else None
ob = R.ob; path = '["%s"]' % V57.prop_name(fL)
for fc, ow in V57.all_fcurves(ob):
    if fc.data_path == path:
        for k in list(fc.keyframe_points):
            pass
        for x in (9, 11):
            kk = next((k for k in fc.keyframe_points if abs(k.co.x - x) < 1e-4), None)
            if kk is not None: fc.keyframe_points.remove(kk)
        fc.update()
C.check_pins("press")
res["joined"] = [(r["a"], r["b"]) for r in C.tracks[fL]]; res["joined_plant_vs_first_mm"] = round(B.mm(R.to_world(C.tracks[fL][0]["loc"]), p1[0]), 3); res["join_note"] = C.edit_note
# 5. stale
scene(); C.holds[fL] = dict(method="BAKE", sig=None, blend=0); V57.apply_all(C, 4, 1); res["state_after_hold"] = V57.hold_state(C, fL)
B.at(8); r5.rot(thigh, R.lat, 25.0); C.check_pins("press"); res["state_after_plant_followed"] = V57.hold_state(C, fL); res["holds_still"] = list(C.holds)
V57.apply_all(C, 4, 1); res["state_after_refresh"] = V57.hold_state(C, fL)
B.dump("t4_edit_%s.json" % TAG, res); print(TAG, json.dumps(res, default=str)); print("DONE", TAG)
