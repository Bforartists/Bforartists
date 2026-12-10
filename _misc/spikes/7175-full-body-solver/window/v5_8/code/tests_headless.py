"""W5 / M51 / M52 / M53 headless tests of the window edition's logic on kit v5.3 (Core / Drag, no window). NEW FILE.
M53: do_drag() rests like the window timer (settle until not pending, then polish until tight); 13 (old solver through the same step() path, workaround gone), 15 (three carry modes), new 16 (release stopped early), 17 (pin switched off mid-drag fades), 18 (rotation pin switched on mid-drag), 19 (pose at rest = released pose).
 M51: targets in scene units (Drag.move = DragSession.step), mid-drag switches, out-and-back, pins across undo, LOCK joint.
M52: step() is anytime: after the moves the mouse "stops" and the pose is settled with settle() ticks before it is measured (the immediate numbers are recorded too); new tests 3b (cancel while pending), 11 (flick tick by tick),
12 (release time of far targets: is the freeze guard still needed), 13 (old solver through step()), 14 (erratic 300 moves, step and settle times), 15 (sidebar tuning: budget and carry).
bforartists -b --factory-startup <rig.blend> --python tests_headless.py -- <plain|rigify> <results dir>"""
import sys, os, json, math, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import bpy
import puppet as pp
import puppet_window as PW
from skel_gen import rot_angle_deg

KIND, OUT = sys.argv[sys.argv.index("--") + 1:][:2]
os.makedirs(OUT, exist_ok=True)
TMP = os.environ.get("TEMP", OUT)
if KIND == "plain":
    import automap  # V58 (item 2): the kit v6 automatic map (was plain5.auto_map)
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    m = automap.auto_map(arm, meshes); MAP = os.path.join(OUT, "plain_map.json"); json.dump(m, open(MAP, "w"), indent=1)
    J = dict(hips="mixamorig:Hips", head="mixamorig:Head", neck="mixamorig:Neck", hand_R="mixamorig:RightHand", hand_L="mixamorig:LeftHand", foot_L="mixamorig:LeftFoot", foot_R="mixamorig:RightFoot",
             chest="mixamorig:Spine2", tip_R="mixamorig:RightHand.tip", elbow_R="mixamorig:RightForeArm")
else:
    MAP = os.path.join(HERE, "maps", os.environ.get("PUPPET_RIG_MAP", "rigify__biped_light.json"))  # R54 (finding G): the Rigify map can be chosen (rigify__biped_light__readorg.json is the v5.5 default of the launcher)
    J = dict(hips="hips", head="head", neck="neck", hand_R="hand_R", hand_L="hand_L", foot_L="foot_L", foot_R="foot_R", chest="spine3", tip_R="hand_end_R", elbow_R="farm_R")
C = PW.CORE
C.setup(MAP, TMP, mode="keep", solver="PUPPET"); R = C.R; S = R.S
if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
C.init_snap = C.snap_all()
mesh_objs = [bpy.data.objects[n] for n in R.map["meshes"]]
RES = dict(kind=KIND, blender=bpy.app.version_string, puppet_py_sha=None)


def mesh_world():
    R.rebind(); dg = bpy.context.evaluated_depsgraph_get(); out = []
    for ob in [bpy.data.objects[n] for n in R.map["meshes"]]:
        ev = ob.evaluated_get(dg); me = ev.data; a = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", a)
        Mo = np.array(ob.matrix_world); out.append(a.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3])
    return np.concatenate(out)


def state():
    R.rebind(); P, D = R.joint_world(); return dict(P=P.copy(), D=D.copy(), mesh=mesh_world(), chan=C.snap_all())


def chan_diff(a, b):
    worst = 0.0
    for k in a:
        if isinstance(k, tuple): worst = max(worst, abs(float(a[k]) - float(b[k]))); continue
        for x, y in zip(a[k], b[k]): worst = max(worst, float(np.abs(np.array(x) - np.array(y)).max()))
    return worst


def cmp(a, b):
    dj = np.linalg.norm(a["P"] - b["P"], axis=1) * 1e3; dm = np.linalg.norm(a["mesh"] - b["mesh"], axis=1) * 1e3
    ang = max(rot_angle_deg(a["D"][i], b["D"][i]) for i in range(S.N) if not S.is_end[i])
    return dict(joint_mm=float(dj.max()), mesh_mm=float(dm.max()), joint_deg=float(ang), channel_abs=chan_diff(a["chan"], b["chan"]))


def vec(name, dist): return {"up": R.up, "down": -R.up, "fwd": R.fwd, "back": -R.fwd, "right": -R.lat, "left": R.lat}[name] * dist


def settle_all(d, cap=400):  # M52: the mouse stops: settle() ticks until nothing is pending (what the window timer does); returns the number of ticks
    n = 0
    while d.pending and n < cap: d.settle(); n += 1
    return n


def polish_all(d, cap=300):  # M53: what the window timer does once the mouse has been still: polish() until the pose is tight; returns the number of calls
    n = 0
    while not d.is_tight and not d.pending and n < cap: d.polish(); n += 1
    return n


def rest(d):  # M53: the mouse rests: settle ticks until nothing is pending, then polish ticks until tight (the timer logic of the modal operator)
    n = settle_all(d); m = polish_all(d); return n, m


def do_drag(jn, offsets, n=20, finish=True, autokey=False, cancel=False):
    """drag joint jn by the sum of the offsets (name, metres) in n smooth moves; returns the Drag"""
    j = S.idx[jn]; d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); tot = sum((vec(a, b) for a, b in offsets), np.zeros(3))      # M51: scene units
    for k in range(1, n + 1):
        t = k / n; t = t * t * (3 - 2 * t); d.move(p0 + tot * t)
    if not cancel: rest(d)  # M52, M53: the state the animator sees when the mouse rests (settled and polished)
    if cancel: d.cancel()
    elif finish: d.finish(autokey, bpy.context.scene.frame_current)
    C.end_drag(); return d


def reset(): C.restore_all(C.init_snap); C.mem = None; C.pins = {}; C.dirty = True; R.clear_animation(); R.rebind()


# ---- 1. toggles do not move the character -----------------------------------------------------------------------------------------------
reset(); before = state(); log = []
for jn in (J["hips"], J["head"], J["hand_R"], J["neck"], J["foot_L"], J["tip_R"], J["chest"]):
    for what in ("PIN_LOC", "PIN_ROT", "LOCK_STOP", "LOCK_ROT", "LOCK_JOINT", "PIN_LOC", "PIN_ROT", "LOCK_STOP", "LOCK_ROT", "LOCK_JOINT"): log.append(C.toggle(jn, what))
    for what in ("PIN_LOC", "PIN_ROT", "LOCK_STOP", "LOCK_ROT", "LOCK_JOINT", "CLEAR_JOINT"): log.append(C.toggle(jn, what))
C.toggle(J["hips"], "PIN_LOC"); C.toggle(J["hand_L"], "LOCK_ROT"); C.toggle(None, "CLEAR_ALL")
after = state(); RES["1_toggles_do_not_move"] = dict(cmp(before, after), n_toggles=len(log) + 2, pins_left=len(C.pins), sample=log[:6])

# ---- 2. pins captured at placement are held across three consecutive drags ---------------------------------------------------------------
reset(); st0 = state(); pins = [J["hips"], J["foot_L"], J["foot_R"]]
pose = C.get_pose()[0]
C.toggle(J["hips"], "PIN_LOC", pose); C.toggle(J["hips"], "PIN_ROT", pose); C.toggle(J["foot_L"], "PIN_LOC", pose); C.toggle(J["foot_R"], "PIN_LOC", pose)
cap = {jn: dict(loc=C.pins[jn]["loc"].copy() if C.pins[jn]["loc"] is not None else None, rot=C.pins[jn]["rot"].copy() if C.pins[jn]["rot"] is not None else None) for jn in pins}
rows = []
for k, offs in enumerate(([("up", 0.30), ("fwd", 0.30)], [("right", 0.25), ("up", 0.10)], [("left", 0.30), ("down", 0.25), ("fwd", 0.15)])):
    d = do_drag(J["hand_R"], offs, n=24)
    P, D = R.joint_world(); row = dict(drag=k + 1, mode=C.mode, hand_target_miss_mm=float(np.linalg.norm(R.to_world(d.pose.P[S.idx[J["hand_R"]]] - d.sess.last_target)) * 1e3),
                                       from_memory=d.from_mem, pins_cap_vs_rig_mm={}, hips_rot_cap_vs_rig_deg=None)
    for jn in pins: row["pins_cap_vs_rig_mm"][jn] = float(np.linalg.norm(P[S.idx[jn]] - cap[jn]["loc"]) * 1e3)
    row["hips_rot_cap_vs_rig_deg"] = float(rot_angle_deg(D[S.idx[J["hips"]]], cap[J["hips"]]["rot"]))
    row["pin_stored_unchanged_mm"] = max(float(np.linalg.norm(C.pins[jn]["loc"] - cap[jn]["loc"]) * 1e3) for jn in pins)
    row["hand_moved_mm"] = float(np.linalg.norm(P[S.idx[J["hand_R"]]] - st0["P"][S.idx[J["hand_R"]]]) * 1e3); rows.append(row)
RES["2_pins_across_three_drags"] = dict(rows=rows, worst_pin_mm=max(max(r["pins_cap_vs_rig_mm"].values()) for r in rows), worst_rot_deg=max(r["hips_rot_cap_vs_rig_deg"] for r in rows))
# a pin placed after a drag holds that place (not the start place)
C.toggle(J["hand_R"], "PIN_LOC"); hold = C.pins[J["hand_R"]]["loc"].copy(); do_drag(J["hips"], [("down", 0.12)], n=16)
RES["2b_pin_placed_after_drag_held_mm"] = float(np.linalg.norm(R.joint_world()[0][S.idx[J["hand_R"]]] - hold) * 1e3)

# ---- 2c. LOCK joint = stop + rotation together
reset(); C.toggle(J["neck"], "LOCK_JOINT"); a_ = dict(C.pins[J["neck"]]); C.toggle(J["neck"], "LOCK_STOP"); b_ = dict(C.pins[J["neck"]]); C.toggle(J["neck"], "LOCK_JOINT"); c_ = dict(C.pins[J["neck"]]); C.toggle(J["neck"], "LOCK_JOINT"); d_ = C.pins.get(J["neck"])
RES["2c_lock_joint_toggle"] = dict(first_press=(a_["stop"], a_["lrot"]), after_stop_off=(b_["stop"], b_["lrot"]), press_with_one_on=(c_["stop"], c_["lrot"]), press_with_both_on_removes=d_ is None); C.pins = {}

# ---- 3. cancel restores exactly ----------------------------------------------------------------------------------------------------------
cancel_rows = []
for mode, sw in ([("keep", "fk"), ("fk", "fk"), ("ik", "ik"), ("fk", "ik"), ("ik", "fk")] if KIND == "rigify" else [("keep", None)]):
    for label, setup_fn in (("rest", lambda: None), ("posed", lambda: do_drag(J["hand_R"], [("up", 0.2)], n=10))):
        reset(); C.mode = mode
        if sw: R.reset_pose(sw); R.vl.update()
        setup_fn(); C.toggle(J["hips"], "PIN_LOC"); C.toggle(J["neck"], "LOCK_ROT")
        a = state(); C.mem = None
        d_ = do_drag(J["hand_R"], [("up", 0.3), ("fwd", 0.3)], n=20, cancel=True)
        b = state(); r = cmp(a, b); r.update(mode=mode, switch_start=sw, start=label, switches_flipped_during_drag=len(d_.flipped)); cancel_rows.append(r)
C.mode = "keep"
RES["3_cancel_restores"] = dict(rows=cancel_rows, worst_channel_abs=max(r["channel_abs"] for r in cancel_rows), worst_joint_mm=max(r["joint_mm"] for r in cancel_rows), worst_mesh_mm=max(r["mesh_mm"] for r in cancel_rows))

# ---- 3b. M52: cancel while the drag is still pending (a 600 mm flick, one settle tick or none): everything goes back exactly -----------------------------------------------------------
def cancel_pending(jn, setup=None, ticks=0, dist=0.6):
    reset()
    if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
    if setup: setup()
    a = state(); C.mem = None; j = S.idx[J[jn]]; d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); v = (vec("up", 1) + vec("fwd", 1)); v = v / np.linalg.norm(v) * dist
    d.move(p0 + v); was_pending = bool(d.pending)
    for _ in range(ticks): d.settle()
    mid = state(); moved = cmp(a, mid)["joint_mm"]; still_pending = bool(d.pending)
    d.cancel(); C.end_drag(); b = state(); r = cmp(a, b); r.update(pending_at_cancel=still_pending, pending_after_first_step=was_pending, moved_before_cancel_mm=moved); reset(); return r
cp = {}
for nm, args in (("hand_R free, 0 ticks", dict(jn="hand_R")), ("hand_R free, 2 ticks", dict(jn="hand_R", ticks=2)), ("hand_R hips pinned, 1 tick", dict(jn="hand_R", ticks=1, setup=lambda: C.toggle(J["hips"], "PIN_LOC"))),
                 ("hips feet pinned, 1 tick", dict(jn="hips", ticks=1, setup=lambda: (C.toggle(J["foot_L"], "PIN_LOC"), C.toggle(J["foot_R"], "PIN_LOC"))))):
    cp[nm] = cancel_pending(**args)
RES["3b_cancel_while_pending"] = dict(rows=cp, worst_channel_abs=max(r["channel_abs"] for r in cp.values()), worst_joint_mm=max(r["joint_mm"] for r in cp.values()), all_were_pending=all(r["pending_at_cancel"] for r in cp.values()))

# ---- 4. after an undo the session re-reads the rig ---------------------------------------------------------------------------------------
reset()
if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
C.init_snap = C.snap_all()
bpy.ops.ed.undo_push(message="start")
s_start = state(); do_drag(J["hand_R"], [("up", 0.3), ("fwd", 0.2)], n=16); bpy.ops.ed.undo_push(message="drag 1"); s1 = state()
do_drag(J["hand_R"], [("left", 0.3)], n=16); bpy.ops.ed.undo_push(message="drag 2"); s2 = state()
mem_before = C.mem is not None
ok_undo = True
try: bpy.ops.ed.undo()
except Exception as e: ok_undo = False; RES["4_undo_error"] = repr(e)
R.rebind(); s_after = state(); d_to_1 = cmp(s_after, s1)["joint_mm"]; d_to_2 = cmp(s_after, s2)["joint_mm"]
# without the handler (only the state key protects): the kit must still read the rig
pose, items, controls, key, from_mem = C.get_pose(); P_rig = R.joint_world()[0]
stale_dist = float(np.linalg.norm(C.mem[0].P - P_rig, axis=1).max() * 1e3) if C.mem is not None else None
RES["4_undo_rereads"] = dict(undo_ok=ok_undo, mem_existed_before_undo=mem_before, state_after_undo_vs_after_drag1_mm=d_to_1, state_after_undo_vs_after_drag2_mm=d_to_2,
                             get_pose_used_remembered_pose=from_mem, pose_used_vs_rig_joints_mm=float(np.linalg.norm(pose.P - P_rig, axis=1).max() * 1e3), stale_memory_vs_rig_mm=stale_dist)
PW._after_undo(); pose2, _, _, _, fm2 = C.get_pose()
RES["4_undo_rereads"]["handler_clears_memory"] = C.mem is None; RES["4_undo_rereads"]["next_get_pose_from_memory"] = fm2
# a drag after the undo starts from the re-read pose and from the rig: first move of 0 length changes nothing
a = state(); d = C.begin_drag(S.idx[J["hand_R"]]); d.move(d.pose0.P[S.idx[J["hand_R"]]]); d.finish(False, 1); C.end_drag(); b = state()
RES["4_undo_rereads"]["touch_after_undo"] = cmp(a, b)

# ---- 5. auto key ---------------------------------------------------------------------------------------------------------------------------
reset()
if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
d = do_drag(J["hand_R"], [("up", 0.2)], n=12, autokey=False)
nk_off = R.count_keys(); ad_off = bool(R.ob.animation_data and R.ob.animation_data.action)
d = do_drag(J["hand_R"], [("fwd", 0.2)], n=12, autokey=True)
RES["5_autokey"] = dict(keys_with_autokey_off=nk_off, action_created_with_off=ad_off, keys_with_autokey_on=R.count_keys(), keyed_channels_reported=d.result["keyed_channels"])
reset()

# ---- 6. what the switches do (sanity numbers, same drag with and without) -----------------------------------------------------------------
def end_state(setup):
    reset()
    if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
    setup(); d = do_drag(J["hand_R"], [("up", 0.30), ("fwd", 0.30)], n=24); P, D = R.joint_world(); out = dict(P=P.copy(), D=D.copy())
    reset(); return out
def hips_drag(setup):
    reset()
    if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
    setup(); do_drag(J["hips"], [("down", 0.12), ("fwd", 0.06)], n=24); P, D = R.joint_world(); out = dict(P=P.copy(), D=D.copy())
    reset(); return out
base = end_state(lambda: None); pin_hips = end_state(lambda: C.toggle(J["hips"], "PIN_LOC"))
def lk(): C.toggle(J["neck"], "LOCK_ROT"); C.toggle(J["neck"], "LOCK_STOP")
def feet(): C.toggle(J["foot_L"], "PIN_LOC"); C.toggle(J["foot_R"], "PIN_LOC")
hb = hips_drag(feet); hl = hips_drag(lambda: (feet(), lk()))
head = J["head"]
RES["6_switch_effects"] = dict(hips_pinned_vs_not_hand_drag_free_parts_mm=float(np.linalg.norm(base["P"] - pin_hips["P"], axis=1).max() * 1e3),
                               neck_locked_vs_not_hips_drag_head_turn_deg=[float(rot_angle_deg(hb["D"][S.idx[head]], hl["D"][S.idx[head]])), "head orientation change caused by the lock"],
                               head_turn_from_rest_without_lock_deg=float(rot_angle_deg(hb["D"][S.idx[head]], base["D"][S.idx[head]]) if False else 0.0))
# head orientation against the start for the two cases
reset()
if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
P0, D0 = R.joint_world()
RES["6_switch_effects"]["head_turn_vs_start_deg_no_lock"] = float(rot_angle_deg(hb["D"][S.idx[head]], D0[S.idx[head]]))
RES["6_switch_effects"]["head_turn_vs_start_deg_neck_locked"] = float(rot_angle_deg(hl["D"][S.idx[head]], D0[S.idx[head]]))
del RES["6_switch_effects"]["head_turn_from_rest_without_lock_deg"]

# ---- 8. switches while the button is held (M51): nothing moves in the frame of the switch, the joint holds where it is, slip afterwards -----------------------------------------
def short_(n): return n.split(":")[-1]
def mid_toggle(jn, what, drag_j="hand_R", offs=(("up", 0.35), ("fwd", 0.15)), n=24, at=12, extra=None):
    reset()
    if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
    if extra: extra()
    j = S.idx[J[drag_j]]; d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); tot = sum((vec(a, b) for a, b in offs), np.zeros(3)); out = {}
    def tgt(k): t = k / n; return p0 + tot * (t * t * (3 - 2 * t))
    for k in range(1, at + 1): d.move(tgt(k))
    settle_all(d)                                                # M52: the mouse rests before the key is pressed
    R.rebind(); Pb = R.to_world(R.joint_world()[0]); Db = R.joint_world()[1].copy()
    d.apply(J[jn], what)
    R.rebind(); Pn = R.to_world(R.joint_world()[0]); out["rig_moved_by_the_switch_itself_mm"] = float(np.linalg.norm(Pn - Pb, axis=1).max() * 1e3)   # M52: before any new step
    d.move(tgt(at)); settle_all(d)                               # the same target again: only the switch changed
    R.rebind(); Pa = R.to_world(R.joint_world()[0]); Da = R.joint_world()[1]
    jj = S.idx[J[jn]]
    out["all_joints_max_jump_mm"] = float(np.linalg.norm(Pa - Pb, axis=1).max() * 1e3); out["toggled_joint_jump_mm"] = float(np.linalg.norm(Pa[jj] - Pb[jj]) * 1e3)
    out["toggled_joint_turn_deg"] = float(rot_angle_deg(Db[jj], Da[jj]))
    for k in range(at + 1, n + 1): d.move(tgt(k))
    settle_all(d)
    R.rebind(); Pe = R.to_world(R.joint_world()[0]); De = R.joint_world()[1]
    out["toggled_joint_slip_after_mm"] = float(np.linalg.norm(Pe[jj] - Pb[jj]) * 1e3); out["toggled_joint_turn_after_deg"] = float(rot_angle_deg(Db[jj], De[jj]))
    out["hand_miss_mm"] = float(np.linalg.norm(Pe[j] - tgt(n)) * 1e3); out["rounds_max"] = max(d.rounds); d.finish(False, 1); C.end_drag()
    out["pin_state_after"] = {short_(k): [v["loc"] is not None, v["rot"] is not None, v["stop"], v["lrot"]] for k, v in C.pins.items()}; reset(); return out
m8 = {}
for jn, what in (("hips", "PIN_LOC"), ("hips", "PIN_ROT"), ("chest", "LOCK_STOP"), ("neck", "LOCK_ROT"), ("neck", "LOCK_JOINT"), ("foot_L", "PIN_LOC"), ("head", "PIN_LOC"), ("hand_L", "PIN_LOC")):
    m8["%s %s" % (jn, what)] = mid_toggle(jn, what)
m8["hips PIN_LOC pinned before the drag, switched OFF mid-drag"] = mid_toggle("hips", "PIN_LOC", extra=lambda: C.toggle(J["hips"], "PIN_LOC"))
m8["hips CLEAR_JOINT mid-drag (hips pin + hips neck lock before)"] = mid_toggle("hips", "CLEAR_JOINT", extra=lambda: (C.toggle(J["hips"], "PIN_LOC"), C.toggle(J["hips"], "LOCK_JOINT")))
RES["8_switches_while_dragging"] = m8
RES["8_worst_rig_moved_by_the_switch_itself_mm"] = max(v["rig_moved_by_the_switch_itself_mm"] for v in m8.values())  # M52
RES["8_worst_toggled_joint_jump_mm"] = max(v["toggled_joint_jump_mm"] for k, v in m8.items() if "OFF" not in k and "CLEAR" not in k)
RES["8_worst_any_joint_jump_mm"] = max(v["all_joints_max_jump_mm"] for v in m8.values())

# ---- 9. a pin keeps its captured world place across an undo (it does not take the place the rig is in at press) --------------------------------------------------------------
reset()
if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
C.init_snap = C.snap_all(); bpy.ops.ed.undo_push(message="s0"); a0 = state()
do_drag(J["hand_L"], [("up", 0.30), ("left", 0.10)], n=16); bpy.ops.ed.undo_push(message="A"); sA = state()
C.toggle(J["hand_L"], "PIN_LOC"); capA = C.pins[J["hand_L"]]["loc"].copy(); bpy.ops.ed.undo_push(message="pin")  # V54: placing a pin is an undo step (the puppet.toggle operator has UNDO)
sPin = state(); do_drag(J["hips"], [("down", 0.05)], n=10); PW.CORE.save_pins(); bpy.ops.ed.undo_push(message="B")  # V54: a drag after the pin; undo takes it back
bpy.ops.ed.undo(); R.rebind(); PW._after_undo(); s_back = state()  # V54: the pins come back with the undo (ID property)
d9 = do_drag(J["head"], [("up", 0.05), ("fwd", 0.10)], n=16); P9 = R.to_world(R.joint_world()[0])
RES["9_pin_across_undo"] = dict(rig_hand_at_s0_vs_captured_mm=float(np.linalg.norm(R.to_world(a0["P"])[S.idx[J["hand_L"]]] - R.to_world(capA)) * 1e3),
                                undo_returned_to_start_mm=cmp(s_back, sPin)["joint_mm"], pin_still_there_after_undo=J["hand_L"] in C.pins, pinned_hand_after_next_drag_vs_captured_mm=float(np.linalg.norm(P9[S.idx[J["hand_L"]]] - R.to_world(capA)) * 1e3))
reset()

# ---- 10. out 400 mm and back to the start before the release: how far is the body from the start pose ----------------------------------------------------------------------
def out_back(jn, setup=None, out=0.40, direction=("up", "fwd"), n=30, flick=False):
    reset()
    if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
    if setup: setup()
    s0 = state(); j = S.idx[J[jn]]; d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); v = (vec(direction[0], 1) + vec(direction[1], 1)); v = v / np.linalg.norm(v) * out
    if flick: d.move(p0 + v); d.move(p0)
    else:
        for k in range(1, n + 1): t = k / n; d.move(p0 + v * (t * t * (3 - 2 * t)))
        for k in range(1, n + 1): t = k / n; d.move(p0 + v * (1 - t * t * (3 - 2 * t)))
    R.rebind(); s1i = state(); ri = cmp(s0, s1i); pend = bool(d.pending); nt = settle_all(d)   # M52: immediately after the last move, then after the settle ticks (mouse rests on the start point)
    R.rebind(); s1 = state(); r = cmp(s0, s1); r["mesh_mm"] = float(np.linalg.norm(s0["mesh"] - s1["mesh"], axis=1).max() * 1e3); r["rounds_max"] = max(d.rounds); r["immediate_joint_mm"] = ri["joint_mm"]; r["pending_at_end"] = pend; r["settle_ticks"] = nt
    d.cancel(); C.end_drag(); reset(); return r
ob = {}
for jn in ("hand_R", "foot_R", "head"):
    ob["%s free" % jn] = out_back(jn); ob["%s flick" % jn] = out_back(jn, flick=True)
ob["hand_R hips pinned"] = out_back("hand_R", setup=lambda: C.toggle(J["hips"], "PIN_LOC"))
ob["hand_R hips+head pinned"] = out_back("hand_R", setup=lambda: (C.toggle(J["hips"], "PIN_LOC"), C.toggle(J["head"], "PIN_LOC")))
ob["hips feet pinned"] = out_back("hips", setup=lambda: (C.toggle(J["foot_L"], "PIN_LOC"), C.toggle(J["foot_R"], "PIN_LOC")), out=0.25, direction=("down", "left"))
RES["10_out_and_back_joint_mm"] = {k: v["joint_mm"] for k, v in ob.items()}; RES["10_out_and_back_mesh_mm"] = {k: v["mesh_mm"] for k, v in ob.items()}
RES["10_worst_return_error_mm"] = max(v["joint_mm"] for v in ob.values()); RES["10_detail"] = ob; RES["10_immediate_joint_mm"] = {k: v["immediate_joint_mm"] for k, v in ob.items()}  # M52

# ---- 11. M52: a flick in ONE mouse event, then stillness: the pose after each settle tick -----------------------------------------------------------------------------------------------------
def flick_ticks(jn, dist=0.6, setup=None, direction=("up", "fwd")):
    reset()
    if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
    if setup: setup()
    j = S.idx[J[jn]]; d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); v = vec(direction[0], 1) + vec(direction[1], 1); v = v / np.linalg.norm(v) * dist; tgt = p0 + v
    def rig_now(): R.rebind(); return R.to_world(R.joint_world()[0])
    Pprev = rig_now(); rows = []
    def rec(ms, kind):
        nonlocal Pprev
        Pn = rig_now(); jmp = float(np.linalg.norm(Pn - Pprev, axis=1).max() * 1e3); moved = float(np.linalg.norm(Pn[j] - Pprev[j]) * 1e3)
        rows.append(dict(kind=kind, ms=round(ms, 1), dist_to_target_mm=round(float(np.linalg.norm(Pn[j] - tgt) * 1e3), 1), max_joint_jump_mm=round(jmp, 1), dragged_moved_mm=round(moved, 1), substeps=d.sess.n_substeps)); Pprev = Pn
    ms = d.move(tgt); rec(ms, "step")
    nt = 0
    while d.pending and nt < 300:
        t0 = time.perf_counter(); d.settle(); rec((time.perf_counter() - t0) * 1e3, "settle"); nt += 1
    fin = d.finish(False, 1); C.end_drag()
    # after the release the pose must be the settled one (release finds nothing pending)
    dist_end = [r["dist_to_target_mm"] for r in rows]; inc = [dist_end[i + 1] - dist_end[i] for i in range(len(dist_end) - 1)]
    ticks = [r for r in rows if r["kind"] == "settle"]
    out = dict(n_ticks=len(ticks), step_ms=rows[0]["ms"], tick_ms_worst=max([r["ms"] for r in ticks], default=0.0), tick_ms_median=float(np.median([r["ms"] for r in ticks])) if ticks else 0.0,
               worst_joint_jump_any_event_mm=max(r["max_joint_jump_mm"] for r in rows), worst_dragged_jump_mm=max(r["dragged_moved_mm"] for r in rows), worst_distance_increase_mm=max(inc, default=0.0),
               final_miss_mm=dist_end[-1], dist_series=dist_end[:40], jump_series=[r["max_joint_jump_mm"] for r in rows][:40], tick_ms_series=[r["ms"] for r in rows][:40], unfollowed=fin.get("unfollowed"), substeps=fin.get("substeps"))
    reset(); return out
fk = {}
for jn, dist in (("hand_R", 0.6), ("foot_R", 0.6), ("hips", 0.6)):
    fk["%s %d mm free" % (jn, dist * 1000)] = flick_ticks(jn, dist)
fk["hand_R 600 mm hips pinned"] = flick_ticks("hand_R", 0.6, setup=lambda: C.toggle(J["hips"], "PIN_LOC"))
fk["hand_R 1200 mm free"] = flick_ticks("hand_R", 1.2)
RES["11_flick_tick_by_tick"] = fk

# ---- 12. M52: release time of a far target. The window shortens targets farther than 2.5 character heights (freeze guard): is that still needed? ---------------------------------------------------------
def far_release(jn, mult):
    reset()
    if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
    j = S.idx[J[jn]]; d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); h = R.height_world; tgt = p0 + (vec("up", 1) + vec("fwd", 1)) / math.sqrt(2) * h * mult
    ms = d.move(tgt); t0 = time.perf_counter(); d.finish(False, 1); rel = (time.perf_counter() - t0) * 1e3; sub = d.sess.n_substeps; C.end_drag(); reset()
    return dict(first_step_ms=ms, release_ms=rel, substeps=sub)
RES["12_far_target_release"] = {"%s %.1f heights" % (jn, m): far_release(jn, m) for jn in ("hand_R",) for m in (1.0, 2.5, 5.0)}

# ---- 13. M52, M53: the old solver through step() / settle() / polish(): the same path as the new solver (kit v5.3 step() works with it, the M52 workaround in Drag.move is gone) -------------------------------------------------
import inspect
try:
    C.set_solver("OLD"); d = do_drag(J["hand_R"], [("up", 0.3), ("fwd", 0.2)], n=12)
    R.rebind(); miss = float(np.linalg.norm(R.to_world(d.pose.P[S.idx[J["hand_R"]]] - d.sess.last_target)) * 1e3)
    src = inspect.getsource(PW.Drag.move)
    RES["13_old_solver_step"] = dict(ok=True, step_median_ms=float(np.median(d.times)), n=len(d.times), substeps=d.sess.n_substeps, never_pending=not any(c[3] for c in d.calls), tight_at_rest=bool(d.sess.is_tight), hand_miss_mm=miss, release=d.result.get("release"),
                                     workaround_gone=("move_world" not in src and "uses_warm" not in src), solver=C.solver_name, carry_mode_attr_present=hasattr(C.solver, "carry_mode"))
except Exception as e:
    import traceback; RES["13_old_solver_step"] = dict(ok=False, error=repr(e), tb=traceback.format_exc()[-600:])
C.set_solver("PUPPET"); C.end_drag() if C.drag is not None else None; reset()

# ---- 14. M52: erratic drag of 300 moves: step times, sub-steps, settle ticks at the end -------------------------------------------------------------------------------------------------------
def erratic(jn, n=300, seed=5, setup=None, amp=0.35):
    reset()
    if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
    if setup: setup()
    rng = np.random.RandomState(seed); j = S.idx[J[jn]]; d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); H = R.height_world; q = np.zeros(3); sp = np.zeros(3); Pp = None; jumps = []
    for k in range(n):
        sp = 0.7 * sp + 0.3 * rng.randn(3) * 0.03 * H; q = np.clip(q + sp, -amp * H, amp * H)
        d.move(p0 + q)
        R.rebind(); Pn = R.to_world(R.joint_world()[0])
        if Pp is not None: jumps.append((float(np.linalg.norm(Pn - Pp, axis=1).max() * 1e3), float(np.linalg.norm(sp) * 1e3)))
        Pp = Pn
    nt = settle_all(d); fin = d.finish(False, 1); C.end_drag(); reset()
    t = np.array(d.times)
    return dict(step_median_ms=float(np.median(t)), step_p95_ms=float(np.percentile(t, 95)), step_worst_ms=float(t.max()), substeps_median=float(np.median(d.sub_counts)), substeps_max=int(max(d.sub_counts)), rounds_max=int(max(d.rounds)),
                settle_ticks_at_end=nt, settle_ms_worst=max(d.settle_times, default=0.0), pops_gt_5x_mouse_and_3mm=sum(1 for jm, mm in jumps if jm > max(5 * mm, 3.0)), worst_jump_mm=max(jm for jm, mm in jumps), unfollowed=fin.get("unfollowed"))
er = {}
for jn in ("hand_R", "hips", "foot_L", "chest"): er[jn] = erratic(jn)
er["hand_R hips pinned"] = erratic("hand_R", setup=lambda: C.toggle(J["hips"], "PIN_LOC"))
er["hips feet pinned"] = erratic("hips", setup=lambda: (C.toggle(J["foot_L"], "PIN_LOC"), C.toggle(J["foot_R"], "PIN_LOC")))
RES["14_erratic_300"] = er
RES["14_step_ms_all"] = dict(median=float(np.median([v["step_median_ms"] for v in er.values()])), p95=float(np.median([v["step_p95_ms"] for v in er.values()])), worst=max(v["step_worst_ms"] for v in er.values()))

# ---- 15. M52, M53: the sidebar settings. Carry: the three modes (hips dragged 300 mm sideways, left hand pinned): the free right hand relative to the hips and its rise ----------------------------------------------------------
def carry_test(mode, dist=0.30, direction="right"):
    C.set_carry_mode(mode); reset()
    if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
    Pa = R.to_world(R.joint_world()[0]); h0 = Pa[S.idx[J["hand_R"]]].copy(); hip0 = Pa[S.idx[J["hips"]]].copy(); hl0 = Pa[S.idx[J["hand_L"]]].copy()
    C.toggle(J["hand_L"], "PIN_LOC"); d = do_drag(J["hips"], [(direction, dist)], n=24); P = R.to_world(R.joint_world()[0])
    r = dict(hand_R_rel_hips=(P[S.idx[J["hand_R"]]] - P[S.idx[J["hips"]]]).tolist(), hand_R_rise_mm=float((P[S.idx[J["hand_R"]]] - h0) @ R.up * 1e3), hand_R_moved_mm=float(np.linalg.norm(P[S.idx[J["hand_R"]]] - h0) * 1e3),
             hips_moved_mm=float(np.linalg.norm(P[S.idx[J["hips"]]] - hip0) * 1e3), pinned_hand_L_drift_mm=float(np.linalg.norm(P[S.idx[J["hand_L"]]] - hl0) * 1e3), carry_mode_in_solver=C.solver.carry_mode, release=d.result.get("release"))
    reset(); return r
cm = {m_: carry_test(m_) for m_ in ("rigid", "hang", "room")}; cm_left = {m_: carry_test(m_, direction="left") for m_ in ("rigid", "hang", "room")}
C.set_carry_mode("rigid")
rel = {m_: np.array(cm[m_]["hand_R_rel_hips"]) for m_ in cm}
RES["15_carry_modes"] = dict(modes=cm, rise_mm={m_: cm[m_]["hand_R_rise_mm"] for m_ in cm}, differs_mm=dict(rigid_hang=float(np.linalg.norm(rel["rigid"] - rel["hang"]) * 1e3), rigid_room=float(np.linalg.norm(rel["rigid"] - rel["room"]) * 1e3), hang_room=float(np.linalg.norm(rel["hang"] - rel["room"]) * 1e3)),
                             kit_report_plain_rise_mm=dict(rigid=529, hang=106, room=27), other_direction_left_rise_mm={m_: cm_left[m_]["hand_R_rise_mm"] for m_ in cm_left}, other_direction_left=cm_left, setter_rejects_unknown=None)
try: C.set_carry_mode("bogus"); RES["15_carry_modes"]["setter_rejects_unknown"] = False
except ValueError: RES["15_carry_modes"]["setter_rejects_unknown"] = True
# the sidebar property: index <-> mode, row takes effect through Core
wm = bpy.context.window_manager
try:
    wm.puppet_w5; ok_prop = True
except Exception: ok_prop = False
RES["15_carry_modes"]["sidebar_property_registered_in_headless"] = ok_prop
bud = {}
for b in (10.0, 25.0, 60.0):
    C.budget_ms = b; d = do_drag(J["hand_R"], [("up", 0.45), ("fwd", 0.3)], n=6); bud[str(b)] = dict(session_budget=d.sess.budget_ms, step_median_ms=float(np.median(d.times)), step_worst_ms=float(max(d.times)), substeps_per_step_median=float(np.median(d.sub_counts)))
C.budget_ms = C.default_budget_ms; RES["15_budget_setting"] = bud; RES["15_default_budget_ms"] = C.default_budget_ms

# ---- 16. M53: release stopped early (time cap) ------------------------------------------------------------------------------------------------------------------------------------------------------------------
def release_case(jn, dist, cap, setup=None, direction=("up", "fwd"), moves=1):
    reset()
    if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
    if setup: setup()
    old = C.release_cap_ms; C.release_cap_ms = cap
    j = S.idx[J[jn]]; d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); v = vec(direction[0], 1) + vec(direction[1], 1); v = v / np.linalg.norm(v) * dist; tgt = p0 + v
    for k in range(1, moves + 1): d.move(p0 + v * (k / moves))
    R.rebind(); Pb = R.to_world(R.joint_world()[0]); miss_b = float(np.linalg.norm(Pb[j] - tgt) * 1e3); pend = bool(d.pending)
    t0 = time.perf_counter(); fin = d.finish(False, 1); wall = (time.perf_counter() - t0) * 1e3; C.end_drag()
    R.rebind(); Pa = R.to_world(R.joint_world()[0]); miss_a = float(np.linalg.norm(Pa[j] - tgt) * 1e3); fin_ok = bool(np.isfinite(Pa).all())
    out = dict(release=fin.get("release"), pending_before_release=pend, miss_before_mm=miss_b, miss_after_mm=miss_a, finish_wall_ms=wall, written_pose_finite=fin_ok, improved=miss_a <= miss_b + 0.5, unfollowed=fin.get("unfollowed"),
               largest_joint_move_at_release_mm=float(np.linalg.norm(Pa - Pb, axis=1).max() * 1e3))
    C.release_cap_ms = old; reset(); return out
rc = {}
for jn, dist in (("hand_R", 0.6), ("hips", 0.6)):
    sup = (lambda: (C.toggle(J["foot_L"], "PIN_LOC"), C.toggle(J["foot_R"], "PIN_LOC"))) if jn == "hips" else None   # hips with both feet pinned (a free hips drag is just a move of the whole body: nothing left for the release to do)
    rc["%s %d mm one event%s, cap 1 ms (forced)" % (jn, dist * 1000, ", feet pinned" if sup else "")] = release_case(jn, dist, 1.0, setup=sup)
    rc["%s %d mm one event%s, default cap" % (jn, dist * 1000, ", feet pinned" if sup else "")] = release_case(jn, dist, pp.RELEASE_CAP_MS, setup=sup)
rc["hand_R 1200 mm one event, default cap"] = release_case("hand_R", 1.2, pp.RELEASE_CAP_MS)
rc["hand_R 100 mm, 3 events, cap 1 ms (forced)"] = release_case("hand_R", 0.10, 1.0, moves=3)
rc["hand_R 100 mm, 3 events, default cap"] = release_case("hand_R", 0.10, pp.RELEASE_CAP_MS, moves=3)
RES["16_release_stopped_early"] = dict(cases=rc, forced_flag_true=all(v["release"]["stopped_early"] for k, v in rc.items() if "forced" in k), forced_all_improved=all(v["improved"] for k, v in rc.items() if "forced" in k),
                                       default_flags={k: v["release"]["stopped_early"] for k, v in rc.items() if "default" in k}, default_solve_ms={k: v["release"]["solve_ms"] for k, v in rc.items() if "default" in k},
                                       overlay_text_example="release stopped early (%.0f ms cap): the pose is the best so far" % 250.0)

# ---- 17. M53: a pin switched off in the middle of a drag fades out ---------------------------------------------------------------------------------------------------------------------------------------
def fade_case(pin_jn, drag_jn="hand_R", offs=(("up", 0.35), ("fwd", 0.15)), n=24, at=12, what="PIN_LOC", extra_pin=()):
    reset()
    if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
    for pj in extra_pin: C.toggle(J[pj], "PIN_LOC")
    C.toggle(J[pin_jn], what)
    j = S.idx[J[drag_jn]]; d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); tot = sum((vec(a, b) for a, b in offs), np.zeros(3))
    def tgt(k): t = k / n; return p0 + tot * (t * t * (3 - 2 * t))
    for k in range(1, at + 1): d.move(tgt(k))
    rest(d); R.rebind(); Pb = R.to_world(R.joint_world()[0]); jj = S.idx[J[pin_jn]]
    d.apply(J[pin_jn], what); R.rebind(); P0_ = R.to_world(R.joint_world()[0]); moved_by_switch = float(np.linalg.norm(P0_ - Pb, axis=1).max() * 1e3)
    pend0 = bool(d.pending); d.move(tgt(at)); R.rebind(); P1 = R.to_world(R.joint_world()[0])           # the next frame (same mouse target, only the pin is gone)
    next_frame_joint = float(np.linalg.norm(P1[jj] - Pb[jj]) * 1e3); next_frame_all = float(np.linalg.norm(P1 - Pb, axis=1).max() * 1e3); pend1 = bool(d.pending)
    calls = 1; maxstep_joint = 0.0; Pprev = P1
    while d.pending and calls < 300:
        d.settle(); calls += 1; R.rebind(); Pn = R.to_world(R.joint_world()[0]); maxstep_joint = max(maxstep_joint, float(np.linalg.norm(Pn[jj] - Pprev[jj]) * 1e3)); Pprev = Pn
    faded_in_calls = calls; still_pending = bool(d.pending); polish_all(d); R.rebind(); Pr = R.to_world(R.joint_world()[0])
    for k in range(at + 1, n + 1): d.move(tgt(k))
    rest(d); R.rebind(); Pr = R.to_world(R.joint_world()[0]); shown_end = Pr.copy()
    fin = d.finish(False, 1); C.end_drag(); R.rebind(); Pf = R.to_world(R.joint_world()[0])
    out = dict(rig_moved_by_the_switch_itself_mm=moved_by_switch, pending_right_after_switch=pend0, pending_after_next_frame=pend1, next_frame_toggled_joint_jump_mm=next_frame_joint, next_frame_any_joint_jump_mm=next_frame_all,
               calls_until_faded=faded_in_calls, pending_after_fade=still_pending, worst_toggled_joint_step_during_fade_mm=maxstep_joint,
               final_shown_vs_released_pose_mm=float(np.linalg.norm(shown_end - Pf, axis=1).max() * 1e3), hand_miss_mm=float(np.linalg.norm(Pf[j] - tgt(n)) * 1e3), release=fin.get("release"))
    reset(); return out
fd = {}
fd["hips pin OFF mid-drag (hand drag)"] = fade_case("hips")
fd["foot_L pin OFF mid-drag"] = fade_case("foot_L")
fd["hips pin OFF mid-drag, feet also pinned"] = fade_case("hips", extra_pin=("foot_L", "foot_R"))
fd["hand_L pin OFF mid-drag"] = fade_case("hand_L")
RES["17_pin_off_mid_drag_fades"] = dict(cases=fd, worst_next_frame_toggled_joint_jump_mm=max(v["next_frame_toggled_joint_jump_mm"] for v in fd.values()), worst_next_frame_any_joint_jump_mm=max(v["next_frame_any_joint_jump_mm"] for v in fd.values()),
                                        all_pending_until_faded=all(v["pending_after_next_frame"] and not v["pending_after_fade"] for v in fd.values()), worst_shown_vs_released_mm=max(v["final_shown_vs_released_pose_mm"] for v in fd.values()),
                                        calls_until_faded={k: v["calls_until_faded"] for k, v in fd.items()})

# ---- 18. M53: a rotation pin switched on in the middle of a drag holds the orientation it had ---------------------------------------------------------------------------------------------------------
rp = {}
for jn in ("hips", "chest", "neck", "head", "hand_L", "foot_L"):
    rp["%s PIN_ROT" % jn] = mid_toggle(jn, "PIN_ROT")
RES["18_rotation_pin_mid_drag"] = dict(cases={k: dict(toggled_joint_jump_mm=v["toggled_joint_jump_mm"], toggled_joint_turn_deg=v["toggled_joint_turn_deg"], all_joints_max_jump_mm=v["all_joints_max_jump_mm"], rig_moved_by_the_switch_itself_mm=v["rig_moved_by_the_switch_itself_mm"],
                                              toggled_joint_slip_after_mm=v["toggled_joint_slip_after_mm"], toggled_joint_turn_after_deg=v["toggled_joint_turn_after_deg"], hand_miss_mm=v["hand_miss_mm"]) for k, v in rp.items()},
                                       worst_toggled_joint_jump_mm=max(v["toggled_joint_jump_mm"] for v in rp.values()), target_mm=0.7)

# ---- 19. M53: the pose at rest (settled + polished, what the timer shows) equals the pose release() writes ---------------------------------------------------------------------------------------------------
def rest_vs_release(jn, offs, setup=None, n=24):
    reset()
    if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
    if setup: setup()
    j = S.idx[J[jn]]; d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); tot = sum((vec(a, b) for a, b in offs), np.zeros(3))
    for k in range(1, n + 1): t = k / n; d.move(p0 + tot * (t * t * (3 - 2 * t)))
    R.rebind(); Pl = R.to_world(R.joint_world()[0]); s0 = settle_all(d); R.rebind(); Ps = R.to_world(R.joint_world()[0]); nt = polish_all(d); R.rebind(); Pp_ = R.to_world(R.joint_world()[0]); tight = bool(d.is_tight)
    fin = d.finish(False, 1); C.end_drag(); R.rebind(); Pf = R.to_world(R.joint_world()[0])
    r = dict(settle_calls=s0, polish_calls=nt, tight_at_rest=tight, loose_vs_released_mm=float(np.linalg.norm(Pl - Pf, axis=1).max() * 1e3), settled_vs_released_mm=float(np.linalg.norm(Ps - Pf, axis=1).max() * 1e3),
             polished_vs_released_mm=float(np.linalg.norm(Pp_ - Pf, axis=1).max() * 1e3), release_ms=fin["release"]["solve_ms"], release_early=fin["release"]["stopped_early"]); reset(); return r
rv = {"hand_R up/fwd 300": rest_vs_release("hand_R", [("up", 0.3), ("fwd", 0.3)]), "hand_R hips pinned": rest_vs_release("hand_R", [("up", 0.3), ("fwd", 0.2)], setup=lambda: C.toggle(J["hips"], "PIN_LOC")),
      "hips feet pinned": rest_vs_release("hips", [("down", 0.12), ("right", 0.15)], setup=lambda: (C.toggle(J["foot_L"], "PIN_LOC"), C.toggle(J["foot_R"], "PIN_LOC"))),
      "head hips+feet pinned": rest_vs_release("head", [("down", 0.10), ("fwd", 0.10)], setup=lambda: (C.toggle(J["hips"], "PIN_LOC"), C.toggle(J["foot_L"], "PIN_LOC"), C.toggle(J["foot_R"], "PIN_LOC")))}
RES["19_rest_equals_release"] = dict(cases=rv, worst_polished_vs_released_mm=max(v["polished_vs_released_mm"] for v in rv.values()), worst_loose_vs_released_mm=max(v["loose_vs_released_mm"] for v in rv.values()), all_tight=all(v["tight_at_rest"] for v in rv.values()))

# ---- step times (headless, for the record) ----------------------------------------------------------------------------------------------
reset()
if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
C.toggle(J["hips"], "PIN_LOC"); d = do_drag(J["hand_R"], [("up", 0.3), ("fwd", 0.3)], n=40)
RES["7_step_ms_headless_pin_hips_hand_drag"] = dict(median=float(np.median(d.times)), worst=float(max(d.times)), n=len(d.times))
# ---- 20 / 21. V54: pins and locks through undo / redo (pose and pins exact, in mm), and pins vs marker vs rig (the Rigify pin offset) ---------------------------------------------------------------------------------
exec(open(os.path.join(HERE, "tests_v54_body.py")).read())
RES["20_v54_pins_through_undo_redo"] = run_undo()
RES["21_v54_pin_vs_marker_vs_rig"] = run_offsets()
RES["21_v54_pin_vs_marker_vs_rig"]["_worst_pin_vs_rig_mm"] = max(v["worst"] for v in RES["21_v54_pin_vs_marker_vs_rig"].values() if isinstance(v, dict)); RES["21_v54_pin_vs_marker_vs_rig"]["_worst_slip_mm"] = max(v["worst_slip"] for k, v in RES["21_v54_pin_vs_marker_vs_rig"].items() if not k.startswith("_"))
pp.dumpj(os.path.join(OUT, "headless_%s.json" % KIND), RES)
print(json.dumps(RES, indent=1, default=str)[:6000])
bpy.ops.wm.quit_blender()
