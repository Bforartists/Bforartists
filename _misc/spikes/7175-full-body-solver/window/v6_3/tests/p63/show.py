import json, sys, numpy as np
f, name = sys.argv[1], sys.argv[2]; lo, hi = int(sys.argv[3]), int(sys.argv[4])
R = json.load(open(f))
for r in R["pulls"]:
    if r["name"] != name: continue
    g = r["groups"]; print(name, "far", r["far"])
    keys = ["hips", "spine", "chest", "neckhead", "shoulders", "arms", "legs", "P_HeadTop"]
    print("step  s0   miss   " + "  ".join("%9s" % k[:9] for k in keys))
    for i in range(lo, min(hi, r["steps"])):
        print("%4d %5.1f %5.1f  " % (i + 1, r["s0_mm"][i + 1], r["miss_mm"][i + 1]) + "  ".join("%4.1f/%4.0f" % (g[k]["step"][i], g[k]["disp"][i + 1]) for k in keys))
