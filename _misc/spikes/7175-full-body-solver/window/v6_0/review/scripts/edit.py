"""REVIEW v6.0 item 3: normal-mode edits, then re-entry. -- <tentacle|steps> <out> <op> [policy=ENTER|ALWAYS|MANUAL]
ops: rotkey (rotate + key one bone inside a contact), retime6 (keys of the contact span moved +6, contact keys included), scale15 (all keys scaled x1.5 about frame 1),
delkey (one key pose inside a contact deleted), interp (interpolation of the keys of one frame -> LINEAR), handle (one handle moved), undo (rotkey with ALWAYS, the timer runs, then undo)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv, json, time, re, numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUT, OP = A[0], A[1], A[2]; OPT = dict(a.split("=", 1) for a in A[3:] if "=" in a); POL = OPT.get("policy", "ENTER")
G = rv.init(KIND, OUT); C, R, S, E, V60, LAY = G["C"], G["R"], G["S"], G["E"], G["V60"], G["LAY"]
V60.set_policy(C, POL); sc = rv.sc(); FR = list(range(sc.frame_start, sc.frame_end + 1)); RES = dict(scene=KIND, op=OP, policy=POL, code=rv.CODE)
cons0 = [(c["jn"], c["a"], c["b"]) for c in E.holding()]; RES["contacts_before"] = cons0
c0 = E.holding()[0]; A0, B0 = c0["a"], c0["b"]
def keyframes():
    ks = set()
    for (dp, i), d in rv.adump().items():
        if dp.startswith("pose.bones") and '["contact' not in dp: ks |= set(d)
    return sorted(ks)
KF = keyframes(); seen = {f: (rv.at(f) or rv.Pw()) for f in KF}
bone = "t06" if KIND == "tentacle" else next(it[0] for it in R.plan(C.mode) if it[0].endswith("Spine1"))
fin = A0 + (B0 - A0) // 2
starts = {c["a"] for c in E.holding()} | {c["b"] for c in E.holding() if c["b"]}
inside_keys = [f for f in KF if A0 < f < B0 - 1 and int(f) not in starts] or [f for f in KF if A0 < f < B0 - 1]   # not a frame where a contact starts or ends
rv.leave(); d0 = rv.adump(); l0 = rv.ldump(); V0 = rv.series(FR)
def shift_keys(fn, sel):
    for fc in rv.fcurves_of(rv.action()):
        for k in fc.keyframe_points:
            if sel(k.co.x):
                x = fn(k.co.x); dx = x - k.co.x; k.co.x = x; k.handle_left.x += dx; k.handle_right.x += dx
        fc.update()
mapf = lambda f: f
if OP in ("rotkey", "undo"):
    if OP == "undo": bpy.ops.ed.undo_push(message="before edit")
    f = inside_keys[0] if inside_keys else fin; rv.at(f); pb = R.pb[bone]; rv.rot_ctrl(bone, (1, 0, 0), 12.0); rv.key_bone(bone, f); RES["edit_frame"] = f
    if OP == "undo": bpy.ops.ed.undo_push(message="rot key")
elif OP == "retime6":
    shift_keys(lambda x: x + 6, lambda x: A0 - 1e-3 <= x <= B0 + 1e-3); mapf = lambda f: f + 6 if A0 - 1e-3 <= f <= B0 + 1e-3 else f
elif OP == "retime6b":   # the keys of the frames from the contact's first frame to the frame before its off key, +6 (no key lands on another)
    shift_keys(lambda x: x + 6, lambda x: A0 - 1e-3 <= x <= B0 - 1 + 1e-3); mapf = lambda f: f + 6 if A0 - 1e-3 <= f <= B0 - 1 + 1e-3 else f
elif OP == "scale15":
    shift_keys(lambda x: 1 + (x - 1) * 1.5, lambda x: True); mapf = lambda f: 1 + (f - 1) * 1.5; sc.frame_end = int(1 + (sc.frame_end - 1) * 1.5) + 1
elif OP == "delkey":
    f = inside_keys[0]; RES["edit_frame"] = f
    for fc in rv.fcurves_of(rv.action()):
        if '["contact' in fc.data_path: continue
        for k in reversed(list(fc.keyframe_points)):
            if abs(k.co.x - f) < 1e-3: fc.keyframe_points.remove(k)
        fc.update()
elif OP == "interp":
    f = inside_keys[0]; RES["edit_frame"] = f
    for fc in rv.fcurves_of(rv.action()):
        for k in fc.keyframe_points:
            if abs(k.co.x - f) < 1e-3 and '["contact' not in fc.data_path: k.interpolation = 'LINEAR'
        fc.update()
elif OP == "handle":
    f = inside_keys[0]; RES["edit_frame"] = f
    for fc in rv.fcurves_of(rv.action()):
        if fc.data_path.startswith('pose.bones["%s"].rotation' % bone):
            for k in fc.keyframe_points:
                if abs(k.co.x - f) < 1e-3: k.handle_right_type = 'FREE'; k.handle_left_type = 'FREE'; k.handle_right.y += 0.15
            fc.update(); break
R.ob.update_tag(); rv.at(sc.frame_current)
d1 = rv.adump(); rows = rv.adiff(d0, d1); RES["animator_values_changed_by_the_edit"] = len(rows)
RES["layer_values_changed_by_the_edit"] = rv.ldiff(l0, rv.ldump())
# what the tool does while the animator stays in normal mode: the ALWAYS timer (ticks emulated), nothing for ENTER / MANUAL
t = time.perf_counter(); ticks = 0
if POL == "ALWAYS":
    while ticks < 60:
        r = V60._timer_always(); ticks += 1
        if r is None or (r == 0.3 and not LAY.dirty_contacts(C) and ticks > 2): break
RES["normal_mode_ticks"] = ticks; RES["normal_mode_s"] = round(time.perf_counter() - t, 2)
d2 = rv.adump(); RES["animator_values_changed_in_normal_mode_by_tool"] = len(rv.adiff(d1, d2))
def hold_report():
    return {"%s %d-%s" % (c["jn"].split(":")[-1], c["a"], c["b"]): rv.joint_hold(c, rv.held_frames(c), plant=None) for c in E.holding() if c["kind"] == "loc"}
RES["holds_before_entry"] = hold_report()
if OP == "undo":
    t = time.perf_counter(); bpy.ops.ed.undo(); RES["undo_s"] = round(time.perf_counter() - t, 2); G["PW"]._after_undo(); R.rebind(); rv.arm()
    RES["after_undo_animator_vs_before_edit"] = len(rv.adiff(d0, rv.adump())); RES["after_undo_layer_vs_before_edit"] = rv.ldiff(l0, rv.ldump())
    V2 = rv.series(FR); RES["after_undo_visible_vs_before_edit_mm"] = round(max(float(np.linalg.norm(V2[f] - V0[f], axis=1).max()) for f in FR) * 1e3, 3)
# re-entry
t = time.perf_counter(); rv.enter(); RES["entry_s"] = round(time.perf_counter() - t, 2)
RES["animator_values_changed_by_entry"] = len(rv.adiff(d2, rv.adump())) if OP != "undo" else None
RES["contacts_after"] = [(c["jn"], c["a"], c["b"]) for c in E.holding()]; RES["loose"] = {str(k): [round(v[0], 1), v[1]] for k, v in E.loose.items()}
RES["holds_after_entry"] = hold_report()
# markers: the plant vs the joint on the first frame
mk = []
for c in E.holding():
    if c["kind"] == "loc": rv.at(c["a"]); mk.append(round(rv.mm(R.to_world(E.plants[c.key()]["loc"]), rv.Pw()[rv.jidx(c["jn"])]), 3))
RES["marker_vs_joint_first_frame_mm"] = mk
# key poses: the pose seen before the edit at each key frame (mapped to its new frame) against the pose now (frames the edit itself changed are listed apart)
edited = {RES.get("edit_frame")}
kp = {}
for f in KF:
    nf = mapf(f)
    if abs(nf - round(nf)) > 1e-6 or nf in edited: continue
    rv.at(int(round(nf))); kp[f] = round(float(np.linalg.norm(rv.Pw() - seen[f], axis=1).max()) * 1e3, 2)
RES["key_poses_vs_seen_before_edit_mm"] = kp
rv.dumpj("edit_%s_%s_%s.json" % (KIND, OP, POL), RES); rv.log("EDIT", json.dumps(RES, default=str))
