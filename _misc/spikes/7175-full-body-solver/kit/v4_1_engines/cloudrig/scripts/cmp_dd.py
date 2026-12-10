"""Own script: v3 against v4.1 per start and role from d_drags results. usage: cmp_dd.py <map>"""
import json, sys
m = sys.argv[1]
a = json.load(open("results/dd_v3_%s/d_drags_v3_%s.json" % (m, m)))["drag"]; b = json.load(open("results/dd_v4_1_%s/d_drags_v4_1_%s.json" % (m, m)))["drag"]
print("map", m, "| start, role | v3 miss / pinned moved | v4.1 miss / pinned moved")
for x, y in zip(a, b):
    assert x["start"] == y["start"] and x["role"] == y["role"]
    f = lambda r: "%8.2f / %7.2f" % (r["rig_miss_mm"], r["pinned_all_joints_moved_mm"])
    flag = "  <-- worse" if (y["rig_miss_mm"] > x["rig_miss_mm"] + 1 or y["pinned_all_joints_moved_mm"] > x["pinned_all_joints_moved_mm"] + 1) else ("  better" if (y["rig_miss_mm"] < x["rig_miss_mm"] - 1 or y["pinned_all_joints_moved_mm"] < x["pinned_all_joints_moved_mm"] - 1) else "")
    print("%-46s %-5s %s | %s%s" % (x["start"], x["role"], f(x), f(y), flag))
