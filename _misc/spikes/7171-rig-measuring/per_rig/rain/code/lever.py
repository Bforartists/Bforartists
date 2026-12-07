import sys, math; sys.path.insert(0,'.')
import lab, numpy as np, rank
def lever_cands(tag,key,bone,fr=(0.15,0.85),tol=0.12):
    d,arr=lab.get(tag,key); meta=d["meta"]; names=[x["name"] for x in meta["deform"]]; b=names.index(bone)
    D=meta["deform"][b]; h=np.array(D["head"]); t=np.array(D["tail"]); ax=t-h; L=np.linalg.norm(ax); ax/=L
    ci={c["name"]:c for c in meta["controls"]}; out={}
    for ri,r in enumerate(meta["responses"]):
        if r["kind"]!="rot": continue
        ang=np.linalg.norm(arr["rot"][ri][b]); ratio=ang/r["step"]
        if ratio<0.15: continue
        c=ci.get(r["ctrl"]); 
        if not c: continue
        p=np.array(c["head"]); frac=1-float(np.dot(p-h,ax)/L)       # fraction of the bone's length that lies beyond the control's pivot (the aim target moves by this share of the angle)
        off=np.linalg.norm((p-h)-np.dot(p-h,ax)*ax)/L
        if not (fr[0]<frac<fr[1]) or off>0.25: continue
        if abs(ratio-frac)<tol:
            key_=(r["ctrl"],r["state"]); e=out.get(key_)
            if e is None or abs(ratio-frac)<e["err"]: out[key_]=dict(ctrl=r["ctrl"],state=r["state"],err=abs(ratio-frac),nall=r.get("n_all_moved",0),vis=0 if (c["visible_collections"] and not c["hide"]) else 1,shape=0 if c["custom_shape"] else 1)
    return sorted(out.values(),key=lambda e:e["err"])
if __name__=="__main__":
    for tag,key in lab.RIGS:
        T=rank.prep(tag,key); meta=T["meta"]; truth,body=lab.TR.load(key); seen={}
        rows=[]
        for j in lab.TR.JOINTS:
            tb,_=lab.S.map_truth_bone(meta,truth[j]["bone"]); seen[j]=tb
            if not tb: continue
            lc=lever_cands(tag,key,tb)
            tc=truth[j]["ctrl"]
            inq=tc in {c["ctrl"] for c in rank.candidates(T,tb)}
            if lc or not inq: rows.append((j,tc,inq,sorted({e['ctrl'] for e in lc})[:6]))
        print("==",key)
        for r in rows: print("   ",r)
