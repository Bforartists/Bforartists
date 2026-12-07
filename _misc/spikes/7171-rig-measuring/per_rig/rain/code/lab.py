"""offline harness: stubs bpy, loads saved results of any rig, re-analyses with measure_v2r (copy of v2 that also returns body_all)."""
import sys, os, json, types, numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
for n in ("bpy","mathutils"):
    m=types.ModuleType(n); sys.modules[n]=m
sys.modules["mathutils"].Matrix=sys.modules["mathutils"].Quaternion=sys.modules["mathutils"].Euler=sys.modules["mathutils"].Vector=object
import measure_v2r as M2
import score as S, truth as TR
R="D:/bfa_spikes_work/7171-measure/results/"
def load(tag,key):
    d=json.load(open(R+"%s_%s.json"%(tag,key))); arr=dict(np.load(R+"%s_%s_resp.npz"%(tag,key))); return d,arr

def rows(meta, ctrl, state=0, kind=None):
    return [(i,r) for i,r in enumerate(meta["responses"]) if r["ctrl"]==ctrl and r["state"]==state and (kind is None or r["kind"]==kind)]
def resp_table(meta, arr, ctrl, bones, state=0, kind="rot"):
    names=[d["name"] for d in meta["deform"]]; out=[]
    for i,r in rows(meta,ctrl,state,kind):
        rot=arr["rot"][i]; dp=arr["dpos"][i]; ang=np.linalg.norm(rot,axis=1)
        out.append((r["axis"], {b:(round(float(ang[names.index(b)]/r["step"]),3), round(float(np.linalg.norm(dp[names.index(b)])),4)) for b in bones}))
    return out

import importlib, json as _json
OUT="D:/bfa_spikes_work/7171-measure/per_rig/rain/out/"
RIGS=[("devF","mixamo"),("devF","rigify"),("devF","sky"),("heldF","bm_jack"),("heldF","bm_jill"),("heldF","cartoon"),("heldF","doll"),("heldF","mrb"),("heldF","rain")]
_cache={}
def get(tag,key):
    if (tag,key) not in _cache: _cache[(tag,key)]=load(tag,key)
    return _cache[(tag,key)]
def score_order(mod, order, rigs=RIGS, **kw):
    res={}
    for tag,key in rigs:
        d,arr=get(tag,key)
        d2=dict(meta=d["meta"]); d2["analysis"]=mod.analyse(d["meta"],arr,order=order,list_cap=10**6,**kw)
        _json.dump(d2,open(OUT+"tmpvar_%s.json"%key,"w"),default=lambda o:o.tolist() if hasattr(o,"tolist") else repr(o))
        o=S.score_rig("tmpvar",key,None); res[key]=o
    return res
