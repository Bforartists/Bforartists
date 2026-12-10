"""V51: the kit comparison on Rigify, leaf by leaf (timings and info ignored), v5 results against v5.1 results. usage: cmp_kit1.py <v5 prefix> <v5.1 prefix> -> prints one line per test and writes results/KIT_COMPARE_<prefix>.json"""
import json, os, glob, sys
V5 = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5/results/"); V51 = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_1/results/")
a_, b_ = sys.argv[1], sys.argv[2]
TESTS = ["touch", "pinned", "keep", "memory", "touchkeys", "dragkeys", "repeat", "fit", "hold", "roundtrip", "quatkeys", "smalldrag", "newcurve"]
def leaves(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("info", "key_check") or "ms" in str(k).lower().replace("terms", "").replace("items", "").replace("forms", "").replace("names", "").replace("elems", ""): continue
            yield from leaves(v, p + "/" + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from leaves(v, p + "[%d]" % i)
    elif isinstance(o, (int, float)) and not isinstance(o, bool): yield p, float(o)
out = {}; tot = 0; totd = 0
for t in TESTS:
    fa = sorted(glob.glob("%s%s_rig_%s/*.json" % (V5, a_, t))); fb = sorted(glob.glob("%s%s_rig_%s/*.json" % (V51, b_, t)))
    if not fa or not fb: continue
    a = dict(leaves(json.load(open(fa[0])))); b = dict(leaves(json.load(open(fb[0]))))
    keys = set(a) & set(b); d = [(k, a[k], b[k]) for k in keys if abs(a[k] - b[k]) > 1e-6 + 1e-6 * abs(a[k])]; d.sort(key=lambda t_: -abs(t_[1] - t_[2]))
    out[t] = dict(leaves=len(keys), differing=len(d), only_v5=len(set(a) - set(b)), only_v51=len(set(b) - set(a)), top=[(k, round(x, 5), round(y, 5)) for k, x, y in d[:10]]); tot += len(keys); totd += len(d)
    print("%-10s leaves %5d differing %3d only-v5 %d only-v5.1 %d %s" % (t, len(keys), len(d), len(set(a) - set(b)), len(set(b) - set(a)), out[t]["top"][:3]))
print("TOTAL leaves", tot, "differing", totd)
json.dump(out, open(V51 + "KIT_COMPARE_%s_vs_%s.json" % (a_, b_), "w"), indent=1)
