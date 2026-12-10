"""review test D: hand edits between puppet drags.
(1) the Rigify `hips` control moved by hand (builder: "next drag up to 150 mm off, kit limit"): what is off, and why; same for torso and for the plain Hips.
(2) pins follow a hand edit (tool left, rig posed with its own controls, tool chosen again): foot moved on purpose vs hips moved with the feet expected to stay planted.
bforartists -b --factory-startup <copy.blend> --python rv_hand.py -- <code dir> <plain|rigify> <out dir> <tag>"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
from mathutils import Matrix, Vector
import rv_common as RC

A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
G = RC.init(CODE, KIND, OUT); C, R, S, J = G["C"], G["R"], G["S"], G["J"]
PW = G["PW"]; V54 = G["V54"]
Mo = np.array(R.ob.matrix_world)[:3, :3]
if V54:
    info = PW.register(G["MAP"], os.environ.get("TEMP", OUT), mode="keep", solver="PUPPET"); R = C.R; S = R.S; G["R"] = R; G["S"] = S
    if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
    C.init_snap = C.snap_all()
    TOOL = [True]; PW.puppet_tool_now = lambda: TOOL[0]; PW._push_later = lambda msg: bpy.ops.ed.undo_push(message=msg)
    def leave(): TOOL[0] = False; PW.tool_sync()
    def enter(): TOOL[0] = True; PW.tool_sync()
else:
    def leave(): pass
    def enter(): pass


def reset(mode="fk"):
    C.restore_all(C.init_snap); C.mem = None; C.pins = {}; C.dirty = True; R.clear_animation(); R.rebind()
    if KIND == "rigify" and mode: R.reset_pose(mode); R.vl.update()


def move(ctrl, world_vec):
    pb = R.pb[ctrl]; PM = np.array(pb.matrix)[:3, :3]; B = np.array(pb.matrix_basis)[:3, :3]
    base = (PM / np.linalg.norm(PM, axis=0)) @ np.linalg.inv(B / np.linalg.norm(B, axis=0))
    loc_dir = np.linalg.inv(base) @ np.linalg.inv(Mo) @ np.asarray(world_vec, float)
    pb.location = tuple(np.array(pb.location) + loc_dir / np.cbrt(abs(np.linalg.det(Mo)))); R.vl.update()


def rot(ctrl, world_axis, deg):
    pb = R.pb[ctrl]; PM = np.array(pb.matrix)[:3, :3]; PM = PM / np.linalg.norm(PM, axis=0); B = np.array(pb.matrix_basis)[:3, :3]; B = B / np.linalg.norm(B, axis=0)
    a = np.linalg.inv(PM @ np.linalg.inv(B)) @ np.linalg.inv(Mo) @ np.asarray(world_axis, float); a = a / np.linalg.norm(a)
    pb.matrix_basis = pb.matrix_basis @ Matrix.Rotation(math.radians(deg), 4, Vector(a)); R.vl.update()


def lengths(P):
    return np.array([np.linalg.norm(P[i] - P[S.parent[i]]) if S.parent[i] >= 0 else 0.0 for i in range(S.N)])


out = dict(kind=KIND, code=CODE, v54=V54, hips_edit={}, pins_follow={})
# ---- (1) control moved by hand, then a drag of the left hand (feet pinned) --------------------------------------------------------------------------------
if KIND == "rigify":
    EDITS = [("hips moved 100 mm sideways", "hips", "move", R.lat * 0.10), ("hips moved 150 mm down", "hips", "move", -R.up * 0.15), ("torso moved 100 mm side, 100 down", "torso", "move", R.lat * 0.1 - R.up * 0.1),
             ("hips turned 30 deg", "hips", "rot", (R.fwd, 30.0)), ("chest moved 80 mm fwd", "chest", "move", R.fwd * 0.08)]
else:
    EDITS = [("Hips moved 100 mm sideways", "mixamorig:Hips", "move", R.lat * 0.10), ("Hips moved 150 mm down", "mixamorig:Hips", "move", -R.up * 0.15), ("Spine1 turned 30 deg", "mixamorig:Spine1", "rot", (R.fwd, 30.0))]
for name, ctrl, how, arg in EDITS:
    for pinned in (False, True):
        reset(); C.save_pins() if V54 else None
        if pinned: C.toggle(J["foot_L"], "PIN_LOC"); C.toggle(J["foot_R"], "PIN_LOC")
        L0 = lengths(RC.rigP_world()); leave()
        if how == "move": move(ctrl, arg)
        else: rot(ctrl, arg[0], arg[1])
        enter()
        Prig = RC.rigP_world(); L1 = lengths(Prig)
        pc = R.read_pose(clamp=True)[0]; pu = R.read_pose(clamp=False)[0]
        o = RC.drag(J["hand_L"], R.fwd * 0.10 + R.up * 0.05, n=12)
        d = o["d"]; jd = S.idx[J["hand_L"]]
        dots_vs_rig_at_press = float(np.linalg.norm(R.to_world(d.pose0.P) - o["P_before"], axis=1).max() * 1e3)        # the overlay draws d.joint_world() (solver pose) while dragging
        j_dots = S.names[int(np.argmax(np.linalg.norm(R.to_world(d.pose0.P) - o["P_before"], axis=1)))]
        mv = np.linalg.norm(o["P_after"] - o["P_before"], axis=1) * 1e3
        others = [i for i in range(S.N) if i != jd and not S.anc[i, jd] and not S.anc[jd, i]]
        r = dict(stretch_max_mm=float(np.abs(L1 - L0).max() * 1e3), stretch_joint=S.names[int(np.argmax(np.abs(L1 - L0)))],
                 fk_clamped_vs_rig_mm=float(np.linalg.norm(R.to_world(pc.P) - Prig, axis=1).max() * 1e3), fk_unclamped_vs_rig_mm=float(np.linalg.norm(R.to_world(pu.P) - Prig, axis=1).max() * 1e3),
                 overlay_dots_vs_rig_during_drag_mm=dots_vs_rig_at_press, overlay_dots_joint=j_dots,
                 hand_moved_mm=float(mv[jd]), hand_wanted_mm=float(np.linalg.norm(R.fwd * 0.10 + R.up * 0.05) * 1e3), unrelated_moved_mm=float(mv[others].max()), unrelated_joint=S.names[others[int(np.argmax(mv[others]))]],
                 max_frame_unrelated_mm=float(o["steps"][:, others].max()), viol_max_deg=max(o["viol_deg"]), unfollowed=(o["result"] or {}).get("unfollowed"))
        if pinned: r["feet_moved_mm"] = [float(mv[S.idx[J["foot_L"]]]), float(mv[S.idx[J["foot_R"]]])]
        out["hips_edit"][name + (" | feet pinned" if pinned else "")] = r
        print(TAG, name, "pinned" if pinned else "", {k: (round(v, 1) if isinstance(v, float) else v) for k, v in r.items()}, flush=True)

# ---- (2) pins follow a hand edit -----------------------------------------------------------------------------------------------------------------------------
if V54:
    if KIND == "rigify":
        FOOT = [("foot_L", "thigh_fk.L", (R.lat, 35.0))]; BODY = ("torso", R.fwd * 0.10 - R.up * 0.08)
    else:
        FOOT = [("foot_L", "mixamorig:LeftUpLeg", (R.lat, 35.0))]; BODY = ("mixamorig:Hips", R.fwd * 0.10 - R.up * 0.08)
    for case in ("A: foot moved on purpose (its leg control turned)", "B: body moved by hand, feet expected to stay planted"):
        for limb_mode in (["fk", "ik"] if KIND == "rigify" else [None]):
            reset(limb_mode); C.mode = "keep"
            C.toggle(J["foot_L"], "PIN_LOC"); C.toggle(J["foot_R"], "PIN_LOC"); bpy.ops.ed.undo_push(message="pins")
            pin0 = {k: R.to_world(C.pins[J[k]]["loc"]).copy() for k in ("foot_L", "foot_R")}
            leave()
            if case.startswith("A"):
                jn, ctrl, (ax, deg) = FOOT[0]
                if KIND == "rigify" and limb_mode == "ik": move("foot_ik.L", R.fwd * 0.15 + R.up * 0.08)
                else: rot(ctrl, ax, deg)
            else: move(*BODY)
            bpy.ops.ed.undo_push(message="hand edit")
            Pedit = RC.rigP_world()
            enter()
            pin1 = {k: R.to_world(C.pins[J[k]]["loc"]).copy() for k in ("foot_L", "foot_R")}
            o = RC.drag(J["hand_R"], R.up * 0.10 + R.fwd * 0.10, n=12)
            P2 = RC.rigP_world()
            r = dict(limb_mode=limb_mode, msg=C.msg,
                     feet_moved_by_hand_edit_mm={k: float(np.linalg.norm(Pedit[S.idx[J[k]]] - pin0[k]) * 1e3) for k in pin0},
                     pins_moved_on_reentry_mm={k: float(np.linalg.norm(pin1[k] - pin0[k]) * 1e3) for k in pin0},
                     feet_after_next_drag_vs_planted_place_mm={k: float(np.linalg.norm(P2[S.idx[J[k]]] - pin0[k]) * 1e3) for k in pin0},
                     feet_after_next_drag_vs_after_hand_edit_mm={k: float(np.linalg.norm(P2[S.idx[J[k]]] - Pedit[S.idx[J[k]]]) * 1e3) for k in pin0})
            # one Ctrl+Z after the re-entry: the "pins follow" step is undone -> pose of the hand edit with the old pins; the next drag
            bpy.ops.ed.undo(); R.rebind()
            pin_u = {k: (R.to_world(C.pins[J[k]]["loc"]).copy() if J[k] in C.pins else None) for k in pin0}
            Pu = RC.rigP_world(); o2 = RC.drag(J["hand_R"], R.up * 0.10, n=12); P3 = RC.rigP_world()
            r["after_one_ctrl_z"] = dict(pins_vs_rig_mm={k: (float(np.linalg.norm(pin_u[k] - Pu[S.idx[J[k]]]) * 1e3) if pin_u[k] is not None else None) for k in pin0},
                                         feet_jump_in_next_drag_mm={k: float(np.linalg.norm(P3[S.idx[J[k]]] - Pu[S.idx[J[k]]]) * 1e3) for k in pin0},
                                         biggest_frame_mm=float(o2["steps"].max()))
            out["pins_follow"]["%s [%s]" % (case, limb_mode)] = r
            print(TAG, case, limb_mode, json.dumps(r, default=lambda x: round(float(x), 1)), flush=True)
RC.dumpj("hand_%s_%s.json" % (KIND, TAG), out)
bpy.ops.wm.quit_blender()
