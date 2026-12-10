"""v5.5 test B (finding 3): pin versus joint rule. FK body move with planted feet, a limb moved on purpose (FK and IK), Ctrl+Z after re-entry, hand edit while the tool stays active, frame change with animation.
Measured per mouse move (RC.drag: rig positions after every move). Works on v5.4 code too (reference numbers): bforartists -b --factory-startup <rig.blend> --python t_pins.py -- <code dir> rigify <out dir> <tag>"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
from mathutils import Matrix, Vector
import rv_common as RC

A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
G = RC.init(CODE, KIND, OUT); C, R, S, J = G["C"], G["R"], G["S"], G["J"]; PW = G["PW"]
Mo = np.array(R.ob.matrix_world)[:3, :3]
info = PW.register(G["MAP"], os.environ.get("TEMP", OUT), mode="keep", solver="PUPPET"); R = C.R; S = R.S; G["R"] = R; G["S"] = S
if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
C.init_snap = C.snap_all()
TOOL = [True]; PW.puppet_tool_now = lambda: TOOL[0]; PW._push_later = lambda msg: bpy.ops.ed.undo_push(message=msg)
def leave(): TOOL[0] = False; PW.tool_sync()
def enter(): TOOL[0] = True; PW.tool_sync()
V55 = hasattr(C, "check_pins")


def reset(mode="fk"):
    C.msg = ""; C.restore_all(C.init_snap); C.mem = None; C.pins = {}; C.dirty = True; R.clear_animation(); R.rebind()
    if KIND == "rigify" and mode: R.reset_pose(mode); R.vl.update()
    for a in list(bpy.data.actions): bpy.data.actions.remove(a)
    bpy.context.scene.frame_set(1)


def move(ctrl, world_vec):
    pb = R.pb[ctrl]; PM = np.array(pb.matrix)[:3, :3]; B = np.array(pb.matrix_basis)[:3, :3]
    base = (PM / np.linalg.norm(PM, axis=0)) @ np.linalg.inv(B / np.linalg.norm(B, axis=0))
    pb.location = tuple(np.array(pb.location) + np.linalg.inv(base) @ np.linalg.inv(Mo) @ np.asarray(world_vec, float) / np.cbrt(abs(np.linalg.det(Mo)))); R.vl.update()


def rot(ctrl, world_axis, deg):
    pb = R.pb[ctrl]; PM = np.array(pb.matrix)[:3, :3]; PM = PM / np.linalg.norm(PM, axis=0); B = np.array(pb.matrix_basis)[:3, :3]; B = B / np.linalg.norm(B, axis=0)
    a = np.linalg.inv(PM @ np.linalg.inv(B)) @ np.linalg.inv(Mo) @ np.asarray(world_axis, float); a = a / np.linalg.norm(a)
    pb.matrix_basis = pb.matrix_basis @ Matrix.Rotation(math.radians(deg), 4, Vector(a)); R.vl.update()


def pinw(k): return R.to_world(C.pins[J[k]]["loc"]).copy() if J[k] in C.pins and C.pins[J[k]]["loc"] is not None else None
def mm(a, b): return float(np.linalg.norm(a - b) * 1e3)


def drag_report(o, pin0, keys=("foot_L", "foot_R")):
    P = RC.rigP_world(); st = o["steps"]
    return dict(first_frame_mm={k: round(float(st[0][S.idx[J[k]]]), 2) for k in keys}, max_frame_mm={k: round(float(st[:, S.idx[J[k]]].max()), 2) for k in keys},
                per_frame_foot_L=[round(float(x), 1) for x in st[:, S.idx[J["foot_L"]]]],
                final_vs_planted_mm={k: round(mm(P[S.idx[J[k]]], pin0[k]), 1) for k in keys}, hand_moved_mm=round(float(np.linalg.norm(o["P_after"][S.idx[J["hand_R"]]] - o["P_before"][S.idx[J["hand_R"]]]) * 1e3), 1))


out = dict(kind=KIND, code=CODE, v55=V55, cases={})
def case(name, d): out["cases"][name] = d; print(TAG, name, json.dumps(d, default=lambda x: round(float(x), 2)), flush=True)

if KIND == "rigify": BODY = ("torso", R.fwd * 0.10 - R.up * 0.08); LEG = ("thigh_fk.L", (R.lat, 35.0)); IKF = "foot_ik.L"
else: BODY = ("mixamorig:Hips", R.fwd * 0.10 - R.up * 0.08); LEG = ("mixamorig:LeftUpLeg", (R.lat, 35.0)); IKF = None
HANDDRAG = (R.up * 0.10 + R.fwd * 0.10)
for limb in (["fk", "ik"] if KIND == "rigify" else [None]):
    # ---- B: body moved by hand, feet planted
    reset(limb); C.toggle(J["foot_L"], "PIN_LOC"); C.toggle(J["foot_R"], "PIN_LOC"); bpy.ops.ed.undo_push(message="pins")
    pin0 = {k: pinw(k) for k in ("foot_L", "foot_R")}
    leave(); move(*BODY); bpy.ops.ed.undo_push(message="hand edit"); Pedit = RC.rigP_world()
    enter()
    pin1 = {k: pinw(k) for k in pin0}
    r = dict(feet_moved_by_edit_mm={k: round(mm(Pedit[S.idx[J[k]]], pin0[k]), 1) for k in pin0}, pins_moved_on_reentry_mm={k: round(mm(pin1[k], pin0[k]), 2) for k in pin0}, msg=C.msg)
    o = RC.drag(J["hand_R"], HANDDRAG, n=12); r["next_drag"] = drag_report(o, pin0)
    # Ctrl+Z once after the re-entry
    bpy.ops.ed.undo(); R.rebind(); PW.tool_sync()
    pin_u = {k: pinw(k) for k in pin0}; Pu = RC.rigP_world()
    o2 = RC.drag(J["hand_R"], R.up * 0.10, n=12); P3 = RC.rigP_world()
    r["after_one_ctrl_z"] = dict(pins_moved_by_undo_mm={k: (round(mm(pin_u[k], pin0[k]), 2) if pin_u[k] is not None else None) for k in pin0},
                                 first_frame_mm={k: round(float(o2["steps"][0][S.idx[J[k]]]), 2) for k in pin0}, max_frame_mm={k: round(float(o2["steps"][:, S.idx[J[k]]].max()), 2) for k in pin0})
    bpy.ops.ed.redo(); R.rebind(); PW.tool_sync(); pin_r = {k: pinw(k) for k in pin0}; Pr = RC.rigP_world()     # the state "new pose + old pins" (what the Move tool's step holds): redo of the hand edit
    if os.environ.get("DBG"): print("DBGGAP", limb, {k: v for k, v in C.gaps().items()}, "rigfoot", RC.rigP_world()[S.idx[J["foot_L"]]], "pin", pinw("foot_L"), "mat", np.array(R.pb["foot_ik.L"].matrix)[:3,3] if limb=="ik" else None, flush=True)
    o3 = RC.drag(J["hand_R"], R.up * 0.10, n=12)
    r["after_undo_redo_(new pose, old pins)"] = dict(pins_moved_mm={k: round(mm(pin_r[k], pin0[k]), 2) for k in pin0}, msg=C.msg, first_frame_mm={k: round(float(o3["steps"][0][S.idx[J[k]]]), 2) for k in pin0}, max_frame_mm={k: round(float(o3["steps"][:, S.idx[J[k]]].max()), 2) for k in pin0})
    case("B body moved by hand, feet planted [%s]" % limb, r)
    # ---- A: foot limb moved on purpose
    reset(limb); C.toggle(J["foot_L"], "PIN_LOC"); C.toggle(J["foot_R"], "PIN_LOC"); bpy.ops.ed.undo_push(message="pins")
    pin0 = {k: pinw(k) for k in ("foot_L", "foot_R")}
    leave()
    if limb == "ik": move(IKF, R.fwd * 0.15 + R.up * 0.08)
    else: rot(LEG[0], LEG[1][0], LEG[1][1])
    bpy.ops.ed.undo_push(message="hand edit"); Pedit = RC.rigP_world()
    enter(); pin1 = {k: pinw(k) for k in pin0}
    o = RC.drag(J["hand_R"], HANDDRAG, n=12); P2 = RC.rigP_world()
    r = dict(foot_L_moved_on_purpose_mm=round(mm(Pedit[S.idx[J["foot_L"]]], pin0["foot_L"]), 1), pin_foot_L_followed_mm=round(mm(pin1["foot_L"], pin0["foot_L"]), 1), pin_foot_R_moved_mm=round(mm(pin1["foot_R"], pin0["foot_R"]), 2),
             foot_L_slip_after_drag_vs_new_place_mm=round(mm(P2[S.idx[J["foot_L"]]], Pedit[S.idx[J["foot_L"]]]), 1), foot_R_slip_mm=round(mm(P2[S.idx[J["foot_R"]]], Pedit[S.idx[J["foot_R"]]]), 1), msg=C.msg,
             first_frame_mm={k: round(float(o["steps"][0][S.idx[J[k]]]), 2) for k in pin0})
    case("A foot limb moved on purpose [%s]" % limb, r)
    # ---- G/R while the tool stays active (no leave/enter): a body move, then a press
    reset(limb); C.toggle(J["foot_L"], "PIN_LOC"); C.toggle(J["foot_R"], "PIN_LOC")
    pin0 = {k: pinw(k) for k in ("foot_L", "foot_R")}
    move(*BODY); Pedit = RC.rigP_world()
    o = RC.drag(J["hand_R"], HANDDRAG, n=12); r = drag_report(o, pin0); r["feet_moved_by_edit_mm"] = {k: round(mm(Pedit[S.idx[J[k]]], pin0[k]), 1) for k in pin0}
    case("C body moved with G while the tool stays active [%s]" % limb, r)

# ---- frame change with animation (FK legs): torso keyed at frames 1 and 20, feet planted at frame 1, auto key on, drag at frame 20
reset("fk"); sc = bpy.context.scene
bodyc = BODY[0]; pb = R.pb[bodyc]
sc.frame_set(1); pb.keyframe_insert("location", frame=1); move(*BODY); pb.keyframe_insert("location", frame=20); sc.frame_set(1); R.vl.update(); R.rebind()
C.toggle(J["foot_L"], "PIN_LOC"); C.toggle(J["foot_R"], "PIN_LOC"); pin0 = {k: pinw(k) for k in ("foot_L", "foot_R")}
sc.frame_set(20); R.rebind(); R.vl.update(); PW.tool_sync()
P20 = RC.rigP_world(); pin_f = {k: pinw(k) for k in pin0}
for a in list(bpy.data.actions): pass
before_keys = {k: None for k in ()}
o = RC.drag(J["hand_R"], HANDDRAG, n=12, autokey=True); P_after = RC.rigP_world()
case("F frame change (torso animated, feet planted on frame 1, drag on frame 20, auto key)",
     dict(feet_vs_planted_frame1_mm={k: round(mm(P20[S.idx[J[k]]], pin0[k]), 1) for k in pin0}, pins_moved_by_frame_change_mm={k: round(mm(pin_f[k], pin0[k]), 1) for k in pin0},
          first_frame_mm={k: round(float(o["steps"][0][S.idx[J[k]]]), 2) for k in pin0}, feet_moved_by_drag_mm={k: round(mm(P_after[S.idx[J[k]]], P20[S.idx[J[k]]]), 1) for k in pin0}, msg=C.msg))
RC.dumpj("pins_%s_%s.json" % (KIND, TAG), out)
bpy.ops.wm.quit_blender()
