"""Plain Python: table of the drag results per version, and joint-by-joint difference of the final rig poses between versions."""
import json, sys, numpy as np
OUT = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4/review/out/")
tag = sys.argv[1] if len(sys.argv) > 1 else "all"
vers = sys.argv[2].split(",") if len(sys.argv) > 2 else ["v3", "v4", "v4z", "v4L"]
D = {v: json.load(open(OUT + "drag_%s_%s.json" % (tag, v))) for v in vers}
rows = {v: {(r["start"], r["role"]): r for r in D[v]["rows"]} for v in vers}
keys = [(r["start"], r["role"]) for r in D[vers[0]]["rows"]]
print("%-18s %-6s %6s | %s" % ("start", "role", "clamp", " | ".join("%-27s" % ("%s miss/pin/turn/gap" % v) for v in vers)), "| final joints v4-v3 mm")
summary = []
for k in keys:
    cells = []
    for v in vers:
        r = rows[v][k]; cells.append("%7.2f %6.2f %5.2f %7.2f" % (r["miss_mm"], r["pinned_moved_mm"], r["pinned_turn_deg"], r["rig_vs_puppet_change_mm"]))
    a = np.array(D["v3"]["finals"]["%s|%s" % k]); b = np.array(D["v4"]["finals"]["%s|%s" % k]); dj = np.linalg.norm(a - b, axis=1) * 1e3
    print("%-18s %-6s %6.1f | %s | %.3f (%s)" % (k[0], k[1], rows[vers[0]][k]["clamp_deg"], " | ".join(cells), dj.max(), D["v3"]["names"][int(dj.argmax())]))
    summary.append(dict(start=k[0], role=k[1], clamp_deg=rows[vers[0]][k]["clamp_deg"], final_joints_v4_minus_v3_mm=float(dj.max()),
                        **{v: {x: rows[v][k][x] for x in ("miss_mm", "puppet_miss_mm", "pinned_moved_mm", "pinned_turn_deg", "rig_vs_puppet_change_mm", "lag_mm_max", "lag_mm_last")} for v in vers}))
json.dump(summary, open(OUT + "cmp_drag_%s.json" % tag, "w"), indent=1)
