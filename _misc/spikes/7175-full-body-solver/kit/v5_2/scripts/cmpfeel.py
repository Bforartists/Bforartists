import json, glob, os, sys
O = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_1/review/out/")
def load(kind, pats):
    out = {}
    for p in pats:
        for f in glob.glob(O + p % kind):
            for r in json.load(open(f)).get("feel", []): out[(r["case"], r["path"])] = r
    return out
for kind in ("plain", "rigify"):
    P = load(kind, ["w1/rv51_%s_feel_[abcd].json"]); OL = load(kind, ["w1/rv51_%s_feel_old_a.json", "w2/rv51_%s_feel_old_*.json"]); NL = load(kind, ["w2/rv51_%s_feel_nl_*.json"])
    print("#####", kind, len(P), len(OL), len(NL))
    print("%-30s %-7s | %-34s | %-34s | %-34s" % ("case", "path", "puppet v5.1: pops ratio deg ret ms95", "old solver", "review patch (no loose)"))
    def f(r):
        if r is None: return "-"
        ret = max([x["rig_mm"] for x in r["return_err"]], default=0)
        return "%3d %6.1f %5.1f %6.1f %5.0f" % (r["n_pops"], r["ratio_moving"]["max"], (r["deg_small_steps"] or {}).get("max", 0), ret, r["step_ms"]["p95"])
    for k in sorted(P):
        print("%-30s %-7s | %-34s | %-34s | %-34s" % (k[0][:30], k[1], f(P[k]), f(OL.get(k)), f(NL.get(k))))
    # totals
    for lab, D in (("puppet", P), ("old", OL), ("noloose", NL)):
        ks = [k for k in P if k in D]
        if not ks: continue
        print("  TOTAL %-8s cases %3d pops %4d | returns>2mm %3d of %3d | worst return %.1f" % (lab, len(ks), sum(D[k]["n_pops"] for k in ks), sum(1 for k in ks for x in D[k]["return_err"] if x["rig_mm"] > 2), sum(len(D[k]["return_err"]) for k in ks), max(x["rig_mm"] for k in ks for x in D[k]["return_err"])))
