# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""(d) aggregate the timing sessions: per rig and per mode: drag step (Drag.move) and first-visit contact-hold frame (frame_set with the Live cache cleared): median and 95th percentile per repeat, spread over the three
repeats, and the ratio 0 / 1. usage: agg_timing.py <out dir c_sessions> <out.json> <out.md>"""
import sys, os, json, glob, re
import numpy as np
D = sys.argv[1]; rows = {}
for f in sorted(glob.glob(D + "/tm_*/session_*.json")):
    d = json.load(open(f)); m = re.match(r"tm_(\w+?)_m(\w+?)_r(\d+)$", os.path.basename(os.path.dirname(f)))
    if not m: continue
    kind, mode, rep = m.group(1), m.group(2), int(m.group(3))
    rows.setdefault(kind, {}).setdefault(mode, {})[rep] = d
out = {}; md = []
def stat(a): a = np.asarray(a, float); return dict(n=int(a.size), median=float(np.median(a)), p95=float(np.percentile(a, 95)), mean=float(a.mean())) if a.size else None
for kind in rows:
    out[kind] = {}
    for gest, key in (("drag_step", "drag_steps_ms"), ("hold_frame", "hold_frames_ms")):
        per = {}
        for mode in sorted(rows[kind]):
            per[mode] = {rep: stat(d[key]) for rep, d in sorted(rows[kind][mode].items())}
        out[kind][gest] = per
        if "0" in per and "1" in per:
            med0 = [v["median"] for v in per["0"].values()]; med1 = [v["median"] for v in per["1"].values()]; p0 = [v["p95"] for v in per["0"].values()]; p1 = [v["p95"] for v in per["1"].values()]
            out[kind][gest]["summary"] = dict(median_0=[min(med0), float(np.median(med0)), max(med0)], median_1=[min(med1), float(np.median(med1)), max(med1)], p95_0=[min(p0), float(np.median(p0)), max(p0)], p95_1=[min(p1), float(np.median(p1)), max(p1)],
                                              speedup_median=float(np.median(med0) / np.median(med1)), speedup_range=[min(med0) / max(med1), max(med0) / min(med1)], n_0=[v["n"] for v in per["0"].values()], n_1=[v["n"] for v in per["1"].values()])
json.dump(out, open(sys.argv[2], "w"), indent=1)
md.append("| rig | gesture | median ms mode 0 (min / mid / max of 3 repeats) | median ms mode 1 | p95 ms mode 0 | p95 ms mode 1 | speed-up (median) | range over repeats | samples per repeat 0 / 1 |"); md.append("|---|---|---|---|---|---|---|---|---|")
for kind in out:
    for gest in ("drag_step", "hold_frame"):
        s = out[kind][gest].get("summary")
        if not s: continue
        f = lambda t: "%.2f / %.2f / %.2f" % tuple(t)
        md.append("| %s | %s | %s | %s | %s | %s | %.2fx | %.2f - %.2fx | %s / %s |" % (kind, gest.replace("_", " "), f(s["median_0"]), f(s["median_1"]), f(s["p95_0"]), f(s["p95_1"]), s["speedup_median"], s["speedup_range"][0], s["speedup_range"][1], s["n_0"], s["n_1"]))
open(sys.argv[3], "w").write("\n".join(md) + "\n"); print("\n".join(md))
