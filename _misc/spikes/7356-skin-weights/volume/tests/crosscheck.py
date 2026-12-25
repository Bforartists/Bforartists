# What it is: check the own solver against a direct sparse solve (issue #7356). Runs in a SYSTEM Python with
# scipy, outside the method; the method itself never imports scipy.
# Must never: become part of the method.
import os, json
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = os.path.join(ROOT, "tmp")
d = np.load(os.path.join(T, "system.npz"))
nb, w, diag, b = d["nb"], d["w"], d["diag"], d["b"].astype(float)
n = len(diag)
row = np.repeat(np.arange(n), 6)
col, val = nb.ravel(), w.ravel().astype(float)
ok = (col < n) & (val > 0)
A = (sp.diags(diag.astype(float)) - sp.csr_matrix((val[ok], (row[ok], col[ok])), (n, n))).tocsc()
exact = splu(A).solve(b)
out = {"unknowns": n, "symmetric_error": float(abs(A - A.T).max()),
       "direct_sum_error": float(np.abs(exact.sum(1) - 1).max()),
       "direct_range": [float(exact.min()), float(exact.max())]}
for f in sorted(os.listdir(T)):
    if f.startswith("x_"):
        x = np.load(os.path.join(T, f))
        out[f[2:-4]] = {"max_error": float(np.abs(x - exact).max()), "mean_error": float(np.abs(x - exact).mean())}
print(json.dumps(out, indent=1))
json.dump(out, open(os.path.join(ROOT, "results", "crosscheck.json"), "w"), indent=1)
