"""Compares result files of two versions of the kit on the same rig, leaf by leaf (timings and info ignored). usage: cmp_kits.py <vA> <vB> -> results/KIT_COMPARE_<vA>_<vB>.json and a printout"""
import json, os, glob, sys
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5/results")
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
out = {}
for t in TESTS:
    for f in sorted(glob.glob("%s/%s_rig_%s/*.json" % (W, a_, t))):
        g = f.replace("/%s_rig_" % a_, "/%s_rig_" % b_).replace("_%s_rig_" % a_, "_%s_rig_" % b_)
        n = os.path.basename(f)
        gg = [x for x in glob.glob("%s/%s_rig_%s/*.json" % (W, b_, t))]
        if not gg: out[t] = "missing"; continue
        a = dict(leaves(json.load(open(f)))); b = dict(leaves(json.load(open(gg[0]))))
        keys = set(a) & set(b); d = [(k, a[k], b[k]) for k in keys if abs(a[k] - b[k]) > 1e-6 + 1e-6 * abs(a[k])]
        d.sort(key=lambda t_: -abs(t_[1] - t_[2]))
        out[t] = dict(file=n, leaves=len(keys), differing=len(d), only_a=len(set(a) - set(b)), only_b=len(set(b) - set(a)), top=[(k, round(x, 4), round(y, 4)) for k, x, y in d[:8]])
json.dump(out, open("%s/KIT_COMPARE_%s_%s.json" % (W, a_, b_), "w"), indent=1)
for t, x in out.items(): print(t, x if isinstance(x, str) else "leaves %d differing %d %s" % (x["leaves"], x["differing"], x["top"][:4]))
