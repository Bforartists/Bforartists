"""Leaf-by-leaf comparison of two kit result folders (same file names), timings ignored. usage: compare_kits_mx.py <dirA> <dirB> <out.json>.
(Same idea as the kit author's compare tool; own copy so that nothing outside this folder is written.)"""
import json, os, glob, sys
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
    if not os.path.exists(g): out[n] = "missing in B"; continue
    a = dict(leaves(json.load(open(f)))); b = dict(leaves(json.load(open(g))))
    keys = set(a) & set(b); diffs = [(k, a[k], b[k]) for k in keys if abs(a[k] - b[k]) > 1e-6 + 1e-6 * abs(a[k])]
    diffs.sort(key=lambda t: -abs(t[1] - t[2]))
    out[n] = dict(leaves=len(keys), only_A=len(set(a) - set(b)), only_B=len(set(b) - set(a)), differing=len(diffs), top=[(k, round(x, 4), round(y, 4)) for k, x, y in diffs[:8]])
json.dump(out, open(OUT, "w"), indent=1)
for n, x in out.items(): print(n, x if isinstance(x, str) else "leaves %d differing %d (only A %d, only B %d) %s" % (x["leaves"], x["differing"], x["only_A"], x["only_B"], x["top"][:3]))
