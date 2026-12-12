# K1: k_show.py <label> <rig> <pull> [from] [n]  per mouse step after the limit: miss, group displacement and per-step movement of head / free hand / free foot
import json, sys
lab, rg, nm = sys.argv[1:4]; a0 = int(sys.argv[4]) if len(sys.argv) > 4 else 0; n = int(sys.argv[5]) if len(sys.argv) > 5 else 30
r = next(x for x in json.load(open("out/%s/r_%s_v53_%s.json" % (lab, rg, rg)))["pulls2"] if x["name"] == nm); L = r["limit_step"] or 1; G = r["groups"]; Wt = r["watch"]
print(nm, lab, "L", L, "miss_end", r["miss_end"], "pops", r["pops"], [(p["f"], p["mm"], p["joint"]) for p in r["pop_list"]][:5])
ks = list(G); print("rel  s0    miss  " + " ".join("%8s" % k[:8] for k in ks) + " | step: " + " ".join("%7s" % k[:7] for k in Wt))
for i in range(L + a0, min(r["steps"] + 1, L + a0 + n)):
    print("%3d %5.0f %6.1f " % (i - L, r["s0_mm"][i], r["miss_mm"][i]) + " ".join("%8.1f" % G[k]["disp"][i] for k in ks) + " | " + " ".join("%7.1f" % (Wt[k]["step"][i - 1] if i > 0 else 0) for k in Wt))
