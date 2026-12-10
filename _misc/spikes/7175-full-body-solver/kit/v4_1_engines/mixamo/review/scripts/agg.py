"""Aggregate v3 and v4.1 rows: per start family (case name up to the first role field) and drag kind (role, size), the worst value of each metric.
usage: python agg.py <out dir> <tag v3> <tag v41> <group> [family depth]"""
import json, sys, os
import numpy as np
O, TA, TB, G = sys.argv[1:5]; DEP = int(sys.argv[5]) if len(sys.argv) > 5 and not sys.argv[5].startswith("--") else 2
a = json.load(open(os.path.join(O, TA, G + ".json")))["rows"]; b = json.load(open(os.path.join(O, TB, G + ".json")))["rows"]
na = np.load(os.path.join(O, TA, G + ".npz")); nb = np.load(os.path.join(O, TB, G + ".npz"))
M = [("miss", lambda r: r["miss_mm"]), ("pinned", lambda r: r["pinned_mm"]), ("fkloc", lambda r: r["at_frame"]["fk_loc_change_mm"]),
     ("bodydeg", lambda r: r["at_frame"]["body_turn_deg"]), ("hfreedeg", lambda r: r["at_frame"]["hfree_turn_deg"]),
     ("mesh@f", lambda r: r["at_frame"]["mesh_mm"]), ("keys+", lambda r: r["keys"]["keys_added"]), ("unwr", lambda r: r["frames"]["unwritten_chan_max_all"] if r.get("frames") else r["at_frame"]["unwritten_chan_max"]),
     ("othmesh", lambda r: r["frames"]["mesh_other_max"] if r.get("frames") else 0), ("legsoth", lambda r: r["frames"]["legs_other_max"] if r.get("frames") else 0),
     ("spin", lambda r: r["frames"]["spin_excess_deg"] if r.get("frames") else 0), ("stepaft", lambda r: r["frames"]["step_after_deg"] if r.get("frames") else 0),
     ("polesall", lambda r: r["frames"]["poles_max_all"] if r.get("frames") else max(r["at_frame"]["poles_mm"].values())),
     ("ikall", lambda r: r["frames"]["ik_max_all"] if r.get("frames") else max(r["at_frame"]["iktargets_mm"].values()))]
fam = {}
for i, (ra, rb) in enumerate(zip(a, b)):
    p = ra["case"].split("|")
    # family = start name (first DEP fields, trimmed), kind = role|size|n|mode|frame
    k = None
    for j in range(len(p)):
        if p[j] in ("hand", "hips", "chest", "foot", "handL"): k = j; break
    key = ("|".join(p[:min(DEP, k)]), "|".join(p[k:]))
    dm = float(np.linalg.norm(na["%d|mesh" % i] - nb["%d|mesh" % i], axis=1).max())
    e = fam.setdefault(key, dict(n=0, v3={}, v41={}, d=0.0))
    e["n"] += 1; e["d"] = max(e["d"], dm)
    for nm, f in M:
        try: e["v3"][nm] = max(e["v3"].get(nm, -1e9), f(ra)); e["v41"][nm] = max(e["v41"].get(nm, -1e9), f(rb))
        except Exception: pass
cols = [m[0] for m in M]
for x in sys.argv:
    if x.startswith("--cols="): cols = x[7:].split(",")
print("%-44s %-24s %3s | " % ("family", "drag", "n") + " | ".join("%15s" % c for c in cols) + " | v3-v41 mesh")
for (f, k), e in fam.items():
    print("%-44s %-24s %3d | " % (f[:44], k[:24], e["n"]) + " | ".join("%7.3g %7.3g" % (e["v3"].get(c, -1), e["v41"].get(c, -1)) for c in cols) + " | %.3f" % e["d"])
