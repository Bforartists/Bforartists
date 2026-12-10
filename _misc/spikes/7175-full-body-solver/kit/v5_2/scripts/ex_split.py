import sys, os, json, time
W=(__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_1")
CODE=os.environ.get("PUPPET_CODE", W+"/code")
sys.path[:0]=[W+"/scripts", CODE+"/solver", CODE]
import bpy, numpy as np
import puppet as pp, scen5 as SC
R=pp.Rig(CODE+"/maps/rigify__biped_light.json", os.environ["TEMP"]); S=R.S; B=SC.Subject("rigify",S,R.fwd,R.up)
sol=R.make_solver("puppet")
R.clear_animation(); R.reset_pose("fk"); R.vl.update()
pose0=R.read_pose()[0]; dj=B.j("RightHandTip"); a=pose0.P[dj].copy(); tgt=a+0.3*B.UP+0.3*B.FWD
import solve_puppet as SPm
res={}
for n in (1,5,10,40,200):
    sess=pp.DragSession(R,sol,"fk",pinned=[]).press(pose0.copy(),dj,pin_specs=[dict(joint=B.n("Hips"),kind="both")],authored=False)
    t=np.linspace(0,1,n+1)[1:]; sm=t*t*(3-2*t)
    for k in range(n):
        if k==n-1 and n==10: SPm._TRACE=[]
        sess.move(a+sm[k]*(tgt-a))
    if n==10:
        for tr in SPm._TRACE[-70:]: print('TR',['%.3g'%x for x in tr])
        SPm._TRACE=None
    res[n]=sess.pose.copy(); print(n,"last",{k:(np.round(v,2).tolist() if isinstance(v,list) else v) for k,v in sol.last.items() if k in("shortfall","participation","stage","iters")}, "miss %.2f"%(np.linalg.norm(sess.pose.P[dj]-tgt)*1e3))
for n in (1,5,10,200):
    d=np.linalg.norm(res[n].P-res[40].P,axis=1)*1e3; ang=[float(np.degrees(np.linalg.norm(res[n].rv[j]-res[40].rv[j]))) for j in range(S.N)]
    top=np.argsort(-d)[:4]; print(n,"vs 40: joint pos max %.1f"%d.max(),[(S.names[j],round(d[j],1)) for j in top],"max rv diff deg %.1f %s"%(max(ang),S.names[int(np.argmax(ang))]))
