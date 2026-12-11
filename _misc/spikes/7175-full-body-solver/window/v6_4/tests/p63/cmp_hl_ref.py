import json, sys, os
def flat(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items(): yield from flat(v, p + "/" + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from flat(v, p + "[%d]" % i)
    else: yield p, o
for rg in ("plain", "rigify"):
    a = "out/rv61_final_%s" % rg; b = "out/rv62_final_%s" % rg; n = 0; diffs = []
    for f in sorted(os.listdir(a)):
        if not f.endswith(".json") or not os.path.exists(os.path.join(b, f)): continue
        A = dict(flat(json.load(open(os.path.join(a, f))))); B = dict(flat(json.load(open(os.path.join(b, f)))))
        for k in set(A) | set(B):
            x, y = A.get(k), B.get(k)
            if isinstance(x, bool) or isinstance(y, bool) or isinstance(x, str) or isinstance(y, str) or x is None or y is None:
                n += 1
                if x != y: diffs.append((f, k, x, y))
    print(rg, "booleans/strings compared", n, "different", len(diffs))
    for d in diffs[:15]: print("  ", d)
