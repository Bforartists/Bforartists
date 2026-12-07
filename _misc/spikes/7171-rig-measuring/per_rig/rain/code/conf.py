import sys; sys.path.insert(0,'.')
import rank, lab
G="shape,ik,carry,pivot_good,dof,mixed,nmoved,gate,nall,depth,state,pivotv,ratio"
tot=dict(right=0,wrong=0,flag_right=0,flag_wrong=0)
print("flag = best candidate is 'mixed' (not every unlocked channel passes) or pivot > 1% of height or does not carry")
for t,k in lab.RIGS:
    T=rank.prep(t,k); meta=T["meta"]; truth,body=lab.TR.load(k); seen={}; fr=fw=r=w=0
    for j in lab.TR.JOINTS:
        tb,_=lab.S.map_truth_bone(meta,truth[j]["bone"]); virtual=tb in seen.values(); seen[j]=tb
        if not tb or virtual: continue
        c=rank.add_ik(T,rank.candidates(T,tb),tb)
        if not c: 
            continue
        best=min(c,key=lambda f:tuple(f[x] for x in G.split(",")))
        ok=best["ctrl"]==truth[j]["ctrl"]
        flag=bool(best["mixed"] or best["pivot_good"] or best["carry"])
        if ok: r+=1; fr+=flag
        else: w+=1; fw+=flag
    print("%-8s right %2d (flagged %2d) wrong %2d (flagged %2d)"%(k,r,fr,w,fw))
    tot["right"]+=r;tot["wrong"]+=w;tot["flag_right"]+=fr;tot["flag_wrong"]+=fw
print(tot)
