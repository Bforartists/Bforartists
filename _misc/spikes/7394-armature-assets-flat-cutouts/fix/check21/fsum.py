import json,sys
for w,d in (("first round","../results"),("mine","my/bt/out/results"),("patched","my/bt/out_patched/results")):
    for s in ("simple","new","hard"):
        try: r=json.load(open(d+"/f_%s.json"%s))
        except Exception as e: print(w,s,e); continue
        print(w,s,type(r).__name__,len(r), (str(r[0]) if isinstance(r,list) else str(list(r.items())[0]))[:300])
