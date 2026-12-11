import numpy as np, sys, json
a = np.load(sys.argv[1]); b = np.load(sys.argv[2]); bad = 0
ka, kb = set(a.files), set(b.files)
print("keys", len(ka), len(kb), "only a", len(ka - kb), "only b", len(kb - ka))
for k in sorted(ka & kb):
    x, y = a[k], b[k]
    if x.shape != y.shape or (x.dtype.kind in "fiu" and not np.array_equal(x, y, equal_nan=True)): bad += 1; print("DIFF", k, x.shape, y.shape, (np.nanmax(np.abs(x.astype(float) - y.astype(float))) if x.shape == y.shape else None))
print("arrays compared", len(ka & kb), "different", bad)
