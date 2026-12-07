"""Claim 6: score the Rigify human on the ORG bones instead of the DEF twins, and show why each joint differs."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv, rules, truths
k = "rigify"; d, _ = rv.load(k)
t = rv.truth_orig(k)
org = {j: t[j]["bone"] for j in rv.JOINTS}
lines = []
for tr in ("orig", "rev"):
    for n in ("V0 frozen", "V1 shape first", "P1 parent rule on V1"):
        c = rules.BASE[n]; p = rules.picks(k, c)
        A_def, rows_def = rv.score(k, p, truths.get(tr, k))
        A_org, rows_org = rv.score(k, p, truths.get(tr, k), bone_override=org)
        lines.append("truth %-4s %-24s DEF %d  ORG %d" % (tr, n, A_def, A_org))
        for (j, tb, acc, mc, ok, v), (_, tbo, _, mco, oko, _) in zip(rows_def, rows_org):
            if ok != oko or mc != mco: lines.append("     %-8s truth %-28s DEF %-16s %s | ORG %-16s %s" % (j, acc, mc, ok, mco, oko))
# why: qualifying list for ORG-shoulder.L and DEF-shoulder.L
S, names, par2 = rv.summaries(k)
ix = {n: i for i, n in enumerate(names)}
for bn in ("DEF-shoulder.L", "ORG-shoulder.L", "DEF-spine.003", "ORG-spine.003"):
    best, q = rv.rank(S[ix[bn]], rv.V0)
    lines.append("\n%s  tracked parent %s  children %s" % (bn, names[d["meta"]["deform"][ix[bn]]["parent"]] if d["meta"]["deform"][ix[bn]]["parent"] >= 0 else None,
                 [names[i] for i, x in enumerate(d["meta"]["deform"]) if x["parent"] == ix[bn]]))
    for s in q[:6]:
        lines.append("    %-16s st%d ratio %.2f pivot %5.1f mm carries %s rigid_frac %.2f n_kids %d channels %s nmoved %d" % (s["ctrl"], s["state"], s["ratio"], 1000 * s["pivot"], s["carries"], s["rigid_frac"], s["n_kids"], s["channels"], s["nmoved"]))
txt = "\n".join(lines); print(txt); open(rv.REV + "results/org_vs_def.txt", "w").write(txt + "\n")
