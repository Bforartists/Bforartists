import json,sys,collections
rows=json.load(open(sys.argv[1]))
def tot(s,name):
    f=[r for r in s if "worst2" in r]
    print("%-10s n %4d built-good %4d after %4d ask %3d refused %3d exc %d 3d %d"%(name,len(s),sum(r.get("good0",0) for r in s),sum(r.get("good2",0) for r in s),sum(r["result"]=="ask" for r in s),sum(r["result"]=="refused" for r in s),sum(r["result"]=="exception" for r in s),sum(r["result"]=="3d" for r in s)))
tot([r for r in rows if r["limb"].startswith("arm")],"arm")
tot([r for r in rows if r["limb"].startswith("leg") and not r["foot"]],"leg")
tot([r for r in rows if r["foot"]],"feet")
c=collections.Counter(r.get("reason") for r in rows if r["result"] in("refused","3d","exception")); print(c)
for k in ("clicks",):
    print(k, collections.Counter(len(r[k]) for r in rows if k in r))
bad=collections.defaultdict(list)
for r in rows:
    if "worst2" in r and not r["good2"]: bad[(r["case"],r["limb"],r["seg"])].append(r)
for k,v in bad.items():
    r=v[0]; print(k,len(v),r["worst0"],r["worst2"],r.get("chosen"),r.get("after"),r.get("err2"),r["clicks"],r["ask"])
