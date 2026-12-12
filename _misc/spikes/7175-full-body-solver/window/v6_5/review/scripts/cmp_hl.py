"""RV65: compare two headless_<kind>.json files leaf by leaf. python cmp_hl.py A.json B.json [label]
Prints every boolean / string leaf that differs, the leaves present on one side only, and the count of numeric leaves that differ (> 1e-9 relative)."""
import json, sys
def flat(o, p="", out=None):
    out = {} if out is None else out
    if isinstance(o, dict):
        for k, v in o.items(): flat(v, p + "/" + str(k), out)
    elif isinstance(o, list):
        for i, v in enumerate(o): flat(v, p + "[%d]" % i, out)
    else: out[p] = o
    return out
A = flat(json.load(open(sys.argv[1]))); B = flat(json.load(open(sys.argv[2]))); lab = sys.argv[3] if len(sys.argv) > 3 else ""
bs = [k for k in A if k in B and isinstance(A[k], (bool, str)) or (k in B and isinstance(B[k], (bool, str)))]
bs = sorted(set(k for k in A if k in B and (isinstance(A[k], (bool, str, type(None))) or isinstance(B[k], (bool, str, type(None))))))
dif = [k for k in bs if A[k] != B[k]]
only = sorted(set(A) ^ set(B))
num = [k for k in A if k in B and isinstance(A[k], (int, float)) and not isinstance(A[k], bool) and isinstance(B[k], (int, float)) and not isinstance(B[k], bool)]
ndif = [k for k in num if abs(A[k] - B[k]) > 1e-9 * max(1.0, abs(A[k]), abs(B[k]))]
print("== %s  bool/str leaves %d, differ %d; one side only %d; numeric %d, differ %d" % (lab, len(bs), len(dif), len(only), len(num), len(ndif)))
for k in dif: print("  DIFF", k, repr(A[k])[:80], "->", repr(B[k])[:80])
for k in only[:40]: print("  ONLY", "A" if k in A else "B", k)
if len(only) > 40: print("  ... %d more one-side leaves" % (len(only) - 40))
for k in ("/10_worst_return_error_mm", "/8_worst_rig_moved_by_the_switch_itself_mm"):
    if k in A or k in B: print("  KEY", k, A.get(k), "->", B.get(k))
