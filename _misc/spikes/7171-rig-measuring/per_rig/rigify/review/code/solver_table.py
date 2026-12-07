"""Table of the solver runs (review/solver/results/sol_*.json) -> review/results/solver_table.txt"""
import json, glob, os
R = "D:/bfa_spikes_work/7171-measure/per_rig/rigify/review/"
lines = ["description (anchor) | drag | joint worst mm (max) | worst joint | drag vs target mm (mean) | feet vs pin mm (max) | mesh rigid95 max mm (max) | mesh vs solver max mm (max) | error"]
for f in sorted(glob.glob(R + "solver/results/sol_*.json")):
    d = json.load(open(f)); n = os.path.basename(f)[4:-5]
    if d.get("error"): lines.append("%s | ERROR %s" % (n, d["error"][:200])); continue
    for r in d["runs"]:
        jm = r.get("joint_mm", {}); mm = r.get("mesh_mm") or {}
        g = lambda x, k="max": (x or {}).get(k)
        lines.append("%-22s | %s | %8.2f | %-10s | %7.2f | %6.2f | %s | %s |" % (n, r["drag"], g(jm.get("worst_joint")), r.get("worst_joint_name"), g(jm.get("drag_vs_target"), "mean"), g(jm.get("feet_vs_pin")),
                     g(mm.get("rigid95_max")), g(mm.get("vs_solver_max"))))
    desc = d.get("description")
    if desc: lines.append("    ctrl spine: %s  translate %s anchor %s" % ({j: desc["ctrl"].get(j) for j in ("hips", "spine1", "spine2", "spine3")}, desc.get("translate"), desc.get("anchor")))
txt = "\n".join(lines); print(txt); open(R + "results/solver_table.txt", "w").write(txt + "\n")
