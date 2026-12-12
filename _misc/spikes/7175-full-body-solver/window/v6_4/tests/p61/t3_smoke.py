import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = os.environ.get("P61_KIND", "tentacle")
G = rv.init(KIND, OUT); C, R, S, E = G["C"], G["R"], G["S"], G["E"]
import puppet_v61_live as LIVE
rv.log("STATE0", LIVE.S["state"], [(c["jn"], c["kind"], c["a"], c["b"], c["e"]) for c in E.holding()])
cons = E.holding()
def hold_err(c, frames):
    j = rv.jidx(c["jn"]); rv.at(c["a"]); plant = rv.Pw()[j].copy(); w = 0.0
    for f in frames:
        rv.at(f); w = max(w, rv.mm(rv.Pw()[j], plant))
    return round(w, 3)
for c in cons:
    fr = list(range(c["a"], c["e"] + 1))
    LIVE.S["on"] = False; raw = hold_err(c, fr); LIVE.S["on"] = True; rv.at(c["a"]); LIVE.S["dirty"] = True
    t0 = time.perf_counter(); live = hold_err(c, fr); dt = (time.perf_counter() - t0) / (len(fr) + 1) * 1e3
    rv.log("HOLD", c["jn"], c["a"], c["e"], "raw", raw, "live", live, "ms/frame", round(dt, 1), "calls", LIVE.S["calls"], "solved", LIVE.S["solved"], "err", LIVE.S["last_error"])
