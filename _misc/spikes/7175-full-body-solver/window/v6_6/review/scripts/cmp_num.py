"""RV66 reviewer: numeric + boolean/string comparison of two headless_<rig>.json (tests_headless.py).
Per top-level test: number of numeric leaves that differ by more than tol, the largest difference and its path; every bool/str difference.
Then every leaf whose path mentions pin/slip/stuck/held (the pin slip promise) side by side when it differs by > 0.05 mm, and the max of each side.
usage: python cmp_num.py A.json B.json [tol]"""
import json, sys, re
a = json.load(open(sys.argv[1])); b = json.load(open(sys.argv[2])); tol = float(sys.argv[3]) if len(sys.argv) > 3 else 1e-6
num = []; oth = []
def walk(x, y, p):
    if isinstance(x, dict) and isinstance(y, dict):
        for k in sorted(set(x) | set(y), key=str):
            if k not in x or k not in y: oth.append((p + "/" + str(k), x.get(k, "<missing>"), y.get(k, "<missing>"))); continue
            walk(x[k], y[k], p + "/" + str(k))
    elif isinstance(x, list) and isinstance(y, list):
        if len(x) != len(y): oth.append((p + "[len]", len(x), len(y)))
        for i, (u, v) in enumerate(zip(x, y)): walk(u, v, p + "[%d]" % i)
    elif isinstance(x, bool) or isinstance(y, bool) or isinstance(x, str) or isinstance(y, str) or x is None or y is None:
        if x != y: oth.append((p, x, y))
    elif isinstance(x, (int, float)) and isinstance(y, (int, float)):
        num.append((p, float(x), float(y)))
walk(a, b, "")
tops = {}
for p, x, y in num:
    t = p.split("/")[1] if p.count("/") >= 1 else p
    d = abs(x - y); e = tops.setdefault(t, [0, 0, 0.0, ""]); e[0] += 1
    if d > tol:
        e[1] += 1
        if d > e[2]: e[2] = d; e[3] = "%s  %.6g -> %.6g" % (p, x, y)
print("== numeric leaves per test: n, n differing > %g, largest diff (path a -> b)" % tol)
for t, (n, nd, mx, s) in tops.items(): print("%-45s %5d %5d %10.4g  %s" % (t[:45], n, nd, mx, s[:160]))
print("== bool/str/len differences:", len(oth))
for p, x, y in oth: print("  DIFF", p[:150], "|", str(x)[:60], "->", str(y)[:60])
pin = [(p, x, y) for p, x, y in num if re.search(r"pin|slip|stuck|held", p, re.I) and re.search(r"mm", p, re.I)]
print("== pin/slip leaves (mm): n=%d, max A %.4f, max B %.4f" % (len(pin), max([x for _, x, _ in pin] or [0]), max([y for _, _, y in pin] or [0])))
for p, x, y in pin:
    if abs(x - y) > 0.05: print("  PIN", p[:150], "%.4f -> %.4f" % (x, y))
