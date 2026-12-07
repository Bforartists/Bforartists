import sys, json, os; sys.path.insert(0,'.')
import harness as H, importlib
import score as S
RULE = "carry2,pivot,mixed,shape,ik,dof,nmoved,nall,depth,state,pivotv,ratio"
V0 = "ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio"
SHARED = "D:/bfa_spikes_work/7171-measure/results/"
mod = importlib.import_module("mine_base")
rows = {}
for tag, k in H.RIGS:
    d, arr = H.load(tag, k)
    g = json.load(open(SHARED + "guess_%s.json" % k)) if os.path.exists(SHARED + "guess_%s.json" % k) else None
    out = {}
    for name, kw in (("V0 frozen (reanalysed)", dict(order=V0)), ("RULE", dict(order=RULE, rel=True, ratio_band_rel=(0.4, 2.5)))):
        d2 = dict(d); d2["analysis"] = mod.analyse(d["meta"], arr, list_cap=999, **kw)
        o = S.score_rig("x", k, g, res=d2)
        out[name] = dict(A=o["A"], Aq=o["A_in_qualifying"], B=o["B"], body_ok=o["body_ok"], mirror=o["mirror_measured_pairs_recognised"], mirror_truth=o["mirror_truth_pairs_recognised"], mirror_den=o["mirror_denominator"], miss=[(r["joint"], r["truth_ctrl"], r["measured_ctrl"]) for r in o["rows"] if not r["A"]])
    rows[k] = out
    print(k, {n: (v["A"], v["Aq"], v["B"], v["body_ok"]) for n, v in out.items()}, flush=True)
json.dump(rows, open("../results/final_eval.json", "w"), indent=1)
for n in ("V0 frozen (reanalysed)", "RULE"):
    print(n, "A", sum(rows[k][n]["A"] for k in rows), "dev", sum(rows[k][n]["A"] for k in ("sky", "rigify", "mixamo")), "held", sum(rows[k][n]["A"] for k in rows if k not in ("sky", "rigify", "mixamo")), "inQ", sum(rows[k][n]["Aq"] for k in rows), "B", sum(rows[k][n]["B"] for k in rows), "body", sum(rows[k][n]["body_ok"] for k in rows))
