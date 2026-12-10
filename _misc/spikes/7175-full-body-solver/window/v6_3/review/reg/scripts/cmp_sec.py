"""cmp_sec.py <jsonA> <jsonB> [tol] : per top-level section: leaves compared, different (bool/str, numeric); then every difference whose path is not an _ms / series / tick leaf"""
import json, sys, re, collections
def flat(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items(): yield from flat(v, p + "/" + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from flat(v, p + "[%d]" % i)
    else: yield p, o
A = dict(flat(json.load(open(sys.argv[1])))); B = dict(flat(json.load(open(sys.argv[2])))); tol = float(sys.argv[3]) if len(sys.argv) > 3 else 1e-6
isn = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
sec = collections.OrderedDict(); other = []
for k in sorted(set(A) | set(B)):
    x, y = A.get(k, "<absent>"), B.get(k, "<absent>"); s = k.split("/")[1]
    d = sec.setdefault(s, [0, 0, 0, 0])
    if isn(x) and isn(y): d[2] += 1; bad = abs(x - y) > tol * (1 + max(abs(x), abs(y))); d[3] += bad; kind = "NUM"
    else: d[0] += 1; bad = x != y; d[1] += bad; kind = "BS"
    if bad and not re.search(r"(_ms|ms_|series|ticks?)\b|_ms\b|\[\d+\]$", k.split("/")[-1]) : other.append((kind, k, x, y))
for s, d in sec.items(): print("%-36s bool/str %4d diff %3d | numeric %4d diff %3d" % (s, *d))
print("TOTAL bool/str %d diff %d | numeric %d diff %d" % tuple(sum(d[i] for d in sec.values()) for i in range(4)))
print("differences outside _ms/series/tick leaves:", len(other))
for o in other: print("  ", o)
