"""final rule evaluation: baseline vs RA (strength gate 0.5) vs RA+RE (also IK end must move >= 0.8 of the nudge). Prints A strict per rig, IK-end controls found per rig. offline only."""
import sys, json, os, types, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for n in ("bpy", "mathutils"):
    m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
import score as S, measure_bm as M
SRC = "D:/bfa_spikes_work/7171-measure/results/"; OUT = "D:/bfa_spikes_work/7171-measure/per_rig/bodymech/results/"; S.R = OUT
RIGS = [("sky", "devF"), ("rigify", "devF"), ("mixamo", "devF"), ("cartoon", "heldF"), ("bm_jack", "heldF"), ("bm_jill", "heldF"), ("mrb", "heldF"), ("doll", "heldF"), ("rain", "heldF")]
ORD = {"F": "ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio", "V1": "shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio"}
CFG = [("base", 0.0, 0.5), ("RA", 0.5, 0.5), ("RA+RE", 0.5, 0.8)]
out = {}
for k, tag in RIGS:
    d = json.load(open(SRC + "%s_%s.json" % (tag, k))); a = dict(np.load(SRC + "%s_%s_resp.npz" % (tag, k))); out[k] = {}
    for oname, o in ORD.items():
        for cname, g, em in CFG:
            an = M.analyse(d["meta"], a, order=o, ik_gate=g, ik_end_min=em)
            d2 = dict(meta=d["meta"], analysis=an); json.dump(d2, open(OUT + "tmpre_%s.json" % k, "w"), default=lambda x: x.tolist() if hasattr(x, "tolist") else repr(x))
            sc = S.score_rig("tmpre", k, None)
            ik = sorted({i["ctrl"] for i in an["ik_candidates"] if i["kind"] == "ik_end"})
            out[k]["%s|%s" % (oname, cname)] = dict(A=sc["A"], inQ=sc["A_in_qualifying"], body_ok=sc["body_ok"], ik_end=ik)
    print(k, {c: (v["A"], v["inQ"]) for c, v in out[k].items()}, flush=True)
json.dump(out, open(OUT + "rule_eval.json", "w"), indent=1)
for oname in ORD:
    for cname, _, _ in CFG:
        key = "%s|%s" % (oname, cname)
        print(key, "dev", sum(out[k][key]["A"] for k in ("sky", "rigify", "mixamo")), "held", sum(out[k][key]["A"] for k in ("cartoon", "bm_jack", "bm_jill", "mrb", "doll", "rain")), "all9", sum(out[k][key]["A"] for k, _ in RIGS), "inQ all9", sum(out[k][key]["inQ"] for k, _ in RIGS))
for k, _ in RIGS:
    print(k, "IK ends base:", out[k]["V1|base"]["ik_end"], "\n    RA:", out[k]["V1|RA"]["ik_end"], "\n    RA+RE:", out[k]["V1|RA+RE"]["ik_end"])
