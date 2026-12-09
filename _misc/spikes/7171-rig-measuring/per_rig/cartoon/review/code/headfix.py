"""Reviewer: principled fixes for 'torso beats head' (claim 7), tested on all nine rigs. Output results/headfix.txt"""
import rk
EX = dict(extra=lambda f, b, s: dict(nout=s["n_out"], fout=round(s["n_out"] / max(1, s["nmoved"]), 3), carryfull=0 if s["rigid_frac"] >= 0.95 else 1))
TAIL = "nall,depth,state,pivotv,ratio"
RULES = {
    "RC (as claimed)": rk.RC,
    "RD (doll)": rk.RD,
    "RDp (RD, present after pivot)": "ik,carry,pivot,present,mixed,shape,dof,nmoved," + TAIL,
    "suggested: present,ik,carryfull,nmoved (fewest bones among full carriers)": "present,ik,carryfull,nmoved,carry,pivot,dof,mixed,shape," + TAIL,
    "present,ik,carry,nmoved,pivot,...": "present,ik,carry,nmoved,pivot,dof,mixed,shape," + TAIL,
    "present,ik,carry,nout,pivot,... (fewest moved outside the joint subtree)": "present,ik,carry,nout,pivot,dof,mixed,nmoved,shape," + TAIL,
    "present,ik,carry,fout,pivot,...": "present,ik,carry,fout,pivot,dof,mixed,nmoved,shape," + TAIL,
    "present,ik,carry,mixed,pivot,...": "present,ik,carry,mixed,pivot,dof,nmoved,nall,shape,depth,state,pivotv,ratio",
    "RD with nout before pivot": "ik,carry,nout,pivot,mixed,shape,dof,nmoved," + TAIL,
    "RDp with nout before pivot": "ik,carry,nout,pivot,present,mixed,shape,dof,nmoved," + TAIL,
    "RDp with mixed before pivot": "ik,carry,mixed,pivot,present,shape,dof,nmoved," + TAIL,
}
lines = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s); lines.append(s)
P("%-74s" % "rule", " ".join("%7s" % k[:7] for k in rk.RIGS), "  all9  cartoon head pick")
base = {k: rk.score(k, rk.RC)[1] for k in rk.RIGS}
for nm, o in RULES.items():
    sc = {k: rk.score(k, o, scen=EX) for k in rk.RIGS}
    head = [r for r in sc["cartoon"][1] if r[0] == "head"][0][2]
    P("%-74s" % nm, " ".join("%7d" % sc[k][0] for k in rk.RIGS), "  %d   %s" % (sum(v[0] for v in sc.values()), head))
    ch = []
    for k in rk.RIGS:
        for (j, t, a, oka), (_, _, b, okb) in zip(base[k], sc[k][1]):
            if oka != okb: ch.append("%s/%s %s(%s->%s)" % (k, j, "+" if okb else "-", a, b))
    P("      vs RC: " + ("; ".join(ch) if ch else "no change"))
open(rk.OUT + "headfix.txt", "w").write("\n".join(lines) + "\n")
