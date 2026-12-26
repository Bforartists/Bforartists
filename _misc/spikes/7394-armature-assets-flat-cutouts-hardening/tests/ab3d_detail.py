import json, collections
a, b = (json.load(open("results/ab3d_%s.json" % t))["res"] for t in ("base", "new"))
c = collections.Counter()
for k in a:
    if a[k] != b[k]:
        f, pl, view, ij, v = k.split("|")
        c[(f, pl, a[k][0], str(a[k][1])[:20], b[k][0], str(b[k][2])[:40] if b[k][0] != "ok" else b[k][1])] += 1
for k, n in c.most_common(40): print(n, k)
print("different on bare files", sum(1 for k in a if a[k] != b[k] and k.split("|")[1] == "0"))
print("different where base found a limb", sum(1 for k in a if a[k] != b[k] and a[k][0] == "ok"))
