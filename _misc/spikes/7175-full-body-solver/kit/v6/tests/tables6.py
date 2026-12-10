"""markdown tables for FIX_REPORT_V6.md from results/: python tables6.py soft|trunk|chain|dog"""
import json, sys, glob, os
R = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v6/results/")
what = sys.argv[1]
def J(p):
    try: return json.load(open(R + p))
    except Exception: return None
if what == "soft":
    print("| rig | start made by hand | press read gap mm: v5.3 -> v6 | touch (mesh mm): v5.3 -> v6 | 10 mm drag moves mm: v5.3 -> v6 | 150 mm hand drag, miss mm: v5.3 -> v6 | + feet pinned: slip mm v5.3 -> v6 |")
    print("|---|---|---|---|---|---|---|")
    for rig in ["rigify", "cloudrig", "mixamo", "plain", "dog"]:
        a = J("soft/%s_v53.json" % rig); b = J("soft/%s_v6.json" % rig)
        if not a or not b: continue
        for st in b["rows"]:
            x = a["rows"].get(st); y = b["rows"][st]
            if not x: continue
            f = lambda r, k, kk: r[k].get(kk, float("nan")) if isinstance(r.get(k), dict) else float("nan")
            print("| %s | %s | %.1f -> %.2f | %.2f -> %.2f | %.2f -> %.2f | %.1f -> %.1f | %.2f -> %.2f |" % (rig, st, x["read_gap_mm"], y["read_gap_mm"], f(x, "touch", "mesh_total_mm"), f(y, "touch", "mesh_total_mm"), f(x, "drag10", "moved_mm"), f(y, "drag10", "moved_mm"), f(x, "drag150", "miss_mm"), f(y, "drag150", "miss_mm"), f(x, "drag150_feet", "pin_slip_mm"), f(y, "drag150_feet", "pin_slip_mm")))
