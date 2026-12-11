import json, sys, numpy as np
O = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/review/kit/out/flip/")
rigs = sys.argv[1].split(",")
def load(lb, rg): return {(r["pins"], r["off"], r["L"], r["theta"], r["guard"]): r for r in json.load(open(O + "%s_%s.json" % (lb, rg)))["rows"] if "error" not in r}
print("| rig | guard | flip cases (unguarded >100) | still >100 after guard | guard fired on non-flip cases (false) of | non-flip largest jump mm with guard | flip cases: end miss unguarded median / guarded median mm | flip cases: share of samples frozen/limited | flip cases: end miss worse by >50 mm |")
print("|---|---|---|---|---|---|---|---|---|")
for rg in rigs:
    N = load("nog", rg); G = load("gd", rg)
    for g in ("hold", "rate"):
        fl = []; nf = []
        for k, r in N.items():
            kg = k[:4] + (g,)
            if kg not in G: continue
            (fl if r["big"] > 100 else nf).append((r, G[kg]))
        false = sum(1 for r, q in nf if q["hits"] > 0)
        print("| %s | %s | %d | %d | %d of %d | %.0f | %.0f / %.0f | %.0f%% | %d |" % (rg, g, len(fl), sum(1 for r, q in fl if q["big"] > 100), false, len(nf), max([q["big"] for r, q in nf], default=0),
              np.median([r["miss"] for r, q in fl]) if fl else 0, np.median([q["miss"] for r, q in fl]) if fl else 0, 100 * sum(q["hits"] for r, q in fl) / max(1, sum(q["n"] for r, q in fl)), sum(1 for r, q in fl if q["miss"] > r["miss"] + 50)))
