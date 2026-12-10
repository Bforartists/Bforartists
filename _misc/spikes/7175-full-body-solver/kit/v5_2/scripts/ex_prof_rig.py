import sys, os, json, time, cProfile, pstats, io
W=(__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_1")
CODE=os.environ.get("PUPPET_CODE", W+"/code")
sys.path[:0]=[W+"/scripts", CODE+"/solver", CODE]
import bpy, numpy as np
import puppet as pp, scen5 as SC
R=pp.Rig(CODE+"/maps/rigify__biped_light.json", os.environ["TEMP"]); S=R.S; B=SC.Subject("rigify",S,R.fwd,R.up)
sol=R.make_solver(os.environ.get("PRESET","puppet"))
R.clear_animation(); R.reset_pose("fk"); R.vl.update()
pose0=R.read_pose()[0]; dj=B.j("RightHandTip"); a=pose0.P[dj].copy()
tgt=a+0.212*B.RIGHT+0.212*B.UP+0.3*B.FWD
sess=pp.DragSession(R,sol,"fk",pinned=[]).press(pose0.copy(),dj,authored=False)
n=120; t=np.linspace(0,1,n); sm=t*t*(3-2*t)
gl=[]; pr=cProfile.Profile(); ms=[]; sv=[]; wr=[]; up=[]
for k in range(n):
    t0=time.perf_counter(); pr.enable()
    sess.move(a+sm[k]*(tgt-a)); t1=time.perf_counter(); w,u=sess.write_step(); pr.disable(); t2=time.perf_counter()
    ms.append((t2-t0)*1e3); gl.append([round(x,3) for x in R.last_gaps]); sv.append((t1-t0)*1e3); wr.append(w*1e3); up.append(u*1e3)
f=lambda v: "median %.1f p95 %.1f max %.1f"%(np.median(v),np.percentile(v,95),max(v))
print("STEP",f(ms)); print("SOLVE",f(sv)); print("WRITE",f(wr)); print("UPDATE",f(up)); print("GAPS", gl[10], gl[30], gl[60], gl[100]); print("ROUNDS",np.bincount(sess.rounds))
s=io.StringIO(); pstats.Stats(pr,stream=s).sort_stats("tottime").print_stats(22); print(s.getvalue()[:5500])
