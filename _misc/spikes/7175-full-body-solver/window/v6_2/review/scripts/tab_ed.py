"""REVIEW v6.2: table of ed62 results. python tab_ed.py <glob prefix under review/out>"""
import json, glob, sys, os
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_2/review/out/")
rows = []
for f in sorted(glob.glob(RV + sys.argv[1] + "*/ed.json")):
    d = json.load(open(f)); a = d["after_key"]; m = a["moved_after_key"]; p = d["pops"]
    tag = f.split("/")[-1].split("\\")[-2] if "\\" in f else f.split("/")[-2]
    rows.append("| %s | %s | %.1f | %.1f (%s) | %d | %.1f | %.1e | %.2f -> %.2f | %s | %.3f | %d | %.0f / %.0f / %.0f | %.0f / %.0f / %.0f | %.0f / %.1f |" % (
        tag, d["rule"], m["root"], m["body"], (m["body_top"][0][1].split(":")[-1] if m["body_top"] else "-"), m["body_n_over_1mm"], m["distal"], a["ctrl_value_diff"],
        a["contact_err_at_release"], a["contact_err_after"], ("break said" if "breaks" in a["line"] else "-"), d["repeat_mm"], d["animator_rows_changed"],
        p["whole"]["jerk_before"], p["whole"]["jerk_raw_after_edit"], p["whole"]["jerk_after"], p["quarter"]["jerk_before"], p["quarter"]["jerk_raw_after_edit"], p["quarter"]["jerk_after"],
        d["cost_ms"]["first_mean"], d["cost_ms"]["second_mean"]))
print("| run | rule | root moved | body moved (worst joint) | body joints > 1 mm | distal moved | keyed ctrl diff | contact err release -> after | line | repeat mm | rows changed | whole jerk before / raw / after | quarter jerk before / raw / after | ms first / second |")
print("|" + "---|" * 15)
print("\n".join(rows))
