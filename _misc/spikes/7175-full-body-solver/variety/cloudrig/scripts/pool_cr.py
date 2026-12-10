"""VAR pooled numbers over all drags of a task run: step time percentiles (per step() call, from the raw frames), write rounds (weighted), pops, unfollowed.
usage: python pool_cr.py <tag> [<tag> ...]  (files in results/tasks)"""
import sys, json, glob, numpy as np
for tag in sys.argv[1:]:
    kind = "rigify" if "rigify" in tag else "cloudrig"
    raw = np.load("results/tasks/raw_%s_v53_%s.npz" % (kind, tag)); d = json.load(open("results/tasks/r_%s_v53_%s.json" % (kind, tag)))
    ms = []; msall = []
    for k in raw.files:
        if k.endswith("##ms"):
            kd = raw[k.replace("##ms", "##kind")]; m = raw[k]; ms += list(m[kd == 1]); msall += list(m)
    ms = np.array(ms); msall = np.array(msall)
    tot = 0; w = 0; mx = 0; hist = {}
    for t in d["tasks"]:
        for dr in t["drags"]:
            n = dr["rounds"]["n"]; tot += dr["rounds"]["mean"] * n; w += n; mx = max(mx, dr["rounds"]["max"])
    pops = sum(dr["pops"] for t in d["tasks"] for dr in t["drags"]); pin = sum(dr["pops_in_reach"] for t in d["tasks"] for dr in t["drags"])
    unf = sum(dr["unf_during"]["n"] for t in d["tasks"] for dr in t["drags"]); calls = w
    print("%-16s step() calls %d: median %.1f / p95 %.1f / p99 %.1f / max %.1f ms; all calls (step+settle+polish) p95 %.1f max %.1f | write rounds mean %.2f max %d | pops %d (in reach %d) | unfollowed moves %d of %d (%.0f %%)" % (
        tag, len(ms), np.median(ms), np.percentile(ms, 95), np.percentile(ms, 99), ms.max(), np.percentile(msall, 95), msall.max(), tot / w, mx, pops, pin, unf, calls, 100.0 * unf / calls))
