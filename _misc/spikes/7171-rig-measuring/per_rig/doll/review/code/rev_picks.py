"""REVIEW: control picks for the doll's 22 joints under truth, V0, V1, R and the LOO-chosen orders (doll held out), for the live write-back test."""
import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rev_score as RS, rev_loo as L
d = RS.load("doll"); out = {}
orders = dict(V0=L.V0, V1=L.V1, R=L.R, LOO_a="carry,pivot,shape,mixed,ik,dof".split(",") + L.T6, LOO_b="carry,shape,pivot,mixed,ik,dof".split(",") + L.T6)
for on, o in orders.items():
    out[on] = {jn: (None if (v or tb is None) else RS.pick(d["feats"].get(tb, []), o)) for jn, tb, tc, v in d["rows"]}
out["truth"] = {jn: tc for jn, tb, tc, v in d["rows"]}
out["bones"] = {jn: tb for jn, tb, tc, v in d["rows"]}
out["body"] = dict(V0=RS.body_pick("doll", 0.9), V1=RS.body_pick("doll", 0.9), R=RS.body_pick("doll", 0.95), LOO_a=RS.body_pick("doll", 0.9), LOO_b=RS.body_pick("doll", 0.9), truth="waist.001")
json.dump(out, open(os.path.join(RS.RES, "doll_picks.json"), "w"), indent=1)
for jn in out["bones"]: print("%-8s %-14s truth %-14s V0 %-14s V1 %-14s R %-14s LOOa %-14s LOOb %s" % (jn, out["bones"][jn], out["truth"][jn], out["V0"][jn], out["V1"][jn], out["R"][jn], out["LOO_a"][jn], out["LOO_b"][jn]))
print(out["body"])
