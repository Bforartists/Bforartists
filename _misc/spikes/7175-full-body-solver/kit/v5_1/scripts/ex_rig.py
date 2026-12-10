import sys, os
W=(__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_1")
CODE=os.environ.get("PUPPET_CODE", W+"/code")
sys.path[:0]=[CODE+"/solver", CODE]
import bpy, numpy as np, time
import puppet as pp
R = pp.Rig(CODE+"/maps/rigify__biped_light.json", os.environ.get("TEMP","."))
items = R.plan("fk"); ctr=[it[0] for it in items]
print("N joints", R.S.N, "items", len(items), "K", R.K, "height", R.height)
for c,k,j,g in items:
    chain=[]; b=R.bones[c]
    while b.parent:
        b=b.parent; chain.append((b.name, [ (k_.type, getattr(k_,'subtarget','')) for k_ in R.pb[b.name].constraints]))
    own=[(k_.type, getattr(k_,'subtarget',''), round(k_.influence,2)) for k_ in R.pb[c].constraints]
    print(c, k, j, "own", own, "| parents:", [(n, cs) for n,cs in chain])
t=[]
for i in range(30):
    t0=time.perf_counter(); R.pb[ctr[0]].location=(0,0,0.001*i); R.vl.update(); t.append((time.perf_counter()-t0)*1e3)
print("update ms", np.median(t), max(t))
