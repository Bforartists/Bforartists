"""REVIEW v6.2 (A.4): detection robustness of the animator's explicit edits. One case per process. Biped steps (right foot held 10-21, right hand 5-17, left foot 1-11).
args: out case     cases: never_shown | two_bones | move_merge | move_pair | nudge | handle | undo_puppet | autosave_write | autosave_open <file> | contact_later | bake_keys | noise
Measures: is the animator's key shown exactly on its frame (ctrl value - key value), which controls are explicit, contact error, what moved."""
import sys, os, json, math, random
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_2/tests/p62"))
import h62
from h62 import *
import puppet_v62_edit as EDIT, puppet_v57 as V57, puppet_v60 as V60

OUT, CASE = A[0], A[1]
THIGH, SHIN = "mixamorig:RightUpLeg", "mixamorig:RightLeg"
RES_ = dict(case=CASE, code=rv.CODE, rule=os.environ.get("PUPPET_RV62_RULE", "-"))


def key_vals(ctrl, f):
    out = {}
    for fc, _ in V57.all_fcurves(rv.arm()):
        m = V60.RE_CH.match(fc.data_path)
        if m and m.group(1) == ctrl and m.group(2) == "rotation_quaternion":
            out[fc.array_index] = fc.evaluate(f)
    return np.array([out[i] for i in range(4)])


def shown_vs_key(ctrl, f):
    rv.at(f); tick(1); q = np.array(R().pb[ctrl].rotation_quaternion); k = key_vals(ctrl, f)
    return round(float(min(np.abs(q - k).max(), np.abs(q + k).max())), 6)


def explicit(): return sorted("%s@%g" % (c.split(":")[-1], f) for c, f in EDIT.X["active"])


def fcs(ctrl, path="rotation_quaternion"):
    out = []
    for fc, _ in V57.all_fcurves(rv.arm()):
        m = V60.RE_CH.match(fc.data_path)
        if m and m.group(1) == ctrl and (path is None or m.group(2) == path): out.append(fc)
    return out


def move_keys(ctrl, f0, f1):
    """Blender's Dope Sheet move: the key goes from f0 to f1; a key the control already had on f1 is replaced (merge of duplicates keeps the moved one)"""
    for fc in fcs(ctrl, None):
        ks = [k for k in fc.keyframe_points if abs(k.co.x - f0) < 1e-3]
        if not ks: continue
        old = [k for k in fc.keyframe_points if abs(k.co.x - f1) < 1e-3]
        for k in old: fc.keyframe_points.remove(k)
        k = [k for k in fc.keyframe_points if abs(k.co.x - f0) < 1e-3][0]; d = f1 - f0
        k.co.x += d; k.handle_left.x += d; k.handle_right.x += d; fc.update()
    R().vl.update()


open_scene("steps", OUT); rv.autokey(False); rv.enter(); tick(2)
A0 = rv.adump()
if CASE == "never_shown":   # the pose of 3 controls at frame 12 duplicated to frame 19 (Shift+D in the Dope Sheet); frame 19 was never shown
    rv.leave(); tick(2); rv.at(3); tick(2)
    RES_["19_shown_before"] = round(19.0, 4) in EDIT.X["shown"]
    for ctrl in (THIGH, SHIN, "mixamorig:Spine1"):
        for fc in fcs(ctrl, None):
            v = fc.evaluate(12); fc.keyframe_points.insert(19, v)
    R().vl.update(); tick(2)
    RES_["explicit"] = explicit(); RES_["thigh_shown_vs_key_19"] = shown_vs_key(THIGH, 19); RES_["contact_err_19"] = contact_err(19)
    RES_["line_19"] = LIVE.overlay_line(C())[0]
    # same thing, but the frame was shown first
elif CASE == "two_bones":   # thigh keyed at 15, then (later) shin keyed at 15
    rv.leave(); rv.at(15); tick(2); P0 = rv.Pw().copy()
    rv.rot_ctrl(THIGH, (1, 0, 0), 10); rv.key_bone(THIGH, 15); R().vl.update(); tick(2); P1 = rv.Pw().copy()
    rv.rot_ctrl(SHIN, (1, 0, 0), 10); P2r = rv.Pw().copy(); rv.key_bone(SHIN, 15); R().vl.update(); tick(2); P2 = rv.Pw().copy()
    RES_["after_second_key_moved_mm"] = dmax(P2, P2r); RES_["explicit"] = explicit()
    RES_["thigh_vs_key"] = shown_vs_key(THIGH, 15); RES_["shin_vs_key"] = shown_vs_key(SHIN, 15)
    rep_w, _ = repeat_diff([x / 4 for x in range(40, 81)]); RES_["repeat_mm"] = rep_w
elif CASE in ("move_merge", "move_pair"):
    rv.leave(); rv.at(15); tick(2); rv.rot_ctrl(THIGH, (1, 0, 0), 15); rv.key_bone(THIGH, 15); R().vl.update(); tick(2)
    RES_["explicit_after_key"] = explicit()
    if CASE == "move_merge":   # 15 -> 18, where the thigh already has a key (replaced)
        move_keys(THIGH, 15, 18); tick(2)
        RES_["explicit_after_move"] = explicit(); RES_["thigh_vs_key_18"] = shown_vs_key(THIGH, 18); RES_["contact_err_18"] = contact_err(18)
    else:   # the same pose keyed again at 25 (outside every contact), then both keys moved by +1 (one Dope Sheet move)
        vals = {fc.array_index: fc.evaluate(15) for fc in fcs(THIGH)}; rv.at(25); tick(1)
        for fc in fcs(THIGH): fc.keyframe_points.insert(25, vals[fc.array_index])
        R().vl.update(); tick(2); move_keys(THIGH, 25, 26); move_keys(THIGH, 15, 16); tick(2)
        RES_["explicit_after_move"] = explicit(); RES_["thigh_vs_key_16"] = shown_vs_key(THIGH, 16)
elif CASE in ("nudge", "handle"):
    rv.leave(); rv.at(15); tick(2); rv.rot_ctrl(THIGH, (1, 0, 0), 15); rv.key_bone(THIGH, 15); R().vl.update(); tick(2); Pk = rv.Pw().copy()
    fc = [f_ for f_ in fcs(THIGH) if f_.array_index == 1][0]; k = [k for k in fc.keyframe_points if abs(k.co.x - 15) < 1e-3][0]
    if CASE == "nudge": k.co.y += 5e-5; k.handle_left.y += 5e-5; k.handle_right.y += 5e-5
    else: k.handle_left_type = 'FREE'; k.handle_right_type = 'FREE'; k.handle_left.y -= 0.05; k.handle_right.y += 0.05; k.interpolation = 'BEZIER'
    fc.update(); R().vl.update(); tick(2)
    RES_["explicit"] = explicit(); RES_["thigh_vs_key_15"] = shown_vs_key(THIGH, 15); RES_["pose_change_at_15_mm"] = dmax(rv.Pw().copy(), Pk); RES_["contact_err_15"] = contact_err(15)
elif CASE == "undo_puppet":   # edit at 15; a puppet pose at 15 (clears it); Ctrl+Z of the puppet pose
    rv.leave(); rv.at(15); tick(2); rv.rot_ctrl(THIGH, (1, 0, 0), 15); rv.key_bone(THIGH, 15); R().vl.update(); tick(2); Pk = rv.Pw().copy()
    bpy.ops.ed.undo_push(message="edit"); RES_["explicit_after_key"] = explicit()
    rv.enter(); rv.autokey(True); tick(2); jn_d = "mixamorig:LeftHand"; rv.drag(jn_d, np.array([0.0, -0.05, 0.03]) * R().height_world, ak=True); tick(2)
    bpy.ops.ed.undo_push(message="puppet pose"); RES_["explicit_after_puppet"] = explicit()
    bpy.ops.ed.undo(); R().rebind(); tick(3); rv.leave(); tick(2)
    RES_["explicit_after_undo"] = explicit(); RES_["thigh_vs_key_15_after_undo"] = shown_vs_key(THIGH, 15); RES_["pose_vs_after_edit_mm"] = dmax(rv.Pw().copy(), Pk)
elif CASE == "autosave_write":   # what an autosave or a crash file holds: the file written without the save handlers (Blender's autosave does not run them)
    rv.leave(); rv.at(15); tick(2); rv.rot_ctrl(THIGH, (1, 0, 0), 15); rv.key_bone(THIGH, 15); R().vl.update(); tick(2)
    RES_["prop_on_object_now"] = EDIT.PROP in rv.arm().keys(); RES_["thigh_vs_key_15"] = shown_vs_key(THIGH, 15)
    hs = [(lst, list(lst)) for lst in (bpy.app.handlers.save_pre, bpy.app.handlers.save_post)]
    for lst, _ in hs: lst.clear()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "autosave_like.blend"), copy=True)
    for lst, old in hs: lst.extend(old)
elif CASE == "autosave_open":   # that file opened with the add-on: is the key shown?
    RES_["prop_in_file"] = EDIT.PROP in rv.arm().keys(); RES_["explicit"] = explicit(); RES_["thigh_vs_key_15"] = shown_vs_key(THIGH, 15); RES_["contact_err_15"] = contact_err(15)
elif CASE == "contact_later":   # a key made in normal mode at frame 25 (no contact there), then a contact over it in puppet mode
    rv.leave(); rv.at(25); tick(2); rv.rot_ctrl(SHIN, (1, 0, 0), 15); rv.key_bone(SHIN, 25); R().vl.update(); tick(2); RES_["explicit_after_key"] = explicit()
    rv.enter(); rv.autokey(True); rv.at(23); tick(2); rv.toggle("mixamorig:RightFoot", "PIN_LOC"); rv.at(28); tick(2); rv.toggle("mixamorig:RightFoot", "PIN_LOC"); tick(2); rv.leave(); tick(2)
    RES_["contacts"] = [(c["jn"], c["a"], c["e"]) for c in cons()]; RES_["shin_vs_key_25"] = shown_vs_key(SHIN, 25); RES_["line"] = LIVE.overlay_line(C())[0]
elif CASE == "bake_keys":   # Graph Editor "Bake keyframes" on the thigh 10..21 (a key on every frame with the curve's own value): every frame inside the contact becomes an "edit"
    rv.leave(); tick(2)
    for t in range(10, 22): rv.at(t); tick(0)
    before = {t: contact_err(t) for t in range(10, 22)}
    for fc in fcs(THIGH, None):
        vs = {t: fc.evaluate(t) for t in range(10, 22)}
        for t, v in vs.items(): fc.keyframe_points.insert(t, v)
        fc.update()
    R().vl.update(); tick(2)
    RES_["explicit_n"] = len(EDIT.X["active"]); RES_["contact_err_before"] = before; RES_["contact_err_after"] = {t: (rv.at(t), tick(0), contact_err(t))[2] for t in range(10, 22)}
elif CASE == "stale_break":   # a key that breaks the contact (line said), then deleted from another frame (Dope Sheet): does the sidebar still list it?
    rv.leave(); rv.at(15); tick(2); rv.rot_ctrl(SHIN, (1, 0, 0), 90); rv.key_bone(SHIN, 15); R().vl.update(); tick(2)
    RES_["breaks_after_key"] = dict(LIVE.S["breaks"]); rv.at(5); tick(2)
    for fc in fcs(SHIN, None):
        for k in [k for k in fc.keyframe_points if abs(k.co.x - 15) < 1e-3]: fc.keyframe_points.remove(k)
        fc.update()
    R().vl.update(); tick(3); RES_["breaks_after_delete_seen_from_frame_5"] = dict(LIVE.S["breaks"]); RES_["explicit"] = explicit()
ch, added = action_rows_changed(rv.adump()); RES_["tool_changed_rows_after"] = len(ch)
json.dump(RES_, open(os.path.join(OUT, "det.json"), "w"), indent=1, default=str); rv.log("DET", json.dumps(RES_, default=str))
