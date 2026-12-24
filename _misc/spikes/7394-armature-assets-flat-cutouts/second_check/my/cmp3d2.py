import json,collections
L=lambda p: json.load(open(p))["res"]
b,n,p=L("../results/ab3d_base.json"),L("../results/ab3d_new.json"),L("my/bt/out_patched/results/ab3d_new.json")
for t,x,y in (("first round base/new",b,n),("first round new/patched",n,p),("base/patched",b,p)):
    d=[k for k in x if x[k]!=y.get(k)]
    print(t,len(d),collections.Counter(k.split("|")[0] for k in d).most_common(5),collections.Counter((x[k][0],y[k][0]) for k in d))
    for k in d[:4]: print("   ",k,str(x[k])[:260],"\n      ->",str(y[k])[:260])
    e=[k for k in d if x[k][0]=="ok" or y[k][0]=="ok"]; print("   differing with a limb found on either side",len(e))
    for k in e[:3]: print("   ",k,str(x[k])[:300],"\n      ->",str(y[k])[:300])
