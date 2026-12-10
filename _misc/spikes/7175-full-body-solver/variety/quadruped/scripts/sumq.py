"""Table of the task results of one variant. usage: python sumq.py <r json> [csv|md]"""
import sys, json
d = json.load(open(sys.argv[1]))
print("variant", d["kind"], "map", d["map"].split("/")[-1], "ver", d["ver"], "seconds", d.get("seconds"), "errors", d.get("errors"))
rows = d.get("tasks", [])
print("%-4s %s %-2s | %5s %5s %5s %4s %5s | %6s %6s %6s %6s | %5s %5s %5s | %6s %5s %6s | %5s %5s %5s %s" % ("task", "r", "d", "pops", "inR", "out", "lag", "worst", "slip", "miss", "unt_mm", "untouched", "step50", "p95", "max", "lag_med", "lag>100", "behind", "gap", "gapfr", "rounds", "bend-flips/unfollowed"))
for t in rows:
    for g in t["drags"]:
        flips = {k: v["opposite_frames"] for k, v in g["bend"].items() if v["opposite_frames"]}
        print("%-4s %s %-2d | %5d %5d %5d %4d %5.0f | %6.2f %6.2f %6.0f %-9s | %5.1f %5.1f %5.1f | %6.0f %5d %6.1f | %5.2f %5.2f %5.2f %s %s" % (
            t["task"].split()[0], t["route"], g["drag"], g["pops"], g["pops_in_reach"], g["pops_out"], g["pops_lag"], g["pop_max_mm"], g["slip_max_mm"], g["miss_release_mm"], g["free_moved_mm"], (g["free_worst"] or "")[:9],
            g["step_ms"]["median"], g["step_ms"]["p95"], g["step_ms"]["max"], g["lag_ms"]["median"], g["lag_over100"], g["behind_live_mm"]["median"], g["gap_mm"]["max"] if g["gap_mm"]["n"] else 0, g["gap_frames_mm"]["max"], g["rounds"]["mean"],
            flips or "", g["unfollowed"] or ""))
