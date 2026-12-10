import sys, os, json, time
W=(__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_1")
CODE=os.environ.get("PUPPET_CODE", W+"/code")
sys.path[:0]=[W+"/scripts", CODE+"/solver", CODE]
import bpy, numpy as np
import puppet as pp, scen5 as SC, plain5
arm=[o for o in bpy.data.objects if o.type=='ARMATURE'][0]; meshes=[o.name for o in bpy.data.objects if o.type=='MESH']
m=plain5.auto_map(arm,meshes); mp=os.environ["TEMP"]+"/m.json"; json.dump(m,open(mp,"w"))
R=pp.Rig(mp, os.environ["TEMP"]); S=R.S; B=SC.Subject("plain",S,R.fwd,R.up)
sol=R.make_solver("puppet")
pose=R.read_pose()[0]; dj=B.j("RightHandTip"); a=pose.P[dj].copy()
tgt=a+(0.3*B.UP+0.3*B.FWD)
sess=pp.DragSession(R,sol,"fk",pinned=[]).press(pose.copy(),dj,pin_specs=[dict(joint=B.n("Hips"),kind="loc")],authored=False)
t=np.linspace(0,1,40); sm=t*t*(3-2*t)
K13=int(sys.argv[-1]) if sys.argv[-1].isdigit() else 13
for k in range(K13+1): sess.move(a+sm[k]*(tgt-a))
tg=a+sm[K13]*(tgt-a)
inner=sol.inner(dj); G=sol.groups; print("groups",[[S.names[j].split(":")[-1] for j in g] for g in G])
st1=sess._warm[1]
for cc in (0.05,0.2,0.4,0.6,0.78,0.9,1.0):
  for lam0 in (None,):
    mult=np.ones(S.N); 
    for j in G[0]: mult[j]=1+sol.k_grp*(1-cc)/cc
    fz=[j for g in G[1:] for j in g if j!=dj]
    out=inner.solve(st1,sess.pins,(dj,tg),ref=sess.ref,frozen=sorted(fz),frozen_root=True,prior_mult=mult if cc<1 else None,carry=True,tol=3e-4,lam0=lam0)
    miss=np.linalg.norm(out.P[dj]-tg)/sol.tol
    mv={S.names[j].split(":")[-1]:round(float(np.degrees(np.linalg.norm(out.rv[j]-sess.ref.rv[j]))),1) for j in G[0]}
    print("c",cc,"miss/tol %.2f"%miss,"iters",out.iters,"rej",out.info["rejected"],"lam %.3f"%out.info["lam"],mv)
