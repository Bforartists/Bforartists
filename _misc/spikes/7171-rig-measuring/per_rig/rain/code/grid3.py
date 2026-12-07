import sys; sys.path.insert(0,'.')
import rank, lab, random, itertools
names=[k for t,k in lab.RIGS]
cache={}
def ev(order):
    if order in cache: return cache[order]
    a=[rank.score(t,k,rank.lex(order))[0] for t,k in lab.RIGS]; cache[order]=a; return a
feats=["shape","ik","carry","pivot_good","dof","mixed","nmoved","gate","nall","depth","state","ndef","vis","onchain"]
tail=["pivotv","ratio"]
base=rank.ORD_V2.split(",")
base=base[:7]+["gate"]+base[7:]
b0=ev(",".join(base)); print("base",b0,sum(b0[:8]),b0[8])
# local search: move one feature to any position, accept if non-rain total >= base nonrain and rain better, or total better
best=(sum(b0[:8]),b0[8],base)
cur=base
improved=True
allf=set(feats)
def full(o): 
    rest=[f for f in feats if f not in o]
    return o  # others absent
seen=set()
def neighbors(o):
    for i in range(len(o)):
        x=o[:i]+o[i+1:]
        for j in range(len(x)+1):
            if j!=i: yield x[:j]+[o[i]]+x[j:]
    for f in feats:
        if f not in o:
            for j in range(len(o)+1): yield o[:j]+[f]+o[j:]
    for i in range(len(o)):
        yield o[:i]+o[i+1:]
results=[]
for it in range(3):
    cand=[]
    for n in neighbors(cur):
        s=",".join(n)
        if s in seen: continue
        seen.add(s); a=ev(s)
        cand.append((sum(a[:8]),a[8],n,a))
    # lexicographic: first non-rain total (no loss), then rain
    base_nr=sum(ev(",".join(cur))[:8])
    ok=[c for c in cand if c[0]>=base_nr]
    ok.sort(key=lambda c:(-c[1],-c[0]))
    if not ok or ok[0][1]<=ev(",".join(cur))[8]: break
    cur=ok[0][2]; print("iter",it,ok[0][3],",".join(cur))
    results.append(ok[0])
print("final",",".join(cur),ev(",".join(cur)))
