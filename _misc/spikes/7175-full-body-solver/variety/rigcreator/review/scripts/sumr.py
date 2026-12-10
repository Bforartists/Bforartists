"""Per task summary of r_*.json task results (rvc/rvr harness): pops (in reach), worst in reach, pin slip, capture offset, miss, unfollowed, gap max, rounds mean, step ms.
python sumr.py <r.json> [<r2.json> ...]  (several files: one table each)"""
import sys, json
import numpy as np
for fn in sys.argv[1:]:
    d = json.load(open(fn)); print("==", fn.replace("\\", "/").split("/")[-1], d.get("opt"))
    print("task | pops (in reach) | worst in reach mm | slip mm | cap offset mm | miss mm (last drag) | unfollowed | gap max mm | rounds mean | step ms med/p95/max | shown-vs-exact max")
    tot = dict(p=0, i=0, u=0, n=0); caps = []
    by = {}
    for t in d["tasks"]:
        by.setdefault(t["task"][:3], []).append(t)
    for k, ts in by.items():
        ds = [x for t in ts for x in t["drags"]]
        p = sum(x["pops"] for x in ds); i = sum(x["pops_in_reach"] for x in ds); u = sum(x.get("unfollowed_moves", 0) for x in ds)
        tot["p"] += p; tot["i"] += i; tot["u"] += u; caps.append(max(x.get("cap_off_mm", -1) for x in ds))
        sm = [x["step_ms"] for x in ds]; sx = [x.get("shown_vs_exact") or {} for x in ds]
        if "-r" in sys.argv[0:0]: pass
        print("%s | %d (%d) | %.0f | %.1f | %.1f | %s | %d | %.1f | %.2f | %.0f/%.0f/%.0f | %s" % (k, p, i, max(x["pop_max_in_reach"] for x in ds), max(x["slip_max_mm"] for x in ds), max(x.get("cap_off_mm", -1) for x in ds),
              "/".join("%.0f" % t["drags"][-1]["miss_release_mm"] for t in ts), u, max((x.get("gap_mm") or {"max": -1})["max"] for x in ds), float(np.mean([(x.get("rounds") or {"mean": -1})["mean"] for x in ds])),
              float(np.median([s["median"] for s in sm])), max(s["p95"] for s in sm), max(s["max"] for s in sm), ("%.0f" % max(s.get("max", 0) for s in sx)) if any(sx) else "-"))
    print("TOTAL pops %d (in reach %d), unfollowed %d, worst capture offset %.1f mm" % (tot["p"], tot["i"], tot["u"], max(caps) if caps else 0))
