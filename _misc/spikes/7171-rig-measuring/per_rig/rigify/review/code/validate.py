"""Check that rv.py reproduces the saved frozen (V0) and v2 (V1) picks on every deform bone of all nine rigs, and the A strict totals."""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
tot = {"V0": 0, "V1": 0}; lines = []
for k in rv.KEYS:
    t0 = time.time()
    S, names, _ = rv.summaries(k)
    d, _ = rv.load(k)
    d2 = json.load(open(rv.SH + "%s_%s.json" % (rv.V2TAGS[k], k)))
    res = {}
    for vn, order, ref in (("V0", rv.V0, d), ("V1", rv.V1, d2)):
        picks = {}; diff = []
        for b, L in enumerate(S):
            best, q = rv.rank(L, order)
            picks[names[b]] = best["ctrl"] if best else None
            fb = ref["analysis"]["fk"][names[b]]["best"]
            sv = fb["ctrl"] if fb else None
            if sv != picks[names[b]]: diff.append((names[b], sv, picks[names[b]]))
        A, rows = rv.score(k, picks, rv.truth_orig(k))
        tot[vn] += A; res[vn] = (A, len(diff), diff[:3])
    lines.append("%-8s V0 A=%2d bones differing from saved=%d %s | V1 A=%2d differing=%d %s  (%.1fs)" % (k, res["V0"][0], res["V0"][1], res["V0"][2], res["V1"][0], res["V1"][1], res["V1"][2], time.time() - t0))
    print(lines[-1], flush=True)
lines.append("TOTAL V0 %d  V1 %d" % (tot["V0"], tot["V1"]))
print(lines[-1])
open(rv.REV + "results/validate.txt", "w").write("\n".join(lines) + "\n")
