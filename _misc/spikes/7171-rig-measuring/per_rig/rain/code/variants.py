"""offline: re-analyse saved collections with ordering variants and print the A / in-qualifying / body numbers for every rig. python variants.py <module> <tag_in> <rig>...  (writes results/<tag_out>_<key>.json for the default order only if --write)"""
import sys, json, os, types, importlib, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for n in ("bpy", "mathutils"):
    m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
import score as S
mod = importlib.import_module(sys.argv[1]); tin = sys.argv[2]; keys = sys.argv[3:]
R = "D:/bfa_spikes_work/7171-measure/results/"; OUT = "D:/bfa_spikes_work/7171-measure/per_rig/rain/out/"
VARS = {
 "V0 frozen order": "ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio",
 "V1 shape first": "shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio",
 "V2 shape first, dof after nmoved": "shape,ik,carry,pivot,mixed,nmoved,nall,dof,depth,state,pivotv,ratio",
 "V3 shape first, no dof": "shape,ik,carry,pivot,mixed,nmoved,nall,depth,state,pivotv,ratio",
 "V4 no dof, shape late": "ik,carry,pivot,mixed,nmoved,nall,shape,depth,state,pivotv,ratio",
 "V5 shape, ik, nmoved, nall": "shape,ik,nmoved,nall,carry,pivot,dof,depth,state,pivotv,ratio",
}
out = {}
for vn, order in VARS.items():
    row = {}
    for k in keys:
        d = json.load(open(R + "%s_%s.json" % (tin, k))); arr = dict(np.load(R + "%s_%s_resp.npz" % (tin, k)))
        d["analysis"] = mod.analyse(d["meta"], arr, order=order)
        json.dump(d, open(OUT + "tmpvar_%s.json" % k, "w"), default=lambda o: o.tolist() if hasattr(o, "tolist") else repr(o))
        o = S.score_rig("tmpvar", k, None)
        row[k] = (o["A"], o["A_in_qualifying"], o["body_ok"])
    out[vn] = row
    print("%-34s" % vn, "  ".join("%s %d/%d%s" % (k, row[k][0], row[k][1], "" if row[k][2] else "!") for k in keys), " total A", sum(r[0] for r in row.values()))
json.dump(out, open(OUT + "variants_%s.json" % tin, "w"), indent=1)
