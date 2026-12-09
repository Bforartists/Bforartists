"""Final candidate rule (no names): published v2 order + gate + lever fallback."""
import sys; sys.path.insert(0,'.')
import lab, rank, lever
G="shape,ik,carry,pivot_good,dof,mixed,nmoved,gate,nall,depth,state,pivotv,ratio"
GK=G.split(",")
def ranker_factory(tag,key,use_lever=True):
    def ranker(t,bone,cands):
        best=min(cands,key=lambda f:tuple(f[k] for k in GK))
        if use_lever and (best["mixed"] or best["pivot_good"]):
            pool=lever.lever_cands(tag,key,bone)
            if pool: return min(pool,key=lambda e:(e["state"],e["vis"],e["shape"],e["nall"]))["ctrl"]
        return best["ctrl"]
    return ranker
if __name__=="__main__":
    names=[k for t,k in lab.RIGS]
    for nm,ul in (("V2 + gate",False),("V2 + gate + lever",True)):
        r=[rank.score(t,k,ranker_factory(t,k,ul))[0] for t,k in lab.RIGS]
        print("%-20s"%nm," ".join("%d"%x for x in r),"dev",sum(r[:3]),"held",sum(r[3:]),"total",sum(r))
    A,rows=rank.score("heldF","rain",ranker_factory("heldF","rain",True))
    print([r for r in rows if not r[4]])
