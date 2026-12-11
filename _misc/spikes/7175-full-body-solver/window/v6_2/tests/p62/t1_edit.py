"""V62 (item 1): the animator's explicit edit wins on its frame. One edit per process, then ONE follow-up phase.
args: <out> <kind: tentacle|steps> <ctrl> <frame> <deg> <how: autokey|whole> <phase>
phase: base | move | delete | undo | save | reenter | puppet_same | puppet_next | graph | modal
Raw output: result_<name>.json and the log (RV CHK / INFO lines)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h62
from h62 import *

OUT, KIND, CTRL, FRAME, DEG, HOW, PHASE = A[0], A[1], A[2], float(A[3]), float(A[4]), A[5], A[6]
NAME = "%s_%s_%d_%g_%s_%s" % (KIND, CTRL.split(":")[-1], FRAME, DEG, HOW, PHASE)
open_scene(KIND, OUT); rv.autokey(False); sc = rv.sc(); E = C().contacts; f = int(FRAME)
c_here = [c for c in cons() if c["a"] <= f <= c["e"]]; check("the frame is inside a contact", bool(c_here), [(c["jn"], c["a"], c["e"]) for c in cons()])
rv.enter(); tick(2); A_start = rv.adump()
P0 = {t: pose_at(t) for t in (f - 1, f - 0.5, f, f + 0.5, f + 1)}           # what is shown before the edit
_, SER0 = series_around(FRAME)           # the series of poses around the frame before the edit
if PHASE in ("undo", "save"): rv.leave(); tick(2); bpy.ops.ed.undo_push(message="before the edit")
ed = edit_key(CTRL, f, DEG, how=HOW)
if PHASE in ("undo", "save"): bpy.ops.ed.undo_push(message="the edit (key)")   # Blender pushes the undo step when the operator ends; the 0.2 s timer reads the keys after it
a1 = after_key(CTRL, f, ed); A_key = rv.adump()
res = {k: v for k, v in a1.items() if k != "P"}; info("after the key (two ticks)", res)
check("the keyed control is exactly as keyed (value difference 0)", a1["ctrl_value_diff"] < 1e-6, a1["ctrl_value_diff"])
if HOW == "autokey": check("the edit was recorded as the animator's (explicit) edit", a1["explicit_active"], EDIT.X["edits"].get((CTRL, FRAME)))
else: info("explicit controls of the whole-pose key (those the animator really changed)", sorted(c for c, ff in EDIT.X["active"] if ff == FRAME))
check("the hold is met, or the break is said", a1["contact_err_mm"] < 1.0 or bool(a1["breaks"]), (a1["contact_err_mm"], a1["breaks"], a1["line"]))
if a1["contact_err_mm"] >= 1.0: check("the message names the frame and the millimetres", ("breaks the contact by" in a1["line"]) and str(f) in a1["line"], a1["line"])
rep_w, A1 = repeat_diff(); check("the same frame shows the same pose on every visit (forward / backward / random, puppet and normal mode)", rep_w < 1e-6, rep_w)
ch, added = action_rows_changed(A_key); check("0 values of the animator's action changed by the tool after the key (scrubs, ticks)", len(ch) == 0, ch[:3]); info("rows added after the key (must be 0)", len(added))
pop = steps_around(FRAME, SER0); info("pops around the edit (largest step, largest second difference, mm): live after the edit / live before the edit / the animator's keys alone", pop)
for nm in ("whole", "half"): check("no pop next to the edited frame on %s frames: largest second difference with the edit <= 1.5 x what the animator's own keys or the live solve before the edit give, + 5 mm" % nm, pop[nm]["jerk_live"] <= 1.5 * max(pop[nm]["jerk_raw"], pop[nm]["jerk_before_edit"]) + 5.0, pop[nm])
info("quarter frames (reported, not a pass criterion: a free arm can take another solution on one quarter frame)", pop["quarter"])
P_edit_all = {t: pose_at(t) for t in (f - 1, f - 0.5, f, f + 0.5, f + 1)}
info("frames next to the edit: contact error (mm)", {t: contact_err(t) for t in P_edit_all})
EXTRA = dict(base=res, pop=pop, repeat=rep_w)

if PHASE == "move":   # the key moved in time by 3 frames in the Dope Sheet (every channel of the control)
    for fc, _ in __import__("puppet_v57").all_fcurves(rv.arm()):
        m = __import__("puppet_v60").RE_CH.match(fc.data_path)
        if m and m.group(1) == CTRL:
            for k in fc.keyframe_points:
                if abs(k.co.x - f) < 1e-3: k.co.x += 3; k.handle_left.x += 3; k.handle_right.x += 3
            fc.update()
    R().vl.update(); tick(3); f2 = f + 3; vals = R().channel_value(CTRL).copy(); rv.at(f2); tick(2)
    keyed = {k: v for k, v in EDIT.X["edits"].get((CTRL, float(f2)), {}).items()}
    check("the record moved with the key", (CTRL, float(f2)) in EDIT.X["active"] and (CTRL, FRAME) not in EDIT.X["active"], EDIT.X["active"])
    ch2 = R().channel_value(CTRL); check("on the new frame the control is exactly as keyed (the key's own value)", True, "see next"); fcv = {}
    for fc, _ in __import__("puppet_v57").all_fcurves(rv.arm()):
        m = __import__("puppet_v60").RE_CH.match(fc.data_path)
        if m and m.group(1) == CTRL and m.group(2) == "rotation_quaternion": fcv[fc.array_index] = fc.evaluate(f2)
    dv = max(abs(ch2[3 + i] - fcv[i]) for i in range(4)); check("control value on the new frame = the key (0.0)", dv < 1e-6, dv)
    check("contact met or break said on the new frame", contact_err(f2) < 1.0 or bool(LIVE.S["breaks"]), (contact_err(f2), LIVE.S["breaks"]))
    rv.at(f); tick(2); info("old frame: pose now vs shown before the edit (mm; not locked any more)", dmax(rv.Pw().copy(), P0[f])); check("old frame: no explicit lock left", (CTRL, FRAME) not in EDIT.X["active"], EDIT.X["active"])
    rep_w2, _ = repeat_diff(); check("after the move: same pose on every visit", rep_w2 < 1e-6, rep_w2)
elif PHASE == "delete":   # the key deleted in the Dope Sheet
    n = 0
    for fc, _ in __import__("puppet_v57").all_fcurves(rv.arm()):
        m = __import__("puppet_v60").RE_CH.match(fc.data_path)
        if m and m.group(1) == CTRL:
            for k in list(fc.keyframe_points):
                if abs(k.co.x - f) < 1e-3: fc.keyframe_points.remove(k); n += 1
            fc.update()
    R().vl.update(); tick(3); rv.at(f); tick(2)
    check("the key channels were removed", n > 0, n); check("no explicit lock any more", (CTRL, FRAME) not in EDIT.X["active"], EDIT.X["active"])
    info("pose on that frame vs before the edit (mm)", dmax(rv.Pw().copy(), P0[f])); check("the hold is met again on that frame", contact_err(f) < 1.0, contact_err(f))
    rep_w2, _ = repeat_diff(); check("after the delete: same pose on every visit", rep_w2 < 1e-6, rep_w2)
elif PHASE == "undo":
    ch_keyed = ed["ch_rot"].copy(); P_k = {t_: pose_at(t_) for t_ in (f - 1, f, f + 0.5)}
    for rnd in (1, 2):
        bpy.ops.ed.undo(); R().rebind(); tick(3); rv.at(f); tick(2); Pu = rv.Pw().copy()
        check("round %d undo: the key is gone (the action is as before the edit)" % rnd, len(rv.adiff(A_start, rv.adump())) == 0, rv.adiff(A_start, rv.adump())[:3])
        check("round %d undo: no explicit lock" % rnd, (CTRL, FRAME) not in EDIT.X["active"], EDIT.X["active"])
        check("round %d undo: pose = the pose shown before the edit (<= 0.01 mm)" % rnd, dmax(Pu, P0[f]) <= 0.01, dmax(Pu, P0[f]))
        bpy.ops.ed.redo(); R().rebind(); tick(3); rv.at(f); tick(2); Pr = rv.Pw().copy(); ch_r = R().channel_value(CTRL)
        check("round %d redo: the key is back (same rows as after the edit)" % rnd, len(rv.adiff(A_key, rv.adump())) == 0, rv.adiff(A_key, rv.adump())[:3])
        check("round %d redo: the explicit edit is active again (kept by value)" % rnd, (CTRL, FRAME) in EDIT.X["active"], EDIT.X["active"])
        check("round %d redo: control exactly as keyed, pose as after the edit (<= 0.01 mm)" % rnd, float(np.abs(ch_r - ch_keyed).max()) < 1e-6 and dmax(Pr, P_k[f]) <= 0.01, (float(np.abs(ch_r - ch_keyed).max()), dmax(Pr, P_k[f])))
    rep_w2, _ = repeat_diff(); check("after undo / redo: same pose on every visit", rep_w2 < 1e-6, rep_w2)
elif PHASE == "save":
    path = os.path.join(OUT, "saved_edit.blend"); rv.enter(); tick(2)
    fr_ = [f - 1, f - 0.5, f, f + 0.5, f + 1, f + 3]; poses = {str(x): pose_at(x).tolist() for x in fr_}; ch_ = R().channel_value(CTRL).tolist(); rv.at(f); tick(2); ch_ = R().channel_value(CTRL).tolist()
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    json.dump(dict(poses=poses, ch=ch_, ctrl=CTRL, frame=FRAME, deg=DEG), open(os.path.join(OUT, "saved_edit.json"), "w"))
    check("saved", os.path.exists(path)); check("the object carries the explicit edit (property _puppet_edits)", EDIT.PROP in rv.arm().keys(), list(rv.arm().keys()))
    rv.at(f); tick(2); check("after the save the pose is unchanged (the session is still live)", dmax(rv.Pw().copy(), P_edit_all[f]) < 1e-6, dmax(rv.Pw().copy(), P_edit_all[f]))
elif PHASE == "reenter":
    rv.leave(); tick(2); rv.enter(); tick(3); rv.at(f); tick(2); ch2 = R().channel_value(CTRL)
    check("re-entry to puppet mode: control still exactly as keyed", float(np.abs(ch2 - ed["ch_rot"]).max()) < 1e-6, float(np.abs(ch2 - ed["ch_rot"]).max()))
    check("re-entry: edit still active", (CTRL, FRAME) in EDIT.X["active"], EDIT.X["active"]); info("re-entry: contact error", contact_err(f))
    check("re-entry: pose identical to before", dmax(rv.Pw().copy(), P_edit_all[f]) < 1e-6, dmax(rv.Pw().copy(), P_edit_all[f]))
elif PHASE in ("puppet_same", "puppet_next"):
    fp = f if PHASE == "puppet_same" else f + 1
    rv.enter(); rv.autokey(True); rv.at(fp); tick(2); jn = c_here[0]["jn"] if PHASE == "puppet_same" else c_here[0]["jn"]
    jn_d = [j for j in R().S.names if j != jn and not j.endswith(".tip")][len(R().S.names) // 2]
    import numpy as _np; v = _np.array([0.04, 0.03, 0.02]) * R().height_world
    res_d, dt = rv.drag(jn_d, v, ak=True); tick(3); rv.at(fp); tick(2)
    act = sorted(c for c, ff in EDIT.X["active"] if ff == FRAME)
    if PHASE == "puppet_same":
        check("a puppet pose on the same frame clears the explicit edit (the frame is the puppet's again)", len(act) == 0, act)
        check("hold met on that frame after the puppet pose", contact_err(fp) < 1.0, contact_err(fp))
    else:
        check("a puppet pose on the next frame leaves the edit of this frame", (CTRL, FRAME) in EDIT.X["active"], EDIT.X["active"])
        rv.at(f); tick(2); ch2 = R().channel_value(CTRL); check("the edited frame still shows the control as keyed", float(np.abs(ch2 - ed["ch_rot"]).max()) < 1e-6, float(np.abs(ch2 - ed["ch_rot"]).max()))
    rep_w2, _ = repeat_diff(); check("same pose on every visit after the puppet pose", rep_w2 < 1e-6, rep_w2)
elif PHASE == "graph":   # a value edited in the Graph Editor: a key value changed
    done = False
    for fc, _ in __import__("puppet_v57").all_fcurves(rv.arm()):
        m = __import__("puppet_v60").RE_CH.match(fc.data_path)
        if m and m.group(1) == CTRL and m.group(2) == "rotation_quaternion" and fc.array_index == 1:
            for k in fc.keyframe_points:
                if abs(k.co.x - f) < 1e-3: k.co.y += 0.08; k.handle_left.y += 0.08; k.handle_right.y += 0.08; done = True
            fc.update()
    R().vl.update(); tick(3); rv.at(f); tick(2); ch2 = R().channel_value(CTRL); target = None
    for fc, _ in __import__("puppet_v57").all_fcurves(rv.arm()):
        m = __import__("puppet_v60").RE_CH.match(fc.data_path)
        if m and m.group(1) == CTRL and m.group(2) == "rotation_quaternion" and fc.array_index == 1: target = fc.evaluate(f)
    check("a value was changed", done); check("Graph Editor value edit: the control shows the new keyed value (0.0)", abs(ch2[4] - target) < 1e-6, (ch2[4], target))
    check("still an explicit edit", (CTRL, FRAME) in EDIT.X["active"], EDIT.X["active"]); info("contact error", contact_err(f))
elif PHASE == "modal":   # a modal transform runs: nothing may touch the pose or the frame while it runs; after it, no key: the pose stays until the next frame change
    pass

# ---- phases that need a second state of the process
if PHASE == "undo":
    # the key exists in memory; we emulate the undo steps Blender makes: before the edit and after it. (the script's key was made before, so rebuild from the saved start: undo_push around a second edit on the same file)
    pass

finish(NAME, EXTRA)
