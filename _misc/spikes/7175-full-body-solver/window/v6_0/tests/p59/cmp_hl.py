import json, sys, math
def leaves(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items(): yield from leaves(v, p + "/" + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from leaves(v, p + "[%d]" % i)
    elif isinstance(o, (int, float)) and not isinstance(o, bool): yield p, float(o)
for kind in ("plain", "rigify"):
    a = dict(leaves(json.load(open((__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/out/hl_%s/headless_%s.json") % (kind, kind))))); b = dict(leaves(json.load(open((__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/out/%s_v59/headless_%s.json") % (kind, kind)))))
    skip = lambda k: any(t in k for t in ("ms", "time", "_s/", "wall", "calls"))
    ks = [k for k in a if k in b and not skip(k)]; diff = [(k, a[k], b[k]) for k in ks if abs(a[k] - b[k]) > 1e-6 * max(1, abs(a[k]))]
    print(kind, "numeric leaves", len(ks), "differ", len(diff), "only in v5.8", len([k for k in a if k not in b]), "only in v5.9", len([k for k in b if k not in a]))
    for k, x, y in diff[:12]: print("   ", k, round(x, 4), round(y, 4))
