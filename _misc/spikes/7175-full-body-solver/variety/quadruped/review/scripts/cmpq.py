"""Reviewer: compare task results of several runs, per task. usage: python cmpq.py label=r_json [label=r_json ...]  -> markdown on stdout"""
import sys, json
import numpy as np
runs = [(a.split("=", 1)[0], json.load(open(a.split("=", 1)[1]))) for a in sys.argv[1:]]
names = []
for _, d in runs:
    for t in d.get("tasks", []):
        if t["task"] not in names: names.append(t["task"])
print("| task | " + " | ".join(l for l, _ in runs) + " |"); print("|---|" + "---|" * len(runs))
tot = {l: dict(pops=0, inr=0, flips=0, wrong=0, steps=[], slip=0.0, unf=0, drags=0) for l, _ in runs}
for nm in names:
    cells = []
    for l, d in runs:
        ts = [t for t in d.get("tasks", []) if t["task"] == nm]
        if not ts: cells.append("-"); continue
        G = [g for t in ts for g in t["drags"]]
        pops = sum(g["pops"] for g in G); inr = sum(g["pops_in_reach"] for g in G); wmm = max(g["pop_max_mm"] for g in G); slip = max(g["slip_max_mm"] for g in G)
        A = ts[0]["drags"]; miss = "/".join("%.0f" % g["miss_release_mm"] for g in A)
        st = float(np.median([g["step_ms"]["median"] for g in G]))
        flips = sum(b["opposite_frames"] or 0 for g in G for b in g["bend"].values())
        wrong = sum((a.get("wrong_side_frames") or 0) for g in G for k_, a in g.get("anat", {}).items() if k_.startswith(("fel", "fwr", "hknee", "hhock")))
        unf = sum(1 for g in G if g["unfollowed"])
        T = tot[l]; T["pops"] += pops; T["inr"] += inr; T["flips"] += flips; T["wrong"] += wrong; T["steps"] += [g["step_ms"]["median"] for g in G]; T["slip"] = max(T["slip"], slip); T["unf"] += unf; T["drags"] += len(G)
        cells.append("pops %d (%d in reach), worst %.0f mm; slip %.2f; miss A %s; step %.1f ms; flips %d%s%s" % (pops, inr, wmm, slip, miss, st, flips, ("; wrong-side %d" % wrong) if "anat" in G[0] else "", ("; unfollowed %d" % unf) if unf else ""))
    print("| %s | %s |" % (nm, " | ".join(cells)))
print("| **all** | " + " | ".join("drags %d, pops %d (%d in reach), slip max %.2f, step median %.1f ms, flips %d, wrong-side %d, unfollowed drags %d" % (
    T["drags"], T["pops"], T["inr"], T["slip"], float(np.median(T["steps"])) if T["steps"] else 0, T["flips"], T["wrong"], T["unf"]) for T in tot.values()) + " |")
