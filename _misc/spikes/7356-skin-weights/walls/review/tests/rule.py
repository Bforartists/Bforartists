# What it is: the bench's decision rule per case and per character, from stored results; any system Python (issue #7356). Must never: change results.
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import percase as P
R, refname, bad = sys.argv[1], sys.argv[2], sys.argv[3]; cases = sorted(f[:-5] for f in os.listdir(os.path.join(R, bad)) if f.endswith(".json"))
def vals(m, c):
    d = P.get(m, c)
    if not d or "review" not in d or d["static"]["points_without_weight_pct"] >= 10: return None
    v, p = d["review"], d["wrong_part"]["pairs"]; leg = max([p[k]["mean"] for k in p if k.startswith("other_leg")] or [0])
    return d["subject"], {"dead": v["dead_joints"], "unrelated": 100 * v["wrong_unrelated_mean"], "digit": 100 * p.get("neighbour_digit", {}).get("mean", 0), "leg": 100 * leg, "repaint": v["points_to_repaint_pct"], "borders": v["hard_border_pct"] or 0}
lim = {"dead": 0.5, "unrelated": .02, "digit": .05, "leg": .02, "repaint": .1, "borders": .1}; by = {}
for c in cases:
    a, b = vals(refname, c), vals(bad, c)
    if a is None or b is None: continue
    lost = [k for k in lim if b[1][k] > a[1][k] + lim[k]]; by.setdefault(a[0], []).append((c, lost))
ok = sum(not l for v in by.values() for _, l in v); print(bad, "against", refname, "passes the rule on", ok, "of", sum(map(len, by.values())), "cases")
for s, v in by.items(): print("  ", s, {c: "+".join(l) or "pass" for c, l in v})
