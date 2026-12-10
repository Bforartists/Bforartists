"""REVIEW v6.0 item 8: what scrubbing costs and shows (no GPU: the data the overlay draws). -- <tentacle|steps> <out>
Per frame change: the window's frame handler + the 0.2 s timer (tool_sync -> check_pins -> apply_frame) and the overlay's E.read(); timed; the pins / contact text per frame; the same frame twice in a different order gives the same pins."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv, json, time, numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUT = A[0], A[1]
G = rv.init(KIND, OUT); C, R, S, E, V60, PW = G["C"], G["R"], G["S"], G["E"], G["V60"], G["PW"]
sc = rv.sc(); FR = list(range(sc.frame_start, sc.frame_end + 1)); RES = dict(scene=KIND)
t_read = []; t_tick = []; pins = {}
for order in (FR, list(reversed(FR))):
    for f in order:
        sc.frame_set(f); t = time.perf_counter(); PW.tool_sync(); t_tick.append(time.perf_counter() - t)
        t = time.perf_counter(); cl = E.read(); t_read.append(time.perf_counter() - t)
        pins.setdefault(f, []).append(tuple(sorted((jn, None if st["loc"] is None else tuple(np.round(st["loc"], 6))) for jn, st in C.pins.items())))
RES["tick_ms_median_max"] = (round(float(np.median(t_tick)) * 1e3, 2), round(max(t_tick) * 1e3, 2)); RES["read_ms_median_max"] = (round(float(np.median(t_read)) * 1e3, 2), round(max(t_read) * 1e3, 2))
RES["pins_same_both_orders"] = all(v[0] == v[1] for v in pins.values()); RES["frames_with_contact_pins"] = sum(1 for v in pins.values() if v[0])
# the marker (plant) against the joint on the first frame, the loose text
rv.enter(); RES["markers_mm"] = []
for c in E.holding():
    rv.at(c["a"]); RES["markers_mm"].append(round(rv.mm(R.to_world(E.plants[c.key()]["loc"]), rv.Pw()[rv.jidx(c["jn"])]), 3))
rv.dumpj("scrub_%s.json" % KIND, RES); rv.log("SCRUB", json.dumps(RES))
