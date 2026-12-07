import sys; sys.path.insert(0,'.')
import rank, lab
def pick(T, min0):
    a=T["ana"]; ci=T["meta"] and {c["name"]:c for c in T["meta"]["controls"]}
    bl=[b for b in a["body_all"] if b["per_state"].get("0",0.0)>=min0]
    if not bl: return None
    mx=max(b["frac_union"] for b in bl)
    big=[e for e in bl if e["frac_union"]>=0.9*mx and e["frac_union"]>0]
    big.sort(key=lambda e:(e["n_all_moved"], e["depth"], 0 if ci.get(e["ctrl"],{}).get("custom_shape") else 1))
    return big[0]["ctrl"]
for min0 in (0.0,0.05,0.1,0.15,0.3):
    res=[]
    for t,k in lab.RIGS:
        T=rank.T(t,k); tr,body=lab.TR.load(k)
        p=pick(T,min0); res.append((k,p,p==body[0]))
    print("min0",min0,"correct",sum(r[2] for r in res),[ (r[0],r[1]) for r in res if not r[2]])
