import sys, json, types, importlib, numpy as np
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/per_rig/cartoon/code")
for n in ("bpy","mathutils"):
    m=types.ModuleType(n); sys.modules[n]=m
sys.modules["mathutils"].Matrix=sys.modules["mathutils"].Quaternion=sys.modules["mathutils"].Euler=sys.modules["mathutils"].Vector=object
import measure_frozen as MF, measure_v2 as M2, truth as TR
R="D:/bfa_spikes_work/7171-measure/per_rig/cartoon/results/"
d=json.load(open(R+"live_dump.json")); B=d["bones"]
vis={c["name"]:c["visible"] for c in d["collections"]}
acts={a["name"]:set(a["bones"]) for a in d["actions"]}
def vs(n):
    b=B[n]; v=any(vis[c] for c in b["collections"]) if b["collections"] else True
    return v and not b["hide"]
J=json.load(open(R+"reFx_cartoon.json")); meta=J["meta"]; arr=dict(np.load(R+"reFx_cartoon_resp.npz"))
A0=M2.analyse(meta,arr,order="ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio",list_cap=100000)
A2=M2.analyse(meta,arr,list_cap=100000)
truth,_=TR.load("cartoon")
import score as S
rows=[]
for j in TR.JOINTS:
    t=truth[j]; tb,_h=S.map_truth_bone(meta,t["bone"])
    row=dict(joint=j,bone=tb,truth=t["ctrl"])
    for nm,A in (("F",A0),("V2",A2)):
        f=A["fk"].get(tb)
        q=f["qualifying"] if f else []
        row[nm+"_best"]=f["best"]["ctrl"] if f and f["best"] else None
        row[nm+"_q"]=[(x["ctrl"],x["state"],x["nmoved"],x["shape"],x["carries"]) for x in q]
    rows.append(row)
json.dump(rows,open(R+"audit_lists.json","w"),indent=1)
for r in rows:
    q=r["F_q"]; tc=r["truth"]
    names=[x[0] for x in q]
    print("%-8s %-22s truth=%-14s F_best=%-16s V2_best=%-16s nq=%d truthrank F=%s V2=%s"%(r["joint"],r["bone"],tc,r["F_best"],r["V2_best"],len(q),names.index(tc) if tc in names else None,[x[0] for x in r["V2_q"]].index(tc) if tc in [x[0] for x in r["V2_q"]] else None))
