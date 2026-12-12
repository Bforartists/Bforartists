"""Step 1: wall clock + exclusive category split of (a) interactive drag steps (Drag.move = DragSession.step = solve + write-back + depsgraph update) and
(b) contact-hold frames (scene.frame_set with the Live handler on), headless Bforartists. -- <out> <plain|rigify|tentacle> [passes=N] [cprofile=1]"""
import sys, os, json, math, time, cProfile, pstats, io
sys.path.insert(0, os.environ["NS_SCRIPTS"]); sys.path.insert(0, os.environ["PUPPET_TESTS"])
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = A[1]; OPT = dict(a.split("=", 1) for a in A[2:])
PASSES = int(OPT.get("passes", "6")); CPROF = OPT.get("cprofile") == "1"; NMOVE = int(OPT.get("nmove", "60"))
import numpy as np, bpy, rv, scn61, instr
G = scn61.open_scene({"plain": "blind_plain", "rigify": "blind_rigify", "tentacle": "tentacle"}[KIND], OUT)
C, R, S, E = G["C"], G["R"], G["S"], G["E"]; pp = G["pp"]
import solve_puppet as SP, puppet_v61_live as LIVE
instr.install(pp, SP); instr.proxy_rig(R)
sc = rv.sc(); RES = dict(kind=KIND, N=S.N, ndof=int(S.total_dof), contacts=[(c["jn"], c["a"], c["b"], c["e"]) for c in E.holding()], threads="single (OPENBLAS/OMP/MKL=1, bforartists -t 1)",
                         budget_ms=C.budget_ms, solver=type(C.solver).__name__)
def log(*a): print("NS", *a, flush=True)
up = np.array(R.up, float); fwd = np.array(R.fwd, float); lat = np.cross(up, fwd); H = R.height_world
def jn_of(role):
    if KIND == "tentacle": return {"tip": "t12.tip", "t12": "t12", "t08": "t08", "t05": "t05", "t03": "t03"}[role]
    return scn61.jname(S, role)
if KIND == "tentacle":
    # the tentacle wall: pull in the plane of the wall, out of it, and bend it
    DRAGS = [("tip", fwd * 0.30 * H), ("tip", up * -0.25 * H), ("tip", lat * 0.30 * H), ("t12", (up + fwd) * 0.2 * H), ("t08", fwd * 0.2 * H), ("t08", lat * 0.2 * H), ("t05", (fwd + lat) * 0.1 * H), ("t03", lat * 0.08 * H)]
    PINS = []
else:
    DRAGS = [("lhand", (fwd + up) * 0.25 * H), ("rhand", (lat + fwd * 0.5) * 0.30 * H), ("lhand", -up * 0.35 * H), ("rhand", up * 0.4 * H), ("head", fwd * 0.12 * H), ("chest", lat * 0.10 * H), ("hips", -up * 0.12 * H), ("hips", fwd * 0.15 * H),
             ("lfoot", (fwd + up) * 0.10 * H), ("rfoot", lat * 0.12 * H)]
    PINS = ["lfoot", "rfoot"]
LIVE.S["on"] = False
rv.autokey(False)
if PINS:
    for r in PINS: C.toggle(jn_of(r), "PIN_LOC")

# ------------------------------------------------------------------ (a) drag steps
def smooth(t): return t * t * (3 - 2 * t)
steps = []
def drag_battery(passes):
    for ps in range(passes):
        for (role, delta) in DRAGS:
            if role in PINS and ps >= 0 and KIND != "tentacle": pass
            j = rv.jidx(jn_of(role)); d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); instr.reset()
            for k in range(1, NMOVE + 1):
                tgt = p0 + np.asarray(delta, float) * smooth(k / NMOVE) * (1.0 if ps % 2 == 0 else 0.7)
                instr.reset(); a0, c0 = dict(instr.ACC), dict(instr.CNT)
                t0 = time.perf_counter(); d.move(tgt); dt = time.perf_counter() - t0
                acc, cnt = dict(instr.ACC), dict(instr.CNT)
                steps.append(dict(pass_=ps, drag=role, k=k, total_ms=dt * 1e3, **{c + "_ms": acc.get(c, 0.0) * 1e3 for c in ("solver_inner", "staged", "read", "write", "eval")},
                                  inner_calls=cnt.get("solver_inner", 0), substeps=d.last_substeps, rounds=int(d.rounds[-1]) if d.rounds else 0))
            d.cancel(); C.end_drag(); R.rebind(); R.vl.update()
drag_battery(1)  # warm up (imports, caches)
steps.clear()
if CPROF:
    pr = cProfile.Profile(); pr.enable(); drag_battery(max(1, PASSES // 3)); pr.disable(); s = io.StringIO(); pstats.Stats(pr, stream=s).sort_stats("tottime").print_stats(45); RES["cprofile_drag"] = s.getvalue()
else:
    drag_battery(PASSES)
RES["drag_steps"] = steps; log("DRAG steps", len(steps), "median ms", float(np.median([s["total_ms"] for s in steps])))

# ------------------------------------------------------------------ (b) contact holds
cons = E.holding()
def frames_of(c): return [c["a"] + 0.25 * k for k in range(0, 4 * (c["e"] - c["a"]) + 1)]
allf = sorted({t for c in cons for t in frames_of(c)})
def fs(t): sc.frame_set(int(math.floor(t)), subframe=float(t - math.floor(t)))
holds = []
def hold_battery(passes):
    LIVE.S["on"] = False
    base = {}
    for t in allf:
        ts = []
        for _ in range(3): t0 = time.perf_counter(); fs(t); ts.append(time.perf_counter() - t0)
        base[t] = min(ts) * 1e3
    LIVE.S["on"] = True; LIVE.mark_dirty(); fs(allf[0])
    for ps in range(passes):
        for t in (allf if ps % 2 == 0 else allf[::-1]):
            instr.reset(); n0 = LIVE.S["solved"]
            t0 = time.perf_counter(); fs(t); dt = time.perf_counter() - t0
            acc, cnt = dict(instr.ACC), dict(instr.CNT); solved = LIVE.S["solved"] - n0
            holds.append(dict(pass_=ps, t=t, solved=int(solved), total_ms=dt * 1e3, base_ms=base[t], **{c + "_ms": acc.get(c, 0.0) * 1e3 for c in ("solver_inner", "staged", "read", "write", "eval")}, inner_calls=cnt.get("solver_inner", 0), staged_calls=cnt.get("staged", 0)))
LIVE.S["on"] = True; fs(allf[0])
hold_battery(2)  # warm up
holds.clear()
if CPROF:
    pr = cProfile.Profile(); pr.enable(); hold_battery(max(2, PASSES // 3)); pr.disable(); s = io.StringIO(); pstats.Stats(pr, stream=s).sort_stats("tottime").print_stats(45); RES["cprofile_hold"] = s.getvalue()
else:
    hold_battery(PASSES)
RES["hold_frames"] = holds; ns = [h for h in holds if h["solved"] > 0]
log("HOLD frames", len(holds), "solved", len(ns), "median solved ms", float(np.median([h["total_ms"] for h in ns])) if ns else None)
json.dump(RES, open(os.path.join(OUT, "profile_%s%s.json" % (KIND, "_cprof" if CPROF else "")), "w"))
log("DONE")
