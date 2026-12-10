import sys, os, json, time, cProfile, pstats, io
W=(__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_1")
CODE=os.environ.get("PUPPET_CODE", W+"/code")
sys.path[:0]=[W+"/scripts", CODE+"/solver", CODE]
import bpy, numpy as np
import puppet as pp, scen5 as SC, plain5
arm=[o for o in bpy.data.objects if o.type=='ARMATURE'][0]; meshes=[o.name for o in bpy.data.objects if o.type=='MESH']
m=plain5.auto_map(arm,meshes); mp=os.environ["TEMP"]+"/m.json"; json.dump(m,open(mp,"w"))
R=pp.Rig(mp, os.environ["TEMP"]); S=R.S; B=SC.Subject("plain",S,R.fwd,R.up)
sol=R.make_solver(os.environ.get("PRESET","puppet"))
pose=R.read_pose()[0]; dj=B.j("RightHandTip"); a=pose.P[dj].copy()
tgt=a+(0.3*B.UP+0.3*B.FWD)
sess=pp.DragSession(R,sol,"fk",pinned=[]).press(pose.copy(),dj,pin_specs=[dict(joint=B.n("Hips"),kind="loc")],authored=False)
t=np.linspace(0,1,40); sm=t*t*(3-2*t)
ms=[]
from skel_gen import rot_angle_deg
Pprev=sess.pose.P.copy(); Wprev=sess.pose.W.copy(); tprev=a.copy()
pr=cProfile.Profile()
for k in range(40):
    t0=time.perf_counter()
    if k>=0: pr.enable()
    sess.move(a+sm[k]*(tgt-a))
    pr.disable()
    ms.append((time.perf_counter()-t0)*1e3)
    Pn=sess.pose.P; Wn=sess.pose.W
    jm=np.linalg.norm(Pn-Pprev,axis=1); jm[dj]=0; ja=[rot_angle_deg(Wn[i],Wprev[i]) for i in range(S.N)]
    tg_=a+sm[k]*(tgt-a); mouse=np.linalg.norm(tg_-tprev)*1e3; tprev=tg_
    print("   jump %.1f mm (%s) %.1f deg (%s) mouse %.1f mm"%(jm.max()*1e3,S.names[int(jm.argmax())].split(":")[-1],max(ja),S.names[int(np.argmax(ja))].split(":")[-1],mouse))
    Pprev=Pn.copy(); Wprev=Wn.copy()
    if getattr(sol,"last",None): print(k, "stage", sol.last["stage"], "short", [round(x,1) for x in sol.last["shortfall"]], "c", [round(x,2) for x in sol.last["participation"]], "iters", sol.last["iters"], "rej", sol.last["rejected"], "ms %.1f"%ms[-1])
print("SOLVE ms median %.1f p95 %.1f max %.1f"%(np.median(ms),np.percentile(ms,95),max(ms)))
print("iters",sess.iters)
s=io.StringIO(); ps=pstats.Stats(pr,stream=s).sort_stats("cumulative"); ps.print_stats(25); print(s.getvalue()[:6000])
