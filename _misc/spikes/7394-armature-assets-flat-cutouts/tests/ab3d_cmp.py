"""plain Python: results/ab3d_base.json against results/ab3d_new.json"""
import json, os, collections, statistics
Q = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
a, b = (json.load(open(os.path.join(Q, "ab3d_%s.json" % t))) for t in ("base", "new"))
d = [k for k in a["res"] if a["res"][k] != b["res"].get(k)]
print("drops", len(a["res"]), "with a limb found", sum(1 for v in a["res"].values() if v[0] == "ok"), "different", len(d))
for k in d[:10]:
    print(k, a["res"][k][:3], b["res"].get(k, [])[:3])
for f in sorted({k.split("|")[0] for k in a["res"]}):
    x, y = ([m["ms"][k] for k in m["ms"] if k.startswith(f)] for m in (a, b))
    print(f, "median ms", round(statistics.median(x), 1), round(statistics.median(y), 1))
