"""Reviewer: joint-by-joint comparison of the cartoon rule (RC) and the doll rule (RD), and combinations. Output -> results/compare.txt"""
import rk, json
OUT = rk.OUT
RULES = {
    "V0 frozen": rk.V0, "V2 shape first": rk.V2, "RC cartoon (present first)": rk.RC, "RD doll": rk.RD,
    "RC+RD present first then doll order": "present," + rk.RD,
    "RD with present after pivot": "ik,carry,pivot,present,mixed,shape,dof,nmoved,nall,depth,state,pivotv,ratio",
    "RD with present after mixed (replaces shape)": "ik,carry,pivot,mixed,present,dof,nmoved,nall,depth,state,pivotv,ratio",
    "RD with present right before shape": "ik,carry,pivot,mixed,present,shape,dof,nmoved,nall,depth,state,pivotv,ratio",
    "RC2 investigator R2 (shape before nmoved)": "present,ik,carry,pivot,dof,mixed,shape,nmoved,nall,depth,state,pivotv,ratio",
}
lines = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s); lines.append(s)
P("A strict per rig (22 joints each)")
P("%-46s" % "rule", " ".join("%7s" % k[:7] for k in rk.RIGS), "  all9")
res = {}
for nm, o in RULES.items():
    sc = {k: rk.score(k, o) for k in rk.RIGS}; res[nm] = sc
    P("%-46s" % nm, " ".join("%7d" % sc[k][0] for k in rk.RIGS), "  %d" % sum(v[0] for v in sc.values()))
P("\nfree joints (truth control None and joint has no bone of its own, counted right whatever the ranking):")
for k in rk.RIGS:
    f = rk.load(k); fr = [j for j, m in f["jm"].items() if (m["virtual"] or m["bone"] is None) and m["truth"] is None]
    nonebone = [j for j, m in f["jm"].items() if m["bone"] is None]
    tnone = [j for j, m in f["jm"].items() if m["truth"] is None and not m["virtual"]]
    P("  %-8s free %s | truth bone unmapped %s | truth ctrl None with own bone %s" % (k, fr, nonebone, tnone))
P("\njoint-by-joint: RC vs RD (only joints where they differ)")
for k in rk.RIGS:
    a = res["RC cartoon (present first)"][k][1]; b = res["RD doll"][k][1]
    for (j, t, mc, ok), (_, _, md, okd) in zip(a, b):
        if mc != md: P("  %-8s %-8s truth %-22s RC %-24s%s RD %-24s%s" % (k, j, t, mc, " ok" if ok else " --", md, " ok" if okd else " --"))
P("\nmisses common to both RC and RD:")
for k in rk.RIGS:
    a = res["RC cartoon (present first)"][k][1]; b = res["RD doll"][k][1]
    both = [(j, t, mc) for (j, t, mc, ok), (_, _, md, okd) in zip(a, b) if not ok and not okd]
    P("  %-8s %d: %s" % (k, len(both), ", ".join("%s(truth %s, RC %s)" % x for x in both)))
open(OUT + "compare.txt", "w").write("\n".join(lines) + "\n")
