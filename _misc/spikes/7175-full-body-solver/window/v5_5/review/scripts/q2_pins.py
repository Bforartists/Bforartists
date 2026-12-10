"""Q2 (fix B): the pin-versus-joint rule, reviewer's cases (builder's own cases re-measured plus blind ones).
Tool active / left simulated as the builder and the v5.4 review do (PW.puppet_tool_now patched, PW.tool_sync() called). Per mouse move: rig joints.
bforartists -b <copy> --python q2_pins.py -- <code dir> <plain|rigify> <out dir> <tag>"""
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
def mm(a, b): return round(float(np.linalg.norm(np.asarray(a) - np.asarray(b)) * 1e3), 1)
def pinw(k): st = C.pins.get(J[k]); return None if not st or st["loc"] is None else R.to_world(st["loc"]).copy()
def jwk(k): return r5.rigP_world()[S.idx[J[k]]].copy()
out = dict(kind=KIND, code=CODE, map=G["MAP"], cases={})
def case(name, d): out["cases"][name] = d; print(TAG, name, json.dumps(r5.r2(d, 2), default=str), flush=True)


def plant(keys, mode="fk"):
    r5.reset(mode)
    for k in keys: C.toggle(J[k], "PIN_LOC")
    enter(); bpy.ops.ed.undo_push(message="pins"); return {k: pinw(k) for k in keys}


def drag_report(o, keys, plant0):
    st = o["steps"]; P = o["P_after"]
    return dict(first_frame_mm={k: round(float(st[0][S.idx[J[k]]]), 1) for k in keys}, max_frame_mm={k: round(float(st[:, S.idx[J[k]]].max()), 1) for k in keys},
                end_vs_plant_mm={k: mm(P[S.idx[J[k]]], plant0[k]) for k in keys}, end_moved_mm={k: mm(P[S.idx[J[k]]], o["P_before"][S.idx[J[k]]]) for k in keys},
                dragged_moved_mm=None, per_frame={k: [round(float(x), 1) for x in st[:, S.idx[J[k]]]] for k in keys[:2]})


def after_edit(keys, plant0, note):
    Pedit = r5.rigP_world(); enter(); pin1 = {k: pinw(k) for k in keys}
    return dict(note=note, moved_by_edit_mm={k: mm(Pedit[S.idx[J[k]]], plant0[k]) for k in keys}, pin_moved_on_reentry_mm={k: (mm(pin1[k], plant0[k]) if pin1[k] is not None else None) for k in keys},
                msg=C.msg, check=getattr(C, "last_check", None))


HD = R.up * 0.10 + R.fwd * 0.10
FEET = ["foot_L", "foot_R"]
modes = ["fk", "ik"] if KIND == "rigify" else ["fk"]
for mode in modes:
    # B1 body moved by hand, feet planted; short drag (3 moves), then a 12-move drag, then a 30-move drag
    pl = plant(FEET, mode); leave(); r5.move(CT["body"], R.fwd * 0.10 - R.up * 0.08); bpy.ops.ed.undo_push(message="hand edit")
    r = after_edit(FEET, pl, "body control moved 128 mm by hand")
    o = r5.drag(J["hand_R"], R.up * 0.03, n=3); r["short_drag_3_moves"] = drag_report(o, FEET, pl); bpy.ops.ed.undo_push(message="d1")
    o = r5.drag(J["hand_R"], HD, n=12); r["next_drag_12_moves"] = drag_report(o, FEET, pl); bpy.ops.ed.undo_push(message="d2")
    o = r5.drag(J["hand_R"], -HD, n=30); r["third_drag_30_moves"] = drag_report(o, FEET, pl); bpy.ops.ed.undo_push(message="d3")
    bpy.ops.ed.undo(); bpy.ops.ed.undo(); R.rebind(); PW.tool_sync(); r["after_2_undo_vs_plant_mm"] = {k: mm(jwk(k), pl[k]) for k in FEET}
    bpy.ops.ed.redo(); R.rebind(); PW.tool_sync(); r["after_redo_vs_plant_mm"] = {k: mm(jwk(k), pl[k]) for k in FEET}
    case("B1 body moved by hand, feet planted [%s]" % mode, r)
    # B2 leg posed on purpose
    pl = plant(FEET, mode); leave()
    if mode == "ik": r5.move(CT["footik_L"], R.fwd * 0.15 + R.up * 0.08)
    else: r5.rot(CT["thigh_L"], R.lat, 35.0)
    bpy.ops.ed.undo_push(message="hand edit"); Pnew = jwk("foot_L"); r = after_edit(FEET, pl, "left leg posed on purpose")
    o = r5.drag(J["hand_R"], HD, n=12); r["next_drag"] = drag_report(o, FEET, pl); r["foot_L_vs_new_place_mm"] = mm(o["P_after"][S.idx[J["foot_L"]]], Pnew)
    case("B2 left leg posed on purpose [%s]" % mode, r)
    # B3 (blind, Rigify IK): heel roll / foot rotated with a control that is not in the limb's signature
    if mode == "ik" and "foot_heel_ik.L" in R.pb:
        pl = plant(FEET, mode); leave(); r5.rot("foot_heel_ik.L", R.lat, 30.0); bpy.ops.ed.undo_push(message="heel roll"); Pnew = jwk("foot_L")
        r = after_edit(FEET, pl, "foot_heel_ik.L rolled 30 deg (foot posed on purpose)")
        o = r5.drag(J["hand_R"], HD, n=12); r["next_drag"] = drag_report(o, FEET, pl); r["foot_L_vs_rolled_place_mm"] = mm(o["P_after"][S.idx[J["foot_L"]]], Pnew)
        case("B3 blind: heel roll control [ik]", r)
    # B4 (blind): the whole character relocated: Rigify root control / the armature object moved 300 mm sideways
    for how in (["root", "object"] if KIND == "rigify" else ["object"]):
        keys = FEET + ["hand_L"]
        pl = plant(keys, mode); leave()
        if how == "root": r5.move("root", -R.lat * 0.30)
        else: R.ob.location = tuple(np.array(R.ob.location) + np.array([0.3, 0.0, 0.0])); R.vl.update(); R.rebind()
        bpy.ops.ed.undo_push(message="relocate"); Pnew = r5.rigP_world()
        r = after_edit(keys, pl, "whole character moved 300 mm with the %s" % how)
        o = r5.drag(J["hand_R"], HD, n=12); r["next_drag"] = drag_report(o, keys, pl); r["next_drag"]["end_vs_relocated_mm"] = {k: mm(o["P_after"][S.idx[J[k]]], Pnew[S.idx[J[k]]]) for k in keys}
        o = r5.drag(J["hand_R"], -HD, n=30); r["second_drag_30"] = dict(end_vs_relocated_mm={k: mm(o["P_after"][S.idx[J[k]]], Pnew[S.idx[J[k]]]) for k in keys}, hips_moved_mm=mm(o["P_after"][S.idx[J["hips"]]], Pnew[S.idx[J["hips"]]]))
        case("B4 blind: whole character moved (%s) [%s]" % (how, mode), r)
        if how == "object": R.ob.location = tuple(np.array(R.ob.location) - np.array([0.3, 0.0, 0.0])); R.vl.update(); R.rebind()
    # B5 (blind, Rigify): the rig's own `hips` control tilted with hips + feet pinned
    if KIND == "rigify":
        keys = FEET + ["hips"]; pl = plant(keys, mode); leave(); r5.rot("hips", R.lat, 25.0); bpy.ops.ed.undo_push(message="hips tilt")
        r = after_edit(keys, pl, "Rigify hips control tilted 25 deg")
        o = r5.drag(J["hand_R"], HD, n=12); r["next_drag"] = drag_report(o, keys, pl)
        case("B5 blind: Rigify hips control tilted [%s]" % mode, r)
    # B6 the builder's choice: pins on hips, chest, head, hands, feet; body moved by hand
    keys = FEET + ["hips", "chest", "head", "hand_L"]; pl = plant(keys, mode); leave(); r5.move(CT["body"], R.fwd * 0.10); bpy.ops.ed.undo_push(message="body fwd")
    Pe = r5.rigP_world(); r = after_edit(keys, pl, "body moved 100 mm forward; pins on hips, chest, head, left hand, feet")
    o = r5.drag(J["hand_R"], HD, n=12); r["next_drag"] = drag_report(o, keys, pl)
    r["neck_bend_change_deg"] = None
    P1 = o["P_after"]; hj, nj, cj = S.idx[J["head"]], S.idx[J["neck"]], S.idx[J["chest"]]
    def ang(P): a = P[nj] - P[cj]; b = P[hj] - P[nj]; return math.degrees(math.acos(max(-1, min(1, float(a @ b / np.linalg.norm(a) / np.linalg.norm(b))))))
    r["neck_bend_deg_before_after"] = (round(ang(Pe), 1), round(ang(P1), 1))
    case("B6 body moved, trunk + head + hand + feet pinned [%s]" % mode, r)
    # B7 rotation pins (loc + rot on the feet), body turned 30 deg by hand
    r5.reset(mode)
    for k in FEET: C.toggle(J[k], "PIN_LOC"); C.toggle(J[k], "PIN_ROT")
    enter(); bpy.ops.ed.undo_push(message="pins"); pl = {k: pinw(k) for k in FEET}; D0 = {k: r5.rigPD()[1][S.idx[J[k]]] for k in FEET}
    leave(); r5.rot(CT["body"], R.up, 30.0); bpy.ops.ed.undo_push(message="turn"); r = after_edit(FEET, pl, "body turned 30 deg, feet pinned loc+rot")
    o = r5.drag(J["hand_R"], HD, n=12); r["next_drag"] = drag_report(o, FEET, pl)
    D1 = r5.rigPD()[1]
    from skel_gen import rot_angle_deg
    r["feet_rot_vs_plant_deg"] = {k: round(float(rot_angle_deg(D1[S.idx[J[k]]], D0[k])), 1) for k in FEET}
    case("B7 body turned, feet pinned loc+rot [%s]" % mode, r)

# B8 frame change rules (FK)
sc = bpy.context.scene
# (a) no animation: torso moved by hand, feet planted, frame change -> pins should hold
pl = plant(FEET); leave(); r5.move(CT["body"], R.fwd * 0.10 - R.up * 0.08); enter(); sc.frame_set(10); R.rebind(); PW.tool_sync(); pin_a = {k: pinw(k) for k in FEET}
o = r5.drag(J["hand_R"], HD, n=12)
case("B8a frame change, no animation", dict(pins_moved_by_frame_change_mm={k: mm(pin_a[k], pl[k]) for k in FEET}, msg=C.msg, next_drag=drag_report(o, FEET, pl)))
# (b) only the LEFT ARM is animated (keys on upper_arm at 1 and 20); torso moved by hand (not keyed, auto key off); feet planted; frame change to 10
pl = plant(FEET); uc = CT["uarm_L"]; pb = R.pb[uc]
pb.keyframe_insert("rotation_quaternion" if pb.rotation_mode == 'QUATERNION' else "rotation_euler", frame=1); r5.rot(uc, R.fwd, 30.0); pb.keyframe_insert("rotation_quaternion" if pb.rotation_mode == 'QUATERNION' else "rotation_euler", frame=20)
sc.frame_set(1); R.rebind(); R.vl.update(); PW.tool_sync(); C.check_pins("test")
leave(); r5.move(CT["body"], R.fwd * 0.10 - R.up * 0.08); enter(); Pe = r5.rigP_world()
sc.frame_set(10); R.rebind(); R.vl.update(); PW.tool_sync(); pin_b = {k: pinw(k) for k in FEET}
o = r5.drag(J["hand_R"], HD, n=12)
case("B8b frame change, only an arm animated, torso moved by hand (not animated)", dict(body_still_moved_after_frame_change_mm=mm(r5.rigP_world()[S.idx[J["hips"]]], pl.get("hips", Pe[S.idx[J["hips"]]])) if False else None,
     feet_vs_plant_before_frame_change_mm={k: mm(Pe[S.idx[J[k]]], pl[k]) for k in FEET}, pins_moved_by_frame_change_mm={k: mm(pin_b[k], pl[k]) for k in FEET}, msg=C.msg, next_drag=drag_report(o, FEET, pl)))
# (c) the builder's case: torso animated (1, 20), feet planted at 1, auto key, drag at 20; then back to frame 1 and drag again
r5.reset("fk"); pb = R.pb[CT["body"]]; sc.frame_set(1); pb.keyframe_insert("location", frame=1); r5.move(CT["body"], R.fwd * 0.10 - R.up * 0.08); pb.keyframe_insert("location", frame=20)
sc.frame_set(1); R.rebind(); R.vl.update(); C.mem = None
for k in FEET: C.toggle(J[k], "PIN_LOC")
pl = {k: pinw(k) for k in FEET}; enter(); bpy.ops.ed.undo_push(message="pins")
sc.frame_set(20); R.rebind(); R.vl.update(); PW.tool_sync(); pin_c = {k: pinw(k) for k in FEET}; P20 = r5.rigP_world()
o = r5.drag(J["hand_R"], HD, n=12, autokey=True); rc_ = dict(pins_moved_by_frame_change_mm={k: mm(pin_c[k], pl[k]) for k in FEET}, msg=C.msg, at20=drag_report(o, FEET, pl))
sc.frame_set(1); R.rebind(); R.vl.update(); PW.tool_sync(); pin_d = {k: pinw(k) for k in FEET}; P1_ = r5.rigP_world()
rc_["back_to_frame1"] = dict(feet_vs_original_plant_mm={k: mm(P1_[S.idx[J[k]]], pl[k]) for k in FEET}, pins_vs_original_plant_mm={k: mm(pin_d[k], pl[k]) for k in FEET}, msg=C.msg)
o = r5.drag(J["hand_R"], HD, n=12, autokey=True); rc_["back_to_frame1"]["drag"] = drag_report(o, FEET, pl)
case("B8c torso animated 1-20, feet planted at 1, auto key drag at 20, back to 1", rc_)
# B9 tool re-entry with nothing changed: nothing moves, no message
pl = plant(FEET); leave(); enter(); o = r5.drag(J["hand_R"], HD, n=12)
case("B9 re-entry, nothing changed", dict(msg=C.msg, next_drag=drag_report(o, FEET, pl)))
r5.dumpj("q2_%s_%s.json" % (KIND, TAG), out)
bpy.ops.wm.quit_blender()
