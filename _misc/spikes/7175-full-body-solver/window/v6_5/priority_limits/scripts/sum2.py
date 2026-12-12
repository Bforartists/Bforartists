# RV63 (item 2): metrics of the pull set. sum2.py <label> [<label> ...]  -> one line per rig x pull x label; with --json writes out/sum2_<labels>.json
import json, sys, os, numpy as np
ORDER = ["hips", "spine", "chest", "neckhead", "shoulders", "arms", "legs"]
def load(lab, rg):
    f = "out/%s/r_%s_v53_%s.json" % (lab, rg, rg)
    return {r["name"]: r for r in json.load(open(f)).get("pulls2", [])} if os.path.exists(f) else {}
def metrics(r):
    G = r["groups"]; W = r["watch"]; L = r["limit_step"]; m = {}
    on = {g: G[g]["onset"] for g in ORDER if g in G}
    first = min([v for v in on.values() if v is not None], default=None)
    m["on"] = {g: (None if v is None or first is None else v - first) for g, v in on.items()}
    m["same"] = sum(1 for v in on.values() if v is not None and v == first)       # groups that start in the same step as the first one
    seq = ("hips", "spine", "chest", "neckhead") if r["dragged"] in ("LeftLeg", "LeftFoot") else (("shoulders", "chest", "spine", "hips") if "Right" in r["dragged"] else ())
    tr = [on.get(g) for g in seq if g in on]; tr = [x if x is not None else 10 ** 6 for x in tr]
    m["ordered"] = all(tr[i] <= tr[i + 1] for i in range(len(tr) - 1)) and (on.get("neckhead") is None or on.get("chest") is None or on["neckhead"] >= on["chest"])
    m["head"] = W["HeadTop"]["step_max"]; m["hand"] = max([W[k]["step_max"] for k in W if "Hand" in k], default=0.0); m["foot"] = max([W[k]["step_max"] for k in W if "Foot" in k], default=0.0)
    hs = np.array(W["HeadTop"]["step"]); a = (L or 0) + 10
    m["follow"] = round(float(np.median(hs[a:]) / 10.0), 2) if a < len(hs) else 0.0                 # head movement per mm of mouse, 10 steps after the limit and later
    m["pops"] = r["pops"]; m["miss_end"] = r["miss_end"]; m["slip"] = round(r["slip_max"], 2); m["L"] = L
    m["miss_max"] = round(float(max(r["miss_mm"])), 1)
    return m
if __name__ == "__main__":
    labs = [a for a in sys.argv[1:] if not a.startswith("--")]; out = {}
    for rg in ("plain", "rigify"):
        D = {l: load(l, rg) for l in labs}; names = list(next((d for d in D.values() if d), {}).keys())
        for n in names:
            for l in labs:
                if n not in D[l]: continue
                m = metrics(D[l][n]); out["%s|%s|%s" % (rg, n, l)] = m
                print("%-6s %-15s %-10s L%4s same %d ord %d on %-34s head %6.1f hand %6.1f foot %5.1f fol %4.2f pops %2d miss %6.1f/%6.1f slip %.2f" % (rg, n, l, m["L"], m["same"], m["ordered"], ",".join("%s" % ("-" if m["on"].get(g) is None else m["on"][g]) for g in ORDER if g in m["on"]), m["head"], m["hand"], m["foot"], m["follow"], m["pops"], m["miss_end"], m["miss_max"], m["slip"]))
            print()
    if "--json" in sys.argv: json.dump(out, open("out/sum2_%s.json" % "_".join(labs), "w"), indent=1)
