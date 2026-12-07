"""score reviewer runs (plain python): python rv_score.py <tag>...  -> A strict, A in list, body, mirror v1, C, misses, rotation modes actually measured"""
import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import score_gen as SG
out = {}
for t in sys.argv[1:]:
    row, o = SG.score(t)
    res = json.load(open(SG.R + "%s_mixamo.json" % t)); meta = res["meta"]
    modes = sorted({c["rotation_mode"] for c in meta["controls"]})
    miss = [(r["joint"], r["truth_ctrl"].split(":")[-1] if r["truth_ctrl"] else None, (r["measured_ctrl"] or "None").split(":")[-1], r.get("truth_ctrl_rank_in_qualifying"), r.get("why", {}).get("ratio"), r.get("why", {}).get("pivot_mm")) for r in o["rows"] if not r["A"]]
    print("%-20s A %2d inList %2d body %-16s %s mirror %s C %2d height %.3f modes %s" % (t, row["A"], row["Aq"], row["body"].split(":")[-1] if row["body"] else None, "ok" if row["body_ok"] else "WRONG", row["mirror"], row["C"], meta["height"], modes))
    print("     body top4", [(b[0].split(":")[-1], round(b[1], 2), b[2]) for b in o["body_ranking"]])
    for m in miss: print("     A-miss", m)
    out[t] = dict(row=row, misses=miss, body_ranking=o["body_ranking"], modes=modes, info={k: v for k, v in meta["open_info"].items() if k != "pose_sample_after"})
json.dump(out, open(SG.R + "rv_scores_%s.json" % (sys.argv[1] if len(sys.argv) == 2 else "batch_" + sys.argv[1]), "w"), indent=1, default=str)
