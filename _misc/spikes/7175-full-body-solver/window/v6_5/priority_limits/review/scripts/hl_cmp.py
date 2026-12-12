# RK1: hl_cmp.py <reference headless_*.json> <new headless_*.json>  every leaf of the two result trees: booleans / strings that differ (the acceptance test), numbers that differ (listed, with the largest change),
# keys present on one side only. Wall-clock fields (ms, seconds, pending / tight flags that depend on the clock) are marked "clock".
import json, sys
A = json.load(open(sys.argv[1])); B = json.load(open(sys.argv[2])); CLOCK = ("ms", "_ms", "seconds", "time", "pending", "tight", "budget", "lag", "over33", "work", "stopped_early", "solve_ms", "sha")
bs = []; nums = []; only = []
def clockish(p): return any(c in p.lower() for c in CLOCK)
def walk(a, b, p):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b: only.append("%s/%s" % (p, k)); continue
            walk(a[k], b[k], "%s/%s" % (p, k))
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b): only.append("%s (list length %d vs %d)" % (p, len(a), len(b)))
        for i, (x, y) in enumerate(zip(a, b)): walk(x, y, "%s[%d]" % (p, i))
    elif isinstance(a, bool) or isinstance(b, bool) or isinstance(a, str) or isinstance(b, str) or a is None or b is None:
        if a != b: bs.append((p, a, b))
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if a != b: nums.append((p, a, b))
    elif a != b: bs.append((p, a, b))
walk(A, B, "")
nb = [x for x in bs if not clockish(x[0])]; cb = [x for x in bs if clockish(x[0])]; nn = [x for x in nums if not clockish(x[0])]; cn = [x for x in nums if clockish(x[0])]
print("boolean / string differences: %d (+ %d in clock fields)" % (len(nb), len(cb)))
for p, a, b in nb[:60]: print("   %s: %r -> %r" % (p, a, b))
for p, a, b in cb[:20]: print("   [clock] %s: %r -> %r" % (p, a, b))
print("numeric differences: %d outside clock fields (+ %d clock)" % (len(nn), len(cn)))
for p, a, b in sorted(nn, key=lambda t: -abs(t[2] - t[1]))[:25]: print("   %s: %r -> %r" % (p, a, b))
print("keys / lengths on one side only: %d" % len(only)); [print("   " + x) for x in only[:20]]
