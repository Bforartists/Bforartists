"""plain Python: trial against patched, per case and limb: drops, share within 5 % of the limb length, median and worst error"""
import json, os
Q = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
a, b = (json.load(open(os.path.join(Q, "hard_finder%s.json" % t)))["summary"] for t in ("", "_patched"))
f = lambda s: "%2d/%2d  med %6s  worst %6s" % (s["within5pct"], s["drops"], "-" if s["median"] is None else round(s["median"], 1), "-" if s["worst"] is None else round(s["worst"], 1))
for x, y in zip(a, b):
    print("%-18s %-11s %-3s | %s | %s" % (x["case"], x["view"], x["limb"], f(x), f(y)))
for nm, s in (("trial", a), ("patched", b)):
    for g in ("image", "gp"):
        q = [x for x in s if x["case"].startswith("gp") == (g == "gp") and x["view"] == "plane"]
        for l in ("arm", "leg"):
            print(nm, g, l, sum(x["within5pct"] for x in q if x["limb"] == l), "of", sum(x["drops"] for x in q if x["limb"] == l))
