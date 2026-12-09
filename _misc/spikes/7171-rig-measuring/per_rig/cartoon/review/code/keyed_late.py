"""Reviewer: 'keyed in an action' as a LATE tie-break instead of a first key. Appends to results/keyed.txt"""
import rk, json
def ks(k):
    d = json.load(open(rk.OUT + "probe_%s.json" % k)); S = set()
    for a in d["actions"]: S |= set(a["keyed"])
    return S
out = ["\nkeyed as a late tie-break:"]
for pos, o in (("after pivot RC", "present,ik,carry,pivot,keyed,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio"), ("before nmoved RC", "present,ik,carry,pivot,dof,mixed,keyed,nmoved,nall,shape,depth,state,pivotv,ratio"), ("after mixed RD", "ik,carry,pivot,mixed,keyed,shape,dof,nmoved,nall,depth,state,pivotv,ratio")):
    sc = []
    for k in rk.RIGS:
        S = ks(k); sc.append(rk.score(k, o, scen=dict(extra=lambda f, b, s, S=S: dict(keyed=0 if s["ctrl"] in S else 1)))[0])
    out.append("  %-18s %s %d" % (pos, sc, sum(sc)))
print("\n".join(out)); open(rk.OUT + "keyed.txt", "a").write("\n".join(out) + "\n")
