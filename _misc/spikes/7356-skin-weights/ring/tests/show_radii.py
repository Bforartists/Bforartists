# What it is: print the radius range results of real.py (issue #7356). Read only, any Python 3.
import json, os
root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
for c in ("hand_realistic", "biped_light", "body_male_realistic"):
    d = json.load(open(os.path.join(root, "real_%s_radii.json" % c)))
    print(c)
    for k in ["today", "core", "ring 0.25", "ring 0.5", "ring 1", "ring 2", "ring 4"]:
        v = d[k]
        print("  %-9s" % k, " ".join("%s %.2f/%.1f" % (p, q["worst_stretch"], q["volume_mean_abs"] or 0)
              for p, q in v["poses"].items()), "wrong %.2f" % v["wrong_part_pct"], "none", v["without_weight"])
