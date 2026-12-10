"""Own script: leaf-by-leaf comparison of two kit result folders (timings skipped). usage: cmp_kits.py <v3 folder> <v4.1 folder> <out json>"""
import json, glob, os, sys
A, B, OUT = sys.argv[1:4]
def leaves(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "info" or "ms" in str(k).lower().replace("terms", "").replace("items", "").replace("forms", ""): continue
            yield from leaves(v, p + "/" + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from leaves(v, p + "[%d]" % i)
    elif isinstance(o, (int, float)) and not isinstance(o, bool): yield p, float(o)
out = {}
for f in sorted(glob.glob(A + "/*.json")):
    n = os.path.basename(f); g = os.path.join(B, n)
    if not os.path.exists(g): out[n] = "missing in 4.1"; continue
    a = dict(leaves(json.load(open(f)))); b = dict(leaves(json.load(open(g)))); ks = set(a) & set(b)
    d = [(k, a[k], b[k]) for k in ks if abs(a[k] - b[k]) > 1e-6 + 1e-6 * abs(a[k])]
    inc = sorted([t for t in d if t[2] > t[1] + 1.0], key=lambda t: t[1] - t[2])
    dec = sorted([t for t in d if t[2] < t[1] - 1.0], key=lambda t: t[2] - t[1])
    out[n] = dict(leaves=len(ks), differing=len(d), increased_by_over_1=len(inc), decreased_by_over_1=len(dec), top_increases=[(k, round(x, 3), round(y, 3)) for k, x, y in inc[:8]], top_decreases=[(k, round(x, 3), round(y, 3)) for k, x, y in dec[:5]])
json.dump(out, open(OUT, "w"), indent=1)
for n, x in out.items():
    print(n, x if isinstance(x, str) else "leaves %d differing %d, up>1: %d, down>1: %d" % (x["leaves"], x["differing"], x["increased_by_over_1"], x["decreased_by_over_1"]))
    if not isinstance(x, str):
        for t in x["top_increases"][:5]: print("     UP  ", t)
