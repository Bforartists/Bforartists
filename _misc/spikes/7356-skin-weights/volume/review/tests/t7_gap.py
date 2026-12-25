# What it is: third fill rule tried by the review: "centre" plus links cut where the straight line between two
# neighbouring cube centres leaves the body (#7356). Must never: save .blend files.
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *
CUT=[False]; NCUT=[0]; LAST={}
of=vh_cubes.fill
def fill(grid,tri,*a): LAST.update(g=(tri-grid.origin)/grid.h,shape=grid.shape); return of(grid,tri,*a)
vh_cubes.fill=fill
def gap_links():
    """(axis, cube) pairs whose link to the next cube passes through the outside: winding 0 between the two centres."""
    g,shape=LAST["g"],LAST["shape"]; res=[]
    for axis in range(3):
        u,v=(axis+1)%3,(axis+2)%3; nu,nv=shape[u],shape[v]; p=g[:,:,[u,v]]-np.array([.5+1.37e-4,.5+2.91e-4]); lo=np.maximum(np.ceil(p.min(1)).astype(int),0); hi=np.minimum(np.floor(p.max(1)).astype(int),[nu-1,nv-1]); n=np.maximum(hi-lo+1,0); k=np.flatnonzero(n.prod(1)>0)
        i,col=vh_cubes._ranges(lo[k],n[k]); t=k[i]; a,b,c=p[t,0],p[t,1],p[t,2]
        s=lambda x,y:(y[:,0]-x[:,0])*(col[:,1]-x[:,1])-(y[:,1]-x[:,1])*(col[:,0]-x[:,0])
        w0,w1,w2=s(b,c),s(c,a),s(a,b); A=w0+w1+w2; q=((w0>0)&(w1>0)&(w2>0))|((w0<0)&(w1<0)&(w2<0)); t,col,A=t[q],col[q],A[q]
        z=(w0[q]*g[t,0,axis]+w1[q]*g[t,1,axis]+w2[q]*g[t,2,axis])/A-.5; key=col[:,0]*nv+col[:,1]; o=np.lexsort((z,key)); key,z,col,sg=key[o],z[o],col[o],np.sign(A[o]).astype(int)
        cs=np.cumsum(sg); first=np.r_[True,key[1:]!=key[:-1]]; st=np.flatnonzero(first); base=np.repeat(np.r_[0,cs[st[1:]-1]],np.diff(np.r_[st,len(key)])); run=cs-base; tot=np.repeat(run[np.r_[st[1:]-1,len(key)-1]],np.diff(np.r_[st,len(key)]))
        j=np.flatnonzero((run[:-1]==0)&(tot[:-1]==0)&~first[1:]&(np.floor(z[:-1])==np.floor(z[1:]))); cell=np.empty((len(j),3),int); cell[:,axis]=np.floor(z[j]); cell[:,u]=col[j,0]; cell[:,v]=col[j,1]; res.append(cell)
    return res
OC=vh_graph.Cubes
class Cut(OC):
    def __init__(s,solid):
        super().__init__(solid)
        if CUT[0]:
            NCUT[0]=0
            for axis,cell in enumerate(gap_links()):
                a=s.index[tuple(cell.T)]; e=np.zeros(3,int); e[axis]=1; b=s.index[tuple((cell+e).T)]; k=(a<s.n)&(b<s.n); s.w[a[k],axis*2]=0; s.w[b[k],axis*2+1]=0; NCUT[0]+=int(k.sum())
vh_graph.Cubes=Cut
def leak(gap,res,by=0):
    C.reset(); R=.1; y=R+gap/2; A=C.tube((-.5,-y,0),(.5,-y,0),R,24,40); B=C.tube((-.5,y,0),(.5,y,0),R,24,40); ob=C.mesh("p",*C.join(A,B)); arm=C.armature([("a",(-.45,-y,0),(.45,-y,0)),("b",(-.45,y,0),(.45,y,0))]); SH[0]=by
    r,d=solve(ob,arm,resolution=res,solid_rule="centre"); w=d["weights"]; n=len(A[0]); return 100*np.r_[w[:n,1],w[n:,0]].mean()
SH=[0]; OG=vh_cubes.Grid
class G(OG):
    def __init__(s,*a,**k): super().__init__(*a,**k); s.origin=s.origin+np.array([0,SH[0]*s.h,0])
vh_cubes.Grid=G
if ARGS[0]=="pair":
    for gap in(0,.002,.005,.01,.015):
        for res in((64,192) if len(ARGS)<2 else map(int,ARGS[1:])):
            row=[]
            for c in(False,True):
                CUT[0]=c; row.append(" ".join("%5.1f"%leak(gap,res,b) for b in(0,.25,.5,.75)))
            print("gap %.3f = %.2f cube, res %d | grid shifted 0 .25 .5 .75 cube: centre %s | centre + cut links %s"%(gap,gap*res/1.0,res,*row),flush=True)
else:
    characters.SUBJECT=ARGS[0]; meshes,arm=characters.load(); names=[b.name for b in arm.data.bones]; pts,_=characters.geometry(meshes); seg=[(np.array(b.head_local),np.array(b.tail_local)) for b in arm.data.bones]
    for rule in(ARGS[1].split(",")):
      for res in map(int,ARGS[2:]):
        for b in(0,.5):
            for c in((False,True) if rule=="centre" else (False,)):
                CUT[0]=c; SH[0]=b; r,d=solve(meshes,arm,resolution=res,solid_rule=rule,threads=4); print(rule,"res",res,"shift",b,"cut",c,NCUT[0] if c else "",characters.leaks(d["weights"],pts,seg,names),"unheated",r["cubes_unheated"],"%.0fs"%r["seconds"],flush=True)
