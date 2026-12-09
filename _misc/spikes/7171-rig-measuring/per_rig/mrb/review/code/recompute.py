"""Recompute A/B of the three proposed rules (and V0) on the nine rigs with the reviewer's own ranking code; cross-check V0 against the frozen analyse;
compare with the investigator's final_eval.json. Writes results/recompute.json and results/recompute.txt (stdout)."""
import sys, os, json, pickle, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import myrank as M
t0 = time.time()
rigs = {}
for tag, k in M.RIGS:
    rigs[k] = M.Rig(tag, k); print("loaded", k, len(rigs[k].recs), "records", "%.0fs" % (time.time() - t0), flush=True)
pickle.dump({k: (r.recs, r.joint_rows, r.names, r.H, r.ik_ctrl, r.ik_driven, r.ctrl, r.allb, r.gorder, r.depth, r.frozen_fk, r.guess is not None) for k, r in rigs.items()},
            open(os.path.join(os.path.dirname(__file__), "..", "tmp", "rigs_cache.pkl"), "wb"))
inv = json.load(open("D:/bfa_spikes_work/7171-measure/per_rig/mrb/results/final_eval.json"))
out = {}
for name, (kw, order) in M.RULES.items():
    tot = dict(A=0, B=0); per = {}
    for k, r in rigs.items():
        F = r.features(**kw); A, B, rows = M.score(r, F, order); tot["A"] += A; tot["B"] += B; per[k] = dict(A=A, B=B, rows=rows)
    out[name] = dict(total=tot, per=per)
    print("%-75s A %3d B %3d | %s" % (name, tot["A"], tot["B"], " ".join("%s %d" % (k, v["A"]) for k, v in per.items())))
# cross-check: V0 picks == frozen analyse picks for every joint bone
mism = []
for k, r in rigs.items():
    for row, jr in zip(out["V0 frozen order"]["per"][k]["rows"], r.joint_rows):
        if jr["virtual"] or not jr["tb"]: continue
        if row["pick"] != r.frozen_fk.get(jr["tb"]): mism.append((k, row["joint"], row["pick"], r.frozen_fk.get(jr["tb"])))
print("V0 vs frozen analyse pick mismatches:", mism)
# vs investigator
for k in rigs:
    a = inv[k]["RULE"]; b = out["MrB rule (rel 0.4-2.5; carry2,pivot,mixed,shape + tail without carry)"]["per"][k]
    a0 = inv[k]["V0 frozen (reanalysed)"]; b0 = out["V0 frozen order"]["per"][k]
    print("  %-8s investigator RULE A %2d B %2d | mine A %2d B %2d || V0 investigator A %2d B %2d | mine A %2d B %2d" % (k, a["A"], a["B"], b["A"], b["B"], a0["A"], a0["B"], b0["A"], b0["B"]))
json.dump(out, open(os.path.join(os.path.dirname(__file__), "..", "results", "recompute.json"), "w"), indent=1, default=str)
# joint-by-joint comparison of the three rules
names = list(M.RULES)
print("\nJoint by joint (only joints where the five orderings do not all agree on right/wrong):")
for k in rigs:
    for i, jr in enumerate(rigs[k].joint_rows):
        oks = [out[n]["per"][k]["rows"][i]["A"] for n in names]
        if len(set(oks)) > 1:
            print("  %-8s %-8s truth %-16s | %s" % (k, jr["joint"], jr["tc"], " | ".join("%s%s" % ("OK " if out[n]["per"][k]["rows"][i]["A"] else "-- ", out[n]["per"][k]["rows"][i]["pick"]) for n in names)))
