# What it is: shapes made to break the inside / outside test, both solid rules; truth from the shape's formula (#7356 review).
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *
rng=np.random.default_rng(1)
def grid_box(lo,hi,n):
    """closed box, faces outward, n quads per side"""
    v,f=[],[]; lo,hi=np.array(lo,float),np.array(hi,float)
    for a in range(3):
        for s in (0,1):
            b,c=(a+1)%3,(a+2)%3; base=len(v)
            for i in range(n+1):
                for j in range(n+1):
                    p=np.empty(3); p[a]=(lo,hi)[s][a]; p[b]=lo[b]+(hi[b]-lo[b])*i/n; p[c]=lo[c]+(hi[c]-lo[c])*j/n; v.append(p)
            for i in range(n):
                for j in range(n):
                    q=[base+i*(n+1)+j,base+(i+1)*(n+1)+j,base+(i+1)*(n+1)+j+1,base+i*(n+1)+j+1]; f.append(q if s else q[::-1])
    return v,f
def sheet(o,u,w,n):
    o,u,w=map(lambda x:np.array(x,float),(o,u,w)); v=[o+u*i/n+w*j/n for i in range(n+1) for j in range(n+1)]
    return v,[[i*(n+1)+j,(i+1)*(n+1)+j,(i+1)*(n+1)+j+1,i*(n+1)+j+1] for i in range(n) for j in range(n)]
def flip(p,which=None): return p[0],[f[::-1] if which is None or which[i] else f for i,f in enumerate(p[1])]
def tubepts(): return C.tube((-2,0,0),(2,0,0),.25,24,60)
AB=[("a",(-2,0,0),(0,0,0)),("b",(0,0,0),(2,0,0))]
def run(label,parts,bones,res=128,ref=None,inside=None,note=None):
    out=[]
    for rule in("touch","centre"):
        C.reset(); ob=C.mesh("m",*C.join(*parts)); arm=C.armature(bones)
        r,d=solve(ob,arm,resolution=res,solid_rule=rule); s=""
        w=d["weights"]
        if inside is not None:
            c=d["grid"].centre(np.argwhere(np.ones(d["solid"].shape,bool))); t=inside(c).reshape(d["solid"].shape); sf=d["surface"]
            s+=" inside cubes lost %.0f%% false %d"%(100*(t&~d["solid"]&~sf).sum()/max(1,t.sum()),(d["solid"]&~t&~sf).sum())
        if ref is not None and rule in ref: k=len(ref[rule]); s+=" change against clean: max %.3f"%abs(w[:k]-ref[rule]).max()
        if note: s+=" "+note(r,d,w,ob)
        s+=" unheated cubes %d nearest-read %d"%(r["cubes_unheated"],r["points_from_nearest_cube"])
        print("%-44s %-6s%s"%(label,rule,s),flush=True); out.append(w)
    return dict(zip(("touch","centre"),out))
T=tubepts(); nT=len(T[1]); intube=lambda c:(np.hypot(c[:,1],c[:,2])<.24)&(abs(c[:,0])<1.98)
ref=run("clean tube",[T],AB,inside=intube)
run("all faces inverted",[flip(T)],AB,ref=ref,inside=intube)
for q in(.05,.2,.5): run("%d%% of faces flipped, closed"%(q*100),[flip(T,rng.random(nT)<q)],AB,ref=ref,inside=intube)
hole=lambda p,n:(p[0],p[1][:200]+p[1][200+n:])
run("1 face missing",[hole(T,1)],AB,ref=ref,inside=intube)
run("1 face missing, all inverted",[hole(flip(T),1)],AB,ref=ref,inside=intube)
for q in(.02,.05,.2): run("1 face missing, %d%% flipped"%(q*100),[hole(flip(T,rng.random(nT)<q),1)],AB,ref=ref,inside=intube)
half=(T[0],[f for f in T[1] if np.mean([T[0][i][2] for i in f])<.12]); run("trough: top third missing",[half],AB,ref=ref,inside=intube)
inner=C.tube((-1.9,0,0),(1.9,0,0),.15,24,60)
run("tube in tube, same direction",[T,inner],AB,ref=ref,inside=intube); run("hollow: inner tube inverted",[T,flip(inner)],AB,ref=ref,inside=intube)
run("hollow + 1 face missing",[hole(T,1),flip(inner)],AB,ref=ref,inside=intube)
two=C.tube((-2,0,0),(.3,0,0),.25,24,40),C.tube((-.3,0,0),(2,0,0),.25,24,40); run("two overlapping tubes",list(two),AB,inside=intube)
run("overlapping, one inverted",[two[0],flip(two[1])],AB,inside=intube); run("same, 1 face missing",[hole(two[0],1),flip(two[1])],AB,inside=intube)
# concave closed cup standing open side up (a ray vote can see walls all around)
def cup(): 
    a=C.tube((0,0,-.5),(0,0,.5),.5,32,20); i=C.tube((0,0,-.4),(0,0,.5),.4,32,20)
    va,fa=a; vi,fi=i; fa=fa[:-1]; fi=[f[::-1] for f in fi[:-1]]; n=len(va)
    v=list(va)+list(vi); f=fa+[[k+n for k in q] for q in fi]; ra=len(va)-32; ri=n+len(vi)-32
    f+=[[ra+s,ra+(s+1)%32,ri+(s+1)%32,ri+s] for s in range(32)]; return v,f
incup=lambda c:(np.hypot(c[:,0],c[:,1])<.49)&(abs(c[:,2])<.49)&~((np.hypot(c[:,0],c[:,1])<.41)&(c[:,2]>-.41))
run("closed cup (hollow must stay empty)",[cup()],[("a",(-.45,0,-.4),(-.45,0,.4)),("b",(.45,0,-.4),(.45,0,.4))],res=64,inside=incup)
# single layer shirt around a tube, sleeve gap 1.5 cubes
shirt=C.tube((-1,0,0),(1,0,0),.30,24,40,False); n0=len(T[0])
def cloth(r,d,w,ob):
    k=len(T[0]); p=d["points"]; body,sh=w[:k],w[k:]; near=((p[k:,None]-p[None,:k])**2).sum(2).argmin(1); e=abs(sh-body[near]).max(1); return "| cloth differs from skin below: mean %.3f max %.3f"%(e.mean(),e.max())
run("open shirt, gap .05 = 1.6 cubes",[T,shirt],AB,ref=ref,note=cloth)
shirt=C.tube((-1,0,0),(1,0,0),.27,24,40,False); run("open shirt, gap .02 = .6 cube",[T,shirt],AB,ref=ref,note=cloth)
# a wing membrane: thick body, thin closed plate or single sheet growing out of it, one bone in each
def wing(r,d,w,ob):
    p=d["points"][-WN:]; ww=w[-WN:,1]; g=[ww[abs(p[:,0]-x)<.02].mean() for x in(.3,.4,.5,.7,1,1.5)]; return "| wing bone at x .3 .4 .5 .7 1 1.5: "+" ".join("%.2f"%x for x in g)
body=grid_box((-.3,-.3,-1),(.3,.3,1),12); wb=[("body",(0,0,-1),(0,0,1)),("wing",(.6,0,0),(1.8,0,0))]
pl=grid_box((.2,-.01,-.5),(1.8,.01,.5),32); WN=len(pl[0]); run("thin plate wing (.4 cube) in thick body",[body,pl],wb,res=80,note=wing)
sh=sheet((.2,0,-.5),(1.6,0,0),(0,0,1),32); WN=len(sh[0]); run("single sheet wing in thick body",[body,sh],wb,res=80,note=wing)
pl=grid_box((.2,-.08,-.5),(1.8,.08,.5),32); WN=len(pl[0]); run("thick plate wing (3 cubes), for comparison",[body,pl],wb,res=80,note=wing)
