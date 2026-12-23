"""plain Python: ab3d_before against ab3d_<tag>"""
import json, os, sys, collections, statistics
Q = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
a, b = (json.load(open(os.path.join(Q, "ab3d_%s.json" % t))) for t in ("before", sys.argv[1] if len(sys.argv) > 1 else "trial"))
d = [k for k in a["res"] if a["res"][k] != b["res"][k]]
print("rays", len(a["res"]), "with a limb found before", sum(1 for v in a["res"].values() if v[0] == "ok"), "different", len(d))
print(collections.Counter((k.split("|")[0], k.split("|")[1], k.split("|")[4], str(a["res"][k][:2]), str(b["res"][k][:2])) for k in d).most_common(12))
for f in sorted({k.split("|")[0] for k in a["res"]}):
    x, y = ([m["ms"][k] for k in m["ms"] if k.startswith(f)] for m in (a, b))
    print(f, "median ms", statistics.median(x), statistics.median(y), "first", x[0], y[0])
