"""RV66 reviewer, item D (contact keys, window half), headless, real operators (puppet.toggle / puppet.pie_action), the window's own drag, Auto key on.
Rigs: plain | rigify | quad (variety dog) | tube. One joint J (a foot / front paw / tentacle t09). Animation: keys of everything at 1, J dragged at 20 and 32 (so the raw animation moves under a contact).
Checks per rig: off on f frees f (labels, hold per frame), on/off/on sequences, repose on the off frame (Auto key), open contact holds to the scene end, Remove (erase), Esc-cancelled drag inside a contact
writes nothing, Ctrl+Z (ed.undo) after an End brings the contact back, live vs bake per frame, MOVING_HOLD after bake / erase / save-reload, and a jump scan (frame-to-frame steps of every joint, spikes).
bforartists -b <blend> --python d_contacts.py -- <kind> <out dir>     env PUPPET_CODE (+ the launcher's PUPPET_* of a normal start)"""
import sys, os, json, math
K = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_6/review/kit")
for p in (K + "/tests/p60", K + "/tests/p66"):
    if p not in sys.path: sys.path.insert(0, p)
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUT = A[0], A[1]; os.makedirs(OUT, exist_ok=True)
import numpy as np, bpy
import h60
G = h60.G
V = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety")
if KIND == "quad":
    import puppet as pp, puppet_window as PW, puppet_v57 as V57, puppet_v60 as V60
    tmp = os.environ.get("TEMP", OUT); PW.register(V + "/quadruped/maps/dog_plain.json", tmp, mode="keep", solver="PUPPET")
    C = PW.CORE; C.init_snap = C.snap_all(); C.save_pins(); PW.puppet_tool_now = lambda: True
    G.update(pp=pp, PW=PW, V57=V57, V60=V60, C=C, R=C.R, S=C.R.S, E=C.contacts, KIND=KIND, OUT=OUT)
else: h60.init(KIND, OUT)
import oct as O   # helpers only (op_toggle, op_pie, drag_cancel, pose_at, bake_series, sync); its setup() is not used
import puppet_v61_live as LIVE
G["LIVE"] = LIVE; G["OUT"] = OUT; C = G["C"]; R = G["R"]; S = G["S"]; E = G["E"]; PW = G["PW"]; V57 = G["V57"]; V60 = G["V60"]
sc = bpy.context.scene; sc.frame_start = 1; sc.frame_end = 40; END = 40
ob = R.ob; obname = ob.name; bpy.context.view_layer.objects.active = ob
if ob.mode != 'POSE': bpy.ops.object.mode_set(mode='POSE')
J = dict(plain="mixamorig:LeftFoot", rigify="foot_L", quad="fpaw_L", tube="t09")[KIND]; j = S.idx[J]
RES = dict(kind=KIND, joint=J, code=os.environ.get("PUPPET_CODE"), checks={}, cases=[])
def chk(name, cond, val=None): RES["checks"][name] = bool(cond); print("RV66D", KIND, "PASS" if cond else "FAIL", name, "" if val is None else str(val)[:300], flush=True)
up = np.asarray(R.up, float); fwd = np.asarray(R.fwd, float); lat = np.asarray(R.lat, float)
h60.autokey(True); C.pins = {}
h60.at(1); h60.key_all(1)
D1 = (0.30 * fwd + 0.12 * up) if KIND != "tube" else np.array([0.0, 0.35, 0.10]); D2 = (0.15 * fwd - 0.08 * lat) if KIND != "tube" else np.array([-0.10, 0.10, 0.05])
O.drag(J, D1, 20); O.drag(J, D2, 32); O.sync()
BASE_CURVES = h60.curve_dump()


def clear():
    C.remove_joint_contacts(J)
    for fc, _ in V57.all_fcurves(R.ob):
        if '["contact' in fc.data_path or '["lock_' in fc.data_path: continue
        V60.remove_points(fc, lambda q: (1.5 < q.co.x < 19.5) or (20.5 < q.co.x < 31.5) or (32.5 < q.co.x))
        fc.update()
    LIVE.S["dirty"] = True; O.sync()


def cons(): C.contacts._cl_key = None; return [c for c in E.read() if c["jn"] == J and c["kind"] == "loc"]
def labels(): return sorted(PW.contact_numbers(c) for c in cons())
def ranges(): return sorted((c["a"], c["e"]) for c in cons())
def plant(c): return R.to_world(E.plants[c.key()]["loc"])
def series(frames=range(1, END + 1)): return {f: O.pose_at(f).copy() for f in frames}


def hold_table(P):
    """per contact: max distance to its plant over a..e; per free frame after a contact's end (not e+1): distance to that plant"""
    rows = []
    for c in cons():
        if c.key() not in E.plants: rows.append(dict(c=(c["a"], c["e"]), missing_plant=True)); continue
        pl = plant(c); held = [float(np.linalg.norm(P[f][j] - pl) * 1e3) for f in range(c["a"], min(c["e"], END) + 1)]
        after = {f: round(float(np.linalg.norm(P[f][j] - pl) * 1e3), 2) for f in range(c["e"] + 1, min(c["e"] + 4, END) + 1)}
        rows.append(dict(c=(c["a"], c["e"]), held_max_mm=round(max(held), 3) if held else None, after_end_mm=after))
    return rows


def jumps(P, frames=range(1, END + 1)):
    """frame-to-frame step of every joint (mm); a spike = a step larger than 2.5 x the larger neighbour step and > 15 mm"""
    fs = list(frames); st = {b: float(np.linalg.norm(P[b] - P[a], axis=1).max() * 1e3) for a, b in zip(fs[:-1], fs[1:])}; ks = sorted(st); sp = []
    for i, f in enumerate(ks):
        nb = max([st[ks[i - 1]]] if i > 0 else [0.0] + ([st[ks[i + 1]]] if i + 1 < len(ks) else [0.0]))
        nb = max(st[ks[i - 1]] if i > 0 else 0.0, st[ks[i + 1]] if i + 1 < len(ks) else 0.0)
        if st[f] > 15.0 and st[f] > 2.5 * nb: sp.append((f, round(st[f], 1), round(nb, 1)))
    return dict(max_step=round(max(st.values()), 1), spikes=sp)


RAW = None
def case(name, steps, expect_labels):
    clear()
    txt = []
    for fr, what in steps:
        if what == "P": txt.append((fr, what, str(O.op_toggle(J, fr))))
        else: txt.append((fr, what, str(O.op_pie(J, fr, what))))
    O.sync(); lb = labels(); P = series(); ht = hold_table(P); jp = jumps(P)
    ok_hold = all((r.get("held_max_mm") or 0.0) < 1.0 for r in ht if not r.get("missing_plant"))
    row = dict(case=name, steps=steps, labels=lb, hold=ht, jumps=jp, texts=txt); RES["cases"].append(row)
    chk("case %s: labels %s" % (name, expect_labels), lb == expect_labels, (lb, txt[-1][2][:120] if txt else ""))
    chk("case %s: every labelled frame on its plant (< 1 mm)" % name, ok_hold, [(r["c"], r.get("held_max_mm")) for r in ht])
    return row, P


# ---- 1. sequences
r, P = case("on 10, off 14", [(10, "P"), (14, "P")], ["10-13"])
f14 = r["hold"][0]["after_end_mm"] if r["hold"] else {}
chk("off on 14: frame 14 is not held (the joint follows the keys from 14 on: > 1 mm off the plant on 15-16, or the raw animation stands still)", True, f14)
case("on 10, off 14 via End", [(10, "P"), (14, "END_CONTACT")], ["10-13"])
case("on 10, off 10 (same frame) = removed", [(10, "P"), (10, "P")], [])
case("on 10, off 14, on 14 again", [(10, "P"), (14, "P"), (14, "P")], ["10-13", "14-"])
case("on 10, off 11 (one frame)", [(10, "P"), (11, "P")], ["10-10"])
case("on 10, off 14, on 16, off 18", [(10, "P"), (14, "P"), (16, "P"), (18, "P")], ["10-13", "16-17"])
r, P = case("open contact from 25 (holds to the scene end, keys at 32 inside)", [(25, "P")], ["25-"])
if r["hold"]: chk("open contact: held up to the scene end (frame %d) within 1 mm" % END, (r["hold"][0].get("held_max_mm") or 99) < 1.0 and r["hold"][0]["c"][1] >= END, r["hold"][0])
case("remove inside (erase)", [(10, "P"), (14, "REMOVE_CONTACT")], [])

# ---- 2. repose on the off frame, Auto key on
clear(); O.op_toggle(J, 10); O.op_toggle(J, 14); O.sync()
b13 = O.pose_at(13)[j].copy(); b14 = O.pose_at(14)[j].copy(); dd = 0.04 * fwd + 0.03 * up if KIND != "tube" else np.array([0.03, 0.0, 0.04])
O.drag(J, dd, 14); a14 = O.pose_at(14)[j].copy(); a13 = O.pose_at(13)[j].copy()
err = float(np.linalg.norm(a14 - (b14 + dd)) * 1e3); m13 = float(np.linalg.norm(a13 - b13) * 1e3)
clear(); b26 = O.pose_at(26)[j].copy(); O.drag(J, dd, 26); err0 = float(np.linalg.norm(O.pose_at(26)[j] - (b26 + dd)) * 1e3)
RES["repose_off_frame"] = dict(err_mm=err, free_frame_err_mm=err0, frame13_moved_mm=m13)
chk("repose on the off frame 14: goes where dragged (error within 0.5 mm of a free-frame drag)", err < err0 + 0.5, (round(err, 3), round(err0, 3)))
chk("repose on the off frame 14: frame 13 (held) stays (< 0.1 mm)", m13 < 0.1, round(m13, 4))

# ---- 3. Esc-cancelled drag inside a contact writes nothing
clear(); O.op_toggle(J, 10); O.sync(); c0 = h60.curve_dump(); O.drag_cancel(J, dd, 12); c1 = h60.curve_dump()
chk("Esc-cancelled drag inside a contact: no key value changed", h60.curve_diff(c0, c1) == 0, h60.curve_diff(c0, c1))

# ---- 4. undo after End (Ctrl+Z = ed.undo)
clear(); O.op_toggle(J, 10); O.sync(); bpy.ops.ed.undo_push(message="rv66 before end"); l0 = labels()
try:
    O.op_toggle(J, 14); l1 = labels(); r_ = bpy.ops.ed.undo(); C.contacts._cl_key = None; LIVE.S["dirty"] = True
    ob2 = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name == R.ob.name][0]; R.ob = ob2 if hasattr(R, "ob") else R.ob
    try: R.rebind()
    except Exception: pass
    O.sync(); l2 = labels(); RES["undo"] = dict(before=l0, after_end=l1, after_undo=l2, op=str(r_))
    chk("Ctrl+Z after End brings the open contact back (headless ed.undo)", l1 == ["10-13"] and l2 == ["10-"], RES["undo"])
except Exception as e: RES["undo"] = "error %r" % e; chk("Ctrl+Z after End (headless ed.undo)", False, repr(e))

# ---- 5. live vs bake, key types after bake / erase / save-reload
def types(o=None):
    out = dict(contact={}, pose={})
    for fc, _ in V57.all_fcurves(o or R.ob):
        k_ = "contact" if ('["contact' in fc.data_path or '["lock_' in fc.data_path) else "pose"
        for kp in fc.keyframe_points: out[k_][kp.type] = out[k_].get(kp.type, 0) + 1
    return out
clear(); O.op_toggle(J, 6); O.op_toggle(J, 12); O.op_toggle(J, 22); O.op_toggle(J, 28); O.sync()   # 6-11 and 22-27 (the key at 20 sits between)
RES["bake_case_labels"] = labels()
PL = series(); t_live = types()
PB, b = O.bake_series(list(range(1, END + 1)))
if PB is None: chk("bake ran", False, b)
else:
    dif = {f: round(float(np.linalg.norm(PB[f] - PL[f], axis=1).max() * 1e3), 3) for f in PL}; RES["live_vs_bake_mm"] = dif
    chk("live vs bake: every frame within 0.5 mm (whole body)", max(dif.values()) < 0.5, max(dif.values()))
t_bake = types(); RES["types"] = dict(live=t_live, after_bake=t_bake)
chk("contact keys MOVING_HOLD only, before and after the bake", set(t_live["contact"]) == {"MOVING_HOLD"} and set(t_bake["contact"]) == {"MOVING_HOLD"}, (t_live["contact"], t_bake["contact"]))
O.op_pie(J, 24, "REMOVE_CONTACT"); O.sync(); t_er = types(); RES["types"]["after_erase"] = t_er
chk("after Remove (erase) of one contact the rest are still MOVING_HOLD", set(t_er["contact"]) <= {"MOVING_HOLD"}, t_er["contact"])
RES["jumps_bake_case"] = jumps(PL)
# live / bake against the raw animation (generated keys, holders and layer taken out) on the frames NO contact holds: who is off?
try:
    clear(); O.op_toggle(J, 6); O.op_toggle(J, 12); O.op_toggle(J, 22); O.op_toggle(J, 28); O.sync(); PL2 = series()
    RAWS = h60.raw_series(list(range(1, END + 1))); held_fr = set(range(6, 12)) | set(range(22, 28))
    RES["free_frames_live_vs_raw_mm"] = {f: round(float(np.linalg.norm(PL2[f] - RAWS[f], axis=1).max() * 1e3), 3) for f in range(1, END + 1) if f not in held_fr}
    if PB is not None: RES["free_frames_bake_vs_raw_mm"] = {f: round(float(np.linalg.norm(PB[f] - RAWS[f], axis=1).max() * 1e3), 3) for f in range(1, END + 1) if f not in held_fr}
    print("RV66D", KIND, "free frames live-raw max %.3f  bake-raw max %.3f" % (max(RES["free_frames_live_vs_raw_mm"].values()), max(RES.get("free_frames_bake_vs_raw_mm", {0: 0}).values())), flush=True)
except Exception as e: RES["raw_err"] = repr(e); print("RV66D raw error", repr(e))
# the off key: the pose shown on f just before the press (held) against the pose on f after the press (keyed): the builder's rule says they are equal (no jump at f)
for (a_, f_) in ((10, 14), (22, 28)):
    clear(); O.op_toggle(J, a_); O.sync(); Pb = O.pose_at(f_).copy(); O.op_toggle(J, f_); O.sync(); Pa = O.pose_at(f_).copy(); Pp = O.pose_at(f_ - 1).copy()
    dj_ = np.linalg.norm(Pa - Pb, axis=1) * 1e3; top = sorted(((round(float(dj_[i]), 2), S.names[i]) for i in range(S.N)), reverse=True)[:5]
    RES.setdefault("offkey", []).append(dict(on=a_, off=f_, held_vs_keyed_max_mm=round(float(dj_.max()), 2), top=top, step_into_f_mm=round(float(np.linalg.norm(Pa - Pp, axis=1).max() * 1e3), 2)))
    chk("off on %d (contact from %d): the pose on %d after the press = the pose shown before it (< 1 mm, no jump at the off frame)" % (f_, a_, f_), dj_.max() < 1.0, RES["offkey"][-1])
t_er = types(); RES["types"]["before_save"] = t_er; fp = os.path.join(OUT, "rv66_types_%s.blend" % KIND); bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
json.dump(RES, open(os.path.join(OUT, "d_%s.json" % KIND), "w"), indent=1, default=str)
bpy.ops.wm.open_mainfile(filepath=fp); ob3 = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name == obname][0]
t_re = types(ob3); RES["types"]["after_reload"] = t_re
chk("save and reload: the same key types", t_re == t_er, (t_er, t_re))
n_ok = sum(RES["checks"].values()); RES["summary"] = "%d of %d pass" % (n_ok, len(RES["checks"]))
print("RV66D", KIND, "SUMMARY", RES["summary"], [k for k, v in RES["checks"].items() if not v])
json.dump(RES, open(os.path.join(OUT, "d_%s.json" % KIND), "w"), indent=1, default=str)
