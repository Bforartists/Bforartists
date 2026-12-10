"""S2: traces numbers of the prototype's FINDINGS to its own result files (plain Python, read-only)."""
import json, os, statistics
W = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
R = os.path.join(W, "results")
out = {}
ms_all, over = [], 0
per = {}
for subj in ("light", "heavy", "body_female_stylized", "body_male_stylized"):
    xs = []
    for aim in ("shoulder", "mid"):
        d = json.load(open(os.path.join(R, "t1_%s_%s.json" % (subj, aim))))
        for k, v in d["views"].items():
            xs += [r["ms"] for r in [v["exact"]] + v["drops"]]
    xs.sort()
    per[subj] = dict(n=len(xs), median=round(statistics.median(xs), 1), p95=round(xs[int(0.95 * len(xs))], 1), max=round(xs[-1], 1), over20=sum(1 for x in xs if x > 20))
    ms_all += xs
out["t1_ms_per_body_incl_exact"] = per
out["t1_searches_total"] = len(ms_all)
out["t1_over20_total"] = sum(1 for x in ms_all if x > 20)
for f in ("t1_sculpt.json", "t1_sculpt_hi.json"):
    d = json.load(open(os.path.join(R, f)))
    out[f + "_keys"] = list(d.keys())[:20]
t3 = json.load(open(os.path.join(R, "t3_module.json")))
out["t3"] = dict(passed=t3["passed"], total=t3["total"], make_state=(t3["info"].get("make_state_ms_tube"), t3["info"].get("make_state_ms_socket")))
t2 = json.load(open(os.path.join(R, "t2_socket_arm.json")))
out["t2_socket_build_ms"] = t2["build_ms"]
out["t2_socket_bind_changed"] = t2["report"]["bind"]
for f in ("t2_sculpt3k_arm.json", "t2_sculpt198k_arm.json"):
    d = json.load(open(os.path.join(R, f)))
    out[f] = dict(build_ms=d.get("build_ms"), bind=d["report"].get("bind"), unweighted=d.get("unweighted_vertices"), inside=d.get("bones_inside_mesh"), ops=d.get("operators_7179"))
json.dump(out, open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results", "s2_trace.json"), "w"), indent=1)
print(json.dumps(out, indent=1)[:4000])
