# Issue #7356: point by point, repaired against today's weights on every bench case. Reads results only.
import json, os, sys, glob
import numpy as np

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")
out = {}
for f in sorted(glob.glob(os.path.join(R, "bench", "native_auto", "*.npz"))):
    case = os.path.basename(f)[:-4]
    row = {}
    a = np.load(f)
    A = {(int(v), int(b)): float(w) for v, b, w in zip(a["vi"], a["bi"], a["w"])}
    for label, folder in (("on_failure", os.path.join(R, "bench", "native_repaired")),
                          ("every_piece", os.path.join(R, "bench_always_native_repaired"))):
        g = os.path.join(folder, case + ".npz")
        if not os.path.exists(g):
            continue
        b = np.load(g)
        B = {(int(v), int(x)): float(w) for v, x, w in zip(b["vi"], b["bi"], b["w"])}
        d = [abs(A.get(k, 0) - B.get(k, 0)) for k in set(A) | set(B)]
        row[label] = dict(max=round(max(d, default=0), 4), over01=int(sum(x > 0.01 for x in d)),
                          native_empty=not A)
    out[case] = row
    print(case, row)
json.dump(out, open(os.path.join(R, "bench_compare.json"), "w"), indent=1)
