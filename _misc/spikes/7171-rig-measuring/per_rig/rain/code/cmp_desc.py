"""compare two analyse() outputs: what changed in the derived description"""
def summarize(a):
    return dict(
      best={b:(f["best"]["ctrl"],f["best"]["state"]) if f["best"] else None for b,f in a["fk"].items()},
      qual={b:sorted({(q["ctrl"],q["state"]) for q in f["qualifying"]}) for b,f in a["fk"].items()},
      ik=sorted({(i["ctrl"],i["state"],i["kind"],i["end"]) for i in a["ik_candidates"]}),
      body=[b["ctrl"] for b in a["body_ranking"]],
      pairs=sorted(tuple(sorted((p["a"],p["b"]))) for p in a["mirror"]["pairs"]),
      dead={c:(tuple(map(tuple,v["dead_unlocked"])),v["n_live"]) for c,v in a["channel_liveness_state0"].items()})
def diff(a,b,label=""):
    A,B=summarize(a),summarize(b); out={}
    out["best_changed"]=[k for k in A["best"] if A["best"][k]!=B["best"].get(k)]
    out["qual_changed"]=[k for k in A["qual"] if A["qual"][k]!=B["qual"].get(k)]
    out["ik_same"]=A["ik"]==B["ik"]; out["ik_diff"]=(sorted(set(A["ik"])-set(B["ik"]))[:6],sorted(set(B["ik"])-set(A["ik"]))[:6])
    out["body_same"]=A["body"]==B["body"]; out["pairs_same"]=A["pairs"]==B["pairs"]
    out["liveness_changed"]=[c for c in A["dead"] if A["dead"][c]!=B["dead"].get(c)][:10]
    return out
