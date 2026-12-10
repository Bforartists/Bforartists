import json, sys
SKIP = ("_ms", "median", "p95", "worst_ms", "step_ms", "time", "settle_ticks", "calls")
def leaves(x, p, out):
    if isinstance(x, dict):
        for k, v in x.items(): leaves(v, p + "/" + str(k), out)
    elif isinstance(x, list):
        if len(x) <= 12 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in x):
            for i, v in enumerate(x): out[p + "[%d]" % i] = v
    elif isinstance(x, bool): out[p] = x
    elif isinstance(x, (int, float)): out[p] = x
    elif isinstance(x, str): out[p] = x
for kind in ("plain", "rigify"):
    d = {t: {} for t in ("v53", "v6", "patch")}
    for t in d: leaves(json.load(open("out/%s_code_%s/headless_%s.json" % (kind, t, kind))), "", d[t])
    print("=====", kind, {t: len(d[t]) for t in d})
    def diff(a, b):
        if isinstance(a, str) or isinstance(b, str) or isinstance(a, bool) or isinstance(b, bool): return a != b
        return abs(a - b) > 0.05 + 0.05 * max(abs(a), abs(b))
    for name, (x, y) in (("v53 vs v6", ("v53", "v6")), ("v6 vs patch", ("v6", "patch"))):
        rows = [(k, d[x][k], d[y][k]) for k in d[x] if k in d[y] and not any(s in k for s in SKIP) and diff(d[x][k], d[y][k])]
        print("--", name, "differ", len(rows), "of", len(d[x]), "missing in second", len([k for k in d[x] if k not in d[y]]))
        for r in rows: print("  ", r)
