import json,glob,sys
labs=sys.argv[1].split(","); rig=sys.argv[2] if len(sys.argv)>2 else "rigify"
def L(lab): return json.load(open(glob.glob("../results/%s/r_*_%s.json"%(lab,rig))[0]))
def stat(d):
    out={}
    for t in d["tasks"]:
        k=t["task"][:3]+t["route"]
        out[k]=(sum(x["pops_in_reach"] for x in t["drags"]),max(x["pop_max_in_reach"] for x in t["drags"]),max(x["miss_release_mm"] for x in t["drags"]))
    return out
rs=[stat(L(l)) for l in labs]; ks=list(rs[-1].keys())
print("%-6s"%"task"," ".join("%-18s"%l for l in labs))
for k in ks: print("%-6s"%k," ".join("%-18s"%("%d/%.0f/%.0f"%r[k] if k in r else "-") for r in rs))
tot=lambda r:(sum(v[0] for v in r.values() ),round(max(v[1] for v in r.values())),round(sum(v[2] for v in r.values())))
print("total (in-reach pops, worst pop, sum of misses):"," ".join("%s %s"%(l,tot({k:v for k,v in r.items() if k in ks})) for l,r in zip(labs,rs)))
