# RK1: acc.py <off> <cfg> [<cfg> ...] [-v]  the acceptance test of the review instructions on the 24 scored pulls (12 per rig, spine and shin_out pulls left out as in agg2.py) plus the 8 left-out pulls for pins / limits:
#   pin slip worse = > 0.5 mm and more than OFF + 0.05 mm; limit excess worse = more than OFF + 0.5 deg (solver pose); pops worse = more pops than OFF; largest pop against OFF's largest over all pulls;
#   per-step maxima of head / hand (3 mm tolerance), the first 8 steps after the limit (3 mm), onset same-step count and order (review rule / strict rule), miss at the end (5 mm)
import sys, json; sys.path.insert(0, "scripts"); import sum2, k_score
off = sys.argv[1]; cfgs = [a for a in sys.argv[2:] if not a.startswith("-")]
def load(l): return {rg: sum2.load(l, rg) for rg in ("plain", "rigify")}
B = load(off); offworst = max(r.get("pop_max_mm", 0.0) for rg in B for r in B[rg].values())
for c in cfgs:
    C = load(c); t = {k: [0, 0] for k in ("slip", "lim", "pops", "head", "hand", "early", "same", "order", "strict", "miss")}; notes = []; popmax = 0.0; slipmax = 0.0; limmax = 0.0
    for rg in ("plain", "rigify"):
        for n, b in B[rg].items():
            x = C[rg][n]; scored = not (n.startswith("spine") or n == "shin_out")
            if x["slip_max"] > 0.5 and x["slip_max"] > b["slip_max"] + 0.05: t["slip"][1] += 1; notes.append("%s.%s slip %.2f>%.2f" % (rg[0], n, x["slip_max"], b["slip_max"]))
            elif b["slip_max"] > 0.5 and x["slip_max"] < b["slip_max"] - 0.05: t["slip"][0] += 1
            if x.get("limx_max", 0) > b.get("limx_max", 0) + 0.5: t["lim"][1] += 1; notes.append("%s.%s lim %.1f>%.1f %s" % (rg[0], n, x["limx_max"], b["limx_max"], x.get("limx_j")))
            elif x.get("limx_max", 0) < b.get("limx_max", 0) - 0.5: t["lim"][0] += 1
            popmax = max(popmax, x.get("pop_max_mm", 0.0)); slipmax = max(slipmax, x["slip_max"] - b["slip_max"]); limmax = max(limmax, x.get("limx_max", 0) - b.get("limx_max", 0))
            if not scored: continue
            mb = sum2.metrics(b); mx = sum2.metrics(x); mb.update(k_score.extra(b)); mx.update(k_score.extra(x))
            if mx["pops"] > mb["pops"]: t["pops"][1] += 1; notes.append("%s.%s pops %d>%d (max %.0f mm)" % (rg[0], n, mx["pops"], mb["pops"], x.get("pop_max_mm", 0)))
            elif mx["pops"] < mb["pops"]: t["pops"][0] += 1
            for k, tol in (("head", 3.0), ("hand", 3.0), ("early", 3.0), ("miss_end", 5.0)):
                kk = "miss" if k == "miss_end" else k
                if mx[k] < mb[k] - tol: t[kk][0] += 1
                elif mx[k] > mb[k] + tol: t[kk][1] += 1
            if mx["same"] < mb["same"]: t["same"][0] += 1
            elif mx["same"] > mb["same"]: t["same"][1] += 1
            if mx["ordered"] and not mb["ordered"]: t["order"][0] += 1
            elif mb["ordered"] and not mx["ordered"]: t["order"][1] += 1
            sb = k_score.strict(b, mb); sx = k_score.strict(x, mx)
            if sx and not sb: t["strict"][0] += 1
            elif sb and not sx: t["strict"][1] += 1
    print("%-12s " % c + " ".join("%s %d/%d" % (k, *v) for k, v in t.items()) + " | largest pop %.0f mm (OFF worst %.0f) | slip worse by <= %.2f mm | limit worse by <= %.1f deg" % (popmax, offworst, max(slipmax, 0), max(limmax, 0)))
    if "-v" in sys.argv: print("   " + "; ".join(notes))
