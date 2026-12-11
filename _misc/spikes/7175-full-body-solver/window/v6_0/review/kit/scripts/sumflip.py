import json, sys, collections
O = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/review/kit/out/flip/")
lb = sys.argv[1]; rigs = sys.argv[2].split(","); TH = 100.0
rows = []
for rg in rigs:
    for r in json.load(open(O + "%s_%s.json" % (lb, rg)))["rows"]: r["rig"] = rg; rows.append(r)
rows = [r for r in rows if "error" not in r]
print("rows", len(rows), "errors skipped")
for g in sorted(set(r["guard"] for r in rows)):
    G = [r for r in rows if r["guard"] == g]
    print("== guard", g)
    for rg in rigs:
        for pn in ("hips", "none"):
            R_ = [r for r in G if r["rig"] == rg and r["pins"] == pn]
            if not R_: continue
            fl = [r for r in R_ if r["big"] > TH]
            print("%-9s pins=%-4s drags %3d  jump>100: %3d  largest %.0f mm  rel-jump max %.0f  hits %d" % (rg, pn, len(R_), len(fl), max(r["big"] for r in R_), max(r.get("rel", 0) for r in R_), sum(r["hits"] for r in R_)))
    # angle table: fraction over rigs of cases > 100 by theta, L, off, pins
    for key in ("theta", "L", "off", "pins"):
        c = collections.OrderedDict()
        for r in sorted(G, key=lambda r: (r[key])):
            c.setdefault(r[key], [0, 0]); c[r[key]][1] += 1; c[r[key]][0] += r["big"] > TH
        print("  by %s: " % key + "  ".join("%s:%d/%d" % (k, a, b) for k, (a, b) in c.items()))
