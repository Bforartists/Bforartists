"""review v5.7 B5: pin ranges. Auto key on/off semantics, undo / redo, save + revert, the keyed property puppet_pin_<joint> (hand-edited, moved, deleted keys, curve deleted, merged ranges),
illegal names (stand-in core), the v5.6 replant rule vs ranged pins (frame change, hand edit, first-frame jump).
bforartists -b <copy> --python b_ranges.py -- <code> <plain|rigify> <out> <tag>"""
import sys, os, json, math, time, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import b_common as B
from b_common import G
import r5
A = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
B.init(CODE, KIND, OUT); C, R, S, J, CT, PW, V57 = G["C"], G["R"], G["S"], G["J"], G["CT"], G["PW"], G["V57"]
res = dict(kind=KIND, code=CODE, cases={})
def case(n, d): res["cases"][n] = d; B.log(TAG, n, d)
fL, fR = J["foot_L"], J["foot_R"]

# ---- 1. Auto key semantics -----------------------------------------------------------------------------------------
try:
    B.reset(); B.autokey(False); B.at(10); C.toggle(fL, "PIN_LOC"); off_tracks = dict(C.tracks); off_pins = sorted(C.pins); C.toggle(fL, "PIN_LOC")
    B.autokey(True); B.at(10); C.toggle(fL, "PIN_LOC"); t_open = B.tracks_plain(); k_open = V57.keys_of(R.ob, fL)
    B.at(21); C.toggle(fL, "PIN_LOC"); t_closed = B.tracks_plain(); k_closed = V57.keys_of(R.ob, fL)
    B.at(15); C.check_pins("press"); C.toggle(fL, "PIN_ROT"); t_split = B.tracks_plain(); k_split = V57.keys_of(R.ob, fL)
    B.at(10); C.toggle(fR, "PIN_LOC"); B.at(10); C.toggle(fR, "PIN_LOC"); t_same_frame = B.tracks_plain().get(fR)        # on and off on the same frame: the range vanishes
    case("1 autokey semantics", dict(autokey_off_tracks=off_tracks, autokey_off_pins=off_pins, open=t_open, open_keys=k_open, closed=t_closed, closed_keys=k_closed, split_by_rot_at_15=t_split, split_keys=k_split, on_off_same_frame=t_same_frame))
except Exception: case("1 autokey semantics", dict(error=traceback.format_exc()))

# ---- 2. undo / redo ----------------------------------------------------------------------------------------------------
try:
    B.reset(); bpy.ops.ed.undo_push(message="start"); states = []
    def snap(): return (json.dumps(B.tracks_plain(), sort_keys=True), json.dumps({jn: V57.keys_of(R.ob, jn) for jn in (fL, fR)}), sorted(C.pins))
    states.append(snap())
    ops = [(10, fL, "PIN_LOC"), (21, fL, "PIN_LOC"), (5, fR, "PIN_LOC"), (12, fR, "PIN_ROT"), (30, fR, "PIN_LOC")]
    for f, jn, w in ops:
        B.autokey(True); B.at(f); C.toggle(jn, w); bpy.ops.ed.undo_push(message="toggle %s %s %d" % (jn, w, f)); states.append(snap())
    mism = []
    for k in range(len(ops), 0, -1):
        bpy.ops.ed.undo(); R.rebind(); s = snap()
        if s[0] != states[k - 1][0] or s[1] != states[k - 1][1]: mism.append(("undo to", k - 1, s[0][:200], states[k - 1][0][:200], s[1][:200], states[k - 1][1][:200]))
    for k in range(1, len(ops) + 1):
        bpy.ops.ed.redo(); R.rebind(); s = snap()
        if s[0] != states[k][0] or s[1] != states[k][1]: mism.append(("redo to", k, s[0][:200], states[k][0][:200]))
    case("2 undo redo", dict(steps=len(ops), checks=2 * len(ops), mismatches=len(mism), detail=mism[:4]))
except Exception: case("2 undo redo", dict(error=traceback.format_exc()))
G["C"] = C = PW.CORE; R = C.R

# ---- 3. save, revert in this process; the saved file for the new-process test -------------------------------------------
try:
    B.reset(); B.pin_range(fL, 10, 20); B.pin_range(fR, 5, None)
    t0 = B.tracks_plain(); fdir = os.path.join(OUT, "b_files"); os.makedirs(fdir, exist_ok=True); fp = os.path.join(fdir, "ranges_%s.blend" % KIND)
    bpy.ops.wm.save_as_mainfile(filepath=fp); path_after_save = C.filepath
    C.tracks = {}; C.pins = {}                         # forget in memory; the file has them
    bpy.ops.wm.revert_mainfile(); C = PW.CORE; R = C.R; G.update(C=C, R=R)
    t1 = B.tracks_plain()
    case("3 save + revert (same process)", dict(saved=fp, tool_ready_after_revert=bool(C.ready), filepath_tracked=path_after_save == fp, tracks_before=t0, tracks_after_revert=t1, equal=t0 == t1,
                                                keys_after=V57.keys_of(R.ob, fL)))
except Exception: case("3 save + revert (same process)", dict(error=traceback.format_exc()))

# ---- 4. the keyed property edited by hand ------------------------------------------------------------------------------
def fc_of(jn):
    for fc, ow in V57.all_fcurves(R.ob):
        if fc.data_path == V57._prop_path(jn): return fc, ow
    return None, None
def setkeys(jn, ks):
    fc, ow = fc_of(jn)
    while len(fc.keyframe_points): fc.keyframe_points.remove(fc.keyframe_points[0])
    for f, v in ks: p = fc.keyframe_points.insert(f, v); p.interpolation = 'CONSTANT'
    fc.update()
try:
    B.reset(); B.pin_range(fL, 10, 20); plant = np.array(C.tracks[fL][0]["loc"]); B.at(15)
    rows = {}
    for label, ks in (("moved 10->6 and 20->24", [(5, 0), (6, 1), (24, 1), (25, 0)]), ("start key (1) deleted", [(9, 0), (20, 1), (21, 0)]), ("closing key (0) deleted", [(9, 0), (10, 1), (20, 1)]),
                      ("second bar added 30-35", [(9, 0), (10, 1), (20, 1), (21, 0), (29, 0), (30, 1), (35, 1), (36, 0)])):
        B.reset(); B.pin_range(fL, 10, 20); plant = np.array(C.tracks[fL][0]["loc"]); setkeys(fL, ks); B.at(12); C.check_pins("press")
        rows[label] = dict(ranges=[(r["a"], r["b"]) for r in C.tracks.get(fL, [])], plants_vs_original_mm=[round(B.mm(R.to_world(r["loc"]), R.to_world(plant)), 3) for r in C.tracks.get(fL, []) if r["loc"] is not None], keys_now=V57.keys_of(R.ob, fL))
    B.reset(); B.pin_range(fL, 10, 20); fc, ow = fc_of(fL); ow.remove(fc); B.at(15); C.check_pins("press"); B.at(25); C.check_pins("press")
    rows["whole curve deleted"] = dict(tracks=B.tracks_plain(), pins_at_25=sorted(C.pins), still_pinned_outside_old_range=fL in C.pins)
    case("4 keys edited by hand", rows)
except Exception: case("4 keys edited by hand", dict(error=traceback.format_exc()))

# ---- 5. ranges that are merged by key edits: does a plant move silently? -------------------------------------------
try:
    rows = {}
    # (a) two steps of one foot: 1-10 at plant A, 20-30 at plant B (hips animated so the plants differ)
    B.reset(); body = CT["body"]; B.keyctrl(body, 1); B.at(30); r5.move(body, B.lat() * 0.0 + R.fwd * 0.40); B.keyctrl(body, 30); B.at(1)
    B.pin_range(fL, 1, 10); B.pin_range(fL, 20, 30); pa = np.array(C.tracks[fL][0]["loc"]); pb_ = np.array(C.tracks[fL][1]["loc"])
    ks = V57.keys_of(R.ob, fL); rows["two steps keys"] = ks; rows["plants A-B mm"] = B.mm(R.to_world(pa), R.to_world(pb_))
    setkeys(fL, [(0, 0), (1, 1), (30, 1), (31, 0)]); B.at(5); C.check_pins("press")       # the animator deletes the gap keys (one bar 1-30)
    r0 = C.tracks[fL]; rows["after joining the bars"] = dict(ranges=[(r["a"], r["b"]) for r in r0], held_at_frame5_vs_plantA_mm=B.mm(R.to_world(C.pins[fL]["loc"]), R.to_world(pa)), vs_plantB_mm=B.mm(R.to_world(C.pins[fL]["loc"]), R.to_world(pb_)))
    # (b) a range split by kind (PIN loc at 10, PIN rot added at 15), the end key nudged by one frame
    B.reset(); B.autokey(True); B.at(10); C.toggle(fL, "PIN_LOC"); B.at(15); C.check_pins("press"); C.toggle(fL, "PIN_ROT"); B.at(21); C.check_pins("press"); C.toggle(fL, "PIN_LOC"); C.toggle(fL, "PIN_ROT")
    before = B.tracks_plain()[fL]; ks = V57.keys_of(R.ob, fL)
    setkeys(fL, [(k if k != 20 else 22, v) if k != 21 else (23, v) for k, v in ks]); B.at(12); C.check_pins("press")
    rows["split range, end nudged"] = dict(before=[(x[0], x[1], "loc" if x[2] else "", "rot" if x[3] else "") for x in before], keys_before=ks, after=[(x[0], x[1], "loc" if x[2] else "", "rot" if x[3] else "") for x in B.tracks_plain()[fL]])
    case("5 merged ranges", rows)
except Exception: case("5 merged ranges", dict(error=traceback.format_exc()))

# ---- 6. replant rule vs ranged pins -----------------------------------------------------------------------------------
try:
    rows = {}
    B.reset(); body = CT["body"]; B.keyctrl(body, 1); B.at(24); r5.move(body, B.lat() * 0.30 - R.up * 0.15); B.keyctrl(body, 24); B.at(1)
    B.pin_range(fL, 5, 20); plant = np.array(C.tracks[fL][0]["loc"]); B.autokey(False)
    for f in (12, 22, 12, 5):
        B.at(f); C.check_pins("frame"); P = R.joint_world()[0]
        rows["frame %d" % f] = dict(pinned=fL in C.pins, held_vs_plant_mm=None if fL not in C.pins else B.mm(R.to_world(C.pins[fL]["loc"]), R.to_world(plant)), foot_vs_plant_mm=B.mm(R.to_world(P[S.idx[fL]]), R.to_world(plant)))
    # first-frame jump at frame 12 (animation slid the foot away), drag of the right hand
    B.at(12); C.check_pins("press"); o = r5.drag(J["hand_R"], R.up * 0.05, n=12, autokey=False); st = o["steps"]
    rows["drag at 12 (inside range, foot slid by the animation)"] = dict(foot_first_move_mm=float(st[0, S.idx[fL]]), foot_total_mm=B.mm(o["P_after"][S.idx[fL]], o["P_before"][S.idx[fL]]), worst_joint_first_move_mm=float(st[0].max()), foot_after_vs_plant_mm=B.mm(o["P_after"][S.idx[fL]], R.to_world(plant)))
    bpy.ops.ed.undo_push(message="x")
    # hand edit of the pinned leg at frame 5 (foot on its plant there), then a drag of the head: is the edit undone?
    B.at(5); C.check_pins("press"); P0 = B.P_(); r5.rot(CT["thigh_L"], R.fwd, 20.0); P1 = B.P_(); moved_by_edit = B.mm(P1[S.idx[fL]], P0[S.idx[fL]])
    C.check_pins("press"); still = B.mm(R.to_world(C.pins[fL]["loc"]), R.to_world(plant))
    o = r5.drag(J["head"], R.fwd * 0.03, n=12, autokey=False); st = o["steps"]
    rows["hand edit at 5 (thigh turned 20 deg), then head drag"] = dict(foot_moved_by_edit_mm=moved_by_edit, pin_replanted=still > 0.01, held_vs_plant_mm=still, foot_first_move_mm=float(st[0, S.idx[fL]]), foot_after_vs_plant_mm=B.mm(o["P_after"][S.idx[fL]], R.to_world(plant)))
    # the same with a timeless pin (Auto key off): v5.6 rule
    B.reset(); B.autokey(False); B.at(5); C.toggle(fL, "PIN_LOC"); r5.rot(CT["thigh_L"], R.fwd, 20.0); C.check_pins("press"); o = r5.drag(J["head"], R.fwd * 0.03, n=12, autokey=False)
    rows["timeless pin, same hand edit"] = dict(foot_first_move_mm=float(o["steps"][0, S.idx[fL]]), replanted=bool(C.last_check.get("replanted")) if hasattr(C, "last_check") else None)
    case("6 replant rule vs ranges", rows)
except Exception: case("6 replant rule vs ranges", dict(error=traceback.format_exc()))

# ---- 7. illegal / long names (stand-in core: real armature object, tracks with such names) --------------------------------
class _S: pass
rows = {}
for nm in ('foot"q', 'foot\\b', 'x' * 53, 'y' * 60):
    sc = _S(); sc.R = _S(); sc.R.ob = R.ob; sc.R.S = _S(); sc.R.S.idx = {nm: 0}
    sc.tracks = {nm: [dict(a=10, b=20, loc=np.zeros(3), rot=None, stop=False, lrot=False)]}
    row = {}
    try: row["write_keys"] = V57.write_keys(sc)
    except Exception as e: row["write_keys_error"] = repr(e)[:200]
    try: row["keys_of"] = V57.keys_of(R.ob, nm)
    except Exception as e: row["keys_of_error"] = repr(e)[:200]
    try: ch = V57.read_keys(sc); row["read_keys_changed"] = ch; row["tracks_after_read"] = {k: [(r["a"], r["b"]) for r in v] for k, v in sc.tracks.items()}
    except Exception as e: row["read_keys_error"] = repr(e)[:200]
    row["data_paths_now"] = [fc.data_path for fc, _ in V57.all_fcurves(R.ob) if "puppet_pin" in fc.data_path]
    for fc, ow in V57.all_fcurves(R.ob):
        if "puppet_pin" in fc.data_path: ow.remove(fc)
    rows[nm[:12] + "(%d)" % len(nm)] = row
case("7 names", rows)
B.dump("b_ranges_%s.json" % KIND, res)
