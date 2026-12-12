# RK1: rawcmp.py <labA> <labB>  array-by-array identity of the T01-T17 battery raw frames (plain and Rigify); time fields (t0, t1, ms) are reported apart
import sys, numpy as np
a, b = sys.argv[1:3]; tot = same = 0; diff = {}
for rg in ("plain", "rigify"):
    A = np.load("out/%s/raw_%s_v53_%s.npz" % (a, rg, rg)); B = np.load("out/%s/raw_%s_v53_%s.npz" % (b, rg, rg))
    assert sorted(A.files) == sorted(B.files), "key sets differ"
    for k in A.files:
        tot += 1
        if A[k].shape == B[k].shape and np.array_equal(A[k], B[k]): same += 1
        else: diff.setdefault(k.split("##")[1], []).append(k.split("##")[0])
print("%s vs %s: %d of %d arrays identical" % (a, b, same, tot))
for f, ks in sorted(diff.items()): print("  field %-10s differs in %d drags" % (f, len(ks)))
