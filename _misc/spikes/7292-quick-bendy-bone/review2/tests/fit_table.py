"""Prints the fit comparison of results/r2_fit_<tag>.json: for every shape and unit count, fit off against fit on, per add-on version."""
import json, sys, os
R = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
tags = sys.argv[1:] or ["builder", "patched"]
D = {t: json.load(open(os.path.join(R, "r2_fit_%s.json" % t))) for t in tags}
POSES = ["bend+60", "bend-60", "out45", "random"]
worse = {t: [] for t in tags}
print("| shape | units | fit off: curve mean/max; poses mean | " + " | ".join("%s on: ease; curve; poses mean" % t for t in tags) + " |")
print("|---|---|---|" + "---|" * len(tags))
base = D[tags[0]]
for i in range(0, len(base), 2):
    off = base[i]
    cells = []
    for t in tags:
        on = D[t][i + 1]
        assert on["shape"] == off["shape"] and on["units"] == off["units"] and on["fit"]
        cells.append("%s; %.0f/%.0f; %s" % (on["ease"] if any(e != (1.0, 1.0) and e != [1.0, 1.0] for e in on["ease"]) else "1.0", on["curve_mean_mm"], on["curve_max_mm"],
                                           "/".join("%.0f" % on["poses"][p][0] for p in POSES)))
        for p in POSES:
            a, b = off["poses"][p], on["poses"][p]
            if b[0] > a[0] * 1.1 + 1.0 or b[1] > a[1] * 1.1 + 2.0:
                worse[t].append("%s %s %s: mean %.1f>%.1f max %.1f>%.1f" % (off["shape"], off["units"], p, a[0], b[0], a[1], b[1]))
        if on["curve_mean_mm"] > off["curve_mean_mm"] + 0.5:
            worse[t].append("%s %s drawn curve: %.1f>%.1f" % (off["shape"], off["units"], off["curve_mean_mm"], on["curve_mean_mm"]))
        if on["pull_deg"] and off["pull_deg"] and on["pull_deg"] > off["pull_deg"] * 1.1 + 0.5:
            worse[t].append("%s %s pull section angle %.1f>%.1f" % (off["shape"], off["units"], off["pull_deg"], on["pull_deg"]))
    print("| %s | %s | %.0f/%.0f; %s | %s |" % (off["shape"], off["units"], off["curve_mean_mm"], off["curve_max_mm"], "/".join("%.0f" % off["poses"][p][0] for p in POSES), " | ".join(cells)))
print()
for t in tags:
    print("WORSE with fit on (%s): %d" % (t, len(worse[t])))
    for w in worse[t]:
        print("  ", w)
rest = {t: max(r["rest_mm"] for r in D[t]) for t in tags}
print("rest max mm:", rest)
