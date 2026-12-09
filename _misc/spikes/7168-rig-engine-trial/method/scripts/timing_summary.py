"""Summarise out/timing__<id>__<threads>__r<k>.json: per measure, median over runs of the per-run block median,
run-to-run spread (max-min)/median, and the within-run block spread. Plain Python (no Blender)."""
import json, glob, statistics, os, sys
from collections import defaultdict

here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out")
KEYS = ["empty_scene_frame_set", "rig_no_action", "config_keyed", "all_bones_keyed", "all_bones_keyed_meshes",
        "all_bones_keyed_novis", "drag_config", "drag_leaf", "drag_root", "full_tag",
        "ref20_frame", "ref20_full_tag", "ref200_frame", "ref200_full_tag"]
data = defaultdict(lambda: defaultdict(list))
inrun = defaultdict(lambda: defaultdict(list))
first = defaultdict(list)
for f in sorted(glob.glob(os.path.join(here, "timing__*.json"))):
    d = json.load(open(f))
    base = os.path.basename(f)[8:-5]
    fid, thr, rnd = base.rsplit("__", 2)
    for k in KEYS:
        if k in d:
            data[(fid, thr)][k].append(d[k]["median_ms"])
            inrun[(fid, thr)][k].append((d[k]["max_ms"] - d[k]["min_ms"]) / d[k]["median_ms"] * 100)
    first[(fid, thr)].append(d["first_5_frame_set_after_keying_ms"][0])
out = {}
for key in sorted(data):
    row = {}
    for k, vals in data[key].items():
        med = statistics.median(vals)
        row[k] = {"median_ms": round(med, 4), "runs": len(vals), "run_spread_pct": round((max(vals) - min(vals)) / med * 100, 1),
                  "within_run_block_spread_pct_median": round(statistics.median(inrun[key][k]), 1)}
    row["first_frame_after_keying_ms_median"] = round(statistics.median(first[key]), 3)
    # ratios per run, then spread of the ratio
    for num, den in (("all_bones_keyed", "ref200_frame"), ("full_tag", "ref200_full_tag"), ("config_keyed", "ref20_frame")):
        r = [a / b for a, b in zip(data[key][num], data[key][den])]
        row["ratio_%s_to_%s" % (num, den)] = {"median": round(statistics.median(r), 3),
                                              "run_spread_pct": round((max(r) - min(r)) / statistics.median(r) * 100, 1)}
    out["%s|%s" % key] = row
json.dump(out, open(os.path.join(here, "timing_summary.json"), "w"), indent=1)
for k, row in out.items():
    print("==", k)
    for m, v in row.items():
        print("   ", m.ljust(40), v)
