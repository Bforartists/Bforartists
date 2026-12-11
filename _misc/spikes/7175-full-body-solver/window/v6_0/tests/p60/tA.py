"""v6.0 table A on the tentacle wall: one method per process. Usage: -- <out> <method HOLDER_LONG|KEYS|DENSE|LAYER> [tag]. Raw output <out>/tA_<method>.json"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/p60")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/scenes"))
import h60, json, math, time, numpy as np, bpy
import tentacle_wall as TW, puppet_v60 as V60, puppet_v60_build as B, puppet_v60_layer as LAY, puppet_v60_ik as IKM
from h60 import G, at, mm
A_ = sys.argv[sys.argv.index("--") + 1:]; OUT = A_[0]; METHOD = A_[1]; RES = dict(method=METHOD)
G.update(h60.init("tube", OUT)); C, R, S, E, V57 = G["C"], G["R"], G["S"], G["E"], G["V57"]
if METHOD == "DENSE": B.DENSE_ONLY[0] = True; V60.set_force("KEYS")
else: V60.set_force(METHOD)
TIP = "t12.tip"; jt = h60.jidx(TIP); FR = list(range(1, 61)); sc = h60.sc()
# key poses: the pose seen right before every write-down, the pose seen after the whole build
pre = {}; orig = V60.after_action
chg = {}
def wrap(core, frame, what="drag", **kw):
    at(frame); pre[frame] = h60.Pw().copy(); fs = sorted(f for f in pre if f != frame); b = {f: h60.eval_series([f])[f] for f in fs}
    r = orig(core, frame, what, **kw)
    chg[frame] = max([float(np.linalg.norm(h60.eval_series([f])[f] - b[f], axis=1).max() * 1e3) for f in fs] or [0.0]); chg[frame] = round(chg[frame], 3)
    at(frame); post = h60.Pw(); chg[str(frame) + "_self"] = round(float(np.linalg.norm(post - pre[frame], axis=1).max() * 1e3), 4); return r
V60.after_action = wrap
import puppet_window as PW
t0 = time.time(); reps = TW.build(G, method=("KEYS" if METHOD == "DENSE" else METHOD)); RES["build_s"] = round(time.time() - t0, 1)
V60.after_action = orig
RES["counts"] = h60.counts(); cl = E.read(); c0 = cl[0]; pl = E.plant_of(c0)["loc"]; a, e = c0["a"], c0["e"]; RES["contact"] = [c0["a"], c0["b"], c0["e"], E.methods.get(c0.key())]
RES["writedown_ms"] = [(f, round(r["ms"], 1)) for f, r in reps if r and r.get("scope")]
RES["last_report"] = {m: {k: v for k, v in d.items() if k in ("keys", "dense_keys_whole", "dense_keys_whole_and_half", "n_frames", "iterations", "final_score", "channels", "hold_mm", "layer_keys", "visible_vs_solve_max_mm", "end_keys", "failed", "adjusted", "protected")} for m, d in (E.last_report.get("methods") or {}).items()}
def tipd(f, sub=0.0): sc.frame_set(f, subframe=sub); R.rebind(); R.vl.update(); return mm(R.to_world(R.joint_world()[0][jt]), R.to_world(pl))
RES["hold_whole_max_mm"] = round(max(tipd(f) for f in range(a, e + 1)), 4); RES["hold_whole_mean_mm"] = round(float(np.mean([tipd(f) for f in range(a, e + 1)])), 4)
RES["hold_sub_max_mm"] = round(max(tipd(f, s) for f in range(a, e) for s in (0.25, 0.5, 0.75)), 4)
def series():
    P = h60.eval_series(FR); return P
Ph = series()
# the animation as keyed (the held machinery off)
def raw(): return h60.raw_series(FR)
Pr = raw()
def steps(P): return {f: np.linalg.norm(P[f] - P[f - 1], axis=1) * 1e3 for f in FR[1:]}
sh, sr = steps(Ph), steps(Pr)
RES["pop_in_mm"] = round(max(float(np.abs(sh[f] - sr[f]).max()) for f in range(a - 1, a + 2)), 3); RES["pop_out_mm"] = round(max(float(np.abs(sh[f] - sr[f]).max()) for f in range(e, e + 4)), 3)
RES["largest_step_mm"] = round(max(float(v.max()) for v in sh.values()), 2); RES["largest_step_raw_mm"] = round(max(float(v.max()) for v in sr.values()), 2)
# outside the contact the result must equal the animation (frames far from it)
RES["outside_vs_raw_max_mm"] = round(max(float(np.linalg.norm(Ph[f] - Pr[f], axis=1).max()) * 1e3 for f in FR if f < a - 1 or f > e + 6), 3)
RES["held_vs_raw_in_contact_max_mm"] = round(max(float(np.linalg.norm(Ph[f] - Pr[f], axis=1).max()) * 1e3 for f in range(a, e + 1)), 1)
# jitter: second difference of the rotation angles
Ang = h60.bone_angles(FR); ctr = list(Ang[1]); sd = []
for c in ctr:
    q = np.array([Ang[f][c] for f in FR]); d = np.einsum('ij,ij->i', q[1:], q[:-1]); ang = 2 * np.degrees(np.arccos(np.clip(np.abs(d), 0, 1))); sd.append(float(np.abs(np.diff(ang, 2 if False else 1)).max()))
RES["jitter_max_step_diff_deg"] = round(max(sd), 3); RES["jitter_mean_deg"] = round(float(np.mean(sd)), 3)
# key poses preserved (item 4): the pose seen before each write-down against the pose now
RES["keypose_change_by_write_down_mm"] = chg
# idempotence
d0 = h60.curve_dump(); l0 = {}
cb = LAY.cb_of(C)
if cb is not None: l0 = {(fc.data_path, fc.array_index): [(round(k.co.x, 6), k.co.y) for k in fc.keyframe_points] for fc in cb.fcurves}
h60.refresh(); d0 = h60.curve_dump(); cb = LAY.cb_of(C); l0 = {} if cb is None else {(fc.data_path, fc.array_index): [(round(k.co.x, 6), k.co.y) for k in fc.keyframe_points] for fc in cb.fcurves}; h60.refresh(); d1 = h60.curve_dump(); cb = LAY.cb_of(C); l1 = {} if cb is None else {(fc.data_path, fc.array_index): [(round(k.co.x, 6), k.co.y) for k in fc.keyframe_points] for fc in cb.fcurves}
RES["idempotent_curve_values_differ"] = h60.curve_diff(d0, d1) + sum(1 for k in set(l0) | set(l1) if l0.get(k) != l1.get(k) and (len(l0.get(k, [])) != len(l1.get(k, [])) or max([abs(p[1] - q[1]) + abs(p[0] - q[0]) for p, q in zip(l0.get(k, []), l1.get(k, []))] + [0]) > 1e-6))
RES["counts_after_rebuild"] = h60.counts()
# playback with the add-on removed
RES["playback_identical_mm"] = round(h60.playback_check(list(range(1, 61, 3))), 5)
# objects the method added
RES["objects"] = [o.name for o in bpy.data.objects if o.name.startswith("Puppet")]; RES["constraints"] = sum(len(p.constraints) for p in R.pb)
# files: size of the layer / generated keys
# ---- item 1 acceptance: tool inactive, rotate + key one FK bone
V60.after_action = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("write-down called from normal mode"))
h60.autokey(False); before = h60.curve_dump(); l_b = {} if LAY.cb_of(C) is None else {(fc.data_path, fc.array_index): [round(k.co.y, 9) for k in fc.keyframe_points] for fc in LAY.cb_of(C).fcurves}
Pv0 = h60.eval_series(range(a, e + 1)); at(28); h60.rot_ctrl("t06", (0, 1, 0), 20.0); h60.key_bone("t06", 28); after = h60.curve_dump()
RES["item1_other_curve_values_differ"] = h60.curve_diff(before, after, skip_bones=("t06",)); RES["item1_layer_values_differ"] = 0 if LAY.cb_of(C) is None else sum(1 for fc in LAY.cb_of(C).fcurves if [round(k.co.y, 9) for k in fc.keyframe_points] != l_b.get((fc.data_path, fc.array_index)))
Pv1 = h60.eval_series(range(a, e + 1)); RES["item8_breakdown_hold_after_mm"] = round(max(tipd(f) for f in range(a, e + 1)), 2)
mv = {f: float(np.linalg.norm(Pv1[f] - Pv0[f], axis=1).max() * 1e3) for f in Pv0}; RES["item8_breakdown_max_joint_change_mm"] = round(max(mv.values()), 1); RES["item8_breakdown_frames_changed"] = [f for f, v in mv.items() if v > 0.05][:3] + ["..", max([f for f, v in mv.items() if v > 0.05] or [0])]
V60.after_action = wrap if False else orig
# ---- puppet action afterwards tightens it again
at(30); reps2 = h60.drag("t08", (0.0, 0.0, 0.01)) if False else None
h60.autokey(True); at(28); h60.drag("t07", (0.0, 0.01, 0.0)); RES["item8_after_next_puppet_action_hold_mm"] = round(max(tipd(f) for f in range(a, e + 1)), 3)
# dump the series for the plots / comparisons
np.save(OUT + "/tA_%s_P.npy" % METHOD, np.array([Ph[f] for f in FR])); np.save(OUT + "/tA_%s_Praw.npy" % METHOD, np.array([Pr[f] for f in FR]))
RES["tip_dist_whole"] = [round(tipd(f), 4) for f in range(1, 61)]
h60.dump("tA_%s.json" % METHOD, RES); print("TA DONE", METHOD)
