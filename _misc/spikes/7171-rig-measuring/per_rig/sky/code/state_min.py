"""how often is the reported best state (a) 1 = every switch flipped, while the same control also qualifies with fewer flips (0 or one switch)?"""
import json, offline as O
V0 = "ik,carry,pivot,dof,mixed,nmoved,nall,shape,depth,state,pivotv,ratio"
tot = {}
for k, tag in O.RIGS:
    out = O.run(V0, rigs=[(k, tag)])[k]; j = json.load(open(O.D + "tmpx_%s.json" % k)); fk = j["analysis"]["fk"]; M = j["meta"]
    nflip = {0: 0, 1: len([s for s in M["switches"] if s["kind"] == "prop" and s.get("changes_influence")])}
    for s in M["switches"]:
        if s.get("state_id"): nflip[s["state_id"]] = 1
    n1 = nfix = 0; ex = []
    for r in out["rows"]:
        if r["virtual"] or not r["measured_ctrl"]: continue
        f = fk.get(r["mapped_bone"]); b = f["best"]
        if b["state"] == 1:
            n1 += 1
            alts = [q for q in f["qualifying"] if q["ctrl"] == b["ctrl"] and q["carries"] == b["carries_children"] and nflip.get(q["state"], 99) < nflip[1]]
            if alts: nfix += 1; ex.append((r["joint"], min(q["state"] for q in alts)))
    tot[k] = (n1, nfix, nflip[1]); print(k, "joints whose best is state 1:", n1, "| of those a state with fewer flips exists:", nfix, "| flips in state 1:", nflip[1], ex[:8], flush=True)
