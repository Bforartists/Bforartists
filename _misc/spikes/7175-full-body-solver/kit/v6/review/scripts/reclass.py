"""REVIEW v6: pops re-counted from the raw per-frame arrays of dh.py (raw_*.npz). python reclass.py <label> [...]
official: frame jump (non-dragged joints) > max(5 x mouse, 3 mm) with mouse <= 50, or rotation > 4 deg with mouse <= 10 (the builder's rule)
strict:   jump > max(5 x mouse, 10 mm) with mouse <= 50, or rotation > 10 deg with mouse <= 10 (what an animator sees as a jump)
deg-only: official pops that pass only by the 4 deg rule (no jump over max(5 x mouse, 3 mm))
in reach = miss < 10 mm. Rows per rig; --task prints per task drag."""
import sys, glob, os, collections
import numpy as np
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v6/review/out")
labels = [a for a in sys.argv[1:] if not a.startswith("--")]; PT = "--task" in sys.argv
RIGS = ["plain", "rigify", "arp", "mixamo", "cloudrig", "rigcreator", "dog"]


def classify(z, key):
    kind = z[key + "##kind"]; j = z[key + "##jump"]; dg = z[key + "##deg"]; m = np.where(kind == 1, z[key + "##mouse"], z[key + "##djmove"]); miss = z[key + "##miss"]
    lim50 = (kind != 1) | (m <= 50)
    off = lim50 & ((j > np.maximum(5 * m, 3.0)) | ((m <= 10) & (dg > 4.0)))
    strict = lim50 & ((j > np.maximum(5 * m, 10.0)) | ((m <= 10) & (dg > 10.0)))
    degonly = off & ~(lim50 & (j > np.maximum(5 * m, 3.0)))
    inr = miss < 10.0
    return dict(off=int((off & inr).sum()), strict=int((strict & inr).sum()), degonly=int((degonly & inr).sum()), strict_mm=float(j[strict & inr].sum()), worst=float(j[off & inr].max()) if (off & inr).any() else 0.0)


print("| rig | run | official in reach | of which only by the 4 deg rule | strict in reach | strict sum mm | worst in-reach mm |"); print("|---|---|---|---|---|---|---|")
for rg in RIGS:
    for lb in labels:
        f = glob.glob("%s/%s/raw_%s_*.npz" % (RV, lb, rg))
        if not f: continue
        z = np.load(f[0]); keys = sorted(set(k.split("##")[0] for k in z.files))
        tot = collections.Counter(); per = {}
        for k in keys:
            c = classify(z, k); per[k] = c
            for a, b in c.items():
                if a == "worst": tot[a] = max(tot[a], b)
                else: tot[a] += b
        print("| %s | %s | %d | %d | %d | %.0f | %.0f |" % (rg, lb, tot["off"], tot["degonly"], tot["strict"], tot["strict_mm"], tot["worst"]))
        if PT:
            for k, c in per.items():
                if c["off"] or c["strict"]: print("    ", k, c)
