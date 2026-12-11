import json, sys, numpy as np, os
def load(d, rg):
    f = os.path.join("out", d, "r_%s_v53_%s.json" % (rg, rg)); return {r["name"]: r for r in json.load(open(f))["pulls"]} if os.path.exists(f) else {}
def metrics(r):
    g = r["groups"]; out = {}
    out["miss_max"] = max(r["miss_mm"]); out["miss_end"] = r["miss_mm"][-1]
    hs = g["P_HeadTop"]["step"]; fs = g["P_" + r["far"]]["step"]; out["head_step"] = max(hs); out["far_step"] = max(fs)
    s0 = np.array(r["s0_mm"]); pull = max(s0[-1], 1.0)
    out["pull"] = float(s0[-1]); hd = np.array(g["P_HeadTop"]["disp"]); out["head_per100"] = float(hd[-1] / pull * 100.0)
    st = {k: next((i for i, x in enumerate(v["disp"]) if x > 2.0), None) for k, v in g.items() if not k.startswith("P_")}
    out["start"] = st
    # steps where the largest group step exceeds 3x the median of the active steps (a jump)
    allstep = np.max([v["step"] for k, v in g.items() if not k.startswith("P_")], axis=0)
    out["maxstep_all"] = float(allstep.max())
    # monotonic: head displacement from press should not decrease by > 1 mm
    out["head_back"] = int(np.sum(np.diff(hd) < -1.0))
    out["pops"] = r["pops"]; out["slip"] = r["slip_max"]; out["rel"] = r["release_jump"]
    # steps where >= 3 groups start within the same step
    vals = [v for v in st.values() if v is not None]; out["same_step"] = max([vals.count(v) for v in set(vals)], default=0)
    return out
if __name__ == "__main__":
    labs = sys.argv[1:]
    for rg in ("plain", "rigify"):
        names = None
        for l in labs:
            R = load(l, rg)
            if not R: continue
            for n, r in R.items():
                m = metrics(r)
                print("%-6s %-10s %-16s pull %5.0f  headstep %5.1f farstep %5.1f  maxgrp %5.1f  head/100 %5.1f  missmax %5.1f end %5.1f  same %d  back %d pops %d slip %.2f" % (rg, l, n, m["pull"], m["head_step"], m["far_step"], m["maxstep_all"], m["head_per100"], m["miss_max"], m["miss_end"], m["same_step"], m["head_back"], m["pops"], m["slip"]))
