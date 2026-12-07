"""Claim 5: visibility as a ranking key. For each rig: how many truth controls are visible (enabled collection and not hidden), shaped, 'presented'
(shaped OR visible); and A strict with each key put first, on the frozen order and on the published v2 order. Truth as in truth.py."""
import sys; sys.path.insert(0, ".")
import rv
lines = []
lines.append("rig        n_truth  visible  shaped  presented  | candidates: n  vis  presented   (candidates = qualifying (ctrl,state) over the truth bones)")
for t, k in rv.RIGS:
    T = rv.table(t, k); ci = {c["name"]: c for c in T["meta"]["controls"]}; truth, _ = rv.truth_rows(k)
    tcs = [v["ctrl"] for v in truth.values() if v["ctrl"]]
    def vis(n): c = ci.get(n, {}); return bool(c.get("visible_collections") and not c.get("hide"))
    def shp(n): return bool(ci.get(n, {}).get("custom_shape"))
    nv = sum(vis(n) for n in tcs); ns = sum(shp(n) for n in tcs); npr = sum(vis(n) or shp(n) for n in tcs)
    allc = set()
    for j, v in truth.items():
        tb, _ = rv.S.map_truth_bone(T["meta"], v["bone"])
        for f in T["fk"].get(tb, []): allc.add(f["ctrl"])
    lines.append("%-10s %4d %8d %7d %9d     | %5d %4d %5d" % (k, len(tcs), nv, ns, npr, len(allc), sum(vis(n) for n in allc), sum(vis(n) or shp(n) for n in allc)))
# add a 'pres' feature on the fly
for t, k in rv.RIGS:
    T = rv.table(t, k); ci = {c["name"]: c for c in T["meta"]["controls"]}
    for L in T["fk"].values():
        for f in L: f["pres"] = 0 if (f["vis"] == 0 or f["shape"] == 0) else 1
lines.append("\nA strict per rig (mixamo rigify sky jack jill cartoon doll mrb rain)")
for name, o in (("V0 frozen", rv.ORD_V0), ("V2 published", rv.ORD_V2)):
    for lab, oo in (("base", o), ("vis first", "vis," + o), ("vis last-but-ratio", o.replace(",ratio", ",vis,ratio")), ("presented first", "pres," + o)):
        r = [rv.score(t, k, rv.lex(oo))[0] for t, k in rv.RIGS]
        lines.append("%-14s %-20s %s dev %d held %d all %d" % (name, lab, r, sum(r[:3]), sum(r[3:]), sum(r)))
open(rv.OUT + "c5_vis.txt", "w").write("\n".join(lines)); print("\n".join(lines))
