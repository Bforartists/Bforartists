"""REVIEW v6: wall-clock window battery (dh.py clock=real, run alone): pops, step time over all step() calls, harm"""
import json, glob, sys
import numpy as np
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v6_1/results")
print("| rig | kit | in-reach pops (all) | worst in-reach mm | step ms median / p95 (per-drag p95, median over drags) | step ms max | touch / cancel / keyed mm, keys | repeat mm |")
print("|---|---|---|---|---|---|---|---|")
for rg in ["plain", "rigify", "mixamo", "cloudrig", "arp", "rigcreator"]:
    for k in ["final"]:
        f = glob.glob("%s/real_%s/r_%s_*.json" % (RV, k, rg))
        if not f: continue
        r = json.load(open(f[0])); D = [d for t in r.get("tasks", []) for d in t["drags"]]
        if not D: continue
        P = [p for d in D for p in d["pops_all"]]; I = [p for p in P if p["where"] == "in reach"]
        z = np.load(glob.glob("%s/real_%s/raw_%s_*.npz" % (RV, k, rg))[0]); ms = np.concatenate([z[x] for x in z.files if x.endswith("##ms")]); kd = np.concatenate([z[x] for x in z.files if x.endswith("##kind")]); sm = ms[kd == 1]
        h = r.get("harm", {})
        touch = max([x["mesh_after_mm"] for x in h.get("touch", [])], default=float("nan")); canc = max([x["cancel_mesh_mm"] for x in h.get("cancel", [])], default=float("nan"))
        keyed = max([max(x["keyed_frames_mm"].values()) for x in h.get("keyed", [])], default=float("nan")); keys = sum(x["keys_added"] for x in h.get("touch", []))
        rep = max([max(x["repeat2_vs_1_mm"], x["repeat3_vs_1_mm"]) for x in h.get("repeat", [])], default=float("nan"))
        print("| %s | %s | %d (%d) | %.0f | %.1f / %.1f (%.1f) | %.0f | %.2f / %.2f / %.2f, %d | %.2f |" % (rg, k, len(I), len(P), max([p["mm"] for p in I], default=0), np.median(sm), np.percentile(sm, 95), np.median([d["step_ms"]["p95"] for d in D]), sm.max(), touch, canc, keyed, keys, rep))
