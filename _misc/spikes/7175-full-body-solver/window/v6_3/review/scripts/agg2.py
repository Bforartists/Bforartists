# RV63 (item 2): per config, against the base: how many pulls get better / worse in each metric. agg2.py base cfg1 cfg2 ...
import sys, json
sys.path.insert(0, "scripts"); import sum2
base, cfgs = sys.argv[1], sys.argv[2:]
TOL = dict(head=3.0, hand=3.0, foot=3.0, pops=0, miss_end=5.0, slip=0.1)
print("%-6s %5s %5s %7s %7s %7s %7s %7s %7s %7s | %s" % ("cfg", "same", "ord", "head", "hand", "foot", "pops", "miss", "slip", "maxhd", "worst head / miss cases"))
for c in cfgs:
    tot = {k: [0, 0] for k in ("same", "ord", "head", "hand", "foot", "pops", "miss_end", "slip")}; worst = []; mh = 0
    for rg in ("plain", "rigify"):
        B = sum2.load(base, rg); C = sum2.load(c, rg)
        for n in B:
            if n not in C or n.startswith("spine") or n == "shin_out": continue
            b = sum2.metrics(B[n]); x = sum2.metrics(C[n])
            if x["same"] < b["same"]: tot["same"][0] += 1
            elif x["same"] > b["same"]: tot["same"][1] += 1
            if x["ordered"] and not b["ordered"]: tot["ord"][0] += 1
            elif b["ordered"] and not x["ordered"]: tot["ord"][1] += 1
            for k in ("head", "hand", "foot", "pops", "miss_end", "slip"):
                if x[k] < b[k] - TOL[k]: tot[k][0] += 1
                elif x[k] > b[k] + TOL[k]: tot[k][1] += 1; worst.append("%s.%s %s %.0f>%.0f" % (rg[0], n, k, x[k], b[k])) if k in ("head", "hand", "miss_end") else None
            mh = max(mh, x["head"], x["hand"], x["foot"])
    print("%-6s " % c + " ".join("%3d/%-3d" % tuple(tot[k]) for k in ("same", "ord", "head", "hand", "foot", "pops", "miss_end", "slip")) + " %6.0f | %s" % (mh, "; ".join(worst[:8])))
