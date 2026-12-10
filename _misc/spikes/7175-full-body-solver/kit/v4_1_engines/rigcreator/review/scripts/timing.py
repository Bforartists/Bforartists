"""Time per drag step (solve, write, dependency update) on this rig. usage: timing.py -- <reps>
Starts: rest, the 'several changes' start, and a keyed body turn (drag at frame 11 with the key step). Roles hand, hips, chest, foot, 20 moves each.
Also: one bare dependency update after a control change (median of 60), and a profile of hand drags (where the write time goes)."""
import sys, os, cProfile, pstats, io; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from starts import *
reps = int(sys.argv[sys.argv.index("--") + 1])
STS = [dict(name="rest", group="t"), [s for s in g_multi() if s["name"] == "multi|a"][0],
       dict(name="keyed body Y 0-60", group="t", keys=[("q", TR, "Y", [(1, 0), (21, 60)])], frame=11)]
rows = []
for rep in range(reps):
    for st in STS:
        for role in ("hand", "hips", "chest", "foot"):
            build(st); d = drag(role, "full", timing=True, key=bool(st.get("keys")))
            rows.append(dict(rep=rep, start=st["name"], role=role, **d["ms"]))
# bare dependency update
build(STS[0]); ups = []
for k in range(60):
    PB["fk_arm_R.001"].rotation_quaternion = Quaternion((1, 0, 0), 0.01 * (k % 7)); t = time.perf_counter(); upd(); ups.append((time.perf_counter() - t) * 1e3)
# profile
build(STS[1]); pr = cProfile.Profile(); pr.enable()
for k in range(3): build(STS[1]); drag("hand", "full")
pr.disable(); s = io.StringIO(); pstats.Stats(pr, stream=s).sort_stats("tottime").print_stats(18); prof = s.getvalue()
summ = {}
for st in STS:
    for role in ("hand", "hips", "chest", "foot"):
        rr = [r for r in rows if r["start"] == st["name"] and r["role"] == role]
        summ["%s|%s" % (st["name"], role)] = {k: round(float(np.median([r[k] for r in rr])), 3) for k in ("solve", "write", "update", "step", "press", "release")}
for k, v in summ.items(): log("T %-28s %s" % (k, v))
log("bare update median %.3f ms (min %.3f)" % (float(np.median(ups)), float(np.min(ups))))
log(prof)
dump("timing.json", dict(rows=rows, summary=summ, bare_update_ms=dict(median=float(np.median(ups)), min=float(np.min(ups))), profile=prof))
