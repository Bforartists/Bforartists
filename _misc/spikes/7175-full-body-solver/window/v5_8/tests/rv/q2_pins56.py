"""R55 (item 1) acceptance: the v5.6 pin rule ("pins only hold while the tool is used; any change made outside the tool's own drags plants every pin on its joint again").
Tool active / left simulated as the v5.5 review does (PW.puppet_tool_now patched, PW.tool_sync() called). Every drag measured per mouse move (r5.drag: one Drag.move per move, the evaluated rig read after every move).
bforartists -b <copy> --python q2_pins56.py -- <code dir> <plain|rigify> <out dir> <tag>"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import r5
A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
G = r5.init(CODE, KIND, OUT, register=True); C, R, S, J, CT, PW = G["C"], G["R"], G["S"], G["J"], G["CT"], G["PW"]
TOOL = [True]; PW.puppet_tool_now = lambda: TOOL[0]; PW._push_later = lambda msg: bpy.ops.ed.undo_push(message=msg)
def leave(): TOOL[0] = False; PW.tool_sync()
def enter(): TOOL[0] = True; PW.tool_sync()
def mm(a, b): return round(float(np.linalg.norm(np.asarray(a) - np.asarray(b)) * 1e3), 2)
def pinw(k): st = C.pins.get(J[k]); return None if not st or st["loc"] is None else R.to_world(st["loc"]).copy()
def jwk(k): return r5.rigP_world()[S.idx[J[k]]].copy()
out = dict(kind=KIND, code=CODE, map=G["MAP"], cases={}, checks={})
def case(name, d): out["cases"][name] = d; print(TAG, name, json.dumps(r5.r2(d, 2), default=str), flush=True)
def check(name, ok, why): out["checks"][name] = dict(ok=bool(ok), why=why); print(TAG, "CHECK", name, "PASS" if ok else "FAIL", why, flush=True)
HD = R.up * 0.10 + R.fwd * 0.10
FEET = ["foot_L", "foot_R"]


def plant(keys, mode="fk"):
    r5.reset(mode)
    for k in keys: C.toggle(J[k], "PIN_LOC")
    enter(); bpy.ops.ed.undo_push(message="pins"); return {k: pinw(k) for k in keys}


def report(o, keys, ref):
    """first frame / worst frame movement of each pinned joint during the drag, and where it ends relative to `ref` (where the hand edit left it)"""
    st = o["steps"]; P = o["P_after"]
    return dict(first_frame_mm={k: round(float(st[0][S.idx[J[k]]]), 2) for k in keys}, max_frame_mm={k: round(float(st[:, S.idx[J[k]]].max()), 2) for k in keys},
                end_vs_ref_mm={k: mm(P[S.idx[J[k]]], ref[k]) for k in keys}, end_moved_mm={k: mm(P[S.idx[J[k]]], o["P_before"][S.idx[J[k]]]) for k in keys},
                dragged_hand_R_moved_mm=mm(P[S.idx[J["hand_R"]]], o["P_before"][S.idx[J["hand_R"]]]))


def after_edit(keys):
    """tool comes back after a hand edit: record the joints where the edit left them and the pins after the re-entry check (they must be ON the joints)"""
    Pedit = r5.rigP_world(); enter()
    return Pedit, dict(pin_vs_joint_mm={k: mm(pinw(k), Pedit[S.idx[J[k]]]) for k in keys}, msg=C.msg, replanted=getattr(C, "last_check", {}).get("replanted"))


modes = ["fk", "ik"] if KIND == "rigify" else ["fk"]
for mode in modes:
    # A. FK body control moved 128 mm by hand, feet planted. Next drags.
    pl = plant(FEET, mode); leave(); r5.move(CT["body"], R.fwd * 0.10 - R.up * 0.08); bpy.ops.ed.undo_push(message="hand edit")
    Pe, r = after_edit(FEET); r["moved_by_edit_mm"] = {k: mm(Pe[S.idx[J[k]]], pl[k]) for k in FEET}
    ref = {k: Pe[S.idx[J[k]]].copy() for k in FEET}
    o = r5.drag(J["hand_R"], HD, n=12); r["drag1_12_moves"] = report(o, FEET, ref); bpy.ops.ed.undo_push(message="d1")
    o2 = r5.drag(J["hand_R"], -HD, n=30); r["drag2_30_moves"] = report(o2, FEET, ref); bpy.ops.ed.undo_push(message="d2")
    case("A body moved by hand, feet planted [%s]" % mode, r)
    if mode == "fk":
        check("A first-frame <=1 mm and stays", max(r["drag1_12_moves"]["first_frame_mm"].values()) <= 1.0 and max(r["drag1_12_moves"]["end_vs_ref_mm"].values()) <= 3.0 and max(r["drag2_30_moves"]["end_vs_ref_mm"].values()) <= 3.0,
              "first frame %s, end vs edit %s / %s" % (r["drag1_12_moves"]["first_frame_mm"], r["drag1_12_moves"]["end_vs_ref_mm"], r["drag2_30_moves"]["end_vs_ref_mm"]))
    # B. whole character moved 300 mm: Rigify root / the armature object
    for how in (["root", "object"] if KIND == "rigify" else ["object"]):
        keys = FEET + ["hand_L"]
        pl = plant(keys, mode); leave()
        if how == "root": r5.move("root", -R.lat * 0.30)
        else: R.ob.location = tuple(np.array(R.ob.location) + np.array([0.3, 0.0, 0.0])); R.vl.update(); R.rebind()
        bpy.ops.ed.undo_push(message="relocate"); Pe, r = after_edit(keys)
        r["moved_by_edit_mm"] = {k: mm(Pe[S.idx[J[k]]], pl[k]) for k in keys}; ref = {k: Pe[S.idx[J[k]]].copy() for k in keys}
        o = r5.drag(J["hand_R"], HD, n=12); r["drag1_12_moves"] = report(o, keys, ref)
        o = r5.drag(J["hand_R"], -HD, n=30); r["drag2_30_moves"] = report(o, keys, ref); r["drag2_30_moves"]["hips_moved_mm"] = mm(o["P_after"][S.idx[J["hips"]]], Pe[S.idx[J["hips"]]])
        case("B whole character moved 300 mm with the %s [%s]" % (how, mode), r)
        if mode == "fk": check("B %s: pinned joints move 0.0 mm in the next drags" % how, max(max(r["drag1_12_moves"]["end_moved_mm"].values()), max(r["drag1_12_moves"]["max_frame_mm"].values())) <= 3.0 and max(r["drag1_12_moves"]["first_frame_mm"].values()) <= 1.0 and max(r["drag2_30_moves"]["end_vs_ref_mm"].values()) <= 3.0,
                              "pin vs joint after re-entry %s; first frame %s; end moved %s; after 30-move drag vs relocated %s" % (r["pin_vs_joint_mm"], r["drag1_12_moves"]["first_frame_mm"], r["drag1_12_moves"]["end_moved_mm"], r["drag2_30_moves"]["end_vs_ref_mm"]))
        if how == "object": R.ob.location = tuple(np.array(R.ob.location) - np.array([0.3, 0.0, 0.0])); R.vl.update(); R.rebind()
    # C. Rigify edits the map does not know: heel roll, hips control, chest control: kept (the next drag does not undo them)
    if KIND == "rigify":
        cases = []
        if mode == "ik" and "foot_heel_ik.L" in R.pb: cases.append(("heel roll foot_heel_ik.L 30 deg", FEET, lambda: r5.rot("foot_heel_ik.L", R.lat, 30.0), "foot_heel_ik.L"))
        if mode == "fk": cases += [("hips control tilted 25 deg", FEET + ["hips"], lambda: r5.rot("hips", R.lat, 25.0), "hips"), ("chest control twisted 25 deg (chest pinned too)", FEET + ["chest"], lambda: r5.rot("chest", R.up, 25.0), "chest")]
        for name, keys, fn, ctrl in cases:
            pl = plant(keys, mode); leave(); fn(); bpy.ops.ed.undo_push(message="edit"); ch0 = np.array(R.pb[ctrl].matrix_basis).copy()
            Pe, r = after_edit(keys); ref = {k: Pe[S.idx[J[k]]].copy() for k in keys}; r["moved_by_edit_mm"] = {k: mm(Pe[S.idx[J[k]]], pl[k]) for k in keys}
            o = r5.drag(J["hand_R"], HD, n=12); r["drag1_12_moves"] = report(o, keys, ref); bpy.ops.ed.undo_push(message="d1")
            o = r5.drag(J["hand_R"], -HD, n=30); r["drag2_30_moves"] = report(o, keys, ref)
            r["edited_control_matrix_basis_change"] = round(float(np.abs(np.array(R.pb[ctrl].matrix_basis) - ch0).max()), 5)
            case("C Rigify edit kept: %s [%s]" % (name, mode), r)
            check("C %s kept [%s]" % (name, mode), max(r["drag1_12_moves"]["first_frame_mm"].values()) <= 1.0 and max(r["drag2_30_moves"]["end_vs_ref_mm"].values()) <= 4.0 and r["edited_control_matrix_basis_change"] < 1e-4,
                  "first frame %s, end vs edit %s, control changed by %s" % (r["drag1_12_moves"]["first_frame_mm"], r["drag2_30_moves"]["end_vs_ref_mm"], r["edited_control_matrix_basis_change"]))
# D. frame change on an animated rig, auto key: no jump keyed
sc = bpy.context.scene
r5.reset("fk"); pb = R.pb[CT["body"]]; sc.frame_set(1); pb.keyframe_insert("location", frame=1); r5.move(CT["body"], R.fwd * 0.10 - R.up * 0.08); pb.keyframe_insert("location", frame=20)
sc.frame_set(1); R.rebind(); R.vl.update(); C.mem = None; enter()
for k in FEET: C.toggle(J[k], "PIN_LOC")
bpy.ops.ed.undo_push(message="pins"); pl1 = {k: pinw(k) for k in FEET}
sc.frame_set(20); R.rebind(); R.vl.update(); PW.tool_sync(); P20 = r5.rigP_world(); ref20 = {k: P20[S.idx[J[k]]].copy() for k in FEET}
r = dict(pin_vs_joint_after_frame_change_mm={k: mm(pinw(k), ref20[k]) for k in FEET}, feet_moved_by_animation_mm={k: mm(ref20[k], pl1[k]) for k in FEET}, msg=C.msg)
def keyvals(frame):
    sc.frame_set(frame); R.rebind(); R.vl.update(); return r5.rigP_world()
Pf1_before = keyvals(1); sc.frame_set(20); R.rebind(); R.vl.update(); PW.tool_sync()
o = r5.drag(J["hand_R"], HD, n=12, autokey=True); r["at20_drag"] = report(o, FEET, ref20)
Pf1_after = keyvals(1)
r["frame1_pose_changed_by_the_drag_at_20_mm_max_joint"] = round(float(np.linalg.norm(Pf1_after - Pf1_before, axis=1).max() * 1e3), 3)
r["frame1_feet_vs_original_plant_mm"] = {k: mm(Pf1_after[S.idx[J[k]]], pl1[k]) for k in FEET}
sc.frame_set(20); R.rebind(); R.vl.update(); PW.tool_sync()
case("D frame change on an animated rig, auto key", r)
check("D frame change: no jump keyed", max(r["at20_drag"]["first_frame_mm"].values()) <= 1.0 and r["frame1_pose_changed_by_the_drag_at_20_mm_max_joint"] < 0.01 and max(r["pin_vs_joint_after_frame_change_mm"].values()) <= 0.01,
      "pins on joints after frame change %s, first frame %s, frame 1 pose changed by %.4f mm" % (r["pin_vs_joint_after_frame_change_mm"], r["at20_drag"]["first_frame_mm"], r["frame1_pose_changed_by_the_drag_at_20_mm_max_joint"]))
# E. no change, no replant: tool re-entry, nothing changed; a frame change without animation; the tool's own drag
pl = plant(FEET); leave(); enter(); n0 = C.msg; o = r5.drag(J["hand_R"], HD, n=12)
chk = C.check_pins("probe"); case("E re-entry nothing changed / check after the tool's own drag", dict(msg=n0, next_drag=report(o, FEET, pl), replanted_after_own_drag=chk["replanted"]))
check("E the tool's own drag is not 'a change outside'", not chk["replanted"] and not n0, "msg after re-entry %r, replanted after own drag %s" % (n0, chk["replanted"]))
r5.dumpj("q2_%s_%s.json" % (KIND, TAG), out)
bpy.ops.wm.quit_blender()
