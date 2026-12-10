"""Collects results/t1_*.json into results/t1_summary.json and prints the tables used in FINDINGS (plain Python)."""
import json, os, statistics
R = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
VIEWS = ["front", "back", "low_front_up", "top", "three_q_fl", "three_q_fr", "deg60_arm", "left_side"]
out = {}
for subj in ("light", "heavy", "body_female_stylized", "body_male_stylized"):
    for aim in ("shoulder", "mid"):
        f = os.path.join(R, "t1_%s_%s.json" % (subj, aim))
        if not os.path.exists(f):
            continue
        d = json.load(open(f))
        rows = {}
        for v in VIEWS:
            drops = []
            exact = []
            for pk in ("ortho", "persp"):
                e = d["views"]["%s_%s" % (v, pk)]
                drops += e["drops"]
                exact.append(e["exact"])
            ok = [x for x in drops if x["ok"]]
            row = dict(found=len(ok), of=len(drops), root_ok=sum(1 for x in ok if x.get("root_ok")))
            for k in ("shoulder", "elbow", "wrist", "medial_mean"):
                xs = [x[k] for x in ok]
                row[k] = dict(median=statistics.median(xs), max=max(xs)) if xs else None
            ex = [x for x in exact if x["ok"]]
            row["exact"] = {k: statistics.median([x[k] for x in ex]) for k in ("shoulder", "elbow", "wrist")} if ex else None
            row["ms_median"] = statistics.median([x["ms"] for x in drops])
            row["casts_median"] = statistics.median([x["casts"] for x in drops])
            rows[v] = row
        out["%s_%s" % (subj, aim)] = rows
json.dump(out, open(os.path.join(R, "t1_summary.json"), "w"), indent=1)
for key, rows in out.items():
    print("T1-summary", key)
    for v, r in rows.items():
        f = lambda k: ("%4.0f/%4.0f" % (r[k]["median"], r[k]["max"])) if r[k] else "   -   "
        print("   %-13s found %2d/%2d root %2d  sh %s el %s wr %s med %s  ms %.1f casts %d" % (v, r["found"], r["of"], r["root_ok"], f("shoulder"), f("elbow"), f("wrist"), f("medial_mean"), r["ms_median"], r["casts_median"]))
