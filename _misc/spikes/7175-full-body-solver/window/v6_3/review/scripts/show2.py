# RV63: print per-step group displacement around the limit step for one pull
import json, sys
lab, rg, nm = sys.argv[1:4]; every = int(sys.argv[4]) if len(sys.argv) > 4 else 2
d = json.load(open("out/%s/r_%s_v53_%s.json" % (lab, rg, rg)))
r = next(x for x in d["pulls2"] if x["name"] == nm); L = r["limit_step"] or 1; G = r["groups"]; Wt = r["watch"]
print(nm, "L", L, "steps", r["steps"], "miss_end", r["miss_end"], "pops", r["pops"], [ (p["f"], p["mm"], p["joint"]) for p in r["pop_list"]])
ks = list(G); print("step  s0   miss  " + " ".join("%9s" % k for k in ks) + "  | step: " + " ".join("%7s" % k[:7] for k in Wt))
for i in range(max(0, L - 6), r["steps"] + 1, every):
    print("%4d %5.1f %5.1f " % (i, r["s0_mm"][i], r["miss_mm"][i]) + " ".join("%9.1f" % G[k]["disp"][i] for k in ks) + "  | " + " ".join("%7.1f" % (Wt[k]["step"][i - 1] if i > 0 else 0) for k in Wt))
