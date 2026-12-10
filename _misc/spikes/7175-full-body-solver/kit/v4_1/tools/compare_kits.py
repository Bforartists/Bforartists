"""Compares the result files of the frozen v3 kit run and the v4 kit run on the same rig and map (leaf by leaf; timings ignored). Writes results/KIT_COMPARE_V3_V4.json"""
import json, os, glob, math
import sys
V = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1"); P = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4")
A = sys.argv[1]; B = sys.argv[2]; OUTN = sys.argv[3]
SKIP = ("info", "ms", "time", "lag", "solve_ms", "_ms", "ms_", "median_ms", "ms_per", "move_ms")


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
    if not os.path.exists(g): out[n] = "missing in v4"; continue
    a = dict(leaves(json.load(open(f)))); b = dict(leaves(json.load(open(g))))
    keys = set(a) & set(b); diffs = [(k, a[k], b[k]) for k in keys if abs(a[k] - b[k]) > 1e-6 + 1e-6 * abs(a[k])]
    diffs.sort(key=lambda t: -abs(t[1] - t[2]))
    out[n] = dict(leaves=len(keys), only_v3=len(set(a) - set(b)), only_v4=len(set(b) - set(a)), differing=len(diffs), top=[(k, round(x, 4), round(y, 4)) for k, x, y in diffs[:6]])
json.dump(out, open(V + "/results/" + OUTN, "w"), indent=1)
for n, x in out.items(): print(n, x if isinstance(x, str) else "leaves %d differing %d (only v3 %d, only v4 %d) %s" % (x["leaves"], x["differing"], x["only_v3"], x["only_v4"], x["top"][:3]))
