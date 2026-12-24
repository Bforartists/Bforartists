import json,os
b=json.load(open("my/bt/out/results/ab3d_base.json"))["res"]
for n,p in (("build round","my/bt/out/results/ab3d_new.json"),("patched","my/bt/out_patched/results/ab3d_new.json"),("first round's own base vs mine","../results/ab3d_base.json")):
    if not os.path.exists(p): print(n,"not there yet"); continue
    r=json.load(open(p))["res"]; print(n,"drops",len(b),len(r),"limb found",sum(v[0]=="ok" for v in b.values()),"different",sum(b[k]!=r.get(k) for k in b))
import collections
for n,p in (("first round","../results"),("mine","my/bt/out/results"),("patched","my/bt/out_patched/results")):
    for s in ("simple","new","hard"):
        r=json.load(open(p+"/f_%s.json"%s)); c=collections.Counter()
        for x in r:
            k=(x["limb"].split(".")[0]+(" foot" if x["foot"] else "")); c[k+" n"]+=1; c[k+" good0"]+=bool(x.get("good0")); c[k+" good2"]+=bool(x.get("good2")); c[k+" refused"]+=("refused" in x and bool(x["refused"]))
        print(n,s,dict(sorted(c.items())))
