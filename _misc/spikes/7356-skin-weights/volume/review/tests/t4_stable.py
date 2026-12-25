# What it is: how much do the weights change when the same character is turned, shifted, edited, or the grid changes (#7356 review).
# Must never: save .blend files.  usage: t4_stable.py <subject> <rule> [quick] [sharpness]
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *
from mathutils import Matrix, Vector
S, RULE = ARGS[:2]; QUICK = "quick" in ARGS
characters.SUBJECT = S
meshes, arm = characters.load(); names=[b.name for b in arm.data.bones]; pts,tris=characters.geometry(meshes)
SIZE=float(np.ptp(pts,0).max()); O=dict(solid_rule=RULE)
org_choose, OrgGrid = vh.choose_cube_size, vh_cubes.Grid
class Shifted(OrgGrid):
    by=np.zeros(3)
    def __init__(s,*a,**k): super().__init__(*a,**k); s.origin=s.origin+Shifted.by*s.h
vh_cubes.Grid=Shifted
def pose_mats(deg):
    for pb in arm.pose.bones:
        pb.rotation_mode="XYZ"; pb.rotation_euler=(np.radians(deg),0,0)
    bpy.context.view_layer.update()
    m=np.array([np.array(pb.matrix@pb.bone.matrix_local.inverted()) for pb in arm.pose.bones])
    for pb in arm.pose.bones: pb.rotation_euler=(0,0,0)
    bpy.context.view_layer.update(); return m
PM=pose_mats(20 if "hand" in S else 8)
def posed(w):
    h=np.c_[pts,np.ones(len(pts))]; t=np.einsum("bij,pj->pbi",PM,h)[:,:,:3]; return (w[...,None]*t).sum(1)
def go(rot=None, h=None, by=0, **o):
    M=Matrix.Rotation(np.radians(rot),4,(.36,.48,.8)) if rot else Matrix.Identity(4)
    for x in meshes+[arm]: x.matrix_world=M
    bpy.context.view_layer.update(); Shifted.by=np.zeros(3)+by
    vh.choose_cube_size=(lambda *a:(h,{})) if h else org_choose
    r,d=solve(meshes,arm,**dict(O,**o)); return r,d["weights"],d["raw"]
r0,w0,raw0=go(); H=r0["cube_size"]; p0=posed(w0)
print(S,RULE,"res",r0["resolution"],"cubes",r0["cubes"],"nearest-cube points",r0["points_from_nearest_cube"],"of",len(pts),"%.1fs"%r0["seconds"],flush=True)
def show(label,w,raw,r):
    e=np.linalg.norm(posed(w)-p0,axis=1)/SIZE*100
    raw=raw/raw.sum(1,keepdims=True); rr=raw0/raw0.sum(1,keepdims=True)
    print("%-28s cubes %7d  final %s  raw over01 %s | posed mean %.3f%% p99 %.2f%% max %.2f%%"%(label,r["cubes"],diff(w,w0),diff(raw,rr)["over01"],e.mean(),np.percentile(e,99),e.max()),flush=True)
def case(label,**k): r,w,raw=go(**k); show(label,w,raw,r)
case("grid moved half a cube",by=.5,h=H)
case("one step finer (+4)",resolution=r0["resolution"]+4)
case("one step coarser (-4)",resolution=r0["resolution"]-4)
for a in ((7,45) if QUICK else (1,3,7,15,45)): case("turned %d, same cube size"%a,rot=a,h=H)
case("turned 7, automatic size",rot=7)
# edits of one vertex: an ordinary one, and the one that sets the bounding box
co=pts; i=int(np.argmin(np.linalg.norm(co-np.median(co,0),axis=1))); top=int(co[:,2].argmax())
def edit(k,amount):
    n=0
    for m in meshes:
        if k<n+len(m.data.vertices): v=m.data.vertices[k-n]; old=v.co.copy(); v.co+=Vector(amount); return v,old
        n+=len(m.data.vertices)
for label,k,am in (("middle vertex 0.1 % of size",i,SIZE*.001),("top vertex 1 cube up",top,H)):
    v,old=edit(k,(0,0,am)); case(label); v.co=old
# left / right symmetry
q=pts*[-1,1,1]; q[:,0]+=pts[:,0].min()+pts[:,0].max()
near=np.concatenate([((pts[None]-q[s:s+400,None])**2).sum(2).argmin(1) for s in range(0,len(q),400)]); ok=np.linalg.norm(pts[near]-q,axis=1)<1e-3*SIZE
seg=[(np.array(b.head_local),np.array(b.tail_local)) for b in arm.data.bones]
ax=pts[:,0].min()+pts[:,0].max(); mm=lambda v:v*[-1,1,1]+[ax,0,0]
D=np.array([[np.linalg.norm(mm(h)-g)+np.linalg.norm(mm(t)-u) for g,u in seg] for h,t in seg]); sw=D.argmin(1); bs=D.min(1).max()/SIZE
print("mirrored points",int(ok.sum()),"bones off by %.5f"%bs,"left/right difference",diff(w0[ok],w0[near[ok]][:,sw]) if ok.any() else None)
# four bone limit
f=vh_transfer.clean(raw0,1.0,0,0); e=np.linalg.norm(posed(f)-p0,axis=1)/SIZE*100
E=metrics.edges_of(meshes); L0=np.linalg.norm(pts[E[:,0]]-pts[E[:,1]],axis=1)
st=lambda w:(lambda p:np.percentile(np.linalg.norm(p[E[:,0]]-p[E[:,1]],axis=1)/np.maximum(L0,1e-9),[50,99,99.9]).round(3).tolist())(posed(w))
cut=1-np.sort(raw0/raw0.sum(1,keepdims=True),1)[:,-4:].sum(1)
print("4-bone cut: weight thrown away mean %.1f%% p95 %.1f%% max %.1f%%; bones above .005 per point mean %.1f; posed mean %.3f%% p99 %.2f%% max %.2f%%; edge stretch 50/99/99.9 all bones %s, 4 bones %s"%(cut.mean()*100,np.percentile(cut,95)*100,cut.max()*100,(raw0>.005).sum(1).mean(),e.mean(),np.percentile(e,99),e.max(),st(f),st(w0)))
