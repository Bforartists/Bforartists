"""Own script: v3 puppet against v4.1 puppet on the same 4.1 starts (pinned test rows), by start name. usage: cmp_pinned.py <map> [min_diff_mm]"""
import json, sys
m = sys.argv[1]; thr = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
a = {(x["start"], x["role"]): x for x in json.load(open("results/rt_v3_%s_pinned/pinned_rig_pinned.json" % m))["rows"]}
b = {(x["start"], x["role"]): x for x in json.load(open("kit_v4_1_%s/results/pinned_rig_pinned.json" % m))["rows"]}
worse = []; better = 0; same = 0
for k in a:
    if k not in b: continue
    x, y = a[k], b[k]
    for key, lab in (("dragged_joint_miss_mm", "miss"), ("pinned_joints_moved_mm_max", "pinned")):
        d = y[key] - x[key]
        if d > thr: worse.append((d, k, lab, x[key], y[key], y["limit_clamp_deg"]))
        elif d < -thr: better += 1
        else: same += 1
worse.sort(reverse=True)
print("map", m, "rows compared", len(a), "| values worse by >%.1f mm: %d, better: %d, same: %d" % (thr, len(worse), better, same))
for w in worse[:25]: print("  worse %.1f  %-50s %-6s v3 %.2f -> v4.1 %.2f (puppet-limit clamp %.1f deg)" % (w[0], w[1][0] + " | " + w[1][1], w[2], w[3], w[4], w[5]))
