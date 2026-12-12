# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""RVS1 timing table from the review's own runs (out/runs/B_tm_<kind>_m<mode>_r<rep>/session_*.json): per run the median of every drag step (Drag.move) and of every first-visit hold frame;
then min / median / max over the 3 repeats; speed-up = median of the run medians, mode 0 / mode 1. Also the patched build + shim (p1) next to it.
usage: python agg_timing_rvs.py <runs dir> <out.json> <out.md>"""
import sys, os, json, glob, re
import numpy as np
D, OJ, OM = sys.argv[1:4]; rows = {}
for f in glob.glob(os.path.join(D, "B_tm_*", "session_*.json")):
    m = re.match(r"B_tm_(\w+?)_(m0|m1|p1)_r(\d+)$", os.path.basename(os.path.dirname(f)))
    if not m: continue
    d = json.load(open(f)); rows.setdefault(m.group(1), {}).setdefault(m.group(2), {})[int(m.group(3))] = d
BUILDER = {("plain", "drag"): (7.6, 2.3), ("plain", "hold"): (19.2, 15.2), ("rigify", "drag"): (15.3, 9.6), ("rigify", "hold"): (37.2, 31.4), ("steps", "drag"): (7.6, 2.3), ("steps", "hold"): (21.9, 16.0), ("tentacle", "drag"): (4.1, 1.3), ("tentacle", "hold"): (14.5, 8.7)}
out = {}; md = ["| rig | gesture | mode 0 median ms (min / mid / max of 3) | mode 1 median ms (min / mid / max) | speed-up | p95 ms 0 / 1 | builder 0 -> 1 | patched build + shim, mode 1 (1 run) | failed gestures |", "|---|---|---|---|---|---|---|---|---|"]
for kind in ("plain", "rigify", "tentacle", "steps"):
    if kind not in rows: continue
    for g, key in (("drag", "drag_steps_ms"), ("hold", "hold_frames_ms")):
        med = {m: [float(np.median(rows[kind][m][r][key])) for r in sorted(rows[kind].get(m, {})) if rows[kind][m][r][key]] for m in ("m0", "m1", "p1")}
        p95 = {m: [float(np.percentile(rows[kind][m][r][key], 95)) for r in sorted(rows[kind].get(m, {})) if rows[kind][m][r][key]] for m in ("m0", "m1", "p1")}
        fails = sum(rows[kind][m][r].get("failed", 0) for m in rows[kind] for r in rows[kind][m])
        if not med["m0"] or not med["m1"]: continue
        s = dict(m0=med["m0"], m1=med["m1"], p1=med["p1"], p95_0=p95["m0"], p95_1=p95["m1"], speedup=float(np.median(med["m0"]) / np.median(med["m1"])), n=[len(rows[kind]["m0"][r][key]) for r in sorted(rows[kind]["m0"])], failed=fails)
        out["%s %s" % (kind, g)] = s
        f3 = lambda a: "%.2f / %.2f / %.2f" % (min(a), float(np.median(a)), max(a))
        b = BUILDER[(kind, g)]
        md.append("| %s | %s | %s | %s | %.2fx | %.1f / %.1f | %.1f -> %.1f (%.2fx) | %s | %d |" % (kind, "drag step" if g == "drag" else "first-visit hold frame", f3(med["m0"]), f3(med["m1"]), s["speedup"], float(np.median(p95["m0"])), float(np.median(p95["m1"])), b[0], b[1], b[0] / b[1],
                                                                    ("%.2f" % med["p1"][0]) if med["p1"] else "-", fails))
json.dump(out, open(OJ, "w"), indent=1); open(OM, "w").write("\n".join(md) + "\n"); print("\n".join(md))
