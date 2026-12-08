"""Every correlation of the published table with the Rig Creator add-on-on row in place of the add-on-off row."""
import sys, io, contextlib
sys.path.insert(0, "<work>/timing/check")
with contextlib.redirect_stdout(io.StringIO()):
    import recompute as R
a = R.table(R.SUBSETS["all 24"], "ik")
b = R.table(R.SUBSETS["all 24, RC add-on on instead of off"], "ik")
mx = 0
for k in a:
    if k[1] == "partial":
        for kk in a[k]:
            d = abs(a[k][kk] - b[k][kk]); mx = max(mx, d); print(k, kk, round(a[k][kk], 2), round(b[k][kk], 2))
    else:
        for kk in ("time", "tpb"):
            d = abs(a[k][kk] - b[k][kk]); mx = max(mx, d); print(k, kk, round(a[k][kk], 2), round(b[k][kk], 2))
print("max abs change", round(mx, 3))
