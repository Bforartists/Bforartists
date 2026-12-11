"""REVIEW v6.0 item 4: where the write-down time goes. -- <plain|steps> <out> <case: row|steps>
row: plain biped, hips posed at 1, P on the left foot at 3 (open contact to the last key, 40), then the profiled action: the hips posed at frame 6.
steps: the (regenerated) biped steps scene, the profiled action: a spine pose at frame 8."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv, json, time, cProfile, pstats, io, numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUT, CASE = A[0], A[1], A[2]
G = rv.init(KIND, OUT); C, R, S, E, V60, B = G["C"], G["R"], G["S"], G["E"], G["V60"], G["B"]; rv.autokey(True); sc = rv.sc(); H = R.height_world; fwd = np.array(R.fwd, float); up = np.array(R.up, float)
nm = lambda s: next(n for n in S.names if n.endswith(s))
calls = dict(n=0, s=0.0); _orig = B.solve_at
def _solve_at(*a, **k):
    t = time.perf_counter(); r = _orig(*a, **k); calls["n"] += 1; calls["s"] += time.perf_counter() - t; return r
B.solve_at = _solve_at
if CASE == "row":
    sc.frame_start = 1; sc.frame_end = 40
    for f in (1, 40): rv.at(f); rv.key_all(f)
    rv.at(1); rv.drag(nm("Hips"), -up * 0.05 * H); rv.at(3); rv.toggle(nm("LeftFoot")); calls.update(n=0, s=0.0)
    rv.at(6); joint, delta = nm("Hips"), fwd * 0.04 * H
else:
    rv.at(8); joint, delta = nm("Spine1"), fwd * 0.03 * H
pr = cProfile.Profile(); pr.enable(); t0 = time.perf_counter(); res, dt = rv.drag(joint, delta); T = time.perf_counter() - t0; pr.disable()
s = io.StringIO(); pstats.Stats(pr, stream=s).sort_stats("cumulative").print_stats(30)
rep = C.contact_report or {}; L = (rep.get("methods") or {}).get("LAYER", {})
RES = dict(case=CASE, total_s=round(T, 2), finish_s=round(dt, 2), solve_at_calls=calls["n"], solve_at_s=round(calls["s"], 2), per_solve_ms=round(calls["s"] / max(calls["n"], 1) * 1e3, 1),
           scope=rep.get("scope"), samples=L.get("samples"), solved_samples=L.get("solved_samples"), protected=L.get("protected"), layer_keys=L.get("layer_keys"))
open(os.path.join(OUT, "prof_%s.txt" % CASE), "w").write(s.getvalue()); rv.dumpj("prof_%s.json" % CASE, RES); rv.log("PROF", json.dumps(RES, default=str))
