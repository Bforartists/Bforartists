"""W5 / M51 headless tests of the window edition's logic on kit v5.1 (Core / Drag, no window). NEW FILE. M51: targets in scene units (Drag.move = DragSession.step), mid-drag switches, out-and-back, pins across undo, LOCK joint.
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
    import plain5
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    m = plain5.auto_map(arm, meshes); MAP = os.path.join(OUT, "plain_map.json"); json.dump(m, open(MAP, "w"), indent=1)
    J = dict(hips="mixamorig:Hips", head="mixamorig:Head", neck="mixamorig:Neck", hand_R="mixamorig:RightHand", hand_L="mixamorig:LeftHand", foot_L="mixamorig:LeftFoot", foot_R="mixamorig:RightFoot",
             chest="mixamorig:Spine2", tip_R="mixamorig:RightHand.tip", elbow_R="mixamorig:RightForeArm")
else:
    MAP = os.path.join(HERE, "maps", "rigify__biped_light.json")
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


def do_drag(jn, offsets, n=20, finish=True, autokey=False, cancel=False):
    """drag joint jn by the sum of the offsets (name, metres) in n smooth moves; returns the Drag"""
    j = S.idx[jn]; d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); tot = sum((vec(a, b) for a, b in offsets), np.zeros(3))      # M51: scene units
    for k in range(1, n + 1):
        t = k / n; t = t * t * (3 - 2 * t); d.move(p0 + tot * t)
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
    R.rebind(); Pb = R.to_world(R.joint_world()[0]); Db = R.joint_world()[1].copy()
    d.apply(J[jn], what); d.move(tgt(at))                      # the same target again: only the switch changed
    R.rebind(); Pa = R.to_world(R.joint_world()[0]); Da = R.joint_world()[1]
    jj = S.idx[J[jn]]
    out["all_joints_max_jump_mm"] = float(np.linalg.norm(Pa - Pb, axis=1).max() * 1e3); out["toggled_joint_jump_mm"] = float(np.linalg.norm(Pa[jj] - Pb[jj]) * 1e3)
    out["toggled_joint_turn_deg"] = float(rot_angle_deg(Db[jj], Da[jj]))
    for k in range(at + 1, n + 1): d.move(tgt(k))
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
RES["8_worst_toggled_joint_jump_mm"] = max(v["toggled_joint_jump_mm"] for k, v in m8.items() if "OFF" not in k and "CLEAR" not in k)
RES["8_worst_any_joint_jump_mm"] = max(v["all_joints_max_jump_mm"] for v in m8.values())

# ---- 9. a pin keeps its captured world place across an undo (it does not take the place the rig is in at press) --------------------------------------------------------------
reset()
if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
C.init_snap = C.snap_all(); bpy.ops.ed.undo_push(message="s0"); a0 = state()
do_drag(J["hand_L"], [("up", 0.30), ("left", 0.10)], n=16); bpy.ops.ed.undo_push(message="A"); sA = state()
C.toggle(J["hand_L"], "PIN_LOC"); capA = C.pins[J["hand_L"]]["loc"].copy()
bpy.ops.ed.undo(); R.rebind(); PW._after_undo(); s_back = state()
d9 = do_drag(J["head"], [("up", 0.05), ("fwd", 0.10)], n=16); P9 = R.to_world(R.joint_world()[0])
RES["9_pin_across_undo"] = dict(rig_hand_at_s0_vs_captured_mm=float(np.linalg.norm(R.to_world(a0["P"])[S.idx[J["hand_L"]]] - R.to_world(capA)) * 1e3),
                                undo_returned_to_start_mm=cmp(s_back, a0)["joint_mm"], pinned_hand_after_next_drag_vs_captured_mm=float(np.linalg.norm(P9[S.idx[J["hand_L"]]] - R.to_world(capA)) * 1e3))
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
    R.rebind(); s1 = state(); r = cmp(s0, s1); r["mesh_mm"] = float(np.linalg.norm(s0["mesh"] - s1["mesh"], axis=1).max() * 1e3); r["rounds_max"] = max(d.rounds); d.cancel(); C.end_drag(); reset(); return r
ob = {}
for jn in ("hand_R", "foot_R", "head"):
    ob["%s free" % jn] = out_back(jn); ob["%s flick" % jn] = out_back(jn, flick=True)
ob["hand_R hips pinned"] = out_back("hand_R", setup=lambda: C.toggle(J["hips"], "PIN_LOC"))
ob["hand_R hips+head pinned"] = out_back("hand_R", setup=lambda: (C.toggle(J["hips"], "PIN_LOC"), C.toggle(J["head"], "PIN_LOC")))
ob["hips feet pinned"] = out_back("hips", setup=lambda: (C.toggle(J["foot_L"], "PIN_LOC"), C.toggle(J["foot_R"], "PIN_LOC")), out=0.25, direction=("down", "left"))
RES["10_out_and_back_joint_mm"] = {k: v["joint_mm"] for k, v in ob.items()}; RES["10_out_and_back_mesh_mm"] = {k: v["mesh_mm"] for k, v in ob.items()}
RES["10_worst_return_error_mm"] = max(v["joint_mm"] for v in ob.values()); RES["10_detail"] = ob

# ---- step times (headless, for the record) ----------------------------------------------------------------------------------------------
reset()
if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
C.toggle(J["hips"], "PIN_LOC"); d = do_drag(J["hand_R"], [("up", 0.3), ("fwd", 0.3)], n=40)
RES["7_step_ms_headless_pin_hips_hand_drag"] = dict(median=float(np.median(d.times)), worst=float(max(d.times)), n=len(d.times))
pp.dumpj(os.path.join(OUT, "headless_%s.json" % KIND), RES)
print(json.dumps(RES, indent=1, default=str)[:6000])
bpy.ops.wm.quit_blender()
