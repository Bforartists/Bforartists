"""cmp_stable.py <kind> : leaves stable in v6.2 (runs a,b equal) and stable in v6.3 (runs a,b equal) but different between the two = candidate real changes; leaves unstable within one version = wall-clock noise"""
import json, sys, collections
def flat(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items(): yield from flat(v, p + "/" + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from flat(v, p + "[%d]" % i)
    else: yield p, o
k = sys.argv[1]; R = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/review/reg/out/%s/hl_") + k + "/headless_" + k + ".json"
ref = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/tests/out/rv62_final_%s/headless_%s.json") % (k, k)
L = {n: dict(flat(json.load(open(p)))) for n, p in (("62a", R % "d62a"), ("62b", R % "d62b"), ("63a", R % "fin"), ("63b", R % "fin2"), ("ref", ref))}
tol = 1e-6; isn = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
def same(x, y):
    if isn(x) and isn(y): return abs(x - y) <= tol * (1 + max(abs(x), abs(y)))
    return x == y
keys = set().union(*[set(d) for d in L.values()]); g = lambda n, key: L[n].get(key, "<absent>")
stab62 = {x for x in keys if same(g("62a", x), g("62b", x))}; stab63 = {x for x in keys if same(g("63a", x), g("63b", x))}
cand = sorted(x for x in stab62 & stab63 if not same(g("62a", x), g("63a", x)))
noise62 = keys - stab62; noise63 = keys - stab63
print(k, "leaves", len(keys), "| unstable run-to-run in v6.2: %d, in v6.3: %d, in either: %d" % (len(noise62), len(noise63), len(noise62 | noise63)))
print("   of those, bool/str leaves unstable:", sorted(x for x in (noise62 | noise63) if not isn(g("62a", x)) or not isn(g("63a", x)))[:40])
print("stable in both versions but different between v6.2 and v6.3:", len(cand))
for x in cand: print("   CAND", x, g("62a", x), g("63a", x))
sec = collections.Counter(x.split("/")[1] for x in noise62 | noise63); print("sections with unstable leaves:", dict(sec))
# ref vs v6.2 now: stable leaves of ref-compare
c2 = sorted(x for x in stab62 if not same(g("ref", x), g("62a", x)))
print("stable in v6.2 but different from rv62_final reference:", len(c2))
for x in c2[:40]: print("   REFDIFF", x, g("ref", x), g("62a", x))
