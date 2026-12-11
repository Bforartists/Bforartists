"""v5.9 acceptance on the tentacle wall: a (hold, pop, smoothness), b (counts), c (direction A, five rig-side edits), d (direction B), e (10 toggles with undo / redo). Raw output tests/out/<tag>/ta.json"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/p59")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/scenes"))
import h59, json, math, time, numpy as np, bpy
import tentacle_wall as TW
from h59 import G, at, mm
OUT = sys.argv[sys.argv.index("--") + 1]; FR = list(range(1, 61)); RES = {}
G.update(h59.init("tube", OUT)); C, R, S, E, V57, V59, PW = G["C"], G["R"], G["S"], G["E"], G["V57"], G["V59"], G["PW"]
TIP = "t12.tip"; jt = h59.jidx(TIP)
def log(*a): print("TA", *a, flush=True)
def plant():
    c = [c for c in E.list() if c["jn"] == TIP][0]; return E.plants.get(c.key(), {}).get("loc") if E.plants.get(c.key()) else E.plant_of(c)["loc"]
def tipdist(frames, pl=None):
    pl = plant() if pl is None else pl; return {f: (at(f), mm(R.to_world(R.joint_world()[0][jt]), R.to_world(pl)))[1] for f in frames}
def jumps(P):
    """per joint largest frame-to-frame movement (mm) and the frame"""
    mv = h59.movement(P); out = {}
    for j in range(S.N):
        f = max(mv, key=lambda f: mv[f][j]); out[S.names[j]] = (round(float(mv[f][j]), 2), f)
    return out
def angle_stats(frames):
    """per control: largest angle change per frame (deg) and the largest second difference (deg), sign flips of the quaternion"""
    A = h59.bone_angles(frames); out = {}; flips = 0
    for c in A[frames[0]]:
        q = np.array([A[f][c] for f in frames]); d = np.einsum('ij,ij->i', q[1:], q[:-1]); flips += int((d < 0).sum())
        ang = 2 * np.degrees(np.arccos(np.clip(np.abs(d), 0, 1))); out[c] = (float(ang.max()), float(np.abs(np.diff(ang)).max()) if len(ang) > 1 else 0.0)
    return dict(max_step_deg=max(v[0] for v in out.values()), max_second_diff_deg=max(v[1] for v in out.values()), sign_flips=flips)

# ---- build the scene (the animator's way) ------------------------------------------------------------------------------------------------------------
t0 = time.time(); steps = TW.build(G); log("built in %.1f s" % (time.time() - t0)); R = G["R"]
RES["build_steps"] = [(f, dict(solved=s.get("solved"), ms=round(s["ms"], 1))) for f, s in steps]
PL = np.array(plant()).copy(); log("plant (m)", np.round(R.to_world(PL), 4))
RES["plant_m"] = R.to_world(PL)
# ---- a, b ------------------------------------------------------------------------------------------------------------------------------------------
after = h59.series(FR); d_after = tipdist(FR); cnt = h59.counts(); cache_after = h59.cache_values(); ang_after = angle_stats(FR)
ud0 = h59.user_digest()
# before = the animation as the user's keys give it: delete the contact keys (cache goes), measure, put the contact back
cons = E.list(); c0 = dict(cons[0]); n = V59.delete_contact(C, c0); E.dirty_hint = True; E.refresh_now()
assert h59.counts()["generated"] == 0, h59.counts()
before = h59.series(FR); d_before = tipdist(FR, PL); ang_before = angle_stats(FR); ud_nocontact = h59.user_digest()
V59.key_contact(C, TIP, "loc", 15, True); V59.key_contact(C, TIP, "loc", 40, False); r = E.refresh_now(budget_ms=30.0); cache_re = h59.cache_values()
RES["rebuild_same_as_incremental_max_value_diff"] = h59.cache_diff(cache_after, cache_re); rebuilt = h59.series(FR); RES["rebuild_vs_incremental_max_joint_mm"] = max(float(np.linalg.norm(rebuilt[f] - after[f], axis=1).max()) * 1e3 for f in FR); RES["rebuild_ms"] = r["ms"]; RES["rebuild_slices_ms"] = r.get("slices")
log("rebuild vs incremental (joint mm)", RES["rebuild_vs_incremental_max_joint_mm"])
RES["a_tip_dist_mm"] = dict(before={f: round(d_before[f], 3) for f in FR}, after={f: round(d_after[f], 3) for f in FR})
RES["a_hold_15_40"] = dict(before_max=max(d_before[f] for f in range(15, 41)), after_max=max(d_after[f] for f in range(15, 41)), after_max_frame=max(range(15, 41), key=lambda f: d_after[f]))
mvA = h59.movement(after); mvB = h59.movement(before)
RES["a_tip_step_mm"] = {f: dict(after=round(float(mvA[f][jt]), 2), before=round(float(mvB[f][jt]), 2)) for f in list(range(13, 19)) + list(range(38, 47))}
RES["a_tip_step_all"] = {f: dict(after=round(float(mvA[f][jt]), 2), before=round(float(mvB[f][jt]), 2)) for f in mvA}
km = {}
for fc, _ in V57.all_fcurves(R.ob):
    if (fc.data_path.endswith("rotation_quaternion") and fc.array_index == 0) or "contact" in fc.data_path: km[fc.data_path] = [(round(k.co.x, 2), k.type, round(k.co.y, 3)) for k in fc.keyframe_points]
RES["keymap"] = km
RES["a_largest_jump_per_joint_after"] = jumps(after); RES["a_largest_jump_per_joint_before"] = jumps(before)
RES["a_angles_after"] = ang_after; RES["a_angles_before"] = ang_before
RES["a_outside_change_per_frame_mm"] = {f: round(float(np.linalg.norm(after[f] - before[f], axis=1).max()) * 1e3, 2) for f in FR}
RES["a_outside_change_mm"] = {"frames_1_14": max(float(np.linalg.norm(after[f] - before[f], axis=1).max()) * 1e3 for f in range(1, 15)), "frames_45_60": max(float(np.linalg.norm(after[f] - before[f], axis=1).max()) * 1e3 for f in range(45, 61))}
RES["b_counts"] = cnt; RES["b_counts_per_contact_frame"] = cnt["generated"] / 30.0
RES["b_user_keys_same_with_and_without_cache"] = (ud0 == h59.user_digest())
log("a hold", RES["a_hold_15_40"], "counts", cnt, "outside", RES["a_outside_change_mm"]); log("user digest same after rebuild:", RES["b_user_keys_same_with_and_without_cache"])
RES["playback_identical_mm_scene"] = h59.playback_check(FR); log("playback", RES["playback_identical_mm_scene"])

# ---- c: direction A ---------------------------------------------------------------------------------------------------------------------------------
def settle_edit(tag, frames_hold, pl=None):
    """what the timer does after the edit: scan, then slices of 30 ms; returns the numbers"""
    h59.at(1); t = time.perf_counter(); r = E.refresh_now(budget_ms=30.0); ms = r["ms"]
    pl = plant() if pl is None else pl
    d = tipdist(frames_hold, pl); out = dict(tag=tag, refresh_ms=round(ms, 1), solved=r.get("solved"), slices_ms=[round(x, 1) for x in (r.get("slices") or [])], max_slice_ms=round(max(r.get("slices") or [0]), 1),
                                              tip_dist_max_mm=round(max(d.values()), 3), tip_dist_mean_mm=round(float(np.mean(list(d.values()))), 3), msgs=list(C.contact_msgs), generated=h59.counts()["generated"])
    out["playback_identical_mm"] = round(h59.playback_check(FR), 5); return out
C_ = {}
# (1) rotate a mid bone by 25 deg at frame 28 and key it (rig side, tool not used)
h59.autokey(False); P_pre = h59.series(range(20, 37)); ang_pre = h59.bone_angles([28], ["t06"])[28]["t06"]
at(28); h59.rot_ctrl("t06", (0, 1, 0), 25.0); ang_edit = np.array(R.pb["t06"].rotation_quaternion); h59.key_bone("t06", 28)
c1 = settle_edit("c1 rotate t06 25 deg at 28", range(15, 41))
ang_post = h59.bone_angles([28], ["t06"])[28]["t06"]
def qang(a, b): return 2 * math.degrees(math.acos(min(1.0, abs(float(np.dot(a, b))))))
c1["edit_deg"] = qang(ang_pre, ang_edit); c1["kept_deg_at_28"] = qang(ang_pre, ang_post); c1["fraction_of_edit_kept_at_28"] = round(c1["kept_deg_at_28"] / max(c1["edit_deg"], 1e-9), 3)
P_post = h59.series(range(20, 37)); c1["shape_moved_mm_by_frame"] = {f: round(float(np.linalg.norm(P_post[f] - P_pre[f], axis=1).max()) * 1e3, 1) for f in range(20, 37)}
c1["adjusted_msg"] = [m for m in C.contact_msgs]; C_["c1"] = c1; log("c1", {k: v for k, v in c1.items() if k != "shape_moved_mm_by_frame"}); log("c1 shape moved", c1["shape_moved_mm_by_frame"])
# (2) root key at 40: shoulder 150 mm further in
at(40); h59.move_ctrl("t01", (0.15, 0, 0)); h59.key_bone("t01", 40)
c2 = settle_edit("c2 root +150 mm in at 40", range(15, 41)); c2["max_stretch_mm"] = round(h59.lengths_dev(range(1, 61)), 3); C_["c2"] = c2; log("c2", c2)
# (2b) unreachable: root pulled 1.6 m back at 28 (the tip cannot stay): smooth degrade
snap_keys = h59.cache_values()
at(28); h59.move_ctrl("t01", (-1.6, 0, 0)); h59.key_bone("t01", 28)
c2b = settle_edit("c2b root 1.6 m away at 28 (unreachable)", range(15, 41)); rr = E.last_report
c2b["miss_by_frame_mm"] = {f: round(float(m), 1) for (jn, f), m in sorted(E.job_miss.items())} if hasattr(E, "job_miss") else None
d = tipdist(range(15, 41)); c2b["tip_miss_by_frame_mm"] = {f: round(v, 1) for f, v in d.items()}
Pu = h59.series(range(20, 36)); mvu = h59.movement(Pu); c2b["max_joint_step_mm_20_35"] = round(max(float(v.max()) for v in mvu.values()), 1)
c2b["max_stretch_mm"] = round(h59.lengths_dev(range(15, 41)), 3); C_["c2b"] = c2b; log("c2b", {k: v for k, v in c2b.items()})
# back: remove that root edit (delete the key at 28 on t01 location curves)
for fc, ow in V57.all_fcurves(R.ob):
    if fc.data_path == 'pose.bones["t01"].location':
        for q in list(fc.keyframe_points):
            if abs(q.co.x - 28) < 1e-3 and q.type != 'GENERATED': fc.keyframe_points.remove(q)
        fc.update()
h59.refresh30()
def raw_user():
    out = {}
    for fc, _ in V57.all_fcurves(R.ob):
        if fc.data_path.startswith("pose.bones[") and "contact" not in fc.data_path: out[(fc.data_path, fc.array_index)] = [(round(k.co.x, 3), round(k.co.y, 6)) for k in fc.keyframe_points if k.type != 'GENERATED']
    return out
raw0 = raw_user()
# (3) move the contact-off key from 40 to 48
for fc, ow in V57.all_fcurves(R.ob):
    if fc.data_path == c0["dp"]:
        for q in fc.keyframe_points:
            if abs(q.co.x - 40) < 1e-3: q.co.x = 48; q.handle_left.x += 8; q.handle_right.x += 8
        fc.update()
c3 = settle_edit("c3 off key 40 -> 48", range(15, 49)); c3["contact_now"] = [(c["a"], c["b"]) for c in E.list()]; c3["tip_dist_41_48_max"] = round(max(tipdist(range(41, 49)).values()), 3)
c3["held_through_48"] = c3["tip_dist_max_mm"]; C_["c3"] = c3; log("c3", c3)
raw3 = raw_user(); changed_in_place = sum(1 for k in raw0 if raw0[k] != raw3.get(k))
for fc, ow in V57.all_fcurves(R.ob):   # (3b) move it back: the keys the cache corrected in place go back to what the animator keyed
    if fc.data_path == c0["dp"]:
        for q in fc.keyframe_points:
            if abs(q.co.x - 48) < 1e-3: q.co.x = 40; q.handle_left.x -= 8; q.handle_right.x -= 8
        fc.update()
c3b = settle_edit("c3b off key back 48 -> 40", range(15, 41)); raw3b = raw_user(); c3b["curves_with_user_keys_corrected_during_c3"] = changed_in_place
c3b["curves_still_different_from_before_c3"] = sum(1 for k in raw0 if raw0[k] != raw3b.get(k)); c3b["max_user_key_value_difference_vs_before_c3"] = max((abs(a[1] - b[1]) for k in raw0 for a, b in zip(raw0[k], raw3b.get(k, [])) if a[0] == b[0]), default=0.0); C_["c3b"] = c3b; log("c3b", {k: v for k, v in c3b.items() if k not in ("slices_ms",)})
# (4) rotate the tip pose at frame 15 so that the plant moves 80 mm along the wall
at(15); pl_old = R.joint_world()[0][jt].copy(); h59.rot_ctrl("t09", (1, 0, 0), 5.0); d5 = mm(R.to_world(R.joint_world()[0][jt]), R.to_world(pl_old)); h59.rot_ctrl("t09", (1, 0, 0), -5.0)
ang = 5.0 * 80.0 / d5; at(15); h59.rot_ctrl("t09", (1, 0, 0), ang); h59.key_bone("t09", 15); moved = mm(R.to_world(R.joint_world()[0][jt]), R.to_world(pl_old))
c4 = settle_edit("c4 plant moved along the wall", range(15, 49), pl=None); newpl = plant(); c4["rot_deg"] = round(ang, 2); c4["tip_moved_at_15_mm"] = round(moved, 2); c4["plant_moved_mm"] = round(mm(R.to_world(newpl), R.to_world(pl_old)), 2)
c4["plant_follow_error_mm"] = round(max(tipdist(range(15, 49), newpl).values()), 3); C_["c4"] = c4; log("c4", c4)
# (5) delete the contact keys
udp = h59.user_digest(); cons = E.list(); V59.delete_contact(C, dict(cons[0])); E.dirty_hint = True
r5 = E.refresh_now(budget_ms=30.0); cnt5 = h59.counts(); c5 = dict(tag="c5 delete contact", generated_after=cnt5["generated"], contact_keys_after=cnt5["contact"], user_keys_untouched=(udp.keys() - set(k for k in udp if "contact" in k)) and all(udp[k] == h59.user_digest().get(k) for k in udp if "contact" not in k), refresh_ms=round(r5["ms"], 1))
c5["playback_identical_mm"] = round(h59.playback_check(FR), 5); C_["c5"] = c5; log("c5", c5); RES["c"] = C_

h59.dump("ta.json", RES); log("DONE")
