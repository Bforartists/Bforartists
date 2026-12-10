# review copy of v5_2/review/scripts/cmp_s2_fixed.py: also reads v5_3/results (labels v53*); argv: <new label> [<base label>, default final = v5.1]
"""the builder's scenario comparison (v5_2/scripts/cmp_s2.py) with the E lines matched by case as well (cmp_s2.py keys E lines by (label, kind, solver): E4 and E4b share
labels and kinds, so E4's lines were compared with E4b's). Reads v5_1/results/s2_final_* (v5.1) and v5_2/results/s2_v52i_* (v5.2), read only. Same flag rule: miss +3 mm, pins +1 mm, free parts +30 mm."""
import json, os, sys
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/puppet-round/")
def load(lab, kind, su):
    f = W + ("v5_1/results/" if lab == "final" else ("v5_3/results/" if lab.startswith("v53") else "v5_2/results/")) + f"s2_{lab}_{kind}/s2_{kind}_{su}.json"
    return json.load(open(f))["results"] if os.path.exists(f) else {}
rows = []
for kind in ("plain", "rigify"):
    for su in ("S", "N", "E"):
        b = load(sys.argv[2] if len(sys.argv) > 2 else "final", kind, su); a = load(sys.argv[1] if len(sys.argv) > 1 else "v52i", kind, su)
        for sc in b:
            if sc in ("E_along", "api"): continue
            idx = {(r.get("case"), r.get("label"), r.get("kind"), r["solver"]): r for r in a.get(sc, [])}
            for x in b[sc]:
                y = idx.get((x.get("case"), x.get("label"), x.get("kind"), x["solver"]))
                if y is not None: rows.append(((kind, x.get("case") or sc, x.get("label"), x.get("kind", ""), x["solver"]), x, y))
f = lambda r: (r["miss_rig_mm"], r["pin_rig_max_mm"], r["free_move_max_mm"])
old = [(k, x, y) for k, x, y in rows if k[-1] == "old"]
print("old solver lines %d, largest difference miss %.4f free %.4f pins %.4f mm" % (len(old), max(abs(f(x)[0] - f(y)[0]) for k, x, y in old), max(abs(f(x)[2] - f(y)[2]) for k, x, y in old), max(abs(f(x)[1] - f(y)[1]) for k, x, y in old)))
pup = [(k, x, y) for k, x, y in rows if k[-1] == "puppet"]; worse = []; better = []
for k, x, y in pup:
    a, b = f(x), f(y)
    if b[0] - a[0] > 3 or b[1] - a[1] > 1 or b[2] - a[2] > 30: worse.append((k, a, b))
    if a[0] - b[0] > 3 or a[1] - b[1] > 1 or a[2] - b[2] > 30: better.append((k, a, b))
print("puppet lines %d, worse %d, better %d" % (len(pup), len(worse), len(better)))
for k, a, b in worse: print("  worse %-6s %-4s %-28s %-9s miss %6.1f -> %6.1f | pins %5.2f -> %5.2f | free %6.1f -> %6.1f" % (k[0], k[1], str(k[2])[:28], k[3], a[0], b[0], a[1], b[1], a[2], b[2]))
for k, a, b in better: print("  better %-6s %-4s %-28s %-9s miss %6.1f -> %6.1f | pins %5.2f -> %5.2f | free %6.1f -> %6.1f" % (k[0], k[1], str(k[2])[:28], k[3], a[0], b[0], a[1], b[1], a[2], b[2]))
