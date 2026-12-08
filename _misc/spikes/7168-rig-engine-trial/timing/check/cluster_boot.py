"""Bootstrap over engines (6 clusters) instead of rows, because rows of one engine are not independent.
python cluster_boot.py"""
import sys, io, contextlib
import numpy as np
sys.path.insert(0, "<work>/timing/check")
with contextlib.redirect_stdout(io.StringIO()):
    import recompute as R
F, M, md = R.F, R.M, R.md
ids = R.ALL
eng = sorted(set(F[r]["engine"] for r in ids))
rng = np.random.default_rng(11)
out = {k: [] for k in ("hops~tpb upd", "drv~tpb upd", "hops|bones upd", "drv|bones upd", "hops|bones,drv upd", "drv|bones,hops upd")}
for _ in range(3000):
    pick = rng.choice(eng, len(eng))
    s = [r for e in pick for r in ids if F[r]["engine"] == e]
    if len(set(F[r]["hops"] for r in s)) < 3:
        continue
    t = [md(M[r]["ik"]["full"]) for r in s]
    b = [F[r]["bones"] for r in s]
    h = [F[r]["hops"] for r in s]
    d = [F[r]["drv"] for r in s]
    tpb = [x / y for x, y in zip(t, b)]
    vals = {"hops~tpb upd": R.sp(h, tpb), "drv~tpb upd": R.sp(d, tpb), "hops|bones upd": R.partial_sp(h, t, b),
            "drv|bones upd": R.partial_sp(d, t, b), "hops|bones,drv upd": R.partial_sp(h, t, [b, d]),
            "drv|bones,hops upd": R.partial_sp(d, t, [b, h])}
    for k, v in vals.items():
        if v == v:
            out[k].append(v)
for k, v in out.items():
    print(k, "engine-bootstrap 95%%: [%.2f, %.2f]  n=%d" % (np.percentile(v, 2.5), np.percentile(v, 97.5), len(v)))
