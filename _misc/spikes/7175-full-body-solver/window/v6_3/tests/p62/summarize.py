"""V62: one table from every result_*.json under tests/out/p62_*  -> tests/out/p62_SUMMARY.txt"""
import json, glob, os, re
T = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/tests/out"); rows = []; fails = []; total = 0
for p in sorted(glob.glob(T + "/p62_*/result_*.json")):
    d = json.load(open(p)); n = len(d["results"]); total += n; f = d["failed"]
    base = next((r for r in d["results"] if r["test"] == "after the key (two ticks)"), None); pop = next((r for r in d["results"] if r["test"].startswith("pops around the edit")), None)
    line = "%-52s checks %3d failed %d" % (d["name"][:52], n, len(f))
    if base:
        try:
            b = eval(base["info"]); line += " | ctrl diff %.1e  tail %7.1f mm  all joints %7.1f mm  contact err %7.3f mm" % (b["ctrl_value_diff"], b["tail_springback_mm"], b["all_joints_vs_rotated_mm"], b["contact_err_mm"])
        except Exception: pass
    if pop:
        try:
            q = eval(pop["info"]); line += " | jerk whole %.0f/%.0f half %.0f/%.0f" % (q["whole"]["jerk_live"], max(q["whole"]["jerk_raw"], q["whole"]["jerk_before_edit"]), q["half"]["jerk_live"], max(q["half"]["jerk_raw"], q["half"]["jerk_before_edit"]))
        except Exception: pass
    rows.append(line); fails += [(d["name"], x) for x in f]
out = rows + ["", "total checks %d, failed %d" % (total, len(fails))] + ["FAIL %s: %s" % x for x in fails]
open(T + "/p62_SUMMARY.txt", "w").write("\n".join(out)); print("\n".join(out))
