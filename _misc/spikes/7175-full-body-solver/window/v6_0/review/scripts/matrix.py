"""REVIEW v6.0 item 8: the pin switch matrix on contact 34-42 (plain biped, Layer). -- <out> <press frame> [pose=1]
A contact 34-42 is made with P at 34 and P at 42 (hips moving, keys 1 / 30 / 50); then P on the foot at the press frame, optionally a pose of the foot there, then scrub.
Also: -- <out> tent  : the tentacle scene, P on the tip at 3 and at 12 (the scene's own contact 15-40 must stay)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv, json, time, numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]; OUT, CASE = A[0], A[1]; POSE = "pose=1" in A
if CASE == "tent":
    G = rv.init("tentacle", OUT); C, E, V60 = G["C"], G["E"], G["V60"]; rv.autokey(True)
    before = [(c["a"], c["b"]) for c in E.holding()]; rv.at(3); t1 = rv.toggle("t12.tip"); rv.at(12); t2 = rv.toggle("t12.tip")
    RES = dict(case="tent", before=before, after=[(c["a"], c["b"]) for c in E.holding()], texts=[t1[0], t2[0]], seconds=[round(t1[1], 2), round(t2[1], 2)],
               holds={"%d-%s" % (c["a"], c["b"]): rv.joint_hold(c, rv.held_frames(c)) for c in E.holding()}, loose={str(k): v for k, v in E.loose.items()})
    rv.dumpj("matrix_tent.json", RES); rv.log("MATRIX", json.dumps(RES, default=str)); raise SystemExit
F = int(CASE)
G = rv.init("plain", OUT); C, R, S, E, V60, LAY = G["C"], G["R"], G["S"], G["E"], G["V60"], G["LAY"]
sc = rv.sc(); sc.frame_start = 1; sc.frame_end = 50; rv.autokey(True); H = R.height_world; fwd = np.array(R.fwd, float); up = np.array(R.up, float)
foot = next(n for n in S.names if n.endswith("LeftFoot")); hips = next(n for n in S.names if n.endswith("Hips"))
for f in (1, 30, 50): rv.at(f); rv.key_all(f)
rv.at(30); rv.drag(hips, fwd * 0.03 * H); rv.at(34); rv.toggle(foot); rv.at(38); rv.drag(hips, fwd * 0.04 * H); rv.at(42); rv.toggle(foot); rv.at(46); rv.drag(hips, fwd * 0.04 * H)
RES = dict(case=F, start=[(c["a"], c["b"]) for c in E.holding()])
j = rv.jidx(foot); FR = list(range(30, 51))
def foot_series(): return {f: (rv.at(f) or rv.Pw()[j].copy()) for f in FR}
P0 = foot_series(); rv.at(F); t = rv.toggle(foot); RES["press"] = t[0]; RES["press_s"] = round(t[1], 2); RES["after_press"] = [(c["a"], c["b"]) for c in E.holding()]
P1 = foot_series(); RES["foot_moved_by_press_mm"] = {f: round(rv.mm(P1[f], P0[f]), 1) for f in FR if rv.mm(P1[f], P0[f]) > 0.5}
if POSE:
    rv.at(F); rv.drag(foot, (fwd * 0.5 + up) * 0.05 * H); RES["after_pose"] = [(c["a"], c["b"]) for c in E.holding()]
    P2 = foot_series(); RES["foot_moved_by_pose_mm"] = {f: round(rv.mm(P2[f], P1[f]), 1) for f in FR if rv.mm(P2[f], P1[f]) > 0.5}
RES["holds"] = {"%d-%s" % (c["a"], c["b"]): rv.joint_hold(c, rv.held_frames(c)) for c in E.holding()}; RES["loose"] = {str(k): v for k, v in E.loose.items()}
V0 = rv.series(FR); l0 = rv.ldump(); pl0 = {str(k): np.round(v["loc"], 4).tolist() for k, v in E.plants.items()}; V60.rebuild_all(C); V1 = rv.series(FR); RES["dbg_rep_scope"] = (E.last_report or {}).get("scope"); RES["dbg_prot"] = (E.last_report or {}).get("methods", {}).get("LAYER", {}).get("protected"); RES["dbg_plants_before_after"] = (pl0, {str(k): np.round(v["loc"], 4).tolist() for k, v in E.plants.items()}); RES["dbg_rep_frames_mm"] = {f: round(float(np.linalg.norm(V1[f] - V0[f], axis=1).max()) * 1e3, 1) for f in FR if float(np.linalg.norm(V1[f] - V0[f], axis=1).max()) > 1e-3}; RES["dbg_wd_report"] = {k: v for k, v in (E.last_report or {}).get("methods", {}).get("LAYER", {}).items() if k in ("protected", "skipped_groups", "solved_samples", "hold_max_mm")}; RES["repeat_visible_mm"] = round(max(float(np.linalg.norm(V1[f] - V0[f], axis=1).max()) for f in FR) * 1e3, 3); RES["repeat_layer_values"] = rv.ldiff(l0, rv.ldump())
# scrub back and forth: the same frame shows the same pose
P = {}
for f in [36, 41, 42, 43, 48, 42, 36, 43, 41]: rv.at(f); C.check_pins("frame"); P.setdefault(f, []).append(rv.Pw()[j].copy())
RES["scrub_spread_mm"] = max(round(max(rv.mm(v[0], x) for x in v), 3) for v in P.values())
# remove contacts one by one from the list: what is left
RES["list"] = [(c["a"], c["b"]) for c in E.holding()]
if len(E.holding()) > 1:
    c_ = E.holding()[0]; V60.delete_contact(C, c_); RES["after_deleting_first"] = [(c["a"], c["b"]) for c in E.holding()]
rv.dumpj("matrix_%d%s.json" % (F, "p" if POSE else ""), RES); rv.log("MATRIX", json.dumps(RES, default=str))
