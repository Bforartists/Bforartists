"""Judge every arm/leg drop again from the stored joints: the arm's third joint (wrist) against the reference wrist (the sweep compared the hand tip).
python rejudge.py <root> <base> <new>"""
import json,sys,collections
M=sys.argv[1]; S={s["id"]:s for s in json.load(open(M+"/local/subjects/subjects.json"))}
def D(a,b): return sum((x-y)**2 for x,y in zip(a,b))**.5
def lerp(a,b,t): return [x+(y-x)*t for x,y in zip(a,b)]
def tipof(t): return t["tip"] if t["tip"] else [2*m-r for m,r in zip(t["mid"],t["root"])]
def judge(r,fix=True):
    if r.get("error"): return ("err",)
    o=r.get("outcome")
    if o in("refused","read as flat"): return("ref",)
    if o=="no truth" or not r.get("joints"): return None
    s=S[r["id"]]; H=s["height"]; T=s["truth"]; t=T[r["target"]]; J=r["joints"]
    root,mid=J[0],J[1]; tip=J[2] if (len(J)>=3 and (fix or r["target"].startswith("leg"))) else J[-1]
    d=lambda a,b:D(a,b)/H; tt=tipof(t)
    fwd=d(root,t["root"])+d(tip,tt); bwd=d(tip,t["root"])+d(root,tt); mine=min(fwd,bwd)
    for k,t2 in T.items():
        if k==r["target"]: continue
        x=min(d(root,t2["root"])+d(tip,tipof(t2)),d(tip,t2["root"])+d(root,tipof(t2)))
        if x<mine-.05: return("wrong",)
    if fwd>bwd: return("wrong",)
    return("ok",d(root,t["root"]),d(mid,t["mid"]),d(tip,tt) if t["tip"] else 0)
def c5(j,a,b):
    if j is None: return None
    if j[0]!="ok": return j[0]
    return "right" if j[1]<=a and j[2]<=a and j[3]<=b else "off"
if __name__=="__main__":
    for f in sys.argv[2:]:
        R=[json.loads(l) for l in open(f)]; R=[r for r in R if r["scen"] in("new","spine","handleg") and r["target"]!="spine"]
        print("\n##",f.split("/")[-1])
        for fix in(False,True):
            for a,b in((.09,.12),(.05,.07),(.05,.05),(.03,.03)):
                for h in("tune","hold"):
                    c=collections.Counter(); o=collections.Counter()
                    for r in R:
                        if S[r["id"]]["half"]!=h: continue
                        k=c5(judge(r,fix),a,b)
                        if k: c[k]+=1; o[k]+= (r.get("built") and not r.get("adjust")) or 0
                    n=sum(c.values()); print("wrist" if fix else "handtip",a,b,h,n,{k:"%d %.0f%%"%(v,100*v/n) for k,v in sorted(c.items())},"| at once",dict(o))
        print("kinds with the wrist, 9/12 and 5/5; at once: right at 5/5 of")
        for k in sorted({s["kind"] for s in S.values()}):
            for h in("tune","hold"):
                x=[r for r in R if S[r["id"]]["kind"]==k and S[r["id"]]["half"]==h and judge(r)]
                if not x: continue
                n=len(x); on=[r for r in x if r.get("built") and not r.get("adjust")]
                q=lambda rr,a,b:sum(c5(judge(r),a,b)=="right" for r in rr)
                parts=" ".join("%s %.0f/%.0f"%(p,*(100*q([r for r in x if r["target"].startswith(p)],a,b)/max(1,sum(r["target"].startswith(p) for r in x)) for a,b in((.09,.12),(.05,.05)))) for p in("arm","leg"))
                print("%-18s %s n=%d %3.0f%% %3.0f%% | %s | once %d right5 %d right9 %d"%(k,h,n,100*q(x,.09,.12)/n,100*q(x,.05,.05)/n,parts,len(on),q(on,.05,.05),q(on,.09,.12)))
