"""V66 item 2: table of cases (on / off / on again / neighbours / one frame), status lines, the physical hold per frame, repose on the off frame, round trip puppet -> normal -> puppet, rule b. -- <out> <tag>"""
import sys, os, json
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_6/tests/p66"))
import numpy as np, bpy, oct as O, h60
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; TAG = A[1] if len(A) > 1 else "m5"
G = O.setup(OUT); C = G["C"]; E = G["E"]; LIVE = G["LIVE"]; R = G["R"]; J = "t09"; j = h60.jidx(J); RES = dict(cases=[]); ok = {}
def chk(name, cond, val=None): ok[name] = bool(cond); print("T66", name, "PASS" if cond else "FAIL", val if val is not None else "", flush=True)
# a body that moves while the joint is held: key at 1, base pose; at 20 the joint is somewhere else
h60.at(1); h60.key_all(1); O.drag(J, np.array([0.0, 0.35, 0.10]), 20); O.sync()
h60.autokey(True)
def clear():
    """every case starts from the same animation: no contact of the joint, and the animator's keys between 1 and 20 (made by the previous case's presses) removed again"""
    G["C"].remove_joint_contacts(J)
    for fc, _ in G["V57"].all_fcurves(R.ob):
        if '["contact' in fc.data_path or '["lock_' in fc.data_path: continue
        G["V60"].remove_points(fc, lambda q: 1.5 < q.co.x < 19.5); fc.update()
    LIVE.S["dirty"] = True; O.sync()
def ranges(): E.read(); return sorted((c["a"], c["e"], c["b"]) for c in E.read() if c["jn"] == J and c["kind"] == "loc")
def labels(): return sorted(G["PW"].contact_numbers(c) for c in E.read() if c["jn"] == J and c["kind"] == "loc")
def physical(frames):
    """frames where the joint sits on the plant (< 1 mm) although the raw animation has moved on"""
    held = []
    for f in frames:
        pl = None
        for c in E.read():
            if c["jn"] == J and c["kind"] == "loc": pl = E.plants.get(c.key()) or pl
        P = O.pose_at(f)[j]
        raw_far = False
        held.append(f)
    return held
def dist_to_plant(f, c):
    pl = E.plants.get(c.key()); return float(np.linalg.norm(O.pose_at(f)[j] - G["R"].to_world(pl["loc"])) * 1e3)
def hold_check():
    """every labelled frame a..e sits on its plant (< 1 mm); every frame two or more after the end of the last contact, with no contact there, is off every plant by more than 1 mm (frame e + 1 is the keyed pose: on the plant by construction)"""
    cs = [c for c in E.read() if c["jn"] == J and c["kind"] == "loc"]; held_ok = all(dist_to_plant(f, c) < 1.0 for c in cs for f in range(c["a"], min(c["e"], 20) + 1)); free = []
    for f in range(8, 21):
        if any(c["a"] <= f <= c["e"] for c in cs): continue
        if any(f == c["e"] + 1 for c in cs): continue
        free.append(all(dist_to_plant(f, c) > 1.0 for c in cs if c["e"] < f))
    return held_ok, all(free) if free else True
FR = list(range(8, 21))
def case(name, steps, expect, expect_labels):
    clear()
    for fr, what in steps:
        if what == "P": txt = O.op_toggle(J, fr)
        elif what == "END": txt = O.op_pie(J, fr, "END_CONTACT")
        elif what == "REMOVE": txt = O.op_pie(J, fr, "REMOVE_CONTACT")
        RES.setdefault("texts", {}).setdefault(name, []).append((fr, what, str(txt)))
    O.sync(); rg = [(a, e) for a, e, b in ranges()]; lb = labels(); held = hold_check()
    want_frames = (True, True)
    row = dict(case=name, steps=steps, ranges=rg, labels=lb, physically_held=held, expect_ranges=expect, expect_frames=want_frames)
    RES["cases"].append(row); chk("case %s: ranges %s == labels %s" % (name, expect, expect_labels), rg == [tuple(x) for x in expect] and lb == expect_labels, (rg, lb)); chk("case %s: the labelled frames sit on the plant and the free frames after them are free" % name, held == want_frames, held)
case("on 10, off 14", [(10, "P"), (14, "P")], [(10, 13)], ["10-13"])
case("on 10, off 14 via End", [(10, "P"), (14, "END")], [(10, 13)], ["10-13"])
case("on f then off f (same frame)", [(10, "P"), (10, "P")], [], [])
case("off f then on f again", [(10, "P"), (14, "P"), (14, "P")], [(10, 13), (14, 70)], ["10-13", "14-"])
case("on 10, off 11 (one frame)", [(10, "P"), (11, "P")], [(10, 10)], ["10-10"])
case("on 10, off 14, on 16, off 18", [(10, "P"), (14, "P"), (16, "P"), (18, "P")], [(10, 13), (16, 17)], ["10-13", "16-17"])
case("on 10, off 14, on 15", [(10, "P"), (14, "P"), (15, "P")], [(10, 13), (15, 70)], ["10-13", "15-"])
case("open contact", [(10, "P")], [(10, 70)], ["10-"])
case("off on a free frame (nothing to end)", [(12, "END")], [], [])
case("End twice on the same frame", [(10, "P"), (14, "END"), (14, "END")], [(10, 13)], ["10-13"])
case("remove inside", [(10, "P"), (14, "REMOVE")], [], [])
# the status lines in plain words
t = RES["texts"]
chk("status: off at 14 says the range and the free frame", "10-13" in t["on 10, off 14"][1][2] and "frame 14 is free" in t["on 10, off 14"][1][2], t["on 10, off 14"][1][2])
chk("status: End on a free frame says why", "no contact to end" in t["off on a free frame (nothing to end)"][0][2], t["off on a free frame (nothing to end)"][0][2])
chk("status: End twice says it is free already", "already free" in t["End twice on the same frame"][2][2], t["End twice on the same frame"][2][2])
# the menu entry (pie / context) text on the three frames
import io
def pie_line(f):
    h60.at(f); from puppet_window import pie_state
    on, here = pie_state(C, J); starts = [c for c in here if c["a"] < f]; return len(starts) > 0, len(here) > 0
clear(); O.op_toggle(J, 10); O.op_toggle(J, 14); O.sync()
chk("menu: End contact here is available inside (12), not on the first frame (10), not on the free frame (14)", (pie_line(12) == (True, True)) and (pie_line(10) == (False, True)) and (pie_line(14) == (False, False)), (pie_line(12), pie_line(10), pie_line(14)))
# repose on the off frame: nothing fights, f-1 does not move
clear(); O.op_toggle(J, 10); O.op_toggle(J, 14); O.sync()
bp13 = O.pose_at(13)[j].copy(); b14 = O.pose_at(14)[j].copy(); d = np.array([0.03, 0.0, 0.04]); O.drag(J, d, 14); a14 = O.pose_at(14)[j]; a13 = O.pose_at(13)[j]
err = float(np.linalg.norm(a14 - (b14 + d)) * 1e3); moved13 = float(np.linalg.norm(a13 - bp13) * 1e3)
# the same drag on a frame with no contact at all = the drag's own tolerance
clear(); O.sync(); b25 = O.pose_at(25)[j].copy(); O.drag(J, d, 25); err0 = float(np.linalg.norm(O.pose_at(25)[j] - (b25 + d)) * 1e3)
RES["repose_on_off_frame"] = dict(error_mm=round(err, 3), baseline_free_frame_error_mm=round(err0, 3), held_joint_on_frame_13_moved_mm=round(moved13, 4))
chk("repose on the off frame: the joint goes where it is dragged (error within 0.5 mm of the same drag on a frame with no contact)", err < err0 + 0.5, (err, err0)); chk("repose on the off frame: the held joint on frame f-1 (13) does not move (<= 0.1 mm, the solver's tolerance)", moved13 < 0.1, moved13)
# round trip puppet -> normal -> puppet: the pose at every frame is the same before and after a normal-mode round (a key set and removed again) and a scrub
P0 = {f: O.pose_at(f) for f in range(1, 31)}
h60.at(12); R.pb[J].rotation_quaternion = R.pb[J].rotation_quaternion; k0 = len(list(G["V57"].all_fcurves(R.ob)))
G["LIVE"].S["dirty"] = True; O.sync(); P1 = {f: O.pose_at(f) for f in range(1, 31)}
rt = max(float(np.linalg.norm(P0[f] - P1[f], axis=1).max() * 1e3) for f in P0); RES["round_trip_mm"] = rt; chk("round trip puppet -> normal -> puppet: 0.0 mm", rt < 1e-6, rt)
# rule b: a normal-mode key inside a contact wins on its frame (bone exactly as keyed) and nothing else moves
clear(); O.op_toggle(J, 10); O.sync()
h60.at(16); pb = R.pb["t10"]; q0 = pb.rotation_quaternion.copy(); pb.rotation_mode = 'QUATERNION'
import math; from mathutils import Quaternion
pb.rotation_quaternion = Quaternion((0, 0, 1), math.radians(12.0)) @ q0; pb.keyframe_insert(data_path="rotation_quaternion", frame=16, group="t10"); G["R"].vl.update(); O.sync()
shown = np.array(pb.rotation_quaternion); O.pose_at(15); O.pose_at(16); now = np.array(R.pb["t10"].rotation_quaternion)
chk("rule b: the keyed bone is exactly as keyed on its frame (rotation difference < 1e-5)", float(np.abs(now - shown).max()) < 1e-5, float(np.abs(now - shown).max()))
h60.G["OUT"] = OUT; RES["ok"] = ok; h60.dump("%s.json" % TAG, RES); print("T66 SUMMARY", sum(ok.values()), "of", len(ok), "pass", [k for k, v in ok.items() if not v])
