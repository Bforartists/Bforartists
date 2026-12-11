"""REVIEW v6.1, round trip on v6.0 (the animator's report): tentacle scene of v6.0. -- <out> <tag> [frame] [bone] [deg]
(1) puppet mode, Auto key on, drag t06 at frame F, release; (2) normal mode: rotate one FK bone, key it (Blender's own keyframe_insert, as Auto key / I does);
(3) back to puppet mode (re-entry); (4) scrub. The shown pose (every joint, every quarter frame) is recorded after each step.
env PUPPET_CODE = v6.0 code dir (patched or delivered)."""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv
A = sys.argv[sys.argv.index("--") + 1:]; OUT, TAG = A[0], A[1]; F = int(A[2]) if len(A) > 2 else 28; BONE = A[3] if len(A) > 3 else "t04"; DEG = float(A[4]) if len(A) > 4 else 15.0
G = rv.init("tentacle", OUT); C, R, S, V60, LAY = G["C"], G["R"], G["S"], G["V60"], G["LAY"]
FR = [f / 4 for f in range(4, 60 * 4 + 1)]
def series(order=None):
    out = {}
    for f in (order or FR): rv.at(f); out[f] = rv.Pw().copy()
    return out
def slices(maxn=400):
    n = 0; t0 = time.perf_counter()
    if not hasattr(V60, "_rv_continue"): return 0, 0.0
    while getattr(C.contacts, "_rv_pending", False) and n < maxn: V60._rv_continue(); n += 1
    return n, time.perf_counter() - t0
def dmax(A_, B_, frames=None):
    fr = frames or [f for f in A_ if f in B_]; v = [(float(np.linalg.norm(A_[f] - B_[f], axis=1).max() * 1e3), f) for f in fr]; return max(v) if v else (0.0, None)
def steps(Sx):
    fs = sorted(Sx); v = [(float(np.linalg.norm(Sx[b] - Sx[a], axis=1).max() * 1e3), a, b) for a, b in zip(fs, fs[1:])]; return sorted(v, reverse=True)[:6]
def tip_hold(Sx, a=15, e=39):
    j = S.N - 1; pl = Sx[float(a)][j]; return round(max(float(np.linalg.norm(Sx[f][j] - pl) * 1e3) for f in Sx if a <= f <= e), 2)
res = dict(tag=TAG, code=rv.CODE, F=F, bone=BONE, deg=DEG, tip_joint=S.names[-1])
S0 = series(); res["S0_tip_hold"] = tip_hold(S0); res["S0_steps"] = steps(S0)
# (1) puppet drag with Auto key at F
rv.autokey(True); rv.at(F); t0 = time.perf_counter(); rv.drag(S.names[6], np.array([0.0, 0.0, 0.06]) * R.height_world / 0.5 * 0.5, ak=True); res["drag_s"] = round(time.perf_counter() - t0, 2)
res["slices_after_drag"] = slices(); S1 = series(); res["S1_tip_hold"] = tip_hold(S1); res["S1_vs_S0"] = dmax(S1, S0)
# (2) normal mode, rotate one bone, key it
rv.leave(); rv.at(F); shown_before = rv.Pw().copy(); rv.rot_ctrl(BONE, (1, 0, 0), DEG); shown_rot = rv.Pw().copy(); rv.key_bone(BONE, F); R.vl.update(); shown_key = rv.Pw().copy()
res["key_changes_shown_pose_mm"] = round(float(np.linalg.norm(shown_key - shown_rot, axis=1).max() * 1e3), 3)
fc_keys = sorted({round(k.co.x, 2) for fc in rv.fcurves_of(rv.action()) if fc.data_path == 'pose.bones["%s"].rotation_quaternion' % BONE or fc.data_path == 'pose.bones["%s"].rotation_euler' % BONE for k in fc.keyframe_points})
prev_k = max([k for k in fc_keys if k < F] or [1]); next_k = min([k for k in fc_keys if k > F] or [60]); res["bone_keys"] = fc_keys; res["influence_window"] = (prev_k, next_k)
S2 = series(); rv.at(F); res["normal_mode_scrub_back_at_F_vs_keyed_mm"] = round(float(np.linalg.norm(rv.Pw() - shown_key, axis=1).max() * 1e3), 3)
outside = [f for f in FR if f <= prev_k or f >= next_k]
res["S2_outside_window_vs_S1"] = dmax(S2, S1, outside)
# (3) back to puppet mode
rv.at(F); t0 = time.perf_counter(); rv.enter(); res["enter_s"] = round(time.perf_counter() - t0, 2); res["pending_after_enter"] = bool(getattr(C.contacts, "_rv_pending", False))
rv.at(F); res["entry_at_F_vs_keyed_mm"] = round(float(np.linalg.norm(rv.Pw() - shown_key, axis=1).max() * 1e3), 3)
S3a = series()   # scrub right away (the slices of the rebuild, if any, not run yet: the worst case of a scrub during the timer's slices)
res["slices_after_enter"] = slices()
S3 = series(); S3b = series(list(reversed(FR)))
res["S3a_vs_S3_scrub_during_slices"] = dmax(S3a, S3)
res["S3_at_F_vs_keyed"] = round(float(np.linalg.norm(S3[float(F)] - shown_key, axis=1).max() * 1e3), 3)
res["S3_outside_window_vs_S1"] = dmax(S3, S1, outside); res["S3_outside_window_vs_S2"] = dmax(S3, S2, outside)
res["S3_inside_window_vs_S2"] = dmax(S3, S2, [f for f in FR if prev_k < f < next_k])
res["S3_tip_hold"] = tip_hold(S3); res["S3_steps"] = steps(S3); res["S2_steps"] = steps(S2); res["S1_steps"] = steps(S1)
res["S3_backward_vs_forward"] = dmax(S3b, S3)
res["layer"] = rv.layer_state()
rv.log("RT60", json.dumps(res, default=str))
rv.dumpj("rt60_%s.json" % TAG, res)
