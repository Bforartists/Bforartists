"""Reviewer: compare plain-biped runs of rvw_map.py (tasks + carry). usage: python cmpb.py label=r_json ..."""
import sys, json
import numpy as np
runs = [(a.split("=", 1)[0], json.load(open(a.split("=", 1)[1]))) for a in sys.argv[1:]]
names = []
for _, d in runs:
    for t in d.get("tasks", []):
        if t["task"] not in names: names.append(t["task"])
print("| task | " + " | ".join(l for l, _ in runs) + " |"); print("|---|" + "---|" * len(runs))
tot = {l: [0, 0, 0.0, [], 0.0] for l, _ in runs}
for nm in names:
    cells = []
    for l, d in runs:
        G = [g for t in d.get("tasks", []) if t["task"] == nm for g in t["drags"]]
        A = [g for t in d.get("tasks", []) if t["task"] == nm and t["route"] == "A" for g in t["drags"]]
        if not G: cells.append("-"); continue
        p = sum(g["pops"] for g in G); i = sum(g["pops_in_reach"] for g in G); w = max(g["pop_max_mm"] for g in G); s = max(g["slip_max_mm"] for g in G); st = float(np.median([g["step_ms"]["median"] for g in G]))
        fm = max(g["free_moved_mm"] for g in G)
        T = tot[l]; T[0] += p; T[1] += i; T[2] = max(T[2], s); T[3] += [g["step_ms"]["median"] for g in G]; T[4] = max(T[4], w)
        cells.append("pops %d (%d in reach), worst %.0f; slip %.2f; miss A %s; free moved %.0f; step %.1f" % (p, i, w, s, "/".join("%.0f" % g["miss_release_mm"] for g in A), fm, st))
    print("| %s | %s |" % (nm[:40], " | ".join(cells)))
print("| **all** | " + " | ".join("pops %d (%d in reach), worst %.0f mm, slip max %.2f, step median %.1f ms" % (T[0], T[1], T[4], T[2], float(np.median(T[3]))) for T in tot.values()) + " |")
print()
for l, d in runs:
    for r in d.get("carry", []):
        print("%-10s %-46s miss %6.1f slip %5.2f pops %d legs-vs-hips %s feet moved %s" % (l, r["case"], r["miss"], r["slip_max"], r["pops"], r.get("leg_vs_hips_deg"), r.get("foot_moved_mm")))
