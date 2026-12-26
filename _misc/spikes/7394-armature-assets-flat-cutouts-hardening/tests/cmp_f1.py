"""plain Python: worst joint error (mm) per file and limb, the earlier trial's finder results against this round's"""
import json, collections, sys
old = json.load(open(sys.argv[1]))
new = json.load(open(sys.argv[2]))
o, n = collections.defaultdict(float), collections.defaultdict(float)
for r in old:
    if "max_mm" in r:
        o[(r["file"], r["limb"][:3])] = max(o[(r["file"], r["limb"][:3])], r["max_mm"])
for r in new:
    if r.get("foot"):
        continue
    if "worst0" in r:
        n[(r["case"], r["limb"][:3])] = max(n[(r["case"], r["limb"][:3])], r["worst0"])
for k in sorted(set(o) | set(n)):
    print(k, o.get(k), n.get(k))
