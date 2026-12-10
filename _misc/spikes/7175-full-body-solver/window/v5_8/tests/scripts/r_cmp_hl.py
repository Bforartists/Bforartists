"""v5.7 review (regression fork): leaf-by-leaf comparison of two tests_headless.py result files. python r_cmp_hl.py <a.json> <b.json> [tol]"""
import json, sys
def flat(o, p="", out=None):
    out = {} if out is None else out
    if isinstance(o, dict):
        for k, v in o.items(): flat(v, p + "/" + str(k), out)
    elif isinstance(o, list):
        for i, v in enumerate(o): flat(v, p + "[%d]" % i, out)
    else: out[p] = o
    return out
a = flat(json.load(open(sys.argv[1]))); b = flat(json.load(open(sys.argv[2]))); tol = float(sys.argv[3]) if len(sys.argv) > 3 else 1e-6
SKIP = ("ms", "time", "sec", "_t", "puppet_py_sha", "blender", "code", "tmp", "path", "file", "pid")
def skip(k): kl = k.lower(); return any(s in kl.split("/")[-1] for s in SKIP)
keys = sorted(set(a) | set(b)); diff = []; eq = 0; skipped = 0; only = []
for k in keys:
    if skip(k): skipped += 1; continue
    if k not in a or k not in b: only.append(k); continue
    x, y = a[k], b[k]
    if isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool):
        if abs(x - y) <= tol * max(1.0, abs(x), abs(y)): eq += 1
        else: diff.append((k, x, y))
    elif x == y: eq += 1
    else: diff.append((k, x, y))
print(json.dumps(dict(a=sys.argv[1], b=sys.argv[2], leaves=len(keys), compared=eq + len(diff), equal=eq, differ=len(diff), skipped_timing=skipped, only_one_side=only[:20], n_only=len(only),
      by_test={t: sum(1 for d in diff if d[0].split("/")[1] == t) for t in sorted(set(d[0].split("/")[1] for d in diff))}, diffs=[(k, x, y) for k, x, y in diff][:80]), indent=1, default=str))
