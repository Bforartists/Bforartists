"""v5.9 g: cost. A 200-frame contact on the tentacle: time to a full refresh, slices of 30 ms, when the frames near the playhead are ready. Raw output out/<tag>/tg.json"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_2/tests/p59")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_2/scenes"))
import h59, json, time, numpy as np, bpy
from h59 import G, at, mm
OUT = sys.argv[sys.argv.index("--") + 1]; G.update(h59.init("tube", OUT)); C, R, S, E, V59 = G["C"], G["R"], G["S"], G["E"], G["V59"]
sc = h59.sc(); sc.frame_start = 1; sc.frame_end = 240; h59.autokey(True)
PLANT = np.array([1.5, 0.15, 1.1])
at(1); h59.key_all(1); at(15); h59.drag_to("t12.tip", PLANT); C.toggle("t12.tip", "PIN_LOC")
for f, rx, jn, d in ((60, 0.12, "t06", (0, 0.04, 0)), (110, 0.25, "t08", (0, 0, 0.08)), (160, 0.35, "t05", (0, 0, -0.06)), (215, 0.45, "t07", (0, 0.06, 0))):
    at(f); h59.move_ctrl("t01", (rx - (0.0 if f == 60 else {110: 0.12, 160: 0.25, 215: 0.35}[f]), 0, 0)); h59.key_bone("t01", f); h59.drag(jn, d)
at(215); C.toggle("t12.tip", "PIN_LOC")
at(100); f0 = 100
E.slices = []; sc_ = E.scan(); sc_["clean"] = False; job = E.begin(sc_); t0 = time.perf_counter(); log = []; ready = {}
while True:
    t1 = time.perf_counter(); more = E.step(30.0); t2 = time.perf_counter(); done = list(job["D"][:job["done"]]) if job is not None else []
    log.append(((t2 - t1) * 1e3, job["done"])); el = (t2 - t0) * 1e3
    for w in (2, 5, 10, 20, 40):
        if w not in ready and all((f0 + k) in done or (f0 + k) not in job["D"] for k in range(-w, w + 1)): ready[w] = round(el, 0)
    if not more: break
tot = (time.perf_counter() - t0) * 1e3
tipd = max(mm(R.to_world(R.joint_world()[0][h59.jidx("t12.tip")]), R.to_world(E.plants[E.list()[0].key()]["loc"])) for f in range(15, 216, 5) if (at(f) or True))
RES = dict(frames=len(job["D"]), total_ms=round(tot, 0), per_frame_ms=round(tot / len(job["D"]), 1), slices=len(log), slice_ms_max=round(max(l[0] for l in log), 1), slice_ms_median=round(float(np.median([l[0] for l in log])), 1), frames_per_slice_median=float(np.median(np.diff([0] + [l[1] for l in log]))),
           playhead_100_ready_after_ms=ready, hold_max_mm=round(tipd, 3), generated=h59.counts()["generated"], half_keys=E.last_report.get("half_keys"))
print("TG", json.dumps(RES)); h59.dump("tg.json", RES)
