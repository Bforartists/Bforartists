"""RV65: which top-level sections hold the numeric differences (> 1e-9 rel) between two headless json files; and the largest difference outside timing-named leaves. python cmp_sections.py A B"""
import json, sys, re, collections
def flat(o, p="", out=None):
    out = {} if out is None else out
    if isinstance(o, dict):
        for k, v in o.items(): flat(v, p + "/" + str(k), out)
    elif isinstance(o, list):
        for i, v in enumerate(o): flat(v, p + "[%d]" % i, out)
    else: out[p] = o
    return out
A = flat(json.load(open(sys.argv[1]))); B = flat(json.load(open(sys.argv[2])))
num = [k for k in A if k in B and isinstance(A[k], (int, float)) and not isinstance(A[k], bool) and isinstance(B[k], (int, float)) and not isinstance(B[k], bool)]
dif = [k for k in num if abs(A[k] - B[k]) > 1e-9 * max(1.0, abs(A[k]), abs(B[k]))]
TIME = re.compile(r"ms|_s\b|seconds|time|tick|budget|rounds|substep|steps|calls|n_|count|settle|polish|pending|series|solved|events|median|worst_step|per_|fps|rate|latency", re.I)
c = collections.Counter(k.split("/")[1] for k in dif); print("sections:", dict(c))
nt = [k for k in dif if not TIME.search(k)]
print("numeric diffs whose leaf name is not timing-like:", len(nt))
for k in sorted(nt, key=lambda k: -abs(A[k] - B[k]))[:15]: print("  ", k, A[k], "->", B[k])
