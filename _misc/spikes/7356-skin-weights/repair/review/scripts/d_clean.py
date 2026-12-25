# Issue #7356 review D: is the repaired method equal to today's on meshes that do not fail? Every
# rigify and mixamo test character, at its own place and at the origin, native operator against method.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
H0 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(H0), "methods"))
from rlib import *; import native_repaired as nr
import glob
out = {}
for f in sorted(glob.glob(os.path.join(SPLIT, "rigify__*.blend")) + glob.glob(os.path.join(SPLIT, "mixamo__*.blend"))):
    eng, s = os.path.basename(f)[:-6].split("__")
    for place in ("own place", "origin"):
        V, P, B = character(s, eng, origin=place == "origin")
        if len(V) > 30000: print("skip", s, len(V)); continue
        ob, ao = build(V, P, B); Wn = native(ob, ao)
        ob, ao = build(V, P, B); r = nr.compute_weights(ob, ao); W = weights(ob, ao)
        ob, ao = build(V, P, B); nr.compute_weights(ob, ao, {"centre": True}); Wc = weights(ob, ao)
        A = arrays(ob, ao); X = A[0].astype(float); T = A[1]
        cr = np.linalg.norm(np.cross(X[T[:, 1]] - X[T[:, 0]], X[T[:, 2]] - X[T[:, 0]]), axis=1)
        k = f"{eng} {s} | {place}"
        out[k] = dict(n=len(V), native_empty=int((Wn.sum(1) <= 0).sum()), over1=int((Wn > 1).sum()), dropped=int((cr <= EPS).sum()),
                      vs_native=cmp(W, Wn), vs_native_clamped=cmp(W, np.minimum(Wn, 1)), empty=int((W.sum(1) <= 0).sum()),
                      repairs=r["repairs"], centre_vs_native=cmp(Wc, Wn), pieces=r["pieces"])
        print("@@", k, out[k], flush=True)
save("d_clean%s.json" % ("_patched" if "patched" in sys.argv else ""), out)
