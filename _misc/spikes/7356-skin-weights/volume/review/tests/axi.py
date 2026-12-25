# What it is: independent axisymmetric model of a two-bone tube, direct sparse solve, to derive the blend width (#7356 review).
# Runs in a system Python with scipy; never part of the method.
import numpy as np, scipy.sparse as sp
from scipy.sparse.linalg import spsolve
def width(core, free=0., sink=0., n=48, L=7., aniso=1., eps=None):
    """Tube radius 1. Core radius held at 1 (left) / 0 (right), not held within `free` of the joint.
    sink: every point pulled to the value of its own side with rate sink. aniso: conductance along / across."""
    h=1/n; nz=int(L*n); r=(np.arange(n)+.5)*h; z=(np.arange(2*nz)+.5)*h-L; NR,NZ=n,2*nz
    idx=np.arange(NR*NZ).reshape(NR,NZ); held=(r[:,None]<core)&(np.abs(z)[None]>=free/2)&np.ones((NR,NZ),bool)
    tgt=np.broadcast_to((z<0).astype(float)[None],(NR,NZ))
    I,J,V=[],[],[]; diag=np.zeros(NR*NZ)
    def link(a,b,w):
        for p,q in((a,b),(b,a)): I.append(p);J.append(q);V.append(-w); np.add.at(diag,p,w)
    ri=(np.arange(1,NR))*h
    link(idx[:-1].ravel(),idx[1:].ravel(),np.repeat(ri,NZ)*1.)
    link(idx[:,:-1].ravel(),idx[:,1:].ravel(),np.repeat(r,NZ-1)*aniso)
    vol=np.repeat(r,NZ)*h*h; s=np.zeros(NR*NZ); s+=sink*vol; b=s*tgt.ravel()
    A=sp.csr_matrix((np.concatenate(V),(np.concatenate(I),np.concatenate(J))),(NR*NZ,)*2)+sp.diags(diag+s)
    u=tgt.ravel().copy() ; H=held.ravel(); F=~H
    u[F]=spsolve(A[F][:,F].tocsc(),b[F]-A[F][:,H]@u[H]); y=u.reshape(NR,NZ)[-1][::-1]
    return np.interp(.9,y,z)-np.interp(.1,y,z)
if __name__=="__main__":
    print("thin wire: width / radius against wire radius")
    for n,c in((8,1/8),(16,1/16),(32,1/32),(64,1/64),(128,1/128)):
        w=width(c,n=n,L=8 if n<100 else 6); k=np.sqrt(2/(np.log(1/c)-.75)); print("wire %.4f  %.2f   first-mode formula %.2f"%(c,w,2*np.log(5)/k))
    print("held core of real thickness, no free zone"); 
    for c in(.1,.25,.4,.5,.6,.75,.9): print("core %.2f width %.2f"%(c,width(c,n=40)))
    print("core x free zone (in radii)")
    for c in(.25,.5,.75): print(c,[ (f,round(width(c,free=f,n=40),2)) for f in(0,.5,1,2,3)])
    print("thin wire + free zone",[ (f,round(width(.05,free=f,n=40),2)) for f in(0,.5,1,2,3)])
    print("sink rate c (c = k^2 R^2), wire .025", [(c,round(width(.025,sink=c,n=40),2)) for c in(0,1,2,4,8,16)])
    print("sink only (no held core)", [(c,round(width(0,sink=c,n=40),2)) for c in(2,4,8,16)])
    print("less conductance along the bone, wire .025",[(a,round(width(.025,aniso=a,n=40),2)) for a in(1,.5,.25,.125)])
