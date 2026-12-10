"""v6.0b P3: the six-step story as one run. Usage: -- <out> <kind plain|rigify> <method LAYER|HOLDER|AUTO> [start=fk|ik]"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/p60"))
import h60, json, numpy as np, bpy, time
import puppet_v60 as V60, puppet_v60_layer as LAY
from h60 import G, at, mm
A_ = sys.argv[sys.argv.index("--")+1:]; OUT, KIND, METHOD = A_[0], A_[1], A_[2]; OPT = dict(x.split("=",1) for x in A_ if "=" in x); START = OPT.get("start", "fk")
G.update(h60.init(KIND, OUT)); C, R, E, S, V57 = G["C"], G["R"], G["E"], G["S"], G["V57"]; sc = h60.sc(); sc.frame_start = 1; sc.frame_end = 40; h60.autokey(True); RES = dict(kind=KIND, method=METHOD, start=START, steps={})
if METHOD == "AUTO": V60.MECHANISM[0] = "AUTO"; V60.set_force(None)
else: V60.set_force(METHOD)
if KIND == "rigify" and START == "ik": R.set_mode("ik"); R.vl.update()
if KIND == "plain": FL, FR_, BODY, ROLL = "mixamorig:LeftFoot", "mixamorig:RightFoot", "mixamorig:Hips", "mixamorig:LeftFoot"
else: FL, FR_, BODY, ROLL = "foot_L", "foot_R", "torso", ("foot_ik.L" if START == "ik" else "foot_fk.L")
SP = ([n for n in S.names if "spine" in n.lower()] or [S.names[2]])[0]; fwd = lambda d: np.array(R.fwd, float) * d; FRS = list(range(1, 41))
at(1); h60.move_ctrl(BODY, -np.array(R.up, float) * 0.10)
for f in (1, 40): at(f); h60.key_all(f)
def holds():
    out = {}
    for c in E.read():
        if c["kind"] != "loc": continue
        pl = E.plant_of(c)["loc"]; j = h60.jidx(c["jn"]); out[c["jn"].split(":")[-1] + "@%d" % c["a"]] = dict(frames=(c["a"], c["e"]), whole=round(max(mm(h60.at(f) or R.to_world(R.joint_world()[0][j]), R.to_world(pl)) for f in range(c["a"], c["e"] + 1)), 3), method=E.methods.get(c.key()))
    return out
def pose_at(f, dx): at(f); h60.move_ctrl(BODY, fwd(dx)); h60.key_bone(BODY, f); h60.drag(SP, (0, 0.004, 0))
acted = {}
def record(f): at(f); acted[f] = h60.Pw().copy()
t0 = time.time()
# 1 puppet: set a foot (a small drag of the left foot), pin it
at(1); h60.drag(FL, (0.0, 0.02, 0.0)); C.toggle(FL, "PIN_LOC"); record(1); RES["steps"]["1_pin_left_foot"] = holds()
# 2 move the hips / legs over several keyed poses
for f, dx in ((6, 0.06), (12, 0.12)): pose_at(f, dx); record(f)
RES["steps"]["2_hips_moving"] = holds()
# 3 unpin the left foot, pin the right, move on
at(12); C.toggle(FL, "PIN_LOC"); at(12); C.toggle(FR_, "PIN_LOC"); pose_at(18, 0.2); record(18); at(22); C.toggle(FR_, "PIN_LOC"); pose_at(26, 0.28); record(26)
RES["steps"]["3_swap_feet"] = holds(); RES["build_s_steps_1_to_3"] = round(time.time() - t0, 1)
# 4 leave the tool: foot roll keys, move a block of keys +4, edit a curve handle (normal mode: nothing may run)
orig_after = V60.after_action; V60.after_action = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("write-down from normal mode")); h60.autokey(False)
d_before = h60.curve_dump(); lay_before = LAY.n_keys(C)
at(8); h60.rot_ctrl(ROLL, (1, 0, 0), 15.0); h60.key_bone(ROLL, 8)
for fc, _ in V57.all_fcurves(R.ob):
    for k in fc.keyframe_points:
        if 12 - 1e-6 <= k.co.x <= 22 + 1e-6: k.co.x += 4; k.handle_left.x += 4; k.handle_right.x += 4
    fc.update()
for fc, _ in V57.all_fcurves(R.ob):
    if BODY in fc.data_path and fc.array_index in (0, 1, 2) and "location" in fc.data_path and len(fc.keyframe_points) > 2:
        k = fc.keyframe_points[1]; k.handle_right_type = 'FREE'; k.handle_right.y += 0.03; fc.update(); break
RES["steps"]["4_leave_tool_edits"] = dict(curve_values_differ_vs_before=h60.curve_diff(d_before, h60.curve_dump()), layer_keys_unchanged=(LAY.n_keys(C) == lay_before))
# what playback shows right now (stale)
RES["steps"]["4b_hold_after_edits_before_entry"] = holds()
V60.after_action = orig_after
# 5 re-enter
d5 = h60.curve_dump(); cons = V60.reenter(C); d5b = h60.curve_dump()
RES["steps"]["5_reentry"] = dict(contacts=[(c["jn"].split(":")[-1], c["a"], c["b"], c["e"]) for c in cons], animator_curve_values_changed_by_entering=h60.curve_diff(d5, d5b), holds_after_entry=holds(), loose={str(k): round(v[0], 2) for k, v in E.loose.items()})
at(cons[0]["a"]); C.pins = {}; C.contact_pinned = set(); V60.apply_frame(C, cons[0]["a"]); pk = C.pins.get(cons[0]["jn"], {}).get("loc"); RES["steps"]["5_reentry"]["marker_vs_joint_mm"] = round(mm(R.to_world(pk), R.to_world(R.joint_world()[0][h60.jidx(cons[0]["jn"])])), 4) if pk is not None else None
# 6 two more puppet poses with pins on / off
h60.autokey(True); before = {f: h60.eval_series([f])[f] for f in acted if f <= 40}
pose_at(30, 0.34); at(30); C.toggle(FL, "PIN_LOC"); pose_at(34, 0.4); at(34); C.toggle(FL, "PIN_LOC")
after = {f: h60.eval_series([f])[f] for f in before}
RES["steps"]["6_two_more_poses"] = dict(earlier_key_pose_change_mm={int(f): round(float(np.linalg.norm(after[f] - before[f], axis=1).max() * 1e3), 3) for f in before}, holds=holds())
c1 = h60.counts(); V60.rebuild_all(C); c2 = h60.counts(); V60.rebuild_all(C); c3 = h60.counts(); RES["steps"]["6_two_more_poses"]["generated_and_layer_keys_after_repeat_rebuild"] = (c1["generated"], c1["layer"], c2["generated"], c2["layer"], c3["generated"], c3["layer"])
RES["playback_identical_mm"] = round(h60.playback_check(list(range(1, 41, 4))), 5)
h60.dump("tI_%s_%s_%s.json" % (KIND, METHOD, START), RES); print("TI DONE", json.dumps(RES)[:2500])
