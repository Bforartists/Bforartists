"""compare per-bone best FK control, body ranking head and switch list of two result files: python compare_results.py tagA tagB key"""
import json, sys
R = "D:/bfa_spikes_work/7171-measure/results/"
a = json.load(open(R + "%s_%s.json" % (sys.argv[1], sys.argv[3]))); b = json.load(open(R + "%s_%s.json" % (sys.argv[2], sys.argv[3])))
fa, fb = a["analysis"]["fk"], b["analysis"]["fk"]
same = 0; diff = []
for n in fa:
    ca = fa[n]["best"]["ctrl"] if fa[n]["best"] else None; cb = fb.get(n, {}).get("best"); cb = cb["ctrl"] if cb else None
    if ca == cb: same += 1
    else: diff.append((n, ca, cb))
print("bones", len(fa), "same best control", same, "different", len(diff), diff[:6])
print("body", [x["ctrl"] for x in a["analysis"]["body_ranking"][:3]], [x["ctrl"] for x in b["analysis"]["body_ranking"][:3]])
print("switches", len(a["meta"]["switches"]), len(b["meta"]["switches"]), "evals", a["meta"]["cost"]["evaluations"], b["meta"]["cost"]["evaluations"])
