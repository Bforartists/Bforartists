"""v5.6 review, item 1: the pin rule (pins / locks re-planted after any change outside the tool's own drags; undo / redo of own drags exact).
Cases: A own drags (false re-plants after drag, extra evaluation, undo, redo; margin to TOL), B small hand edits (missed re-plants), C locks after a hand edit,
D rotation pin after a hand rotation, E whole-character moves, F frame change with animation + auto key, G file save / revert, H pin switched during a drag (finish + undo / cancel).
bforartists -b <copy> --python a1_rule.py -- <code dir> <plain|rigify> <out dir> <tag> <fk|ik>"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import r5
A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT, TAG, MODE = A[0], A[1], A[2], A[3], (A[4] if len(A) > 4 else "fk")
G = r5.init(CODE, KIND, OUT, register=True); C, R, S, J, CT, PW = G["C"], G["R"], G["S"], G["J"], G["CT"], G["PW"]
TOOL = [True]; PW.puppet_tool_now = lambda: TOOL[0]; PW._push_later = lambda msg: bpy.ops.ed.undo_push(message=msg)
sc = bpy.context.scene
LIMBS = {ln: ("ik" if (MODE == "ik" and ln.startswith("leg")) else "fk") for ln in R.limbs}  # IK legs, FK arms in "ik" mode (the hand edits below use FK arm controls)
def reset_():
    r5.reset("fk")
    if KIND == "rigify": R.set_mode(LIMBS); R.vl.update()
def leave(): TOOL[0] = False; PW.tool_sync()
def enter(): TOOL[0] = True; PW.tool_sync()
def push(m): bpy.ops.ed.undo_push(message=m)
def mm(a, b): return round(float(np.linalg.norm(np.asarray(a) - np.asarray(b)) * 1e3), 3)
def pinw(jn): st = C.pins.get(jn); return None if not st or st["loc"] is None else R.to_world(st["loc"]).copy()
out = dict(kind=KIND, mode=MODE, limbs=None, code=CODE, map=G["MAP"], tol=[PW.TOL_MM, PW.TOL_ROT], cases={})
def case(name, d): out["cases"][name] = d; print(TAG, name, json.dumps(r5.r2(d, 4), default=str), flush=True)


def diff_now():
    R.rebind(); R.vl.update(); P, D = R.joint_world(); dm, dr = C.rig_diff(P, D)
    return dict(diff_mm=round(dm, 5), diff_rot=float("%.3g" % dr), nan=bool(np.isnan(P).any() or np.isnan(D).any()))


def gaps():
    """for every pin: how far a re-plant would move it now (pin vs joint, mm; rotation pin: max matrix entry)"""
    R.rebind(); R.vl.update(); P, D = R.joint_world(); o = {}
    for jn, st in C.pins.items():
        j = S.idx[jn]
        if st["loc"] is not None: o[jn] = round(float(np.linalg.norm(st["loc"] - P[j]) / R.K * 1e3), 3)
        if st["rot"] is not None: o[jn + ":rot"] = float("%.3g" % float(np.abs(st["rot"] - D[j]).max()))
    return o


def plant(pins):
    reset_()
    for jn, what in pins: C.toggle(J[jn], what)
    enter(); push("pins"); return {jn: pinw(J[jn]) for jn, w in pins if w == "PIN_LOC"}


def first(o, keys): return {k: round(float(o["steps"][0][S.idx[J[k]]]), 3) for k in keys}
def worst(o, keys): return {k: round(float(o["steps"][:, S.idx[J[k]]].max()), 3) for k in keys}


PINS = [("foot_L", "PIN_LOC"), ("foot_R", "PIN_LOC"), ("foot_L", "PIN_ROT"), ("foot_R", "PIN_ROT"), ("hand_L", "PIN_LOC"), ("hand_L", "PIN_ROT")]
FEETH = ["foot_L", "foot_R", "hand_L"]

# ---- A. own drags: false re-plants (after the drag, after an extra evaluation, after undo, after redo) ----------------------------------------------------
plant(PINS)
moves = [("hand_R", R.up * 0.12 + R.fwd * 0.10), ("hips", -R.up * 0.10 + R.fwd * 0.04), ("chest", R.fwd * 0.08 - R.lat * 0.05), ("head", R.lat * 0.06 + R.fwd * 0.05),
         ("hand_R", -R.up * 0.15 - R.lat * 0.10), ("hips", R.lat * 0.06 + R.up * 0.03), ("elbow_R", R.up * 0.08), ("knee_L", R.fwd * 0.10 + R.up * 0.05)]
rows = []
for jn, v in moves:
    if jn not in J: continue
    o = r5.drag(J[jn], v, n=12); push("drag")
    r = dict(joint=jn, rounds=C.last_rounds, after=diff_now(), gaps_after=gaps())
    R.ob.update_tag(); bpy.context.scene.frame_set(bpy.context.scene.frame_current); r["after_reeval"] = diff_now()
    bpy.ops.ed.undo(); PW.tool_sync(); r["undo_check"] = dict(C.last_check or {}); r["undo_gaps"] = gaps()
    bpy.ops.ed.redo(); PW.tool_sync(); r["redo_check"] = dict(C.last_check or {}); r["redo_gaps"] = gaps()
    ck = C.check_pins("press"); r["press_check"] = ck; rows.append(r)
mx = lambda key, f: max(float(x[key][f]) for x in rows if x[key].get(f) is not None)
case("A own drags: false re-plants", dict(rows=rows, worst_after_mm=mx("after", "diff_mm"), worst_after_rot=mx("after", "diff_rot"), worst_reeval_mm=mx("after_reeval", "diff_mm"), worst_reeval_rot=mx("after_reeval", "diff_rot"),
     worst_undo_mm=mx("undo_check", "diff_mm"), worst_undo_rot=mx("undo_check", "diff_rot"), worst_redo_mm=mx("redo_check", "diff_mm"), worst_redo_rot=mx("redo_check", "diff_rot"),
     replanted=sum(1 for x in rows for k in ("undo_check", "redo_check", "press_check") if x[k].get("replanted")),
     worst_pin_gap_mm=max([float(v) for x in rows for k_, v in x["gaps_after"].items() if not k_.endswith(":rot")] or [0])))

# ---- B. small hand edits: missed re-plants ------------------------------------------------------------------------------------------------------------
def pick(names): return next((n for n in names if n in R.pb), None)
toe = pick(["mixamorig:LeftToeBase", "toe_fk.L", "toe.L", "toe_ik.L"]); fing = pick(["mixamorig:LeftHandIndex1", "f_index.01.L", "mixamorig:LeftHandThumb1", "thumb.01.L"])
mapped_ctl = set(it[0] for it in R.plan("keep")) if hasattr(R, "plan") else set()
free = None
for p in R.pb:
    n = p.name
    if n in mapped_ctl or n.startswith(("MCH", "ORG", "DEF", "VIS")) or n in (toe, fing): continue
    if any(k in n.lower() for k in ("jaw", "eye", "ear", "nose", "lip", "brow", "breast", "prop", "tweak", "palm", "f_", "thumb", "index", "middle", "ring", "pinky")):
        P0, D0 = r5.rigPD(); q0 = tuple(p.rotation_quaternion); e0 = tuple(p.rotation_euler); r5.rot(n, R.lat, 20.0); P1, D1 = r5.rigPD()
        p.rotation_quaternion = q0; p.rotation_euler = e0; R.vl.update()
        if float(np.abs(P1 - P0).max()) == 0.0 and float(np.abs(D1 - D0).max()) == 0.0: free = n; break
edits = [("toe 0.05 deg", lambda: r5.rot(toe, R.lat, 0.05)), ("finger 0.05 deg", lambda: r5.rot(fing, R.lat, 0.05)), ("finger 20 deg", lambda: r5.rot(fing, R.lat, 20.0)),
         ("control that moves no mapped joint (%s) 20 deg" % free, lambda: r5.rot(free, R.lat, 20.0)), ("object scale x1.001", lambda: setattr(R.ob, "scale", tuple(np.array(R.ob.scale) * 1.001))),
         ("object scale x1.00001", lambda: setattr(R.ob, "scale", tuple(np.array(R.ob.scale) * 1.00001))), ("object moved 0.03 mm", lambda: setattr(R.ob, "location", tuple(np.array(R.ob.location) + R.lat * 3e-5))),
         ("pinned hand rotated 0.05 deg", lambda: r5.rot(CT.get("hand_L"), R.fwd, 0.05)), ("pinned hand rotated 0.005 deg", lambda: r5.rot(CT.get("hand_L"), R.fwd, 0.005))]
bres = {}
for name, fn in edits:
    if ("toe" in name and not toe) or ("finger" in name and not fing) or ("no mapped" in name and not free): bres[name] = "skipped (no such control)"; continue
    plant(PINS); r5.drag(J["hand_R"], R.up * 0.05, n=6); push("own drag")
    leave(); P0 = r5.rigP_world(); fn(); R.ob.update_tag(); R.vl.update(); push("hand edit"); P1 = r5.rigP_world(); d = diff_now(); g = gaps()
    enter(); ck = dict(C.last_check or {})
    o = r5.drag(J["hand_R"], R.up * 0.06 + R.fwd * 0.04, n=12); push("drag")
    bres[name] = dict(edit_moved_joints_mm=round(float(np.linalg.norm(P1 - P0, axis=1).max() * 1e3), 4), diff=d, gaps_before_check=g, check=ck, first_frame_pinned_mm=first(o, FEETH), worst_frame_pinned_mm=worst(o, FEETH))
case("B small hand edits", bres)

# ---- C. locks after a hand edit -----------------------------------------------------------------------------------------------------------------------
def ang(P, a, b, c):
    u = P[S.idx[J[b]]] - P[S.idx[J[a]]]; w = P[S.idx[J[c]]] - P[S.idx[J[b]]]
    return math.degrees(math.acos(max(-1, min(1, float(u @ w / np.linalg.norm(u) / np.linalg.norm(w))))))
cres = {}
for what in ("LOCK_JOINT", "LOCK_ROT", "LOCK_STOP"):
    plant([("foot_L", "PIN_LOC"), ("foot_R", "PIN_LOC"), ("elbow_R", what)]); r5.drag(J["hand_R"], R.up * 0.04, n=6); push("own")
    Pa = r5.rigP_world(); a0 = ang(Pa, "uarm_R", "elbow_R", "hand_R")
    leave(); r5.rot(CT["farm_R"], R.lat, 30.0); push("hand edit elbow"); Pe = r5.rigP_world(); a1 = ang(Pe, "uarm_R", "elbow_R", "hand_R"); enter()
    o = r5.drag(J["hand_R"], R.fwd * 0.12 - R.lat * 0.08, n=12); P2 = o["P_after"]; a2 = ang(P2, "uarm_R", "elbow_R", "hand_R")
    cres[what] = dict(elbow_angle_before_edit=round(a0, 2), after_edit=round(a1, 2), after_drag=round(a2, 2), elbow_moved_mm=mm(P2[S.idx[J["elbow_R"]]], Pe[S.idx[J["elbow_R"]]]),
                      uarm_moved_mm=mm(P2[S.idx[J["uarm_R"]]], Pe[S.idx[J["uarm_R"]]]), hand_moved_mm=mm(P2[S.idx[J["hand_R"]]], Pe[S.idx[J["hand_R"]]]), first_frame_elbow_mm=first(o, ["elbow_R"]), check=dict(C.last_check or {}))
    push("d")
case("C locks after a hand edit of the locked elbow (30 deg)", cres)

# ---- D. rotation pin after a hand rotation ------------------------------------------------------------------------------------------------------------
plant([("foot_L", "PIN_LOC"), ("foot_R", "PIN_LOC"), ("hand_L", "PIN_LOC"), ("hand_L", "PIN_ROT")]); r5.drag(J["hand_R"], R.up * 0.04, n=6); push("own")
_, D0 = r5.rigPD(); leave(); r5.rot(CT["hand_L"], R.fwd, 30.0); push("hand rot"); Pe, De = r5.rigPD(); enter(); ck = dict(C.last_check or {})
jl = S.idx[J["hand_L"]]; st = C.pins[J["hand_L"]]
o = r5.drag(J["chest"], R.fwd * 0.10 + R.lat * 0.05, n=12); _, D2 = r5.rigPD()
def rdeg(A_, B_): return round(math.degrees(math.acos(max(-1, min(1, (float(np.trace(A_.T @ B_)) - 1) / 2)))), 3)
case("D rotation pin after a hand rotation 30 deg", dict(check=ck, pin_rot_vs_joint_after_check_deg=rdeg(st["rot"], De[jl]), hand_turn_during_drag_deg=rdeg(D2[jl], De[jl]), hand_vs_pre_edit_deg=rdeg(D2[jl], D0[jl]),
                                                       first_frame_hand_mm=first(o, ["hand_L"])))
push("d")

# ---- E. whole-character moves -------------------------------------------------------------------------------------------------------------------------
eres = {}
for how in (["root", "object"] if KIND == "rigify" else ["object"]):
    pl = plant(PINS); r5.drag(J["hand_R"], R.up * 0.04, n=6); push("own"); leave()
    if how == "root": r5.move("root", -R.lat * 0.30)
    else: R.ob.location = tuple(np.array(R.ob.location) - R.lat * 0.30); R.ob.update_tag(); R.vl.update()
    push("whole move"); Pe = r5.rigP_world(); enter(); ck = dict(C.last_check or {}); g = gaps()
    o = r5.drag(J["hand_R"], R.up * 0.10 + R.fwd * 0.10, n=12); push("d1"); o2 = r5.drag(J["hand_R"], -R.up * 0.10 - R.fwd * 0.10, n=30); push("d2")
    eres[how] = dict(check=ck, pin_gaps_after_check=g, first_frame=first(o, FEETH), worst_frame_d1=worst(o, FEETH), worst_frame_d2=worst(o2, FEETH),
                     end_vs_edit_mm={k: mm(o2["P_after"][S.idx[J[k]]], Pe[S.idx[J[k]]]) for k in FEETH}, hips_moved_mm=mm(o2["P_after"][S.idx[J["hips"]]], Pe[S.idx[J["hips"]]]))
    R.ob.location = (0, 0, 0) if how == "object" else R.ob.location; R.ob.update_tag(); R.vl.update()
case("E whole-character moves 300 mm", eres)

# ---- F. frame change with animation and auto key ------------------------------------------------------------------------------------------------------
reset_(); bpy.context.scene.frame_set(1)
body = CT["body"]; pbb = R.pb[body]; pbb.keyframe_insert("location", frame=1)
animated = [body]
if MODE == "ik" and "footik_L" in CT:
    R.pb[CT["footik_L"]].keyframe_insert("location", frame=1); animated.append(CT["footik_L"])
r5.move(body, R.fwd * 0.10 - R.up * 0.08); pbb.keyframe_insert("location", frame=20)
if MODE == "ik" and "footik_L" in CT: r5.move(CT["footik_L"], R.fwd * 0.12 + R.up * 0.05); R.pb[CT["footik_L"]].keyframe_insert("location", frame=20)
bpy.context.scene.frame_set(1); R.rebind(); R.vl.update(); C.mem = None
for jn, what in [("foot_L", "PIN_LOC"), ("foot_R", "PIN_LOC"), ("foot_R", "PIN_ROT")]: C.toggle(J[jn], what)
enter(); push("pins f1")
P1a = r5.rigP_world(); pins1 = {k: pinw(J[k]) for k in ("foot_L", "foot_R")}
nk0 = None
def nkeys():
    ad = R.ob.animation_data
    if not ad or not ad.action: return 0
    try: return sum(len(fc.keyframe_points) for fc in ad.action.fcurves)
    except Exception:
        n = 0
        for lay in getattr(ad.action, "layers", []):
            for strip in lay.strips:
                for cb in strip.channelbags: n += sum(len(fc.keyframe_points) for fc in cb.fcurves)
        return n
nk0 = nkeys()
bpy.context.scene.frame_set(20); R.rebind(); R.vl.update(); PW.tool_sync(); ck20 = dict(C.last_check or {}); P20 = r5.rigP_world(); g20 = gaps()
bpy.context.scene.tool_settings.use_keyframe_insert_auto = True
o = r5.drag(J["hand_R"], R.up * 0.10 + R.fwd * 0.08, n=12, autokey=True); push("autokey drag f20"); nk1 = nkeys(); P20b = r5.rigP_world()
bpy.context.scene.frame_set(1); R.rebind(); R.vl.update(); P1b = r5.rigP_world(); PW.tool_sync(); ck1 = dict(C.last_check or {}); pins1b = {k: pinw(J[k]) for k in ("foot_L", "foot_R")}
o1 = r5.drag(J["hand_L"], R.up * 0.08, n=12, autokey=True); push("autokey drag f1")
bpy.context.scene.frame_set(20); R.rebind(); R.vl.update(); P20c = r5.rigP_world()
bpy.ops.ed.undo(); PW.tool_sync(); nk_undo = nkeys()
case("F frame change, animation, auto key [%s]" % MODE, dict(animated=animated, keys_before=nk0, keys_after_drag20=nk1, keys_after_undo_of_f1_drag=nk_undo, check_at_20=ck20, gaps_at_20_after_check=g20,
     first_frame_feet_f20=first(o, ["foot_L", "foot_R"]), worst_frame_feet_f20=worst(o, ["foot_L", "foot_R"]), feet_moved_by_f20_drag_mm={k: mm(P20b[S.idx[J[k]]], P20[S.idx[J[k]]]) for k in ("foot_L", "foot_R")},
     frame1_pose_changed_by_f20_drag_mm=round(float(np.linalg.norm(P1b - P1a, axis=1).max() * 1e3), 4), check_at_1=ck1, pins_at_1_vs_original_mm={k: mm(pins1b[k], pins1[k]) for k in pins1},
     first_frame_feet_f1=first(o1, ["foot_L", "foot_R"]), frame20_pose_changed_by_f1_drag_mm=round(float(np.linalg.norm(P20c - P20b, axis=1).max() * 1e3), 4)))
bpy.context.scene.tool_settings.use_keyframe_insert_auto = False

# ---- G. file save / revert ---------------------------------------------------------------------------------------------------------------------------
gres = {}
try:
    reset_(); plant([("foot_L", "PIN_LOC"), ("foot_R", "PIN_LOC"), ("hand_L", "PIN_LOC")]); r5.drag(J["hand_R"], R.up * 0.06, n=8); push("own")
    fp = os.path.join(os.environ.get("TEMP"), "g_saved.blend").replace("\\", "/"); bpy.ops.wm.save_as_mainfile(filepath=fp)
    gap0 = gaps(); bpy.ops.wm.revert_mainfile(); r5.rebind(); globals().update(C=PW.CORE, R=PW.CORE.R, S=PW.CORE.R.S); C_ = PW.CORE
    gres["revert_unchanged"] = dict(ready=C_.ready, pins=sorted(C_.pins), diff_before_check=diff_now(), gaps=gaps())
    PW.tool_sync(); gres["revert_unchanged"]["check"] = dict(C_.last_check or {}); gres["revert_unchanged"]["gaps_after"] = gaps()
    leave(); r5.rot(CT["thigh_L"], R.fwd, 25.0); bpy.ops.wm.save_mainfile(); bpy.ops.wm.revert_mainfile(); r5.rebind(); C = PW.CORE; R = C.R; S = R.S; G["R"] = R
    TOOL[0] = True; C.tool_was_active = True; gres["revert_after_hand_edit_saved"] = dict(ready=C.ready, diff_before_check=diff_now(), gaps_before=gaps())
    PW.tool_sync(); gres["revert_after_hand_edit_saved"].update(check=dict(C.last_check or {}), gaps_after=gaps())
    o = r5.drag(J["hand_R"], R.up * 0.05, n=8); gres["revert_after_hand_edit_saved"]["first_frame"] = first(o, ["foot_L", "foot_R", "hand_L"])
except Exception:
    import traceback; gres["error"] = traceback.format_exc(); print(gres["error"])
case("G file save / revert", gres)

# ---- H. pin switched during a drag ------------------------------------------------------------------------------------------------------------------
hres = {}
for end in ("finish", "cancel"):
    reset_(); plant([("foot_L", "PIN_LOC"), ("foot_R", "PIN_LOC")]); r5.drag(J["hand_R"], R.up * 0.04, n=6); push("own")
    Pp = r5.rigP_world(); jl = S.idx[J["hand_L"]]
    def midfn(d): d.apply(J["hand_L"], "PIN_LOC")
    o = r5.drag(J["chest"], R.fwd * 0.15 - R.up * 0.08 + R.lat * 0.06, n=12, mid=(5, midfn), cancel=(end == "cancel"))
    if end == "finish": push("drag with mid pin")
    Pa = r5.rigP_world(); r = dict(pin_hand_L_vs_joint_after_mm=mm(pinw(J["hand_L"]), Pa[jl]) if pinw(J["hand_L"]) is not None else None, hand_L_moved_by_drag_mm=mm(Pa[jl], Pp[jl]))
    if end == "finish":
        bpy.ops.ed.undo(); PW.tool_sync(); r["after_undo"] = dict(pins=sorted(short for short in C.pins), check=dict(C.last_check or {}), pose_back_mm=round(float(np.linalg.norm(r5.rigP_world() - Pp, axis=1).max() * 1e3), 4))
        bpy.ops.ed.redo(); PW.tool_sync(); r["after_redo"] = dict(pins=sorted(C.pins), check=dict(C.last_check or {}), gaps=gaps())
    else: PW.tool_sync(); r["check_after_cancel"] = dict(C.last_check or {}); r["gaps_after_cancel"] = gaps()
    o2 = r5.drag(J["head"], R.fwd * 0.05, n=12)
    r["next_drag_first_frame_hand_L_mm"] = first(o2, ["hand_L"])["hand_L"]; r["next_drag_worst_frame_hand_L_mm"] = worst(o2, ["hand_L"])["hand_L"]
    r["next_drag_hand_L_moved_mm"] = mm(o2["P_after"][jl], o2["P_before"][jl])
    hres[end] = r
case("H pin switched during a drag", hres)

out["limbs"] = LIMBS; out["limb_modes_found_at_end"] = {ln: R.limb_mode_found(ln) for ln in R.limbs}
r5.dumpj("a1_%s.json" % TAG, out)
print("DONE", flush=True)
bpy.ops.wm.quit_blender()
