"""REVIEW v6.0 item 4: the patched write-down (cache of unchanged frames, nearest first, budget + timer slices) against the delivered one.
-- <plain|steps|tentacle> <out> <scenario row|steps|tent> budget=<s> fast=<0|1>
Per action: seconds until control returns, hold on the frames within +-3 of the acted frame at that moment, then the timer slices run to the end (emulated: called in a loop),
seconds per slice, final holds. At the end: a full rebuild from scratch (cache off, stored hashes cleared) and the difference to it (visible pose per frame, layer values)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv, json, time, numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUT, SCN = A[0], A[1], A[2]; OPT = dict(a.split("=", 1) for a in A[3:] if "=" in a)
G = rv.init(KIND, OUT); C, R, S, E, V60, LAY = G["C"], G["R"], G["S"], G["E"], G["V60"], G["LAY"]
PATCHED = hasattr(LAY, "FAST")
if PATCHED: LAY.FAST[0] = OPT.get("fast", "1") == "1"; LAY.BUDGET_S[0] = float(OPT.get("budget", "0"))
rv.autokey(True); sc = rv.sc(); H = R.height_world; fwd = np.array(R.fwd, float); up = np.array(R.up, float); lat = np.cross(up, fwd)
nm = lambda s: next(n for n in S.names if n.endswith(s))
RES = dict(scenario=SCN, patched=PATCHED, opt=OPT, actions=[])


def holds_near(f, w=3):
    out = 0.0
    for c in E.holding():
        if c["kind"] != "loc": continue
        fr = [x for x in rv.held_frames(c) if abs(x - f) <= w]
        if fr: out = max(out, rv.joint_hold(c, fr)[0])
    return round(out, 2)


def holds_all():
    return round(max([rv.joint_hold(c, rv.held_frames(c))[0] for c in E.holding() if c["kind"] == "loc"] or [0]), 2)


def run(label, frame, fn):
    rv.at(frame); t = time.perf_counter(); fn(); ret = time.perf_counter() - t
    rep = (C.contact_report or {}); L = (rep.get("methods") or {}).get("LAYER", {})
    row = dict(label=label, frame=frame, return_s=round(ret, 2), near_hold_mm=holds_near(frame), cache=L.get("cache"), pending=L.get("pending"))
    sl = []
    if PATCHED:
        while getattr(E, "_rv_pending", False):
            t = time.perf_counter(); r = V60._rv_continue(); sl.append(round(time.perf_counter() - t, 3))
            if r is None or len(sl) > 400: break
    row.update(slices=len(sl), slice_max_s=max(sl or [0]), slices_total_s=round(sum(sl), 2), final_hold_mm=holds_all()); RES["actions"].append(row); rv.log("ACT", json.dumps(row))


if SCN == "row":
    sc.frame_start = 1; sc.frame_end = 40
    for f in (1, 40): rv.at(f); rv.key_all(f)
    run("pose hips", 1, lambda: rv.drag(nm("Hips"), -up * 0.05 * H)); run("P foot on", 3, lambda: rv.toggle(nm("LeftFoot")))
    run("pose hips", 6, lambda: rv.drag(nm("Hips"), fwd * 0.04 * H)); run("pose hips", 7, lambda: rv.drag(nm("Hips"), fwd * 0.01 * H))
    run("pose chest", 12, lambda: rv.drag(nm("Spine2"), lat * 0.03 * H)); run("P foot off", 9, lambda: rv.toggle(nm("LeftFoot")))
    run("pose foot", 10, lambda: rv.drag(nm("LeftFoot"), (fwd + up) * 0.05 * H))
elif SCN == "steps":
    run("pose spine", 8, lambda: rv.drag(nm("Spine1"), fwd * 0.03 * H)); run("pose spine again", 8, lambda: rv.drag(nm("Spine1"), fwd * 0.01 * H))
    run("pose chest", 14, lambda: rv.drag(nm("Spine2"), lat * 0.02 * H)); run("pose head", 20, lambda: rv.drag(nm("Head"), fwd * 0.02 * H))
    run("pose hips", 16, lambda: rv.drag(nm("Hips"), up * 0.02 * H))
else:
    run("pose t08", 28, lambda: rv.drag("t08", (0, 0, 0.03))); run("pose t08 again", 28, lambda: rv.drag("t08", (0, 0, 0.01))); run("pose t05", 20, lambda: rv.drag("t05", (0, 0.02, 0)))
    run("pose t10", 35, lambda: rv.drag("t10", (0, 0, -0.02)))
FR = sorted(set(range(sc.frame_start, sc.frame_end + 1)) | {f + q for f in range(sc.frame_start, sc.frame_end) for q in (0.25, 0.5, 0.75)})
V1 = rv.series(FR); l1 = rv.ldump()
if PATCHED: LAY.FAST[0] = False; LAY.BUDGET_S[0] = 0.0; E.__dict__.pop("_rv_cache", None)
st = E.load(); st.setdefault("layer", {})["fh"] = {}; E.save(st); t = time.perf_counter(); V60.rebuild_all(C); RES["full_rebuild_s"] = round(time.perf_counter() - t, 2)
V2 = rv.series(FR); RES["vs_full_rebuild_visible_max_mm"] = round(max(float(np.linalg.norm(V1[f] - V2[f], axis=1).max()) for f in FR) * 1e3, 4); RES["vs_full_rebuild_layer_values"] = rv.ldiff(l1, rv.ldump(), tol=1e-6)
RES["holds_after_full"] = holds_all()
rv.dumpj("speed_%s_%s.json" % (SCN, OPT.get("tag", "x")), RES); rv.log("SPEED", json.dumps(RES, default=str))
