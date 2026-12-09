"""offline re-rank of the saved response data of all nine rigs with measure_bm.analyse (frozen v2 code + two optional rules). python variants_bm.py [out.json]
reads ../../results/<devF|heldF>_<rig>.json + _resp.npz (read only), writes only under per_rig/bodymech."""
import sys, json, os, types, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for n in ("bpy", "mathutils"):
    m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
import score as S, measure_bm as M
SRC = "D:/bfa_spikes_work/7171-measure/results/"; OUT = "D:/bfa_spikes_work/7171-measure/per_rig/bodymech/results/"
S.R = OUT
RIGS = [("sky", "devF"), ("rigify", "devF"), ("mixamo", "devF"), ("cartoon", "heldF"), ("bm_jack", "heldF"), ("bm_jill", "heldF"), ("mrb", "heldF"), ("doll", "heldF"), ("rain", "heldF")]
ORD = {
 "F": "ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio",
 "V1": "shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio",
 "F_pc": "ik,pivot,carry,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio",
 "V1_pc": "shape,ik,pivot,carry,dof,mixed,nmoved,nall,depth,state,pivotv,ratio",
 "F_nout": "ik,carry,pivot,dof,mixed,nout,nall,shape,depth,state,pivotv,ratio",
 "F_nout_first": "ik,carry,nout,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio",
 "V1_nout": "shape,ik,carry,pivot,dof,mixed,nout,nall,depth,state,pivotv,ratio",
 "V1_nout_first": "shape,ik,carry,nout,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio",
}
CFG = []
for o in ("F_pc","V1_pc"):
    for g in (0.5,):
        CFG.append((o, g))
data = {}
def get(k, tag):
    if k not in data:
        d = json.load(open(SRC + "%s_%s.json" % (tag, k))); a = dict(np.load(SRC + "%s_%s_resp.npz" % (tag, k))); data[k] = (d, a)
    return data[k]
res = {}
for (o, g) in CFG:
    name = "%s gate%.1f" % (o, g); row = {}
    for k, tag in RIGS:
        d, a = get(k, tag); d2 = dict(meta=d["meta"]); d2["analysis"] = M.analyse(d["meta"], a, order=ORD[o], ik_gate=g)
        json.dump(d2, open(OUT + "tmpbm_%s.json" % k, "w"), default=lambda x: x.tolist() if hasattr(x, "tolist") else repr(x))
        sc = S.score_rig("tmpbm", k, None)
        row[k] = dict(A=sc["A"], inQ=sc["A_in_qualifying"], body=sc["body_ok"], misses=[r["joint"] for r in sc["rows"] if not r["A"]])
    res[name] = row
    print("%-26s" % name, " ".join("%s %d%s" % (k, row[k]["A"], "" if row[k]["body"] else "!") for k, _ in RIGS), "| dev", sum(row[k]["A"] for k in ("sky", "rigify", "mixamo")), "held", sum(row[k]["A"] for k in ("cartoon", "bm_jack", "bm_jill", "mrb", "doll", "rain")), "all", sum(row[k]["A"] for k, _ in RIGS), flush=True)
json.dump(res, open(OUT + (sys.argv[1] if len(sys.argv) > 1 else "variants_bm.json"), "w"), indent=1)
