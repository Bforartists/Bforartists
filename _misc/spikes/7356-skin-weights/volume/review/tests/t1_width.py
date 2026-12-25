# What it is: blend width against resolution, rule, joint position, bone length and tube direction (#7356 review).
# Must never: save .blend files.
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *
def two(R=.25, L=4., rings=160, j=0., seg=24, rot=None, head=None):
    C.reset()
    v, f = C.tube((-L/2,0,0),(L/2,0,0),R,seg,rings)
    a, b, c = np.array((head if head is not None else -L/2,0,0)), np.array((j,0,0)), np.array((L/2,0,0))
    v = np.array(v)
    M = np.eye(3) if rot is None else rot
    ob = C.mesh("t", v@M.T, f); arm = C.armature([("a",M@a,M@b),("b",M@b,M@c)])
    return ob, arm, v
def prof(w, v):
    x = np.round(v[:,0],5); u = np.unique(x); y = np.array([w[x==k,1].mean() for k in u]); s=np.array([np.ptp(w[x==k,1]) for k in u])
    i = lambda q: float(np.interp(q,y,u))
    return i(.9)-i(.1), i(.5), float(s.max())
def rz(a, ay=0):
    c,s=np.cos(a),np.sin(a); A=np.array([[c,-s,0],[s,c,0],[0,0,1]]); c,s=np.cos(ay),np.sin(ay)
    return A@np.array([[c,0,s],[0,1,0],[-s,0,c]])
print("res rule R/h width/R mid spread")
for rule in ("touch","centre"):
    for res in (32,64,128,256,400):
        ob,arm,v=two(); r,d=solve(ob,arm,resolution=res,solid_rule=rule,tol=1e-5)
        w,m,s=prof(d["raw"],v); print(res,rule,round(.25/r["cube_size"],1),"width/R %.2f mid %.4f spread %.3f"%(w/.25,m,s),flush=True)
print("joint offset at res 64 (cube .0625)")
for j in (0,.01,.02,.03125,.045,.0625):
    ob,arm,v=two(j=j); r,d=solve(ob,arm,resolution=64); w,m,s=prof(d["raw"],v); print("joint %.4f found %.4f off by %.2f cubes"%(j,m,(m-j)/r["cube_size"]))
print("child or parent short")
for j in (1.0,1.5,1.75,1.9):
    ob,arm,v=two(j=j); r,d=solve(ob,arm,resolution=128); x=np.round(v[:,0],5); u=np.unique(x); y=np.array([d["raw"][x==k,1].mean() for k in u])
    print("child length %.2f (%.1f R): weight at joint %.3f, own weight at far end %.3f"%(2-j,(2-j)/.25,np.interp(j,u,y),y[-1]))
print("turned tube, res by cube size")
for a in (0,7,20,45):
    ob,arm,v=two(rot=rz(np.radians(a),np.radians(a/2)))
    L=max(np.ptp([p.co[:] for p in ob.data.vertices],0)); r,d=solve(ob,arm,resolution=L/.0625); w,m,s=prof(d["raw"],v); print(a,"deg width/R %.2f mid %.3f ring spread %.3f"%(w/.25,m,s),flush=True)
