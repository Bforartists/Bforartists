import sys, json; sys.path.insert(0,'.')
import lab, numpy as np, collections, measure_v3 as M3, copy
d,arr=lab.get("heldF","rain"); meta=d["meta"]; R=meta["responses"]
# --- P2: drop the negative-sign retries (the 14 records that only moved with sign -1)
neg=[i for i,r in enumerate(R) if r["sign"]==-1]
print("neg-sign records:",[(R[i]["ctrl"],R[i]["kind"],R[i]["axis"],R[i]["state"]) for i in neg])
# --- P3: which controls are live in state 1 but not 0 ; soundness of candidate set = live0 + switch owners + descendants
live=collections.defaultdict(set)
for r in R:
    if r["moved"]: live[r["state"]].add(r["ctrl"])
new1=live[1]-live[0]; lost1=live[0]-live[1]
print("live0",len(live[0]),"live1",len(live[1]),"newly live in state1",len(new1),"lost in state1",len(lost1))
ab={b["name"]:b for b in meta["all_bones"]}
kids=collections.defaultdict(list)
for n,b in ab.items():
    if b["parent"]: kids[b["parent"]].append(n)
def desc(n):
    out=[];st=[n]
    while st:
        x=st.pop(); 
        for k in kids[x]: out.append(k); st.append(k)
    return out
owners=set()
for s in meta["switches"]:
    if s.get("changes_influence") and s["kind"]=="prop":
        for it in s["influences"]: owners.add(it[0])
print("constraint owners of switched influences:",len(owners))
cand1=set(live[0])|owners
for o in owners:
    cand1|=set(desc(o)); p=ab[o]["parent"]
    while p: cand1.add(p); p=ab[p]["parent"]
print("candidate set for state-1 pass:",len(cand1),"of",len({c['name'] for c in meta['controls']}),"; newly-live covered:",len(new1&cand1),"/",len(new1),"missing:",sorted(new1-cand1)[:10])
# also: dead-in-0, dead-in-1 controls count
allc={c["name"] for c in meta["controls"]}
print("never live in 0/1:",len(allc-live[0]-live[1]))
# evals if pass1 restricted
recs1=[r for r in R if r["state"]==1]; per={}
for r in recs1: per.setdefault(r["ctrl"],0); per[r["ctrl"]]+=1
n1=sum(v for c,v in per.items() if c in cand1)
print("state1 records restricted:",n1,"of",len(recs1))
