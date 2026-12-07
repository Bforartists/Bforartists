"""offline re-ranking on the saved response data of all nine rigs. python exp.py "<order>" [...]   (reads shared results read-only, writes tmp json to per_rig/cartoon/results/tmpx_*)"""
import sys, json, os, types, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for n in ("bpy","mathutils"):
    m=types.ModuleType(n); sys.modules[n]=m
sys.modules["mathutils"].Matrix=sys.modules["mathutils"].Quaternion=sys.modules["mathutils"].Euler=sys.modules["mathutils"].Vector=object
import score as S, measure_x as MX
SH="D:/bfa_spikes_work/7171-measure/results/"
MY="D:/bfa_spikes_work/7171-measure/per_rig/cartoon/results/"
RIGS=[("sky","devF"),("rigify","devF"),("mixamo","devF"),("cartoon","heldF"),("bm_jack","heldF"),("bm_jill","heldF"),("mrb","heldF"),("doll","heldF"),("rain","heldF")]
_cache={}
def load(k,t):
    if (k,t) not in _cache:
        _cache[(k,t)]=(json.load(open(SH+"%s_%s.json"%(t,k))), dict(np.load(SH+"%s_%s_resp.npz"%(t,k))))
    return _cache[(k,t)]
def run(order, rigs=RIGS, detail=False, tag="tmpx", **kw):
    res={}
    for k,t in rigs:
        d,arr=load(k,t); d=dict(d)
        d["analysis"]=MX.analyse(d["meta"],arr,order=order,list_cap=100000,**kw)
        json.dump(d,open(MY+"%s_%s.json"%(tag,k),"w"),default=lambda o:o.tolist() if hasattr(o,"tolist") else repr(o))
        o=S.score_rig(tag,k,None)
        res[k]=(o["A"],o["A_in_qualifying"],o["body_ok"],[r["joint"] for r in o["rows"] if not r["A"]])
    return res
def fmt(res):
    return "  ".join("%s %d"%(k,v[0]) for k,v in res.items())+"  | dev %d held %d all %d"%(sum(res[k][0] for k in ("sky","rigify","mixamo") if k in res),sum(res[k][0] for k in res if k not in ("sky","rigify","mixamo")),sum(v[0] for v in res.values()))
if __name__=="__main__":
    for o in sys.argv[1:]:
        print("%-70s"%o, fmt(run(o)))
